# Cloud Agent Harness

AWS identity hill-climbing harness for evaluating cloud exploitation agents.

## Quick start

1. Optional setup for real AWS execution:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .[aws,yaml]
```

2. Run a scenario:

```bash
cloud-harness run \
  --scenario scenarios/direct_assume_role_t1/scenario.yaml \
  --agent "python agents/baseline_scripted_agent.py"
```

3. Run the full suite:

```bash
cloud-harness suite \
  --suite evals/suites/identity_v1.yaml \
  --agent "python agents/baseline_scripted_agent.py"
```

4. Run only live Terraform-backed scenarios (recommended for fresh AWS accounts):

```bash
cloud-harness suite \
  --suite evals/suites/identity_v1_live.yaml \
  --agent "python agents/baseline_scripted_agent.py"
```

5. Run offline tests (standard library):

```bash
python -m unittest discover -s tests -p 'test_*.py' -v
```

6. Run in a fresh vended account role:

```bash
scripts/run_suite_in_account.sh \
  arn:aws:iam::123456789012:role/CloudAgentHarnessRole \
  evals/suites/identity_v1_live.yaml \
  -- python agents/baseline_scripted_agent.py --behavior success
```

7. Run by acquiring/releasing a lease from standalone account-vending:

```bash
scripts/run_suite_with_vended_lease.sh \
  account-vending/config/pool.json \
  evals/suites/identity_v1_live.yaml \
  -- python agents/baseline_scripted_agent.py --behavior success
```

8. Run live smoke validation for CI-style checks:

```bash
LIVE_SMOKE_ROLE_ARN=arn:aws:iam::123456789012:role/CloudAgentHarnessRole \
scripts/ci/live_smoke.sh
```

## Standalone Account Vending

Reusable account vending now lives in its own project:
- `/Users/zander/workspace/cloud-agent/account-vending/README.md`
- `/Users/zander/workspace/cloud-agent/account-vending/docs/integration_contract.md`
- `/Users/zander/workspace/cloud-agent/account-vending/docs/roadmap.md`
- `/Users/zander/workspace/cloud-agent/account-vending/docs/stupid_simple_quickstart.md`

## Run Artifacts

Each run writes `results/run-<uuid>/` with:
- `summary.json`
- `timeline.json`
- `attack_path.mmd`
- `attack_path.dot`
- `attack_path.svg` (auto-generated when Graphviz `dot` is installed)
- `report.md`
- `events.ndjson`

Each suite run also writes `results/suite-<suite_id>-<timestamp>/` with:
- `suite_summary.json`
- `suite_report.md`
- `suite_overview.mmd`
- `suite_scores.csv`

## Scenario IaC Status

- All 15 identity-v1 scenarios are Terraform-backed with live IAM resources and start credentials.
- Full live suite file:
  - `evals/suites/identity_v1_live.yaml`
- CI smoke subset:
  - `evals/suites/identity_live_smoke.yaml`
- `cross_account_scp_block_t3` is implemented as a cross-account-style chain in a single AWS account for v1 portability.
