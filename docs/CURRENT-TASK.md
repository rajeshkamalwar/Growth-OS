# Current Task

## Task ID

V1-008 — V1 Hardening and End-to-End Acceptance

## Status: V1-007 locally validated; V1-008 implementation in progress

V1-007 now provides a tenant-safe local customer dashboard and durable evidence-backed report history across business memory, goals, website/SEO, GEO/AEO, social, authority, orchestrator priorities, monitoring, approvals, audit activity, and progress. It distinguishes observed, inferred, stale, partial, and unavailable states and does not fabricate customer metrics. Evidence is recorded in [`docs/evidence/v1-007-local.md`](evidence/v1-007-local.md).

The local vertical proves localhost HTTP/API integration, not rendered-browser behavior, production connector truth, PostgreSQL runtime operation, or external outcomes. Completion credit remains bounded by actual acceptance evidence.

## Preserved prior evidence

- V1-005 local authority evidence: [`docs/evidence/v1-005-local.md`](evidence/v1-005-local.md).
- V1-006 local orchestrator evidence: [`docs/evidence/v1-006-local.md`](evidence/v1-006-local.md).
- V1-007 local reporting evidence: [`docs/evidence/v1-007-local.md`](evidence/v1-007-local.md).
- V1-004 local social evidence: [`docs/evidence/v1-004-local.md`](evidence/v1-004-local.md).
- V1-003 local GEO evidence: [`docs/evidence/v1-003-local.md`](evidence/v1-003-local.md).
- V1-002 local website/SEO evidence: [`docs/evidence/v1-002-local.md`](evidence/v1-002-local.md).

## Active implementation target

Construct and execute a realistic local V1 end-to-end acceptance scenario from customer onboarding through reporting and dashboard integration. Cover positive and failure paths, tenant isolation, persistence, deduplication, provenance, audit records, malformed and missing evidence, acquisition/cache/robots failures, duplicate work, idempotency, retries, pause and approval boundaries, rollback notes, empty and partial customer states, packaging, migrations, routes, and API contracts. Consolidate all unavailable external gates without promoting their acceptance status.

## Deferred acceptance register

Live website/search/analytics/SERP/GEO/social/backlink connectors, controlled external writes, production scheduling, PostgreSQL runtime, rendered-browser acceptance, outreach, publishing, and production deployment remain pending where authorization or environment is unavailable. These gates do not block current local construction and will be consolidated during V1-008.

## Approval and execution gates

Credentials, secrets, production or sandbox account access, website modification, social publishing, outreach/email, real backlink creation, paid spending, third-party account changes, production deployment, destructive migrations, and material authentication, tenant-isolation, or security-boundary changes remain explicit human gates.

## V1-006 rollback

Pause monitoring, disable the orchestrator router/page, and revert its logic, models, migration, tests, and evidence. Migration `20260823_0013` is additive, but downgrade drops monitoring and recommendation history and is disposable-environment-only unless explicit approval, verified backup, and tested recovery cover meaningful data.
