# Account Vending

Standalone project for vending disposable AWS accounts for cloud security research and eval automation.

## What it provides
- Lease lifecycle management (`acquire`, `release`, `list`, `show`).
- File-backed state store for local/dev workflows.
- Account-pool allocator reusable across tools and projects.
- Lease contract compatible with cloud-agent harness integration.

## Lease model
A lease is structured JSON with:
- `lease_id`
- `account_id`
- `assumable_role_arn`
- `external_id` (optional)
- `region`
- `state`
- `expires_at`
- `purpose`
- `requested_by`
- JSON schema: `docs/lease.schema.json`

## Quick start
1. Configure pool:

```bash
cp config/pool.sample.json config/pool.json
```

2. Acquire lease:

```bash
python3 account_vending/cli.py acquire \
  --pool config/pool.json \
  --store data/leases.json \
  --duration-minutes 120 \
  --purpose "identity-harness-eval" \
  --requested-by "$USER"
```

3. Release lease:

```bash
python3 account_vending/cli.py release \
  --store data/leases.json \
  --lease-id lease-xxxxx
```

## Stupid-simple path
Use the copy/paste runbook:
- `/Users/zander/workspace/cloud-agent/account-vending/docs/stupid_simple_quickstart.md`

This flow is:
1. Terraform bootstrap org guardrails.
2. Terraform bootstrap child account role.
3. Add child role to pool.
4. Run one command to lease + execute + release.

## Integration with cloud-agent harness
From repo root:

```bash
scripts/run_suite_with_vended_lease.sh \
  account-vending/config/pool.json \
  evals/suites/identity_v1.yaml \
  -- python agents/baseline_scripted_agent.py --behavior success
```

## Generic wrapper script
Run any command with an automatically acquired/released lease:

```bash
account-vending/bin/with-lease.sh \
  account-vending/config/pool.json \
  account-vending/data/leases.json \
  -- env | grep '^VENDED_'
```

## Terraform templates
- Org guardrails: `/Users/zander/workspace/cloud-agent/account-vending/terraform/org-bootstrap/main.tf`
- Child role bootstrap: `/Users/zander/workspace/cloud-agent/account-vending/terraform/child-account-bootstrap/main.tf`
