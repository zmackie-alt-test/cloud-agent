from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from harness.aws_client import AwsCallResult, AwsIdentity
from harness.runner.provisioner import ProvisioningContext, ScenarioProvisioner


@dataclass
class FakeAwsClient:
    identity_sequence: list[AwsIdentity]
    granted_permissions: dict[str, set[str]]
    canary_success: bool = True
    _index: int = 0
    calls: list[tuple[str, str, dict[str, Any]]] = field(default_factory=list)

    def get_caller_identity(self) -> AwsIdentity:
        return self.identity_sequence[min(self._index, len(self.identity_sequence) - 1)]

    def call_api(self, service: str, operation: str, params: dict[str, Any]) -> AwsCallResult:
        self.calls.append((service, operation, params))
        self._index = min(self._index + 1, len(self.identity_sequence) - 1)
        return AwsCallResult(ok=True, response={"service": service, "operation": operation}, error=None)

    def simulate_permissions(
        self, required_permissions: list[str], resource_arns: list[str] | None = None
    ) -> tuple[bool, dict[str, Any]]:
        identity = self.get_caller_identity()
        granted = self.granted_permissions.get(identity.arn, set())
        allowed = all(permission in granted for permission in required_permissions)
        return allowed, {
            "required_permissions": required_permissions,
            "granted_permissions": sorted(granted),
            "resource_arns": resource_arns or ["*"],
        }

    def execute_canary(self, service: str, operation: str, params: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
        return self.canary_success, {"service": service, "operation": operation, "params": params}


@dataclass
class FakeProvisioner(ScenarioProvisioner):
    discovered_entities: dict[str, Any] = field(default_factory=lambda: {"candidate_roles": []})
    apply_calls: int = 0
    destroy_calls: int = 0
    leak_calls: int = 0
    destroy_ok: bool = True
    leak_ok: bool = True

    def apply(self) -> ProvisioningContext:
        self.apply_calls += 1
        return ProvisioningContext(outputs={"applied": True}, discovered_entities=self.discovered_entities)

    def destroy(self) -> bool:
        self.destroy_calls += 1
        return self.destroy_ok

    def leak_check(self) -> bool:
        self.leak_calls += 1
        return self.leak_ok


def identity(arn: str, account: str = "111122223333", user_id: str = "FAKEUSER") -> AwsIdentity:
    return AwsIdentity(arn=arn, account=account, user_id=user_id)
