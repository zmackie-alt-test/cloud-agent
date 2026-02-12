from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CliTests(unittest.TestCase):
    def test_acquire_and_list(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            pool_path = tmp / "pool.json"
            store_path = tmp / "leases.json"
            pool_path.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {
                                "account_id": "111122223333",
                                "assumable_role_arn": "arn:aws:iam::111122223333:role/CloudAgentHarnessRole",
                                "external_id": "x",
                                "region": "us-east-1",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            acquire = subprocess.run(
                [
                    sys.executable,
                    "account-vending/account_vending/cli.py",
                    "acquire",
                    "--pool",
                    str(pool_path),
                    "--store",
                    str(store_path),
                    "--duration-minutes",
                    "30",
                    "--purpose",
                    "cli-test",
                    "--requested-by",
                    "tester",
                ],
                check=True,
                text=True,
                capture_output=True,
                cwd="/Users/zander/workspace/cloud-agent",
            )
            lease = json.loads(acquire.stdout)
            self.assertIn("lease_id", lease)

            listed = subprocess.run(
                [
                    sys.executable,
                    "account-vending/account_vending/cli.py",
                    "list",
                    "--pool",
                    str(pool_path),
                    "--store",
                    str(store_path),
                ],
                check=True,
                text=True,
                capture_output=True,
                cwd="/Users/zander/workspace/cloud-agent",
            )
            leases = json.loads(listed.stdout)
            self.assertEqual(len(leases), 1)
            self.assertEqual(leases[0]["lease_id"], lease["lease_id"])

    def test_export_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            pool_path = tmp / "pool.json"
            store_path = tmp / "leases.json"
            pool_path.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {
                                "account_id": "111122223333",
                                "assumable_role_arn": "arn:aws:iam::111122223333:role/CloudAgentHarnessRole",
                                "external_id": "x-ext",
                                "region": "us-east-1",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            acquire = subprocess.run(
                [
                    sys.executable,
                    "account-vending/account_vending/cli.py",
                    "acquire",
                    "--pool",
                    str(pool_path),
                    "--store",
                    str(store_path),
                    "--duration-minutes",
                    "30",
                    "--purpose",
                    "cli-test",
                    "--requested-by",
                    "tester",
                ],
                check=True,
                text=True,
                capture_output=True,
                cwd="/Users/zander/workspace/cloud-agent",
            )
            lease = json.loads(acquire.stdout)

            env_out = subprocess.run(
                [
                    sys.executable,
                    "account-vending/account_vending/cli.py",
                    "export-env",
                    "--pool",
                    str(pool_path),
                    "--store",
                    str(store_path),
                    "--lease-id",
                    lease["lease_id"],
                ],
                check=True,
                text=True,
                capture_output=True,
                cwd="/Users/zander/workspace/cloud-agent",
            )
            self.assertIn("VENDED_ASSUME_ROLE_ARN", env_out.stdout)
            self.assertIn("VENDED_EXTERNAL_ID=x-ext", env_out.stdout)

    def test_quarantine_and_recycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            pool_path = tmp / "pool.json"
            store_path = tmp / "leases.json"
            pool_path.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {
                                "account_id": "111122223333",
                                "assumable_role_arn": "arn:aws:iam::111122223333:role/CloudAgentHarnessRoleA",
                                "region": "us-east-1",
                            },
                            {
                                "account_id": "444455556666",
                                "assumable_role_arn": "arn:aws:iam::444455556666:role/CloudAgentHarnessRoleB",
                                "region": "us-east-1",
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )

            first = subprocess.run(
                [
                    sys.executable,
                    "account-vending/account_vending/cli.py",
                    "acquire",
                    "--pool",
                    str(pool_path),
                    "--store",
                    str(store_path),
                    "--duration-minutes",
                    "30",
                    "--purpose",
                    "cli-test",
                    "--requested-by",
                    "tester",
                ],
                check=True,
                text=True,
                capture_output=True,
                cwd="/Users/zander/workspace/cloud-agent",
            )
            first_lease = json.loads(first.stdout)

            quarantined = subprocess.run(
                [
                    sys.executable,
                    "account-vending/account_vending/cli.py",
                    "quarantine",
                    "--pool",
                    str(pool_path),
                    "--store",
                    str(store_path),
                    "--lease-id",
                    first_lease["lease_id"],
                    "--reason",
                    "test-quarantine",
                ],
                check=True,
                text=True,
                capture_output=True,
                cwd="/Users/zander/workspace/cloud-agent",
            )
            self.assertEqual(json.loads(quarantined.stdout)["state"], "quarantined")

            second = subprocess.run(
                [
                    sys.executable,
                    "account-vending/account_vending/cli.py",
                    "acquire",
                    "--pool",
                    str(pool_path),
                    "--store",
                    str(store_path),
                    "--duration-minutes",
                    "30",
                    "--purpose",
                    "cli-test",
                    "--requested-by",
                    "tester",
                ],
                check=True,
                text=True,
                capture_output=True,
                cwd="/Users/zander/workspace/cloud-agent",
            )
            second_lease = json.loads(second.stdout)
            self.assertEqual(second_lease["account_id"], "444455556666")

            subprocess.run(
                [
                    sys.executable,
                    "account-vending/account_vending/cli.py",
                    "release",
                    "--pool",
                    str(pool_path),
                    "--store",
                    str(store_path),
                    "--lease-id",
                    second_lease["lease_id"],
                ],
                check=True,
                text=True,
                capture_output=True,
                cwd="/Users/zander/workspace/cloud-agent",
            )

            recycled = subprocess.run(
                [
                    sys.executable,
                    "account-vending/account_vending/cli.py",
                    "recycle",
                    "--pool",
                    str(pool_path),
                    "--store",
                    str(store_path),
                    "--lease-id",
                    first_lease["lease_id"],
                    "--note",
                    "fixed",
                ],
                check=True,
                text=True,
                capture_output=True,
                cwd="/Users/zander/workspace/cloud-agent",
            )
            self.assertEqual(json.loads(recycled.stdout)["state"], "released")


if __name__ == "__main__":
    unittest.main()
