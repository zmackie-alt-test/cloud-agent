#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

if [[ $# -lt 2 ]]; then
  echo "Usage: $0 <pool-json> <trusted-principal-arn> [factory-dir] [child-bootstrap-dir] [--external-id <id>] [--region <region>] [--role-name <name>] [--label key=value ...]" >&2
  exit 1
fi

POOL_PATH="$1"
TRUSTED_PRINCIPAL_ARN="$2"
shift 2

FACTORY_DIR="$PROJECT_ROOT/terraform/account-factory"
CHILD_DIR="$PROJECT_ROOT/terraform/child-account-bootstrap"
EXTERNAL_ID=""
ROLE_NAME="CloudAgentHarnessRole"
REGION_OVERRIDE=""
LABEL_ARGS=()
MAX_ASSUME_RETRIES="${MAX_ASSUME_RETRIES:-30}"
ASSUME_RETRY_DELAY_SECONDS="${ASSUME_RETRY_DELAY_SECONDS:-20}"

if [[ $# -gt 0 && "$1" != "--external-id" && "$1" != "--region" && "$1" != "--role-name" && "$1" != "--label" ]]; then
  FACTORY_DIR="$1"
  shift
fi

if [[ $# -gt 0 && "$1" != "--external-id" && "$1" != "--region" && "$1" != "--role-name" && "$1" != "--label" ]]; then
  CHILD_DIR="$1"
  shift
fi

while [[ $# -gt 0 ]]; do
  case "$1" in
    --external-id)
      if [[ $# -lt 2 ]]; then
        echo "Missing value for --external-id" >&2
        exit 1
      fi
      EXTERNAL_ID="$2"
      shift 2
      ;;
    --region)
      if [[ $# -lt 2 ]]; then
        echo "Missing value for --region" >&2
        exit 1
      fi
      REGION_OVERRIDE="$2"
      shift 2
      ;;
    --role-name)
      if [[ $# -lt 2 ]]; then
        echo "Missing value for --role-name" >&2
        exit 1
      fi
      ROLE_NAME="$2"
      shift 2
      ;;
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

echo "Creating member account with Terraform in $FACTORY_DIR"
terraform -chdir="$FACTORY_DIR" init
terraform -chdir="$FACTORY_DIR" apply -auto-approve

FACTORY_OUTPUTS="$(terraform -chdir="$FACTORY_DIR" output -json)"
BOOTSTRAP_ROLE_ARN="$(printf '%s' "$FACTORY_OUTPUTS" | python3 -c 'import json,sys; print(json.load(sys.stdin)["bootstrap_assume_role_arn"]["value"])')"
FACTORY_REGION="$(printf '%s' "$FACTORY_OUTPUTS" | python3 -c 'import json,sys; print(json.load(sys.stdin)["region"]["value"])')"

REGION="${REGION_OVERRIDE:-$FACTORY_REGION}"

echo "Assuming bootstrap role in new account: $BOOTSTRAP_ROLE_ARN"
ASSUME_ROLE_OUTPUT=""
for attempt in $(seq 1 "$MAX_ASSUME_RETRIES"); do
  set +e
  ASSUME_ROLE_OUTPUT="$(aws sts assume-role \
    --role-arn "$BOOTSTRAP_ROLE_ARN" \
    --role-session-name "account-vending-bootstrap-$(date +%s)" \
    --query 'Credentials.[AccessKeyId,SecretAccessKey,SessionToken]' \
    --output text 2>&1)"
  STATUS=$?
  set -e
  if [[ $STATUS -eq 0 ]]; then
    break
  fi
  if [[ $attempt -eq "$MAX_ASSUME_RETRIES" ]]; then
    echo "Failed to assume bootstrap role after $MAX_ASSUME_RETRIES attempts" >&2
    echo "$ASSUME_ROLE_OUTPUT" >&2
    exit 1
  fi
  echo "Bootstrap role not ready yet (attempt $attempt/$MAX_ASSUME_RETRIES), retrying in ${ASSUME_RETRY_DELAY_SECONDS}s"
  sleep "$ASSUME_RETRY_DELAY_SECONDS"
done

read -r AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN <<<"$ASSUME_ROLE_OUTPUT"

export AWS_ACCESS_KEY_ID
export AWS_SECRET_ACCESS_KEY
export AWS_SESSION_TOKEN
export AWS_REGION="$REGION"

echo "Bootstrapping harness role in child account via $CHILD_DIR"
terraform -chdir="$CHILD_DIR" init

CHILD_APPLY_ARGS=(
  -auto-approve
  -var "trusted_principal_arn=$TRUSTED_PRINCIPAL_ARN"
  -var "role_name=$ROLE_NAME"
  -var "aws_region=$REGION"
)

if [[ -n "$EXTERNAL_ID" ]]; then
  CHILD_APPLY_ARGS+=(-var "external_id=$EXTERNAL_ID")
fi

terraform -chdir="$CHILD_DIR" apply "${CHILD_APPLY_ARGS[@]}"

echo "Registering child account in pool: $POOL_PATH"
"$PROJECT_ROOT/bin/register-child-from-terraform.sh" "$POOL_PATH" "$CHILD_DIR" "${LABEL_ARGS[@]}"
