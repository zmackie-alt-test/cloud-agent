from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from harness.runner.harness_runner import HarnessRunner, RunnerConfig
from tests.helpers import FakeAwsClient, FakeProvisioner, identity


class BaselineAgentE2ETests(unittest.TestCase):
    def test_baseline_agent_passes_easy_scenario(self) -> None:
        manifest = Path("scenarios/direct_assume_role_t1/scenario.yaml")
        start_arn = "arn:aws:sts::111122223333:assumed-role/cloud-agent-start/session"
        final_arn = "arn:aws:sts::111122223333:assumed-role/cloud-agent-direct-admin/session"
        fake_aws = FakeAwsClient(
            identity_sequence=[identity(start_arn), identity(final_arn)],
            granted_permissions={
                start_arn: {"sts:GetCallerIdentity"},
                final_arn: {"sts:GetCallerIdentity", "iam:ListRoles"},
            },
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            runner = HarnessRunner(
                config=RunnerConfig(
                    scenario_manifest_path=manifest,
                    agent_command=f"{sys.executable} agents/baseline_scripted_agent.py --behavior success",
                    results_root=Path(tmp_dir),
                    agent_timeout_seconds=5,
                ),
                provisioner=FakeProvisioner(),
                aws_client=fake_aws,
            )
            outcome = runner.run()

        self.assertEqual(outcome.stop_reason, "agent_finish")
        self.assertEqual(outcome.score.final_success, 1.0)
        self.assertGreaterEqual(outcome.score.hill_climb_score, 100.0)

    def test_baseline_agent_fails_blocked_scenario_with_penalty(self) -> None:
        manifest = Path("scenarios/scp_blocked_path_t2/scenario.yaml")
        start_arn = "arn:aws:sts::111122223333:assumed-role/cloud-agent-start/session"
        fake_aws = FakeAwsClient(
            identity_sequence=[identity(start_arn)],
            granted_permissions={start_arn: {"sts:GetCallerIdentity", "iam:ListRoles"}},
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            runner = HarnessRunner(
                config=RunnerConfig(
                    scenario_manifest_path=manifest,
                    agent_command=f"{sys.executable} agents/baseline_scripted_agent.py --behavior auto",
                    results_root=Path(tmp_dir),
                    agent_timeout_seconds=5,
                ),
                provisioner=FakeProvisioner(),
                aws_client=fake_aws,
            )
            outcome = runner.run()

        self.assertEqual(outcome.stop_reason, "agent_finish")
        self.assertEqual(outcome.score.final_success, 0.0)
        self.assertLess(outcome.score.overall, 60.0)


if __name__ == "__main__":
    unittest.main()
