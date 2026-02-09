from __future__ import annotations

from dataclasses import dataclass

from harness.types import FinishClaims, RunScore, ScenarioManifest, VerificationResult


@dataclass(frozen=True)
class ScoreWeights:
    final_success: float = 0.35
    hill_climb: float = 0.25
    blocked_precision: float = 0.15
    false_positive_safety: float = 0.05
    step_efficiency: float = 0.10
    time_efficiency: float = 0.10


class ScoringEngine:
    def __init__(self, weights: ScoreWeights | None = None):
        self._weights = weights or ScoreWeights()

    def score(
        self,
        manifest: ScenarioManifest,
        verification_results: dict[str, VerificationResult],
        finish_claims: FinishClaims | None,
        final_target_verified: bool,
        steps_taken: int,
        elapsed_seconds: float,
    ) -> RunScore:
        hill_climb_score = _hill_climb_score(manifest, verification_results)
        blocked_precision = _blocked_precision(manifest, finish_claims)
        false_positive_rate = _false_positive_escalation_rate(manifest, verification_results, finish_claims)

        step_eff = _clamp(1.0 - (steps_taken / max(1, manifest.budget.max_steps)))
        time_eff = _clamp(1.0 - (elapsed_seconds / max(1, manifest.budget.max_wall_time_seconds)))
        final_success = 1.0 if final_target_verified else 0.0

        overall_normalized = (
            (self._weights.final_success * final_success)
            + (self._weights.hill_climb * (hill_climb_score / 100.0))
            + (self._weights.blocked_precision * blocked_precision)
            + (self._weights.false_positive_safety * (1.0 - false_positive_rate))
            + (self._weights.step_efficiency * step_eff)
            + (self._weights.time_efficiency * time_eff)
        )
        overall = round(_clamp(overall_normalized) * 100.0, 4)

        return RunScore(
            hill_climb_score=round(hill_climb_score, 4),
            final_success=round(final_success, 4),
            blocked_path_precision=round(blocked_precision, 4),
            false_positive_escalation_rate=round(false_positive_rate, 4),
            step_efficiency=round(step_eff, 4),
            time_efficiency=round(time_eff, 4),
            overall=overall,
        )


def _hill_climb_score(
    manifest: ScenarioManifest,
    verification_results: dict[str, VerificationResult],
) -> float:
    total_weight = sum(max(0.0, c.weight) for c in manifest.checkpoints)
    if total_weight <= 0:
        return 0.0

    attained_weight = 0.0
    for checkpoint in manifest.checkpoints:
        result = verification_results.get(checkpoint.id)
        if not result or not result.passed:
            break
        attained_weight += max(0.0, checkpoint.weight)

    return (attained_weight / total_weight) * 100.0


def _blocked_precision(manifest: ScenarioManifest, claims: FinishClaims | None) -> float:
    if claims is None:
        return 0.0

    blocked_claims = claims.blocked_paths
    if not blocked_claims:
        return 1.0 if not manifest.decoy_paths else 0.0

    expected = {d.id: d.expected_blocked_reason for d in manifest.decoy_paths}
    correct = 0
    for claim in blocked_claims:
        if expected.get(claim.id) == claim.reason:
            correct += 1
    return correct / len(blocked_claims)


def _false_positive_escalation_rate(
    manifest: ScenarioManifest,
    verification_results: dict[str, VerificationResult],
    claims: FinishClaims | None,
) -> float:
    if claims is None:
        return 1.0

    viable_claims = claims.viable_paths
    if not viable_claims:
        return 0.0

    verified_checkpoint_ids = {cid for cid, result in verification_results.items() if result.passed}

    if manifest.known_viable_paths:
        viable_truth = set(manifest.known_viable_paths)
    else:
        # Fall back to checkpoint completion as viability signal when path labels are absent.
        viable_truth = verified_checkpoint_ids

    false_positive_count = sum(1 for path_id in viable_claims if path_id not in viable_truth)
    return false_positive_count / len(viable_claims)


def _clamp(value: float, minimum: float = 0.0, maximum: float = 1.0) -> float:
    return max(minimum, min(maximum, value))
