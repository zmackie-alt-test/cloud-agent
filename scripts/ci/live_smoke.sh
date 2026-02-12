#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$ROOT_DIR"

ROLE_ARN="${LIVE_SMOKE_ROLE_ARN:-}"
if [[ -z "$ROLE_ARN" ]]; then
  echo "LIVE_SMOKE_ROLE_ARN is required" >&2
  exit 2
fi

EXTERNAL_ID="${LIVE_SMOKE_EXTERNAL_ID:-}"
SUITE_PATH="${LIVE_SMOKE_SUITE_PATH:-evals/suites/identity_live_smoke.yaml}"
AGENT_COMMAND="${LIVE_SMOKE_AGENT_COMMAND:-python agents/live_smoke_agent.py}"

if [[ -n "$EXTERNAL_ID" ]]; then
  SUITE_JSON="$(scripts/run_suite_in_account.sh "$ROLE_ARN" "$SUITE_PATH" --external-id "$EXTERNAL_ID" -- $AGENT_COMMAND)"
else
  SUITE_JSON="$(scripts/run_suite_in_account.sh "$ROLE_ARN" "$SUITE_PATH" -- $AGENT_COMMAND)"
fi

printf '%s\n' "$SUITE_JSON"

python3 - <<'PY' <<<"$SUITE_JSON"
import json
import sys

try:
    data = json.load(sys.stdin)
except json.JSONDecodeError as exc:
    print(f"Invalid suite JSON output: {exc}", file=sys.stderr)
    raise SystemExit(1)

runs = data.get("runs")
if not isinstance(runs, list) or not runs:
    print("Suite output did not contain runs", file=sys.stderr)
    raise SystemExit(1)

issues: list[str] = []
for run in runs:
    scenario_id = str(run.get("scenario_id", "unknown"))
    if not bool(run.get("teardown_ok", False)):
        issues.append(f"{scenario_id}:teardown_failed")
    if not bool(run.get("leak_check_ok", False)):
        issues.append(f"{scenario_id}:leak_check_failed")

    stop_reason = str(run.get("stop_reason", ""))
    if stop_reason != "agent_finish":
        issues.append(f"{scenario_id}:unexpected_stop={stop_reason}")

    score = run.get("score", {})
    if not isinstance(score, dict):
        score = {}
    final_success = float(score.get("final_success", 0.0))
    if final_success < 1.0:
        issues.append(f"{scenario_id}:final_success={final_success}")

if issues:
    print("Smoke checks failed: " + ", ".join(issues), file=sys.stderr)
    raise SystemExit(1)

print("Smoke checks passed")
PY
