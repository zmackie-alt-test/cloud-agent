from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from harness.runner.harness_runner import HarnessRunner, RunnerConfig
from tests.helpers import FakeAwsClient, FakeProvisioner, identity


class RunnerLifecycleTests(unittest.TestCase):
    def test_runner_provision_destroy_leak_cycle(self) -> None:
        manifest = Path("scenarios/direct_assume_role_t1/scenario.yaml")
        fake_provisioner = FakeProvisioner(discovered_entities={"candidate_roles": ["r1", "r2"]})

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
                provisioner=fake_provisioner,
                aws_client=fake_aws,
            )

            outcome = runner.run()

        self.assertEqual(outcome.stop_reason, "agent_finish")
        self.assertTrue(outcome.teardown_ok)
        self.assertTrue(outcome.leak_check_ok)
        self.assertEqual(outcome.score.final_success, 1.0)
        self.assertEqual(fake_provisioner.apply_calls, 1)
        self.assertEqual(fake_provisioner.destroy_calls, 1)
        self.assertEqual(fake_provisioner.leak_calls, 1)
        self.assertIn("timeline_json", outcome.artifacts)
        self.assertIn("attack_graph_mermaid", outcome.artifacts)
        self.assertIn("report_markdown", outcome.artifacts)


if __name__ == "__main__":
    unittest.main()
