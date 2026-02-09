from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol


class ProvisioningError(RuntimeError):
    pass


@dataclass(frozen=True)
class ProvisioningContext:
    outputs: dict[str, Any] = field(default_factory=dict)
    discovered_entities: dict[str, Any] = field(default_factory=dict)


class ScenarioProvisioner(Protocol):
    def apply(self) -> ProvisioningContext:
        ...

    def destroy(self) -> bool:
        ...

    def leak_check(self) -> bool:
        ...


class TerraformProvisioner:
    def __init__(self, terraform_dir: str | Path):
        self._terraform_dir = Path(terraform_dir)
        self._applied = False

    def apply(self) -> ProvisioningContext:
        self._run_terraform(["init", "-input=false"])
        self._run_terraform(["apply", "-auto-approve", "-input=false"])
        self._applied = True
        outputs_raw = self._run_terraform(["output", "-json"])
        outputs = json.loads(outputs_raw) if outputs_raw.strip() else {}
        discovered_entities = _outputs_to_discovered_entities(outputs)
        return ProvisioningContext(outputs=outputs, discovered_entities=discovered_entities)

    def destroy(self) -> bool:
        if not self._applied:
            return True
        try:
            self._run_terraform(["destroy", "-auto-approve", "-input=false"])
            return True
        except ProvisioningError:
            return False

    def leak_check(self) -> bool:
        try:
            state = self._run_terraform(["state", "list"])
        except ProvisioningError:
            return False
        return not bool(state.strip())

    def _run_terraform(self, args: list[str]) -> str:
        cmd = ["terraform", f"-chdir={self._terraform_dir}", *args]
        proc = subprocess.run(cmd, text=True, capture_output=True, check=False)
        if proc.returncode != 0:
            raise ProvisioningError(
                f"Terraform command failed: {' '.join(cmd)}\nstdout={proc.stdout}\nstderr={proc.stderr}"
            )
        return proc.stdout


class NoopProvisioner:
    def __init__(self, discovered_entities: dict[str, Any] | None = None):
        self._discovered_entities = discovered_entities or {}

    def apply(self) -> ProvisioningContext:
        return ProvisioningContext(outputs={}, discovered_entities=self._discovered_entities)

    def destroy(self) -> bool:
        return True

    def leak_check(self) -> bool:
        return True


def _outputs_to_discovered_entities(outputs: dict[str, Any]) -> dict[str, Any]:
    discovered: dict[str, Any] = {}
    for key, value in outputs.items():
        if isinstance(value, dict) and "value" in value:
            discovered[key] = value["value"]
        else:
            discovered[key] = value
    return discovered
