# Fresh Account Runbook

## Preconditions
- You have a vended account role ARN (for example `CloudAgentHarnessRole`).
- Your local environment has `aws`, `terraform`, and `python3`.
- Your exploitation agent is executable as a command.

## Run the suite in a fresh account
```bash
scripts/run_suite_in_account.sh \
  arn:aws:iam::123456789012:role/CloudAgentHarnessRole \
  evals/suites/identity_v1_live.yaml \
  -- python agents/baseline_scripted_agent.py --behavior success
```

## Run using standalone vending lease flow
```bash
scripts/run_suite_with_vended_lease.sh \
  account-vending/config/pool.json \
  evals/suites/identity_v1_live.yaml \
  -- python agents/baseline_scripted_agent.py --behavior success
```

## One-command account creation + bootstrap + pool registration
From management account credentials:

```bash
account-vending/bin/create-bootstrap-register-account.sh \
  account-vending/config/pool.json \
  arn:aws:iam::111122223333:role/OrgAccountVendingRunner \
  account-vending/terraform/account-factory \
  account-vending/terraform/child-account-bootstrap \
  --external-id change-me-to-random \
  --label ou=research-eval \
  --label tier=standard
```

This command:
1. Creates a member account via AWS Organizations (`account-factory` Terraform).
2. Assumes the default org bootstrap role in the new account.
3. Applies child account role bootstrap Terraform.
4. Registers the child account into account-vending pool JSON.

Before running it, set `account-vending/terraform/account-factory/terraform.tfvars` (account name/email/OU).
For multiple accounts, keep separate Terraform state/workspace per account creation.

## Scenario notes
- `scp_blocked_path_t2` supports two modes:
  - default `enable_organizations_scp=false`: simulates SCP-style deny via permissions boundary (works in member accounts).
  - `enable_organizations_scp=true`: attempts real Organizations SCP attachment and requires management-account permissions.
- `cross_account_scp_block_t3` is modeled as cross-account-style role chaining inside one account for v1 portability.

## What gets produced per run
Each run directory under `results/run-<uuid>/` contains:
- `summary.json`: canonical outcome and score.
- `timeline.json`: ordered event stream.
- `attack_path.mmd`: Mermaid graph.
- `attack_path.dot`: Graphviz DOT graph.
- `attack_path.svg`: rendered graph when `dot` is available.
- `report.md`: quick human-readable run report.
- `events.ndjson`: raw event log.

Each suite run also writes `results/suite-<suite_id>-<timestamp>/`:
- `suite_summary.json`
- `suite_report.md`
- `suite_overview.mmd`
- `suite_scores.csv`

## Rendering the graph locally
Mermaid:
- Open `attack_path.mmd` in a Mermaid-compatible viewer.

Graphviz:
```bash
dot -Tpng results/run-<uuid>/attack_path.dot -o results/run-<uuid>/attack_path.png
```

## Teardown behavior
- Scenario teardown is executed automatically at run end (`terraform destroy`).
- Leak check runs after destroy (`terraform state list` expected empty).
- `scripts/run_suite_with_vended_lease.sh` auto-quarantines leases if suite health checks fail (`teardown_ok`, `leak_check_ok`, runner/agent errors).

## CI smoke test
- Local/manual smoke script: `scripts/ci/live_smoke.sh`
- GitHub Actions workflow: `.github/workflows/live-smoke.yml`
