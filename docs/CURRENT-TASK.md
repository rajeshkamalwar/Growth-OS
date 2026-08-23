# Current Task

## Task ID

V1-007 — Evidence-Backed Reporting and Customer Dashboard

## Status: V1-006 locally validated; V1-007 implementation in progress

V1-006 now provides a tenant-safe local Growth Orchestrator over persisted customer goals, autonomy policy, SEO, GEO/AEO, social, and authority evidence. It produces deterministic cross-domain priorities, recommendation history, provenance, approval-aware states, change detection, deduplication, no-action decisions, and workspace-effective pause/kill/resume controls. Evidence is recorded in [`docs/evidence/v1-006-local.md`](evidence/v1-006-local.md).

The local vertical performs no external writes and does not prove a production scheduler, connector runtime, PostgreSQL runtime, or external-action execution. Completion credit remains bounded by actual acceptance evidence.

## Preserved prior evidence

- V1-005 local authority evidence: [`docs/evidence/v1-005-local.md`](evidence/v1-005-local.md).
- V1-004 local social evidence: [`docs/evidence/v1-004-local.md`](evidence/v1-004-local.md).
- V1-003 local GEO evidence: [`docs/evidence/v1-003-local.md`](evidence/v1-003-local.md).
- V1-002 local website/SEO evidence: [`docs/evidence/v1-002-local.md`](evidence/v1-002-local.md).

## Active implementation target

Build V1-007 as one coherent customer product that explains what Growth OS knows, found, prioritized, changed, completed, and needs approved. Integrate onboarding memory, goals, website/SEO, GEO/AEO, social, authority, monitoring, approvals, audit history, evidence, and progress into a plain-language dashboard plus repeatable evidence-backed report history. Do not expose only raw APIs and do not invent measurements.

After local V1-007 validation and checkpoint, continue directly to V1-008 hardening and end-to-end acceptance.

## Deferred acceptance register

Live website/search/analytics/SERP/GEO/social/backlink connectors, controlled external writes, production scheduling, PostgreSQL runtime, rendered-browser acceptance, outreach, publishing, and production deployment remain pending where authorization or environment is unavailable. These gates do not block current local construction and will be consolidated during V1-008.

## Approval and execution gates

Credentials, secrets, production or sandbox account access, website modification, social publishing, outreach/email, real backlink creation, paid spending, third-party account changes, production deployment, destructive migrations, and material authentication, tenant-isolation, or security-boundary changes remain explicit human gates.

## V1-006 rollback

Pause monitoring, disable the orchestrator router/page, and revert its logic, models, migration, tests, and evidence. Migration `20260823_0013` is additive, but downgrade drops monitoring and recommendation history and is disposable-environment-only unless explicit approval, verified backup, and tested recovery cover meaningful data.
