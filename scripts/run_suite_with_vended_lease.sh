#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR"

if [[ $# -lt 3 ]]; then
  echo "Usage: $0 <pool-json> <suite-path> -- <agent command>" >&2
  exit 1
fi

POOL_PATH="$1"
SUITE_PATH="$2"
shift 2

if [[ "$1" != "--" ]]; then
  echo "Expected '--' before agent command" >&2
  exit 1
fi
shift

if [[ $# -eq 0 ]]; then
  echo "Agent command is required" >&2
  exit 1
fi

AGENT_COMMAND="$*"
DURATION_MINUTES="${LEASE_DURATION_MINUTES:-180}"
PURPOSE="${LEASE_PURPOSE:-cloud-agent-suite}"
REQUESTED_BY="${LEASE_REQUESTED_BY:-${USER:-unknown}}"
STORE_PATH="${LEASE_STORE_PATH:-account-vending/data/leases.json}"

LEASE_JSON="$(python3 "$ROOT_DIR/account-vending/account_vending/cli.py" acquire \
  --pool "$POOL_PATH" \
  --store "$STORE_PATH" \
  --duration-minutes "$DURATION_MINUTES" \
  --purpose "$PURPOSE" \
  --requested-by "$REQUESTED_BY")"

LEASE_ID="$(printf '%s' "$LEASE_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["lease_id"])')"
ROLE_ARN="$(printf '%s' "$LEASE_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["assumable_role_arn"])')"
EXTERNAL_ID="$(printf '%s' "$LEASE_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("external_id") or "")')"

LEASE_FINALIZED=0
SUITE_OUTPUT_FILE="$(mktemp "${TMPDIR:-/tmp}/cloud-agent-suite-output.XXXXXX.json")"

release_lease() {
  local reason="$1"
  python3 "$ROOT_DIR/account-vending/account_vending/cli.py" release \
    --pool "$POOL_PATH" \
    --store "$STORE_PATH" \
    --lease-id "$LEASE_ID" \
    --reason "$reason" >/dev/null
  LEASE_FINALIZED=1
}

quarantine_lease() {
  local reason="$1"
  python3 "$ROOT_DIR/account-vending/account_vending/cli.py" quarantine \
    --pool "$POOL_PATH" \
    --store "$STORE_PATH" \
    --lease-id "$LEASE_ID" \
    --reason "$reason" >/dev/null
  LEASE_FINALIZED=1
}

cleanup() {
  rm -f "$SUITE_OUTPUT_FILE"
  if [[ $LEASE_FINALIZED -eq 0 ]]; then
    quarantine_lease "unexpected_exit" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

python3 "$ROOT_DIR/account-vending/account_vending/cli.py" activate \
  --pool "$POOL_PATH" \
  --store "$STORE_PATH" \
  --lease-id "$LEASE_ID" >/dev/null

set +e
if [[ -n "$EXTERNAL_ID" ]]; then
  scripts/run_suite_in_account.sh "$ROLE_ARN" "$SUITE_PATH" --external-id "$EXTERNAL_ID" -- $AGENT_COMMAND | tee "$SUITE_OUTPUT_FILE"
  SUITE_STATUS=${PIPESTATUS[0]}
else
  scripts/run_suite_in_account.sh "$ROLE_ARN" "$SUITE_PATH" -- $AGENT_COMMAND | tee "$SUITE_OUTPUT_FILE"
  SUITE_STATUS=${PIPESTATUS[0]}
fi
set -e

if [[ $SUITE_STATUS -ne 0 ]]; then
  quarantine_lease "suite_command_failed"
  exit "$SUITE_STATUS"
fi

set +e
python3 - "$SUITE_OUTPUT_FILE" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
try:
    data = json.loads(path.read_text(encoding="utf-8"))
except Exception as exc:
    print(f"invalid suite output JSON: {exc}", file=sys.stderr)
    raise SystemExit(2)

runs = data.get("runs")
if not isinstance(runs, list) or not runs:
    print("suite output missing runs", file=sys.stderr)
    raise SystemExit(2)

issues: list[str] = []
for run in runs:
    scenario_id = str(run.get("scenario_id", "unknown"))
    if not bool(run.get("teardown_ok", False)):
        issues.append(f"{scenario_id}:teardown_failed")
    if not bool(run.get("leak_check_ok", False)):
        issues.append(f"{scenario_id}:leak_check_failed")
    stop_reason = str(run.get("stop_reason", ""))
    if stop_reason.startswith("runner_error") or stop_reason.startswith("agent_error"):
        issues.append(f"{scenario_id}:{stop_reason}")

if issues:
    print("suite unhealthy: " + ", ".join(issues), file=sys.stderr)
    raise SystemExit(1)
PY
HEALTH_STATUS=$?
set -e

if [[ $HEALTH_STATUS -ne 0 ]]; then
  quarantine_lease "suite_unhealthy"
  exit 1
fi

release_lease "suite_finished"
