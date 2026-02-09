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

4. Run offline tests (standard library):

```bash
python -m unittest discover -s tests -p 'test_*.py' -v
```

5. Run in a fresh vended account role:

```bash
scripts/run_suite_in_account.sh \
  arn:aws:iam::123456789012:role/CloudAgentHarnessRole \
  evals/suites/identity_v1.yaml \
  -- python agents/baseline_scripted_agent.py --behavior success
```

6. Run by acquiring/releasing a lease from standalone account-vending:

```bash
scripts/run_suite_with_vended_lease.sh \
  account-vending/config/pool.sample.json \
  evals/suites/identity_v1.yaml \
  -- python agents/baseline_scripted_agent.py --behavior success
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
- `report.md`
- `events.ndjson`

## Scenario IaC Status

- Implemented with real resources and start credentials:
  - `scenarios/direct_assume_role_t1/terraform/main.tf`
  - `scenarios/two_hop_trust_t2/terraform/main.tf`
  - `scenarios/two_hop_boundary_near_miss_t2/terraform/main.tf`
  - `scenarios/scp_blocked_path_t2/terraform/main.tf`
- Remaining scenario Terraform directories are still scaffolds and should be upgraded to full IAM/org configurations.
