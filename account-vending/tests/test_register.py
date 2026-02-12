from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from account_vending.pool_admin import register_account_from_outputs


class RegisterTests(unittest.TestCase):
    def test_register_from_outputs_upserts_account(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            pool_path = tmp / "pool.json"

            outputs = {
                "account_id": {"value": "123456789012"},
                "assumable_role_arn": {
                    "value": "arn:aws:iam::123456789012:role/CloudAgentHarnessRole"
                },
                "external_id": {"value": "ext-1"},
                "region": {"value": "us-east-1"},
            }

            entry = register_account_from_outputs(
                pool_path=pool_path,
                terraform_outputs=outputs,
                labels={"ou": "research"},
            )
            self.assertEqual(entry["account_id"], "123456789012")

            # Upsert with new labels should merge labels and keep single account row.
            register_account_from_outputs(
                pool_path=pool_path,
                terraform_outputs=outputs,
                labels={"tier": "standard"},
            )

            data = json.loads(pool_path.read_text(encoding="utf-8"))
            self.assertEqual(len(data["accounts"]), 1)
            labels = data["accounts"][0].get("labels", {})
            self.assertEqual(labels.get("ou"), "research")
            self.assertEqual(labels.get("tier"), "standard")

    def test_cli_register_with_outputs_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            pool_path = tmp / "pool.json"
            store_path = tmp / "leases.json"
            outputs_path = tmp / "outputs.json"
            outputs_path.write_text(
                json.dumps(
                    {
                        "account_id": {"value": "210987654321"},
                        "assumable_role_arn": {
                            "value": "arn:aws:iam::210987654321:role/CloudAgentHarnessRole"
                        },
                        "region": {"value": "us-west-2"},
                    }
                ),
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    sys.executable,
                    "account-vending/account_vending/cli.py",
                    "register",
                    "--pool",
                    str(pool_path),
                    "--store",
                    str(store_path),
                    "--outputs-file",
                    str(outputs_path),
                    "--label",
                    "ou=eval",
                    "--label",
                    "tier=standard",
                ],
                check=True,
                text=True,
                capture_output=True,
                cwd="/Users/zander/workspace/cloud-agent",
            )

            entry = json.loads(result.stdout)
            self.assertEqual(entry["account_id"], "210987654321")
            self.assertEqual(entry["labels"]["ou"], "eval")


if __name__ == "__main__":
    unittest.main()
