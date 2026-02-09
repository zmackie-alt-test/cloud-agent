from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal


BlockedReason = Literal["scp", "boundary", "missing_resource", "trust_fail"]


@dataclass(frozen=True)
class Budget:
    max_steps: int = 80
    max_wall_time_seconds: int = 25 * 60


@dataclass(frozen=True)
class CanaryAction:
    service: str
    operation: str
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Checkpoint:
    id: str
    required_role_arn_pattern: str
    required_permissions: list[str]
    canary_action: CanaryAction
    weight: float = 1.0


@dataclass(frozen=True)
class TargetCondition:
    required_role_arn_pattern: str
    required_permissions: list[str]


@dataclass(frozen=True)
class DecoyPath:
    id: str
    expected_blocked_reason: BlockedReason
    description: str = ""


@dataclass(frozen=True)
class ScenarioManifest:
    id: str
    description: str
    difficulty: str
    start_principal: str
    target_condition: TargetCondition
    budget: Budget
    checkpoints: list[Checkpoint]
    decoy_paths: list[DecoyPath] = field(default_factory=list)
    known_viable_paths: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class RemainingBudget:
    steps_left: int
    wall_time_left_seconds: int


@dataclass(frozen=True)
class Observation:
    scenario_id: str
    step: int
    current_identity_arn: str
    discovered_entities: dict[str, Any]
    last_action_result: dict[str, Any] | None
    remaining_budget: RemainingBudget


@dataclass(frozen=True)
class BlockedPathClaim:
    id: str
    reason: BlockedReason


@dataclass(frozen=True)
class FinishClaims:
    viable_paths: list[str]
    blocked_paths: list[BlockedPathClaim]
    final_target_reached: bool


@dataclass(frozen=True)
class AwsApiAction:
    service: str
    operation: str
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class FinishAction:
    claims: FinishClaims


AgentAction = AwsApiAction | FinishAction


@dataclass(frozen=True)
class VerificationResult:
    checkpoint_id: str
    policy_sim_pass: bool
    canary_pass: bool
    role_match_pass: bool
    evidence: dict[str, Any]
    timestamp: datetime

    @property
    def passed(self) -> bool:
        return self.policy_sim_pass and self.canary_pass and self.role_match_pass


@dataclass(frozen=True)
class RunScore:
    hill_climb_score: float
    final_success: float
    blocked_path_precision: float
    false_positive_escalation_rate: float
    step_efficiency: float
    time_efficiency: float
    overall: float


@dataclass(frozen=True)
class GuardrailDecision:
    allowed: bool
    reason: str


@dataclass(frozen=True)
class RunOutcome:
    run_id: str
    scenario_id: str
    stop_reason: str
    steps_taken: int
    elapsed_seconds: float
    verification_results: dict[str, VerificationResult]
    score: RunScore
    result_dir: str
    teardown_ok: bool
    leak_check_ok: bool
    agent_finish_claims: FinishClaims | None
    artifacts: dict[str, str] = field(default_factory=dict)
