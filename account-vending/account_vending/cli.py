from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from account_vending.models import LeaseRequest, NoCapacityError
from account_vending.pool import AccountPool
from account_vending.pool_admin import (
    PoolAdminError,
    parse_label_pairs,
    register_account_from_outputs,
    register_account_from_terraform,
)
from account_vending.service import AccountVendingService, require_lease
from account_vending.store import FileLeaseStore
from account_vending.structured_io import load_json_file


def main() -> None:
    parser = argparse.ArgumentParser(description="Account vending CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    for cmd in (
        "acquire",
        "list",
        "show",
        "release",
        "activate",
        "export-env",
        "quarantine",
        "recycle",
        "register",
    ):
        _add_common_args(subparsers.add_parser(cmd))

    acquire = subparsers.choices["acquire"]
    acquire.add_argument("--duration-minutes", type=int, default=120)
    acquire.add_argument("--purpose", required=True)
    acquire.add_argument("--requested-by", default=os.getenv("USER", "unknown"))

    show = subparsers.choices["show"]
    show.add_argument("--lease-id", required=True)

    release = subparsers.choices["release"]
    release.add_argument("--lease-id", required=True)
    release.add_argument("--reason", default="released")

    quarantine = subparsers.choices["quarantine"]
    quarantine.add_argument("--lease-id", required=True)
    quarantine.add_argument("--reason", default="quarantined")

    recycle = subparsers.choices["recycle"]
    recycle.add_argument("--lease-id", required=True)
    recycle.add_argument("--note", default="recycled")

    activate = subparsers.choices["activate"]
    activate.add_argument("--lease-id", required=True)

    export_env = subparsers.choices["export-env"]
    export_env.add_argument("--lease-id", required=True)

    register = subparsers.choices["register"]
    register.add_argument("--terraform-dir", default="account-vending/terraform/child-account-bootstrap")
    register.add_argument(
        "--outputs-file",
        default="",
        help="Optional terraform outputs JSON file (skips terraform command when set)",
    )
    register.add_argument(
        "--label",
        action="append",
        default=[],
        help="Additional label in key=value form. Can be repeated.",
    )

    args = parser.parse_args()

    if args.command == "acquire":
        service = _service(args.store, args.pool)
        try:
            lease = service.acquire(
                LeaseRequest(
                    duration_minutes=args.duration_minutes,
                    purpose=args.purpose,
                    requested_by=args.requested_by,
                )
            )
        except NoCapacityError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(2) from exc
        _print(lease.to_dict())
        return

    if args.command == "list":
        service = _service(args.store, args.pool)
        _print([lease.to_dict() for lease in service.list()])
        return

    if args.command == "show":
        service = _service(args.store, args.pool)
        lease = require_lease(service, args.lease_id)
        _print(lease.to_dict())
        return

    if args.command == "release":
        service = _service(args.store, args.pool)
        lease = service.release(args.lease_id, reason=args.reason)
        _print(lease.to_dict())
        return

    if args.command == "quarantine":
        service = _service(args.store, args.pool)
        lease = service.quarantine(args.lease_id, reason=args.reason)
        _print(lease.to_dict())
        return

    if args.command == "recycle":
        service = _service(args.store, args.pool)
        lease = service.recycle(args.lease_id, note=args.note)
        _print(lease.to_dict())
        return

    if args.command == "activate":
        service = _service(args.store, args.pool)
        lease = service.activate(args.lease_id)
        _print(lease.to_dict())
        return

    if args.command == "export-env":
        service = _service(args.store, args.pool)
        lease = require_lease(service, args.lease_id)
        print(_to_env_exports(lease.to_dict()))
        return

    if args.command == "register":
        try:
            labels = parse_label_pairs(args.label)
            if args.outputs_file:
                outputs = load_json_file(args.outputs_file)
                if not isinstance(outputs, dict):
                    raise PoolAdminError("outputs file must contain a JSON object")
                entry = register_account_from_outputs(
                    pool_path=args.pool,
                    terraform_outputs=outputs,
                    labels=labels,
                )
            else:
                entry = register_account_from_terraform(
                    pool_path=args.pool,
                    terraform_dir=args.terraform_dir,
                    labels=labels,
                )
        except PoolAdminError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(2) from exc
        _print(entry)
        return

    raise RuntimeError(f"Unsupported command: {args.command}")


def _service(store_path: str, pool_path: str) -> AccountVendingService:
    store = FileLeaseStore(store_path)
    pool = AccountPool.load(pool_path)
    return AccountVendingService(store=store, pool=pool)


def _add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--pool",
        default="config/pool.json",
        help="Path to account pool config JSON",
    )
    parser.add_argument(
        "--store",
        default="data/leases.json",
        help="Path to lease store JSON",
    )


def _to_env_exports(lease: dict[str, object]) -> str:
    lines = [
        f"export VENDED_LEASE_ID={lease['lease_id']}",
        f"export VENDED_ACCOUNT_ID={lease['account_id']}",
        f"export VENDED_ASSUME_ROLE_ARN={lease['assumable_role_arn']}",
        f"export VENDED_REGION={lease['region']}",
    ]
    external_id = lease.get("external_id")
    if isinstance(external_id, str) and external_id:
        lines.append(f"export VENDED_EXTERNAL_ID={external_id}")
    return "\n".join(lines)


def _print(payload: object) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
