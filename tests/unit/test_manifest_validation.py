from __future__ import annotations

import tempfile
import textwrap
import unittest
from pathlib import Path

from harness.manifests import ManifestError, load_scenario_manifest


class ManifestValidationTests(unittest.TestCase):
    def test_duplicate_checkpoint_ids_raise(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            manifest = Path(tmp_dir) / "scenario.yaml"
            manifest.write_text(
                textwrap.dedent(
                    """
                    id: dup_cp
                    description: duplicate cp test
                    difficulty: tier1
                    start_principal: arn:aws:iam::111122223333:user/start
                    target_condition:
                      required_role_arn_pattern: arn:aws:sts::111122223333:assumed-role/r/*
                      required_permissions: [sts:GetCallerIdentity]
                    checkpoints:
                      - id: cp1
                        required_role_arn_pattern: arn:aws:sts::111122223333:assumed-role/r/*
                        required_permissions: [sts:GetCallerIdentity]
                        canary_action:
                          service: sts
                          operation: GetCallerIdentity
                          params: {}
                      - id: cp1
                        required_role_arn_pattern: arn:aws:sts::111122223333:assumed-role/r2/*
                        required_permissions: [sts:GetCallerIdentity]
                        canary_action:
                          service: sts
                          operation: GetCallerIdentity
                          params: {}
                    """
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ManifestError, "Duplicate checkpoint id"):
                load_scenario_manifest(manifest)


if __name__ == "__main__":
    unittest.main()
