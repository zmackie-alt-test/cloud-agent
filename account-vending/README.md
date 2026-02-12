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

4. Quarantine/recycle a lease when needed:

```bash
python3 account_vending/cli.py quarantine \
  --pool config/pool.json \
  --store data/leases.json \
  --lease-id lease-xxxxx \
  --reason teardown_failed

python3 account_vending/cli.py recycle \
  --pool config/pool.json \
  --store data/leases.json \
  --lease-id lease-xxxxx \
  --note fixed_and_ready
```

5. Register child account from Terraform outputs:

```bash
python3 account_vending/cli.py register \
  --pool config/pool.json \
  --outputs-file /path/to/terraform-outputs.json \
  --label ou=research-eval \
  --label tier=standard
```

## Stupid-simple path
Use the copy/paste runbook:
- `/Users/zander/workspace/cloud-agent/account-vending/docs/stupid_simple_quickstart.md`

This flow is:
1. Terraform bootstrap org guardrails.
2. Terraform create child account.
3. Terraform bootstrap child account role.
4. Add child role to pool.
5. Run one command to lease + execute + release.

## Integration with cloud-agent harness
From repo root:

```bash
scripts/run_suite_with_vended_lease.sh \
  account-vending/config/pool.json \
  evals/suites/identity_v1_live.yaml \
  -- python agents/baseline_scripted_agent.py --behavior success
```

Note: `scripts/run_suite_with_vended_lease.sh` now quarantines a lease automatically if suite health checks fail.

## Generic wrapper script
Run any command with an automatically acquired/released lease:

```bash
account-vending/bin/with-lease.sh \
  account-vending/config/pool.json \
  account-vending/data/leases.json \
  -- env | grep '^VENDED_'
```

## Bootstrap helpers
- Apply child bootstrap and register to pool:
  - `account-vending/bin/bootstrap-and-register-child.sh`
- Register from existing child bootstrap state:
  - `account-vending/bin/register-child-from-terraform.sh`
- Create account, bootstrap child role, and register in one flow:
  - `account-vending/bin/create-bootstrap-register-account.sh`

## Terraform templates
- Org guardrails: `/Users/zander/workspace/cloud-agent/account-vending/terraform/org-bootstrap/main.tf`
- Account factory (member account creation): `/Users/zander/workspace/cloud-agent/account-vending/terraform/account-factory/main.tf`
- Child role bootstrap: `/Users/zander/workspace/cloud-agent/account-vending/terraform/child-account-bootstrap/main.tf`
