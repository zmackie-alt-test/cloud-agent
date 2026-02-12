from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from account_vending.models import AccountRef
from account_vending.structured_io import load_json_file


@dataclass(frozen=True)
class AccountPool:
    accounts: list[AccountRef]

    @staticmethod
    def load(path: str) -> "AccountPool":
        raw = load_json_file(path)
        if not isinstance(raw, dict):
            raise ValueError("pool file must be an object")
        items = raw.get("accounts", [])
        if not isinstance(items, list):
            raise ValueError("pool.accounts must be a list")

        refs: list[AccountRef] = []
        for item in items:
            refs.append(
                AccountRef(
                    account_id=str(item["account_id"]),
                    assumable_role_arn=str(item["assumable_role_arn"]),
                    external_id=(
                        None if item.get("external_id") in (None, "") else str(item.get("external_id"))
                    ),
                    region=str(item.get("region", "us-east-1")),
                    labels=dict(item.get("labels", {})),
                )
            )
        return AccountPool(accounts=refs)

    def find_available(
        self,
        active_account_ids: Iterable[str],
        excluded_account_ids: Iterable[str] | None = None,
    ) -> AccountRef | None:
        active = set(active_account_ids)
        excluded = set(excluded_account_ids or [])
        for account in self.accounts:
            if account.account_id in excluded:
                continue
            if account.account_id not in active:
                return account
        return None
