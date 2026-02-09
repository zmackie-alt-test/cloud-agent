# Stupid Simple Quickstart

Goal: bootstrap once, then run evals with 1 command.

## 1) Bootstrap org guardrails (management account)

```bash
cd account-vending/terraform/org-bootstrap
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform apply
```

## 2) Bootstrap child account provisioner role (inside each child account)

```bash
cd account-vending/terraform/child-account-bootstrap
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform apply
```

Record outputs:
- `account_id`
- `assumable_role_arn`
- `external_id` (if set)
- `region`

## 3) Add account to pool

Create `account-vending/config/pool.json` based on `pool.sample.json` and paste outputs.

## 4) Run eval suite (auto lease + release)

```bash
scripts/run_suite_with_vended_lease.sh \
  account-vending/config/pool.json \
  evals/suites/identity_v1.yaml \
  -- python agents/baseline_scripted_agent.py --behavior success
```

## 5) Inspect artifacts

Each run writes `results/run-<uuid>/` with:
- `summary.json`
- `timeline.json`
- `attack_path.mmd`
- `attack_path.dot`
- `report.md`

## Notes
- This is intentionally simple and file-backed.
- You can later swap pool/store backends without changing lease contract.
