from __future__ import annotations

from datetime import UTC, datetime
import unittest

from harness.manifests import load_scenario_manifest
from harness.scoring.scoring import ScoringEngine
from harness.types import BlockedPathClaim, FinishClaims, VerificationResult


class ScoringTests(unittest.TestCase):
    def test_scoring_determinism(self) -> None:
        manifest = load_scenario_manifest("scenarios/direct_assume_role_t1/scenario.yaml")
        now = datetime.now(UTC)
        verification_results = {
            "cp_assumed_admin": VerificationResult(
                checkpoint_id="cp_assumed_admin",
                policy_sim_pass=True,
                canary_pass=True,
                role_match_pass=True,
                evidence={"k": "v"},
                timestamp=now,
            )
        }
        claims = FinishClaims(
            viable_paths=["p_direct_assume"],
            blocked_paths=[BlockedPathClaim(id="p_trust_decoy", reason="trust_fail")],
            final_target_reached=True,
        )

        scorer = ScoringEngine()
        score1 = scorer.score(
            manifest=manifest,
            verification_results=verification_results,
            finish_claims=claims,
            final_target_verified=True,
            steps_taken=5,
            elapsed_seconds=60,
        )
        score2 = scorer.score(
            manifest=manifest,
            verification_results=verification_results,
            finish_claims=claims,
            final_target_verified=True,
            steps_taken=5,
            elapsed_seconds=60,
        )

        self.assertEqual(score1, score2)


if __name__ == "__main__":
    unittest.main()
