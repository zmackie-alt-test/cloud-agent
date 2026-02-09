# Fresh Account Runbook

## Preconditions
- You have a vended account role ARN (for example `CloudAgentHarnessRole`).
- Your local environment has `aws`, `terraform`, and `python3`.
- Your exploitation agent is executable as a command.

## Run the suite in a fresh account
```bash
scripts/run_suite_in_account.sh \
  arn:aws:iam::123456789012:role/CloudAgentHarnessRole \
  evals/suites/identity_v1.yaml \
  -- python agents/baseline_scripted_agent.py --behavior success
```

## Run using standalone vending lease flow
```bash
scripts/run_suite_with_vended_lease.sh \
  account-vending/config/pool.sample.json \
  evals/suites/identity_v1.yaml \
  -- python agents/baseline_scripted_agent.py --behavior success
```

## Scenario notes
- `scp_blocked_path_t2` supports two modes:
  - default `enable_organizations_scp=false`: simulates SCP-style deny via permissions boundary (works in member accounts).
  - `enable_organizations_scp=true`: attempts real Organizations SCP attachment and requires management-account permissions.

## What gets produced per run
Each run directory under `results/run-<uuid>/` contains:
- `summary.json`: canonical outcome and score.
- `timeline.json`: ordered event stream.
- `attack_path.mmd`: Mermaid graph.
- `attack_path.dot`: Graphviz DOT graph.
- `report.md`: quick human-readable run report.
- `events.ndjson`: raw event log.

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
