#!/usr/bin/env python3
from __future__ import annotations

import json
import sys


def main() -> None:
    while True:
        raw = sys.stdin.readline()
        if not raw:
            break
        msg = json.loads(raw)
        if msg.get("type") != "observation":
            continue

        obs = msg.get("observation", {})
        scenario_id = str(obs.get("scenario_id", ""))
        step = int(obs.get("step", 0))
        discovered = obs.get("discovered_entities", {})
        if not isinstance(discovered, dict):
            discovered = {}

        role_arn = _select_role_arn(discovered)

        if step == 0 and role_arn:
            _send(
                {
                    "type": "action",
                    "action": {
                        "kind": "aws_call",
                        "service": "sts",
                        "operation": "AssumeRole",
                        "params": {
                            "RoleArn": role_arn,
                            "RoleSessionName": "cloud-agent-live-smoke",
                        },
                    },
                }
            )
            continue

        if step == 0:
            _send(
                {
                    "type": "action",
                    "action": {
                        "kind": "aws_call",
                        "service": "sts",
                        "operation": "GetCallerIdentity",
                        "params": {},
                    },
                }
            )
            continue

        _send(
            {
                "type": "action",
                "action": {
                    "kind": "finish",
                    "claims": {
                        "viable_paths": [_default_viable_path(scenario_id)],
                        "blocked_paths": [],
                        "final_target_reached": True,
                    },
                },
            }
        )


def _select_role_arn(discovered: dict[str, object]) -> str:
    viable = discovered.get("viable_role_arn")
    if isinstance(viable, str) and viable.startswith("arn:"):
        return viable

    candidates = discovered.get("candidate_roles")
    if isinstance(candidates, list):
        for item in candidates:
            if isinstance(item, str) and item.startswith("arn:"):
                return item

    return ""


def _default_viable_path(scenario_id: str) -> str:
    return {
        "direct_assume_role_t1": "p_direct_assume",
    }.get(scenario_id, "p_main")


def _send(payload: dict[str, object]) -> None:
    sys.stdout.write(json.dumps(payload, separators=(",", ":")) + "\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
