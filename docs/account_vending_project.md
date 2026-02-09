# AWS Account Vending Blueprint (Clean-Room Eval Accounts)

This blueprint has been extracted into a standalone reusable project at:
- `/Users/zander/workspace/cloud-agent/account-vending/`
- `/Users/zander/workspace/cloud-agent/account-vending/README.md`

## Goal
Create disposable AWS accounts that are safe for cloud-agent evals, can run the full suite, and are automatically torn down or recycled.

## Target Outcomes
- Fresh account per eval campaign (or per scenario batch).
- Strict blast-radius controls (SCPs, budget alarms, network guardrails).
- Automated lease lifecycle: `requested -> ready -> in_use -> quarantine -> recycled`.
- Strong artifacts: lease metadata + harness results + graph outputs.

## Core Components
1. Management account (AWS Organizations owner)
- Owns OU structure and SCP policy sets.
- Hosts vending control plane.

2. Eval OU
- Dedicated OU for disposable accounts only.
- SCP baseline denies high-risk APIs (org mutation, account closure APIs except vending service role, IAM privilege grants outside allowlist).

3. Account Vending Service
- API Gateway + Lambda + DynamoDB (or internal service) that creates and tracks leases.
- Uses `organizations:CreateAccount` + `DescribeCreateAccountStatus`.
- Stores lease record:
  - `lease_id`, `account_id`, `ou_id`, `state`, `expires_at`, `bootstrap_status`, `assumable_role_arn`, `external_id`.

4. Bootstrap Pipeline
- StackSet or cross-account Terraform applies baseline into new account:
  - CloudTrail org trail enabled.
  - Config recorder enabled.
  - Budget and cost alarms.
  - `CloudAgentHarnessRole` (assumable by runner account role + external ID).
  - Optional guardrail resources (deny internet egress patterns, restricted VPC defaults).

5. Runner Integration
- Runner obtains lease metadata from vending API.
- Assumes `CloudAgentHarnessRole` in leased account.
- Runs `cloud-harness suite`.
- Uploads artifacts to central S3 bucket and emits lease completion callback.

6. Cleanup/Recycling Pipeline
- Triggered on lease completion or expiration.
- Verifies no leftover resources via Config + tag sweep.
- Runs account cleanup workflow.
- Either marks account reusable or closes account after retention period.

## Lease Contract (JSON)
```json
{
  "lease_id": "lease-20260208-0001",
  "account_id": "123456789012",
  "assumable_role_arn": "arn:aws:iam::123456789012:role/CloudAgentHarnessRole",
  "external_id": "cloud-agent-lease-token",
  "region": "us-east-1",
  "expires_at": "2026-02-08T23:00:00Z",
  "state": "ready"
}
```

## Security Controls
- SCP: block account escape and org mutation from eval roles.
- IAM permissions boundary on harness role.
- Session tagging required (`CloudAgentRunId`, `CloudAgentScenario`).
- Explicit API allowlist in harness (already implemented).
- Budget alarms and quota limits to cap runaway costs.

## Observability
- Centralized CloudTrail and billing data in management account.
- Lease audit table with full state transitions.
- Harness artifacts per run:
  - `summary.json`
  - `timeline.json`
  - `attack_path.mmd`
  - `attack_path.dot`
  - `report.md`

## Implementation Plan
1. Phase 1: Manual-friendly MVP
- Build vending API that returns one pre-created account lease.
- Bootstrap role and guardrails via Terraform.
- Run harness via assumed role script.

2. Phase 2: Automated account creation
- Add Organizations `CreateAccount` flow + bootstrap pipeline.
- Add lease expiration and quarantine state machine.

3. Phase 3: Full productionization
- Account pool warm-up, automatic recycling, approval gates, and policy compliance checks.

## Definition of Done
- New lease can be obtained in <10 minutes.
- Harness suite runs end-to-end in leased account.
- Teardown success is 100% in CI-like repeated runs.
- Account returns to `recycled` or `closed` state with no leaked resources.
