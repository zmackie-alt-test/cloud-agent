# Roadmap

## Phase 1 (implemented)
- Local file-backed account vending CLI.
- Pool allocator with active-lease exclusivity.
- Lease lifecycle transitions and expiration handling.

## Phase 2
- Backing store adapters: DynamoDB/PostgreSQL.
- REST service wrapper (FastAPI/Lambda).
- Webhook/event stream on lease transitions.

## Phase 3
- AWS Organizations adapter:
  - CreateAccount workflow.
  - Bootstrap role installation.
  - Quarantine/recycle state machine.
- Capacity warm pool and SLA metrics.
