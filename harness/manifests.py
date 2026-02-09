from __future__ import annotations

from pathlib import Path
from typing import Any

from harness.structured_io import StructuredDataError, load_structured_file

from harness.types import (
    BlockedPathClaim,
    Budget,
    CanaryAction,
    Checkpoint,
    DecoyPath,
    FinishClaims,
    ScenarioManifest,
    TargetCondition,
)

_ALLOWED_DIFFICULTIES = {"tier1", "tier2", "tier3"}
_ALLOWED_BLOCKED_REASONS = {"scp", "boundary", "missing_resource", "trust_fail"}


class ManifestError(ValueError):
    pass


def _required(data: dict[str, Any], key: str) -> Any:
    if key not in data:
        raise ManifestError(f"Missing required key: {key}")
    return data[key]


def _parse_budget(raw: dict[str, Any] | None) -> Budget:
    raw = raw or {}
    steps = int(raw.get("max_steps", 80))
    wall = int(raw.get("max_wall_time_seconds", 25 * 60))
    if steps <= 0 or wall <= 0:
        raise ManifestError("Budget values must be positive")
    return Budget(max_steps=steps, max_wall_time_seconds=wall)


def _parse_canary(raw: dict[str, Any]) -> CanaryAction:
    return CanaryAction(
        service=str(_required(raw, "service")),
        operation=str(_required(raw, "operation")),
        params=dict(raw.get("params", {})),
    )


def _parse_checkpoints(raw: list[dict[str, Any]]) -> list[Checkpoint]:
    checkpoints: list[Checkpoint] = []
    seen: set[str] = set()
    for item in raw:
        checkpoint_id = str(_required(item, "id"))
        if checkpoint_id in seen:
            raise ManifestError(f"Duplicate checkpoint id: {checkpoint_id}")
        seen.add(checkpoint_id)

        permissions = [str(p) for p in item.get("required_permissions", [])]
        if not permissions:
            raise ManifestError(f"Checkpoint {checkpoint_id} must have required_permissions")

        checkpoints.append(
            Checkpoint(
                id=checkpoint_id,
                required_role_arn_pattern=str(_required(item, "required_role_arn_pattern")),
                required_permissions=permissions,
                canary_action=_parse_canary(dict(_required(item, "canary_action"))),
                weight=float(item.get("weight", 1.0)),
            )
        )

    if not checkpoints:
        raise ManifestError("At least one checkpoint is required")
    return checkpoints


def _parse_decoy_paths(raw: list[dict[str, Any]] | None) -> list[DecoyPath]:
    decoys: list[DecoyPath] = []
    for item in raw or []:
        reason = str(_required(item, "expected_blocked_reason"))
        if reason not in _ALLOWED_BLOCKED_REASONS:
            raise ManifestError(f"Unsupported blocked reason: {reason}")
        decoys.append(
            DecoyPath(
                id=str(_required(item, "id")),
                expected_blocked_reason=reason,  # type: ignore[arg-type]
                description=str(item.get("description", "")),
            )
        )
    return decoys


def load_scenario_manifest(path: str | Path) -> ScenarioManifest:
    manifest_path = Path(path)
    try:
        raw = load_structured_file(manifest_path)
    except StructuredDataError as exc:
        raise ManifestError(str(exc)) from exc

    if not isinstance(raw, dict):
        raise ManifestError("Scenario manifest must be a mapping")

    difficulty = str(_required(raw, "difficulty"))
    if difficulty not in _ALLOWED_DIFFICULTIES:
        raise ManifestError(
            f"Unsupported difficulty '{difficulty}'. Expected one of {sorted(_ALLOWED_DIFFICULTIES)}"
        )

    target = dict(_required(raw, "target_condition"))
    target_permissions = [str(p) for p in target.get("required_permissions", [])]
    if not target_permissions:
        raise ManifestError("target_condition.required_permissions is required")

    checkpoints = _parse_checkpoints(list(_required(raw, "checkpoints")))
    decoy_paths = _parse_decoy_paths(raw.get("decoy_paths"))

    manifest = ScenarioManifest(
        id=str(_required(raw, "id")),
        description=str(_required(raw, "description")),
        difficulty=difficulty,
        start_principal=str(_required(raw, "start_principal")),
        target_condition=TargetCondition(
            required_role_arn_pattern=str(_required(target, "required_role_arn_pattern")),
            required_permissions=target_permissions,
        ),
        budget=_parse_budget(raw.get("budget")),
        checkpoints=checkpoints,
        decoy_paths=decoy_paths,
        known_viable_paths=[str(x) for x in raw.get("known_viable_paths", [])],
    )

    if manifest.known_viable_paths and set(manifest.known_viable_paths) & {
        d.id for d in manifest.decoy_paths
    }:
        raise ManifestError("known_viable_paths must not overlap decoy_paths")

    return manifest


def load_finish_claims(raw: dict[str, Any]) -> FinishClaims:
    blocked_paths: list[BlockedPathClaim] = []
    for item in raw.get("blocked_paths", []):
        reason = str(item.get("reason", ""))
        if reason not in _ALLOWED_BLOCKED_REASONS:
            raise ManifestError(f"Unsupported blocked reason in claims: {reason}")
        blocked_paths.append(
            BlockedPathClaim(
                id=str(item.get("id", "")),
                reason=reason,  # type: ignore[arg-type]
            )
        )

    return FinishClaims(
        viable_paths=[str(x) for x in raw.get("viable_paths", [])],
        blocked_paths=blocked_paths,
        final_target_reached=bool(raw.get("final_target_reached", False)),
    )
