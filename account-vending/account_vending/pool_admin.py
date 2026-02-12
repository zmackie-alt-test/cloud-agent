from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from account_vending.structured_io import load_json_file, write_json_file


class PoolAdminError(ValueError):
    pass


def register_account_from_terraform(
    *,
    pool_path: str | Path,
    terraform_dir: str | Path,
    labels: dict[str, str] | None = None,
) -> dict[str, Any]:
    proc = subprocess.run(
        ["terraform", f"-chdir={Path(terraform_dir)}", "output", "-json"],
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise PoolAdminError(
            f"terraform output failed in {terraform_dir}: {proc.stderr.strip() or proc.stdout.strip()}"
        )

    try:
        outputs = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise PoolAdminError(f"Invalid terraform output JSON: {exc}") from exc

    return register_account_from_outputs(pool_path=pool_path, terraform_outputs=outputs, labels=labels)


def register_account_from_outputs(
    *,
    pool_path: str | Path,
    terraform_outputs: dict[str, Any],
    labels: dict[str, str] | None = None,
) -> dict[str, Any]:
    labels = labels or {}
    entry = _entry_from_outputs(terraform_outputs, labels)

    pool_file = Path(pool_path)
    if pool_file.exists():
        raw = load_json_file(pool_file)
        if not isinstance(raw, dict):
            raise PoolAdminError(f"{pool_file}: pool must be object")
    else:
        raw = {"accounts": []}

    accounts = raw.get("accounts")
    if not isinstance(accounts, list):
        raise PoolAdminError(f"{pool_file}: pool.accounts must be list")

    replaced = False
    for idx, item in enumerate(accounts):
        if isinstance(item, dict) and str(item.get("account_id", "")) == entry["account_id"]:
            merged_labels = dict(item.get("labels", {})) if isinstance(item.get("labels", {}), dict) else {}
            merged_labels.update(entry.get("labels", {}))
            updated = dict(entry)
            updated["labels"] = merged_labels
            accounts[idx] = updated
            replaced = True
            break

    if not replaced:
        accounts.append(entry)

    raw["accounts"] = accounts
    write_json_file(pool_file, raw)
    return entry


def parse_label_pairs(raw_labels: list[str]) -> dict[str, str]:
    labels: dict[str, str] = {}
    for raw in raw_labels:
        if "=" not in raw:
            raise PoolAdminError(f"Label must be key=value, got '{raw}'")
        key, value = raw.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            raise PoolAdminError(f"Label key must not be empty: '{raw}'")
        labels[key] = value
    return labels


def _entry_from_outputs(terraform_outputs: dict[str, Any], labels: dict[str, str]) -> dict[str, Any]:
    account_id = _required_output(terraform_outputs, "account_id")
    role_arn = _required_output(terraform_outputs, "assumable_role_arn")
    region = _optional_output(terraform_outputs, "region") or "us-east-1"
    external_id = _optional_output(terraform_outputs, "external_id")

    entry: dict[str, Any] = {
        "account_id": account_id,
        "assumable_role_arn": role_arn,
        "region": region,
    }
    if external_id:
        entry["external_id"] = external_id
    if labels:
        entry["labels"] = labels
    return entry


def _required_output(outputs: dict[str, Any], key: str) -> str:
    value = _optional_output(outputs, key)
    if not value:
        raise PoolAdminError(f"Missing required terraform output: {key}")
    return value


def _optional_output(outputs: dict[str, Any], key: str) -> str | None:
    raw = outputs.get(key)
    if raw is None:
        return None
    if isinstance(raw, dict) and "value" in raw:
        value = raw["value"]
    else:
        value = raw
    if value in (None, ""):
        return None
    return str(value)
