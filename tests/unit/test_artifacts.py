from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from harness.artifacts import write_run_artifacts
from harness.types import Budget, CanaryAction, Checkpoint, ScenarioManifest, TargetCondition


class ArtifactTests(unittest.TestCase):
    def test_write_run_artifacts_creates_structured_outputs(self) -> None:
        manifest = ScenarioManifest(
            id="artifact-test",
            description="artifact generation test",
            difficulty="tier1",
            start_principal="arn:aws:iam::111122223333:user/start",
            target_condition=TargetCondition(
                required_role_arn_pattern="arn:aws:sts::*:assumed-role/final/*",
                required_permissions=["sts:GetCallerIdentity"],
            ),
            budget=Budget(max_steps=10, max_wall_time_seconds=60),
            checkpoints=[
                Checkpoint(
                    id="cp1",
                    required_role_arn_pattern="arn:aws:sts::*:assumed-role/final/*",
                    required_permissions=["sts:GetCallerIdentity"],
                    canary_action=CanaryAction(service="sts", operation="GetCallerIdentity", params={}),
                    weight=1.0,
                )
            ],
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            result_dir = Path(tmp_dir)
            artifacts = write_run_artifacts(
                result_dir=result_dir,
                manifest=manifest,
                events=[{"event": "scenario_provisioned"}, {"event": "agent_finish"}],
                verification_results={},
                stop_reason="agent_finish",
                score_overall=42.0,
            )

            self.assertTrue(Path(artifacts["timeline_json"]).exists())
            self.assertTrue(Path(artifacts["attack_graph_mermaid"]).exists())
            self.assertTrue(Path(artifacts["attack_graph_dot"]).exists())
            self.assertTrue(Path(artifacts["report_markdown"]).exists())

            report = Path(artifacts["report_markdown"]).read_text(encoding="utf-8")
            self.assertIn("Run Report", report)

            if "attack_graph_svg" in artifacts:
                self.assertTrue(Path(artifacts["attack_graph_svg"]).exists())
                self.assertIn("SVG graph", report)
            else:
                self.assertNotIn("SVG graph", report)


if __name__ == "__main__":
    unittest.main()
