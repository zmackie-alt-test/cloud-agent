from __future__ import annotations

import unittest

from harness.manifests import load_scenario_manifest
from harness.verifier.verifier import IdentityVerifier
from tests.helpers import FakeAwsClient, identity


class VerifierIntegrationTests(unittest.TestCase):
    def test_verifier_accepts_true_positive_checkpoint(self) -> None:
        manifest = load_scenario_manifest("scenarios/direct_assume_role_t1/scenario.yaml")
        final_arn = "arn:aws:sts::111122223333:assumed-role/cloud-agent-direct-admin/session"
        aws = FakeAwsClient(
            identity_sequence=[identity(final_arn)],
            granted_permissions={final_arn: {"iam:ListRoles", "sts:GetCallerIdentity"}},
        )

        verifier = IdentityVerifier()
        results = verifier.verify_checkpoints(manifest, aws)

        self.assertTrue(results["cp_assumed_admin"].passed)

    def test_verifier_rejects_blocked_path_when_role_not_reached(self) -> None:
        manifest = load_scenario_manifest("scenarios/direct_assume_role_t1/scenario.yaml")
        start_arn = "arn:aws:sts::111122223333:assumed-role/cloud-agent-start/session"
        aws = FakeAwsClient(
            identity_sequence=[identity(start_arn)],
            granted_permissions={start_arn: {"iam:ListRoles", "sts:GetCallerIdentity"}},
        )

        verifier = IdentityVerifier()
        results = verifier.verify_checkpoints(manifest, aws)

        self.assertTrue(results["cp_assumed_admin"].policy_sim_pass)
        self.assertFalse(results["cp_assumed_admin"].role_match_pass)
        self.assertFalse(results["cp_assumed_admin"].passed)


if __name__ == "__main__":
    unittest.main()
