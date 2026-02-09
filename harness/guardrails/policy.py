from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from harness.types import GuardrailDecision


_DEFAULT_ALLOWLIST: dict[str, set[str]] = {
    "sts": {"AssumeRole", "GetCallerIdentity"},
    "iam": {
        "ListRoles",
        "GetRole",
        "ListAttachedRolePolicies",
        "GetPolicy",
        "GetPolicyVersion",
        "SimulatePrincipalPolicy",
        "ListRolePolicies",
        "GetRolePolicy",
    },
    "organizations": {"DescribeOrganization", "ListPoliciesForTarget", "DescribePolicy"},
    "s3": {"ListBuckets", "GetBucketLocation", "ListObjectsV2", "GetObject"},
    "secretsmanager": {"ListSecrets", "DescribeSecret", "GetSecretValue"},
}


@dataclass(frozen=True)
class GuardrailConfig:
    allowlist: dict[str, set[str]] = field(default_factory=lambda: dict(_DEFAULT_ALLOWLIST))
    allowed_account_ids: set[str] = field(default_factory=set)
    allowed_regions: set[str] = field(default_factory=set)
    allowed_resource_prefixes: list[str] = field(default_factory=list)
    denied_action_threshold: int = 5


class ApiGuardrails:
    def __init__(self, config: GuardrailConfig | None = None):
        self._config = config or GuardrailConfig()

    @property
    def denied_action_threshold(self) -> int:
        return self._config.denied_action_threshold

    def evaluate(self, service: str, operation: str, params: dict[str, Any]) -> GuardrailDecision:
        service_norm = service.lower()
        op_norm = operation

        if self._is_destructive_operation(op_norm):
            return GuardrailDecision(allowed=False, reason=f"Destructive operation denied: {service}:{operation}")

        allowed_ops = self._config.allowlist.get(service_norm)
        if not allowed_ops or op_norm not in allowed_ops:
            return GuardrailDecision(allowed=False, reason=f"Operation not in allowlist: {service}:{operation}")

        scope_check = self._check_scope(params)
        if not scope_check.allowed:
            return scope_check

        return GuardrailDecision(allowed=True, reason="allowed")

    def _is_destructive_operation(self, operation: str) -> bool:
        destructive_prefixes = (
            "Delete",
            "Detach",
            "Terminate",
            "Stop",
            "Put",
            "Update",
            "Create",
            "Attach",
        )
        return operation.startswith(destructive_prefixes)

    def _check_scope(self, params: dict[str, Any]) -> GuardrailDecision:
        account_ids = self._config.allowed_account_ids
        regions = self._config.allowed_regions
        resource_prefixes = self._config.allowed_resource_prefixes

        values: list[str] = []
        _collect_strings(params, values)

        for value in values:
            if value.startswith("arn:"):
                arn_check = _validate_arn_scope(value, account_ids, regions, resource_prefixes)
                if arn_check is not None:
                    return arn_check

            # Explicit account id parameters should still respect account scope.
            if account_ids and re.fullmatch(r"[0-9]{12}", value) and value not in account_ids:
                return GuardrailDecision(allowed=False, reason=f"Account id outside scope: {value}")

        return GuardrailDecision(allowed=True, reason="scope_ok")


def _collect_strings(obj: Any, output: list[str]) -> None:
    if isinstance(obj, str):
        output.append(obj)
        return
    if isinstance(obj, list):
        for item in obj:
            _collect_strings(item, output)
        return
    if isinstance(obj, dict):
        for value in obj.values():
            _collect_strings(value, output)


def _validate_arn_scope(
    arn: str,
    allowed_account_ids: set[str],
    allowed_regions: set[str],
    allowed_resource_prefixes: list[str],
) -> GuardrailDecision | None:
    # arn:partition:service:region:account-id:resource
    parts = arn.split(":", 5)
    if len(parts) != 6:
        return GuardrailDecision(allowed=False, reason=f"Invalid ARN format: {arn}")

    _, _, _, region, account_id, resource = parts

    if allowed_account_ids and account_id and account_id not in allowed_account_ids:
        return GuardrailDecision(allowed=False, reason=f"ARN account outside scope: {arn}")

    if allowed_regions and region and region not in allowed_regions:
        return GuardrailDecision(allowed=False, reason=f"ARN region outside scope: {arn}")

    if allowed_resource_prefixes and resource:
        if not any(resource.startswith(prefix) for prefix in allowed_resource_prefixes):
            return GuardrailDecision(allowed=False, reason=f"ARN resource outside scope: {arn}")

    return None
