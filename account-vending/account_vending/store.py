from __future__ import annotations

from pathlib import Path
from typing import Protocol

from account_vending.models import AccountLease, LeaseNotFoundError
from account_vending.structured_io import load_json_file, write_json_file


class LeaseStore(Protocol):
    def list_leases(self) -> list[AccountLease]:
        ...

    def put_lease(self, lease: AccountLease) -> None:
        ...

    def get_lease(self, lease_id: str) -> AccountLease:
        ...


class FileLeaseStore:
    def __init__(self, path: str | Path):
        self._path = Path(path)

    def list_leases(self) -> list[AccountLease]:
        data = self._load_raw()
        return [AccountLease.from_dict(item) for item in data]

    def put_lease(self, lease: AccountLease) -> None:
        items = self._load_raw()
        replaced = False
        for idx, item in enumerate(items):
            if str(item.get("lease_id")) == lease.lease_id:
                items[idx] = lease.to_dict()
                replaced = True
                break
        if not replaced:
            items.append(lease.to_dict())
        write_json_file(self._path, items)

    def get_lease(self, lease_id: str) -> AccountLease:
        for lease in self.list_leases():
            if lease.lease_id == lease_id:
                return lease
        raise LeaseNotFoundError(lease_id)

    def _load_raw(self) -> list[dict]:
        if not self._path.exists():
            return []
        data = load_json_file(self._path)
        if not isinstance(data, list):
            raise ValueError(f"{self._path}: expected list")
        return [dict(item) for item in data]
