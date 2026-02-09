from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
import uuid


LeaseState = Literal["ready", "in_use", "released", "expired", "quarantined"]


@dataclass(frozen=True)
class AccountRef:
    account_id: str
    assumable_role_arn: str
    external_id: str | None
    region: str
    labels: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class LeaseRequest:
    duration_minutes: int
    purpose: str
    requested_by: str


@dataclass(frozen=True)
class AccountLease:
    lease_id: str
    account_id: str
    assumable_role_arn: str
    external_id: str | None
    region: str
    state: LeaseState
    issued_at: datetime
    expires_at: datetime
    purpose: str
    requested_by: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "lease_id": self.lease_id,
            "account_id": self.account_id,
            "assumable_role_arn": self.assumable_role_arn,
            "external_id": self.external_id,
            "region": self.region,
            "state": self.state,
            "issued_at": self.issued_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "purpose": self.purpose,
            "requested_by": self.requested_by,
            "metadata": self.metadata,
        }

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "AccountLease":
        return AccountLease(
            lease_id=str(data["lease_id"]),
            account_id=str(data["account_id"]),
            assumable_role_arn=str(data["assumable_role_arn"]),
            external_id=(None if data.get("external_id") in (None, "") else str(data["external_id"])),
            region=str(data.get("region", "us-east-1")),
            state=str(data["state"]),  # type: ignore[arg-type]
            issued_at=_parse_datetime(str(data["issued_at"])),
            expires_at=_parse_datetime(str(data["expires_at"])),
            purpose=str(data.get("purpose", "")),
            requested_by=str(data.get("requested_by", "")),
            metadata=dict(data.get("metadata", {})),
        )


class NoCapacityError(RuntimeError):
    pass


class LeaseNotFoundError(KeyError):
    pass


def new_lease(ref: AccountRef, request: LeaseRequest) -> AccountLease:
    now = datetime.now(UTC)
    return AccountLease(
        lease_id=f"lease-{uuid.uuid4()}",
        account_id=ref.account_id,
        assumable_role_arn=ref.assumable_role_arn,
        external_id=ref.external_id,
        region=ref.region,
        state="ready",
        issued_at=now,
        expires_at=now + timedelta(minutes=request.duration_minutes),
        purpose=request.purpose,
        requested_by=request.requested_by,
        metadata={"labels": dict(ref.labels)},
    )


def is_active_state(state: LeaseState) -> bool:
    return state in {"ready", "in_use"}


def is_expired(lease: AccountLease, now: datetime | None = None) -> bool:
    now = now or datetime.now(UTC)
    return now >= lease.expires_at


def _parse_datetime(value: str) -> datetime:
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)
