# Stupid Simple Quickstart

Goal: bootstrap once, then run evals with 1 command.

## 1) Bootstrap org guardrails (management account)

```bash
cd account-vending/terraform/org-bootstrap
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform apply
```

## 2) Create a fresh child account (management account)

```bash
cd account-vending/terraform/account-factory
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform apply
```

This creates a new member account and outputs `bootstrap_assume_role_arn`.
For multiple accounts, use separate Terraform workspaces or separate state directories per account.

## 3) Bootstrap child account provisioner role (automatic from management account)

```bash
cd /Users/zander/workspace/cloud-agent
cp account-vending/config/pool.sample.json account-vending/config/pool.json
account-vending/bin/create-bootstrap-register-account.sh \
  account-vending/config/pool.json \
  arn:aws:iam::111122223333:role/OrgAccountVendingRunner \
  account-vending/terraform/account-factory \
  account-vending/terraform/child-account-bootstrap \
  --external-id change-me-to-random-string \
  --label ou=research-eval \
  --label tier=standard
```

This does all of the following:
1. Creates member account (if not already applied).
2. Assumes `OrganizationAccountAccessRole` in that account.
3. Applies child bootstrap role (`CloudAgentHarnessRole` by default).
4. Registers the account into `account-vending/config/pool.json`.

## 4) Alternate: bootstrap manually inside each child account

```bash
cd account-vending/terraform/child-account-bootstrap
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform apply
```

Record outputs:
- `account_id`, `assumable_role_arn`, `external_id` (if set), `region`

## 5) Register child account into pool (manual path, no JSON edits)

```bash
cd /Users/zander/workspace/cloud-agent
cp account-vending/config/pool.sample.json account-vending/config/pool.json
account-vending/bin/register-child-from-terraform.sh \
  account-vending/config/pool.json \
  account-vending/terraform/child-account-bootstrap \
  --label ou=research-eval \
  --label tier=standard
```

Or do apply + register in one command:

```bash
cd /Users/zander/workspace/cloud-agent
account-vending/bin/bootstrap-and-register-child.sh \
  account-vending/config/pool.json \
  account-vending/terraform/child-account-bootstrap \
  --label ou=research-eval \
  --label tier=standard
```

## 6) Run eval suite (auto lease + release)

```bash
scripts/run_suite_with_vended_lease.sh \
  account-vending/config/pool.json \
  evals/suites/identity_v1_live.yaml \
  -- python agents/baseline_scripted_agent.py --behavior success
```

## 7) Inspect artifacts

Each run writes `results/run-<uuid>/` with:
- `summary.json`
- `timeline.json`
- `attack_path.mmd`
- `attack_path.dot`
- `attack_path.svg` (if Graphviz `dot` is installed)
- `report.md`

## Notes
- This is intentionally simple and file-backed.
- You can later swap pool/store backends without changing lease contract.
- If suite health checks fail (`teardown_ok`/`leak_check_ok`), the lease is auto-quarantined by `scripts/run_suite_with_vended_lease.sh`.
