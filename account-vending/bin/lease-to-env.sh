#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_ROOT"

if [[ $# -lt 2 ]]; then
  echo "Usage: $0 <pool-json> <lease-id> [store-json]" >&2
  exit 1
fi

POOL_PATH="$1"
LEASE_ID="$2"
STORE_PATH="${3:-account-vending/data/leases.json}"

python3 "$PROJECT_ROOT/account_vending/cli.py" export-env \
  --pool "$POOL_PATH" \
  --store "$STORE_PATH" \
  --lease-id "$LEASE_ID"
