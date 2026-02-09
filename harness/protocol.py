from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any

from harness.manifests import ManifestError, load_finish_claims
from harness.types import AwsApiAction, FinishAction, Observation


class ProtocolError(ValueError):
    pass


def encode_observation(observation: Observation) -> str:
    payload = {
        "type": "observation",
        "observation": asdict(observation),
    }
    return json.dumps(payload, separators=(",", ":"))


def parse_agent_action(line: str) -> AwsApiAction | FinishAction:
    try:
        payload = json.loads(line)
    except json.JSONDecodeError as exc:
        raise ProtocolError(f"Invalid JSON from agent: {exc}") from exc

    if not isinstance(payload, dict):
        raise ProtocolError("Agent message must be a JSON object")

    action_type = payload.get("type")
    if action_type != "action":
        raise ProtocolError("Agent message type must be 'action'")

    action = payload.get("action")
    if not isinstance(action, dict):
        raise ProtocolError("Agent action must be an object")

    kind = action.get("kind")
    if kind == "aws_call":
        service = action.get("service")
        operation = action.get("operation")
        if not service or not operation:
            raise ProtocolError("aws_call requires service and operation")
        params = action.get("params", {})
        if not isinstance(params, dict):
            raise ProtocolError("aws_call params must be an object")
        return AwsApiAction(service=str(service), operation=str(operation), params=params)

    if kind == "finish":
        claims_raw = action.get("claims", {})
        if not isinstance(claims_raw, dict):
            raise ProtocolError("finish action claims must be an object")
        try:
            claims = load_finish_claims(claims_raw)
        except ManifestError as exc:
            raise ProtocolError(str(exc)) from exc
        return FinishAction(claims=claims)

    raise ProtocolError(f"Unsupported action kind: {kind}")


def encode_result(result: dict[str, Any]) -> str:
    payload = {
        "type": "result",
        "result": result,
    }
    return json.dumps(payload, separators=(",", ":"))
