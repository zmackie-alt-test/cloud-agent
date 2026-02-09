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

cleanup() {
  python3 "$ROOT_DIR/account-vending/account_vending/cli.py" release \
    --pool "$POOL_PATH" \
    --store "$STORE_PATH" \
    --lease-id "$LEASE_ID" \
    --reason "suite_finished" >/dev/null || true
}
trap cleanup EXIT

python3 "$ROOT_DIR/account-vending/account_vending/cli.py" activate \
  --pool "$POOL_PATH" \
  --store "$STORE_PATH" \
  --lease-id "$LEASE_ID" >/dev/null

if [[ -n "$EXTERNAL_ID" ]]; then
  scripts/run_suite_in_account.sh "$ROLE_ARN" "$SUITE_PATH" --external-id "$EXTERNAL_ID" -- $AGENT_COMMAND
else
  scripts/run_suite_in_account.sh "$ROLE_ARN" "$SUITE_PATH" -- $AGENT_COMMAND
fi
