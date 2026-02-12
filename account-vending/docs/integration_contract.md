# Lease Integration Contract

## Lease JSON shape
Consumers should rely on:
- `lease_id`
- `account_id`
- `assumable_role_arn`
- `external_id` (optional)
- `region`
- `state`
- `expires_at`

## Contract guarantees
- `state` is one of: `ready`, `in_use`, `released`, `expired`, `quarantined`.
- `lease_id` is globally unique.
- Active leases (`ready`/`in_use`) are exclusive per account id.

## Recommended consumer behavior
1. Acquire lease.
2. Mark lease `in_use` (activate).
3. Assume `assumable_role_arn` with optional `external_id`.
4. Perform workload.
5. If run is unhealthy (teardown/leak/errors), quarantine lease.
6. Otherwise release lease with reason.
7. Recycle quarantined lease only after remediation.
