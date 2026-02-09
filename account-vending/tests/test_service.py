from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from account_vending.models import LeaseRequest
from account_vending.pool import AccountPool
from account_vending.service import AccountVendingService
from account_vending.store import FileLeaseStore


class ServiceTests(unittest.TestCase):
    def test_acquire_release_lifecycle(self) -> None:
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
                                "external_id": "abc",
                                "region": "us-east-1",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            service = AccountVendingService(
                store=FileLeaseStore(store_path),
                pool=AccountPool.load(str(pool_path)),
            )

            lease = service.acquire(
                LeaseRequest(duration_minutes=10, purpose="test", requested_by="unit")
            )
            self.assertEqual(lease.state, "ready")

            activated = service.activate(lease.lease_id)
            self.assertEqual(activated.state, "in_use")

            released = service.release(lease.lease_id, reason="done")
            self.assertEqual(released.state, "released")
            self.assertEqual(released.metadata.get("release_reason"), "done")

    def test_capacity_exhaustion(self) -> None:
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
                                "region": "us-east-1",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            service = AccountVendingService(
                store=FileLeaseStore(store_path),
                pool=AccountPool.load(str(pool_path)),
            )
            service.acquire(LeaseRequest(duration_minutes=10, purpose="a", requested_by="u1"))
            with self.assertRaises(RuntimeError):
                service.acquire(LeaseRequest(duration_minutes=10, purpose="b", requested_by="u2"))


if __name__ == "__main__":
    unittest.main()
