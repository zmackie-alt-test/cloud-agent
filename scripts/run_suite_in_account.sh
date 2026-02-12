#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR"

if [[ $# -lt 3 ]]; then
  echo "Usage: $0 <role-arn> <suite-path> [--external-id <id>] -- <agent command>" >&2
  exit 1
fi

ROLE_ARN="$1"
SUITE_PATH="$2"
shift 2

EXTERNAL_ID=""
if [[ "${1:-}" == "--external-id" ]]; then
  if [[ $# -lt 3 ]]; then
    echo "Missing value for --external-id" >&2
    exit 1
  fi
  EXTERNAL_ID="$2"
  shift 2
fi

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
SESSION_NAME="cloud-agent-harness-$(date +%s)"
REGION="${AWS_REGION:-us-east-1}"
RESULTS_ROOT="${RESULTS_ROOT:-results}"

ASSUME_ROLE_ARGS=(
  --role-arn "$ROLE_ARN"
  --role-session-name "$SESSION_NAME"
)
if [[ -n "$EXTERNAL_ID" ]]; then
  ASSUME_ROLE_ARGS+=(--external-id "$EXTERNAL_ID")
fi

read -r AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN <<<"$(aws sts assume-role \
  "${ASSUME_ROLE_ARGS[@]}" \
  --query 'Credentials.[AccessKeyId,SecretAccessKey,SessionToken]' \
  --output text)"

export AWS_ACCESS_KEY_ID
export AWS_SECRET_ACCESS_KEY
export AWS_SESSION_TOKEN
export AWS_REGION="$REGION"

echo "Running suite '$SUITE_PATH' in assumed role '$ROLE_ARN'" >&2
python3 -m harness.cli suite \
  --suite "$SUITE_PATH" \
  --agent "$AGENT_COMMAND" \
  --results-root "$RESULTS_ROOT"
