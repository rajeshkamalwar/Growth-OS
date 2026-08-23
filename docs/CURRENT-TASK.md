# Current Task

## Task ID

V1-004 — Social strategy and content engine

## Status: local strategy, draft-review, and fixture-performance vertical validated — external acceptance approval required

The local V1-004 vertical now turns durable customer business memory plus available website, GEO, and supplied performance evidence into tenant-safe social strategies, channel plans, calendars, and reviewable drafts. It preserves observed-versus-inferred provenance, avoids unsupported metric claims, deduplicates generation, retains dated performance history, constrains draft review transitions, and records audit events. A plain-language customer page is exposed at `/social-strategy`. Evidence is recorded in [`docs/evidence/v1-004-local.md`](evidence/v1-004-local.md).

This validated slice performs no social OAuth, live provider reads, account changes, scheduling, publishing, paid promotion, or other external writes. Internal draft approval is review state only and does not authorize publishing. V1 scorecard completion credit is intentionally unchanged because production read-only ingestion and approved sandbox/test-account provider execution have not been proven.

## Prior milestone evidence

V1-003 remains validated only within its supplied/cached-observation boundary. It is not proof of live AI/search access or the broader external GEO acceptance boundary. Its evidence remains in [`docs/evidence/v1-003-local.md`](evidence/v1-003-local.md).

V1-002 remains locally validated but externally blocked. The supplied-evidence website/SEO vertical is not proof of live connector or external-write behavior. Its evidence remains in [`docs/evidence/v1-002-local.md`](evidence/v1-002-local.md).

## Next implementation target

V1-004 roadmap completion now requires a production-capable provider adapter exercised against an explicitly approved sandbox or test account, plus separately approved read-only production social ingestion. The acceptance must prove policy, approval, pause, idempotency, provider result, verification, retry/failure handling, and that denied or duplicate actions do not execute. Fixtures are not sufficient completion evidence.

No further normal local development can truthfully cross this boundary without real provider credentials and explicit authorization. After that acceptance, continue to V1-005 — Backlink and competitive opportunity engine.

## Approval and execution gates

Explicit human approval is required before accessing a social sandbox/test/customer account, using provider credentials or secrets, connecting a production social integration, modifying a third-party account, or scheduling/publishing any content. Production deployment remains separately gated. No such access or write has occurred.

## Rollback

Revert the social generator, API/router and page consumers, models, migration, tests, evidence, and this task note while preserving audit and draft history where required. Migration `20260823_0011` is additive, but its downgrade drops all social strategy, draft, and performance history and is therefore disposable-environment-only unless explicit approval, a verified backup, and a tested recovery plan cover meaningful data. All external provider accounts remain untouched.
