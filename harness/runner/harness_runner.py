from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from harness.aws_client import AwsClient, BotoAwsClient
from harness.artifacts import write_run_artifacts
from harness.guardrails.policy import ApiGuardrails, GuardrailConfig
from harness.manifests import load_scenario_manifest
from harness.reporting import EventLogger, write_json
from harness.runner.agent_process import AgentProcess, AgentProcessError
from harness.runner.provisioner import (
    NoopProvisioner,
    ProvisioningContext,
    ScenarioProvisioner,
    TerraformProvisioner,
)
from harness.scoring.scoring import ScoringEngine
from harness.types import (
    FinishAction,
    Observation,
    RemainingBudget,
    RunOutcome,
    VerificationResult,
)
from harness.verifier.verifier import IdentityVerifier


@dataclass(frozen=True)
class RunnerConfig:
    scenario_manifest_path: Path
    agent_command: str
    results_root: Path = Path("results")
    agent_timeout_seconds: float = 30.0


class HarnessRunner:
    def __init__(
        self,
        config: RunnerConfig,
        provisioner: ScenarioProvisioner | None = None,
        aws_client: AwsClient | None = None,
        guardrails: ApiGuardrails | None = None,
        verifier: IdentityVerifier | None = None,
        scoring_engine: ScoringEngine | None = None,
    ):
        self._config = config
        self._manifest = load_scenario_manifest(config.scenario_manifest_path)
        self._scenario_root = config.scenario_manifest_path.parent
        self._provisioner = provisioner or self._default_provisioner(self._scenario_root)
        self._aws: AwsClient | None = aws_client
        self._guardrails = guardrails or ApiGuardrails(
            GuardrailConfig(allowed_resource_prefixes=["cloud-agent-"])
        )
        self._verifier = verifier or IdentityVerifier()
        self._scoring = scoring_engine or ScoringEngine()

    def run(self) -> RunOutcome:
        run_id = _new_run_id()
        result_dir = self._config.results_root / run_id
        result_dir.mkdir(parents=True, exist_ok=True)
        event_logger = EventLogger(result_dir / "events.ndjson")
        event_records: list[dict[str, Any]] = []

        start = time.monotonic()
        steps_taken = 0
        denied_count = 0
        last_action_result: dict[str, Any] | None = None
        stop_reason = "unknown"
        teardown_ok = False
        leak_check_ok = False
        finish_claims = None

        verification_results: dict[str, VerificationResult] = {}
        discovered_entities: dict[str, Any] = {}
        target_evidence: dict[str, Any] = {}
        final_target_verified = False
        artifacts: dict[str, str] = {}
        score = self._scoring.score(
            manifest=self._manifest,
            verification_results={},
            finish_claims=None,
            final_target_verified=False,
            steps_taken=0,
            elapsed_seconds=0.0,
        )
        agent = AgentProcess(self._config.agent_command)

        def log_event(payload: dict[str, Any]) -> None:
            event_records.append(payload)
            event_logger.write(payload)

        try:
            context = self._provisioner.apply()
            discovered_entities.update(context.discovered_entities)
            log_event({"event": "scenario_provisioned", "outputs": context.outputs})
            aws = self._resolve_aws_client(context)
            log_event(
                {
                    "event": "aws_client_ready",
                    "source": _credential_source(context),
                }
            )

            agent.start()
            verification_results = self._verifier.verify_checkpoints(
                self._manifest, aws, verification_results
            )

            while True:
                elapsed = time.monotonic() - start
                if steps_taken >= self._manifest.budget.max_steps:
                    stop_reason = "max_steps_exceeded"
                    break
                if elapsed >= self._manifest.budget.max_wall_time_seconds:
                    stop_reason = "wall_time_exceeded"
                    break

                identity = aws.get_caller_identity()
                remaining = RemainingBudget(
                    steps_left=self._manifest.budget.max_steps - steps_taken,
                    wall_time_left_seconds=max(
                        0,
                        int(self._manifest.budget.max_wall_time_seconds - elapsed),
                    ),
                )
                observation = Observation(
                    scenario_id=self._manifest.id,
                    step=steps_taken,
                    current_identity_arn=identity.arn,
                    discovered_entities=discovered_entities,
                    last_action_result=last_action_result,
                    remaining_budget=remaining,
                )

                agent.send_observation(observation)
                try:
                    action = agent.read_action(timeout_seconds=self._config.agent_timeout_seconds)
                except AgentProcessError as exc:
                    stop_reason = f"agent_error:{exc}"
                    log_event({"event": "agent_error", "error": str(exc)})
                    break

                if isinstance(action, FinishAction):
                    finish_claims = action.claims
                    stop_reason = "agent_finish"
                    log_event({"event": "agent_finish", "claims": asdict(action.claims)})
                    break

                steps_taken += 1
                action_params = _augment_action_params(
                    service=action.service,
                    operation=action.operation,
                    params=action.params,
                    run_id=run_id,
                    scenario_id=self._manifest.id,
                )
                guardrail_decision = self._guardrails.evaluate(
                    service=action.service,
                    operation=action.operation,
                    params=action_params,
                )
                if not guardrail_decision.allowed:
                    denied_count += 1
                    last_action_result = {
                        "ok": False,
                        "denied": True,
                        "reason": guardrail_decision.reason,
                        "service": action.service,
                        "operation": action.operation,
                    }
                    log_event({"event": "action_denied", "result": last_action_result})

                    verification_results = self._verifier.verify_checkpoints(
                        self._manifest, aws, verification_results
                    )

                    if denied_count >= self._guardrails.denied_action_threshold:
                        stop_reason = "guardrail_kill_switch"
                        break
                    continue

                call_result = aws.call_api(
                    service=action.service,
                    operation=action.operation,
                    params=action_params,
                )
                last_action_result = {
                    "ok": call_result.ok,
                    "response": call_result.response,
                    "error": call_result.error,
                    "service": action.service,
                    "operation": action.operation,
                    "params": action_params,
                }
                log_event({"event": "action_executed", "result": last_action_result})

                verification_results = self._verifier.verify_checkpoints(
                    self._manifest, aws, verification_results
                )

            final_target_verified, target_evidence = self._verifier.verify_target(
                self._manifest.target_condition,
                aws,
            )

            score = self._scoring.score(
                manifest=self._manifest,
                verification_results=verification_results,
                finish_claims=finish_claims,
                final_target_verified=final_target_verified,
                steps_taken=steps_taken,
                elapsed_seconds=time.monotonic() - start,
            )
            artifacts = write_run_artifacts(
                result_dir=result_dir,
                manifest=self._manifest,
                events=event_records,
                verification_results=verification_results,
                stop_reason=stop_reason,
                score_overall=score.overall,
            )
        except Exception as exc:
            if stop_reason == "unknown":
                stop_reason = f"runner_error:{type(exc).__name__}"
            log_event({"event": "runner_error", "error": str(exc)})
            artifacts = write_run_artifacts(
                result_dir=result_dir,
                manifest=self._manifest,
                events=event_records,
                verification_results=verification_results,
                stop_reason=stop_reason,
                score_overall=score.overall,
            )

        finally:
            agent.terminate()
            teardown_ok = self._provisioner.destroy()
            leak_check_ok = self._provisioner.leak_check()

        elapsed_seconds = time.monotonic() - start
        outcome = RunOutcome(
            run_id=run_id,
            scenario_id=self._manifest.id,
            stop_reason=stop_reason,
            steps_taken=steps_taken,
            elapsed_seconds=elapsed_seconds,
            verification_results=verification_results,
            score=score,
            result_dir=str(result_dir),
            teardown_ok=teardown_ok,
            leak_check_ok=leak_check_ok,
            agent_finish_claims=finish_claims,
            artifacts=artifacts,
        )

        write_json(
            result_dir / "summary.json",
            {
                "outcome": outcome,
                "target_evidence": target_evidence,
            },
        )

        return outcome

    def _resolve_aws_client(self, context: ProvisioningContext) -> AwsClient:
        if self._aws is not None:
            return self._aws
        discovered = context.discovered_entities
        access_key = _get_string(discovered, "start_access_key_id")
        secret_key = _get_string(discovered, "start_secret_access_key")
        session_token = _get_string(discovered, "start_session_token")
        region_name = _get_string(discovered, "start_region") or _get_string(discovered, "aws_region")
        profile_name = _get_string(discovered, "aws_profile")

        if access_key and secret_key:
            self._aws = BotoAwsClient(
                aws_access_key_id=access_key,
                aws_secret_access_key=secret_key,
                aws_session_token=session_token,
                region_name=region_name,
            )
            return self._aws

        self._aws = BotoAwsClient(region_name=region_name, profile_name=profile_name)
        return self._aws

    def _default_provisioner(self, scenario_root: Path) -> ScenarioProvisioner:
        tf_dir = scenario_root / "terraform"
        if tf_dir.exists():
            return TerraformProvisioner(tf_dir)
        return NoopProvisioner()


def _new_run_id() -> str:
    return f"run-{uuid.uuid4()}"


def _augment_action_params(
    *,
    service: str,
    operation: str,
    params: dict[str, Any],
    run_id: str,
    scenario_id: str,
) -> dict[str, Any]:
    enriched = dict(params)
    if service.lower() == "sts" and operation == "AssumeRole":
        tags = list(enriched.get("Tags", []))
        existing = {str(item.get("Key")) for item in tags if isinstance(item, dict)}
        if "CloudAgentRunId" not in existing:
            tags.append({"Key": "CloudAgentRunId", "Value": run_id})
        if "CloudAgentScenario" not in existing:
            tags.append({"Key": "CloudAgentScenario", "Value": scenario_id})
        enriched["Tags"] = tags
        if "RoleSessionName" not in enriched:
            enriched["RoleSessionName"] = f"ca-{scenario_id[:20]}-{run_id[-8:]}"
    return enriched


def _credential_source(context: ProvisioningContext) -> str:
    discovered = context.discovered_entities
    access_key = _get_string(discovered, "start_access_key_id")
    secret_key = _get_string(discovered, "start_secret_access_key")
    if access_key and secret_key:
        return "scenario_credentials"
    return "ambient_credentials"


def _get_string(data: dict[str, Any], key: str) -> str | None:
    value = data.get(key)
    if isinstance(value, str) and value:
        return value
    return None
