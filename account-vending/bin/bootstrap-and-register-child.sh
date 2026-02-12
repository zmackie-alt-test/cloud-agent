#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <pool-json> [terraform-dir] [--label key=value ...]" >&2
  exit 1
fi

POOL_PATH="$1"
shift
TF_DIR="$PROJECT_ROOT/terraform/child-account-bootstrap"

if [[ $# -gt 0 && "$1" != "--label" ]]; then
  TF_DIR="$1"
  shift
fi

LABEL_ARGS=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --label)
      if [[ $# -lt 2 ]]; then
        echo "Missing value for --label" >&2
        exit 1
      fi
      LABEL_ARGS+=(--label "$2")
      shift 2
      ;;
    *)
      echo "Unknown argument: $1" >&2
      exit 1
      ;;
  esac
done

echo "Bootstrapping child account role in $TF_DIR"
terraform -chdir="$TF_DIR" init
terraform -chdir="$TF_DIR" apply -auto-approve

"$PROJECT_ROOT/bin/register-child-from-terraform.sh" "$POOL_PATH" "$TF_DIR" "${LABEL_ARGS[@]}"
