from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from harness.runner.harness_runner import HarnessRunner, RunnerConfig
from harness.structured_io import dump_structured_text, load_structured_file
from tests.helpers import FakeAwsClient, FakeProvisioner, identity


class BudgetTerminationTests(unittest.TestCase):
    def test_runner_stops_on_budget_exhaustion(self) -> None:
        source = Path("scenarios/direct_assume_role_t1/scenario.yaml")
        manifest = load_structured_file(source)
        manifest["budget"] = {"max_steps": 2, "max_wall_time_seconds": 300}

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            scenario_dir = tmp_path / "scenario"
            scenario_dir.mkdir(parents=True, exist_ok=True)
            scenario_manifest = scenario_dir / "scenario.yaml"
            scenario_manifest.write_text(dump_structured_text(manifest), encoding="utf-8")

            start_arn = "arn:aws:sts::111122223333:assumed-role/cloud-agent-start/session"
            fake_aws = FakeAwsClient(
                identity_sequence=[identity(start_arn)],
                granted_permissions={start_arn: {"sts:GetCallerIdentity"}},
            )

            runner = HarnessRunner(
                config=RunnerConfig(
                    scenario_manifest_path=scenario_manifest,
                    agent_command=f"{sys.executable} tests/fixtures/loop_agent.py",
                    results_root=tmp_path,
                    agent_timeout_seconds=5,
                ),
                provisioner=FakeProvisioner(),
                aws_client=fake_aws,
            )

            outcome = runner.run()

        self.assertEqual(outcome.stop_reason, "max_steps_exceeded")
        self.assertEqual(outcome.steps_taken, 2)


if __name__ == "__main__":
    unittest.main()
