#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_ROOT"

if [[ $# -lt 3 ]]; then
  echo "Usage: $0 <pool-json> <store-json> -- <command...>" >&2
  exit 1
fi

POOL_PATH="$1"
STORE_PATH="$2"
shift 2

if [[ "$1" != "--" ]]; then
  echo "Expected '--' before command" >&2
  exit 1
fi
shift

if [[ $# -eq 0 ]]; then
  echo "Command is required" >&2
  exit 1
fi

CMD=("$@")
DURATION_MINUTES="${LEASE_DURATION_MINUTES:-180}"
PURPOSE="${LEASE_PURPOSE:-generic-workload}"
REQUESTED_BY="${LEASE_REQUESTED_BY:-${USER:-unknown}}"

LEASE_JSON="$(python3 "$PROJECT_ROOT/account_vending/cli.py" acquire \
  --pool "$POOL_PATH" \
  --store "$STORE_PATH" \
  --duration-minutes "$DURATION_MINUTES" \
  --purpose "$PURPOSE" \
  --requested-by "$REQUESTED_BY")"

LEASE_ID="$(printf '%s' "$LEASE_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["lease_id"])')"
VENDED_ACCOUNT_ID="$(printf '%s' "$LEASE_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["account_id"])')"
VENDED_ASSUME_ROLE_ARN="$(printf '%s' "$LEASE_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["assumable_role_arn"])')"
VENDED_REGION="$(printf '%s' "$LEASE_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["region"])')"
VENDED_EXTERNAL_ID="$(printf '%s' "$LEASE_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("external_id") or "")')"

cleanup() {
  python3 "$PROJECT_ROOT/account_vending/cli.py" release \
    --pool "$POOL_PATH" \
    --store "$STORE_PATH" \
    --lease-id "$LEASE_ID" \
    --reason "command_finished" >/dev/null || true
}
trap cleanup EXIT

python3 "$PROJECT_ROOT/account_vending/cli.py" activate \
  --pool "$POOL_PATH" \
  --store "$STORE_PATH" \
  --lease-id "$LEASE_ID" >/dev/null

export VENDED_LEASE_ID="$LEASE_ID"
export VENDED_ACCOUNT_ID
export VENDED_ASSUME_ROLE_ARN
export VENDED_REGION
if [[ -n "$VENDED_EXTERNAL_ID" ]]; then
  export VENDED_EXTERNAL_ID
fi

"${CMD[@]}"
