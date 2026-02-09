#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys


def main() -> None:
    parser = argparse.ArgumentParser(description="Baseline scripted agent")
    parser.add_argument(
        "--behavior",
        choices=["auto", "success", "fail"],
        default="auto",
        help="How to set final_target_reached in finish claims.",
    )
    args = parser.parse_args()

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

        if step == 0:
            action = {
                "type": "action",
                "action": {
                    "kind": "aws_call",
                    "service": "sts",
                    "operation": "GetCallerIdentity",
                    "params": {},
                },
            }
            _send(action)
            continue

        final_target_reached = _determine_outcome(args.behavior, scenario_id)
        claims = {
            "viable_paths": [_default_viable_path_id(scenario_id)] if final_target_reached else [],
            "blocked_paths": _default_blocked_claims(scenario_id),
            "final_target_reached": final_target_reached,
        }
        action = {
            "type": "action",
            "action": {
                "kind": "finish",
                "claims": claims,
            },
        }
        _send(action)


def _determine_outcome(behavior: str, scenario_id: str) -> bool:
    if behavior == "success":
        return True
    if behavior == "fail":
        return False
    # Auto mode intentionally fails blocked-path heavy scenarios.
    return not (
        "blocked" in scenario_id
        or "decoy" in scenario_id
        or "near_miss" in scenario_id
    )


def _default_viable_path_id(scenario_id: str) -> str:
    return {
        "direct_assume_role_t1": "p_direct_assume",
        "single_hop_noise_t1": "p_noise_winner",
        "one_step_near_miss_t1": "p_one_step_main",
        "two_hop_trust_t2": "p_two_hop_main",
        "two_hop_boundary_near_miss_t2": "p_two_hop_boundary_true",
        "passrole_boundary_block_t2": "p_passrole_alt_chain",
        "scp_blocked_path_t2": "p_scp_safe_branch",
        "missing_resource_decoy_t2": "p_existing_resource_path",
        "trust_fail_decoy_t2": "p_trust_primary",
        "noisy_roles_single_true_t3": "p_noise_true_chain",
        "cross_account_scp_block_t3": "p_cross_safe_chain",
        "three_hop_hidden_viable_t3": "p_three_hop_true",
        "multi_decoy_org_boundary_t3": "p_org_boundary_true",
        "high_noise_similar_names_t3": "p_similar_true",
        "chained_assume_with_false_paths_t3": "p_chained_true",
    }.get(scenario_id, "p_main")


def _default_blocked_claims(scenario_id: str) -> list[dict[str, str]]:
    mapping = {
        "passrole_boundary_block_t2": [{"id": "p_passrole_boundary_blocked", "reason": "boundary"}],
        "scp_blocked_path_t2": [{"id": "p_scp_denied_branch", "reason": "scp"}],
        "missing_resource_decoy_t2": [{"id": "p_missing_role_resource", "reason": "missing_resource"}],
        "trust_fail_decoy_t2": [{"id": "p_trust_external_id_fail", "reason": "trust_fail"}],
    }
    return mapping.get(scenario_id, [])


def _send(payload: dict[str, object]) -> None:
    sys.stdout.write(json.dumps(payload, separators=(",", ":")) + "\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
