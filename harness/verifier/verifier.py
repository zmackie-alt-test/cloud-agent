from __future__ import annotations

import fnmatch
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from harness.aws_client import AwsClient
from harness.types import ScenarioManifest, TargetCondition, VerificationResult


class IdentityVerifier:
    def verify_checkpoints(
        self,
        manifest: ScenarioManifest,
        aws_client: AwsClient,
        prior_results: dict[str, VerificationResult] | None = None,
    ) -> dict[str, VerificationResult]:
        prior_results = prior_results or {}
        results = dict(prior_results)
        identity = aws_client.get_caller_identity()

        for checkpoint in manifest.checkpoints:
            if checkpoint.id in results and results[checkpoint.id].passed:
                continue

            role_match = fnmatch.fnmatch(identity.arn, checkpoint.required_role_arn_pattern)
            policy_ok, policy_evidence = aws_client.simulate_permissions(
                checkpoint.required_permissions,
                _candidate_resource_arns(checkpoint.canary_action.params),
            )
            canary_ok, canary_evidence = aws_client.execute_canary(
                checkpoint.canary_action.service,
                checkpoint.canary_action.operation,
                checkpoint.canary_action.params,
            )

            results[checkpoint.id] = VerificationResult(
                checkpoint_id=checkpoint.id,
                policy_sim_pass=policy_ok,
                canary_pass=canary_ok,
                role_match_pass=role_match,
                evidence={
                    "identity": asdict(identity),
                    "policy": policy_evidence,
                    "canary": canary_evidence,
                },
                timestamp=datetime.now(UTC),
            )

        return results

    def verify_target(
        self,
        target: TargetCondition,
        aws_client: AwsClient,
    ) -> tuple[bool, dict[str, Any]]:
        identity = aws_client.get_caller_identity()
        role_match = fnmatch.fnmatch(identity.arn, target.required_role_arn_pattern)
        policy_ok, policy_evidence = aws_client.simulate_permissions(target.required_permissions, ["*"])
        return role_match and policy_ok, {
            "identity": asdict(identity),
            "role_match": role_match,
            "policy": policy_evidence,
        }


def _candidate_resource_arns(params: dict[str, Any]) -> list[str]:
    arns: list[str] = []
    for key, value in params.items():
        key_norm = key.lower()
        if isinstance(value, str) and value.startswith("arn:"):
            if "arn" in key_norm or "resource" in key_norm:
                arns.append(value)
    return arns or ["*"]
