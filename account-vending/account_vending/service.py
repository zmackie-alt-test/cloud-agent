from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

from account_vending.models import (
    AccountLease,
    LeaseNotFoundError,
    LeaseRequest,
    NoCapacityError,
    is_active_state,
    is_expired,
    new_lease,
)
from account_vending.pool import AccountPool
from account_vending.store import LeaseStore


class AccountVendingService:
    def __init__(self, store: LeaseStore, pool: AccountPool):
        self._store = store
        self._pool = pool

    def acquire(self, request: LeaseRequest) -> AccountLease:
        if request.duration_minutes <= 0:
            raise ValueError("duration_minutes must be > 0")
        self._expire_stale_leases()

        leases = self._store.list_leases()
        active = [lease for lease in leases if is_active_state(lease.state)]
        quarantined_account_ids = {lease.account_id for lease in leases if lease.state == "quarantined"}
        ref = self._pool.find_available(
            (lease.account_id for lease in active),
            excluded_account_ids=quarantined_account_ids,
        )
        if ref is None:
            raise NoCapacityError("No account capacity available")

        lease = new_lease(ref, request)
        self._store.put_lease(lease)
        return lease

    def activate(self, lease_id: str) -> AccountLease:
        lease = self._store.get_lease(lease_id)
        if is_expired(lease):
            lease = replace(lease, state="expired")
            self._store.put_lease(lease)
            return lease
        if lease.state == "ready":
            lease = replace(lease, state="in_use")
            self._store.put_lease(lease)
        return lease

    def release(self, lease_id: str, reason: str = "released") -> AccountLease:
        lease = self._store.get_lease(lease_id)
        now = datetime.now(UTC)
        metadata = dict(lease.metadata)
        metadata["release_reason"] = reason
        metadata["released_at"] = now.isoformat()
        lease = replace(lease, state="released", metadata=metadata)
        self._store.put_lease(lease)
        return lease

    def quarantine(self, lease_id: str, reason: str = "quarantined") -> AccountLease:
        lease = self._store.get_lease(lease_id)
        now = datetime.now(UTC)
        metadata = dict(lease.metadata)
        metadata["quarantine_reason"] = reason
        metadata["quarantined_at"] = now.isoformat()
        lease = replace(lease, state="quarantined", metadata=metadata)
        self._store.put_lease(lease)
        return lease

    def recycle(self, lease_id: str, note: str = "recycled") -> AccountLease:
        lease = self._store.get_lease(lease_id)
        now = datetime.now(UTC)
        metadata = dict(lease.metadata)
        metadata["recycle_note"] = note
        metadata["recycled_at"] = now.isoformat()
        lease = replace(lease, state="released", metadata=metadata)
        self._store.put_lease(lease)
        return lease

    def show(self, lease_id: str) -> AccountLease:
        lease = self._store.get_lease(lease_id)
        if is_expired(lease) and lease.state in {"ready", "in_use"}:
            lease = replace(lease, state="expired")
            self._store.put_lease(lease)
        return lease

    def list(self) -> list[AccountLease]:
        self._expire_stale_leases()
        return sorted(self._store.list_leases(), key=lambda l: l.issued_at)

    def _expire_stale_leases(self) -> None:
        leases = self._store.list_leases()
        for lease in leases:
            if lease.state in {"ready", "in_use"} and is_expired(lease):
                expired = replace(lease, state="expired")
                self._store.put_lease(expired)


def require_lease(service: AccountVendingService, lease_id: str) -> AccountLease:
    try:
        return service.show(lease_id)
    except LeaseNotFoundError as exc:
        raise RuntimeError(f"Lease not found: {lease_id}") from exc
