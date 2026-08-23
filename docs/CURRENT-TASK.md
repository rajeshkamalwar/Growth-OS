# Current Task

## Task ID

V1-003 — Local GEO/AEO intelligence vertical

## Status: local supplied/cached-observation vertical validated — external acceptance approval required

The local V1-003 vertical now provides tenant-safe, durable, idempotent GEO/AEO intelligence from bounded customer-supplied or cached AI-answer observations. It tracks prompts, brand and competitor mentions, supplied citations/source domains, deterministic visibility trends, source-backed opportunities, provenance, confidence, deduplication, and audit records. A plain-language customer page is exposed at `/geo-intelligence`. Evidence is recorded in [`docs/evidence/v1-003-local.md`](evidence/v1-003-local.md).

This validated slice performs no live AI-answer checks, search, crawl, connector OAuth, external account access, website write, scheduled work, or external write. V1 scorecard completion credit is intentionally unchanged because V1-002 remains blocked at the external acceptance boundary.

## Prior blocked task

V1-002 remains locally validated but externally blocked. The supplied-evidence website/SEO vertical is not proof of live connector or external-write behavior. Its evidence remains in [`docs/evidence/v1-002-local.md`](evidence/v1-002-local.md).

## Next implementation target

After authorization, exercise approved read-only customer ingestion for V1-002 and approved live/read-only GEO/AEO observations for V1-003 through the existing policy, approval, audit, pause, idempotency, verification, and rollback foundations. Do not treat supplied/cached local observations as proof of live connector, live model, or external-write behavior.

## Approval and execution gates

Reversible low-risk work and roadmap-authorized medium-risk development may proceed autonomously through all repository checks and a separate read-only review. Auto-merge applies only when every condition in `AGENTS.md` and the active milestone is satisfied. It authorizes merge only, never deployment or external/customer-facing action.

Explicit human approval remains required for authentication/authorization architecture, tenant-isolation architecture, destructive migrations, secrets, production infrastructure or deployment, material security tradeoffs, spending money, external writes, live website modification, social publishing, outreach/email, real backlink creation, third-party account modification, real connector credentials, live AI/search access, and production/customer-facing operations.

## Rollback

Revert the GEO analyzer, UI/API/router consumers, tests, evidence, and this task note while retaining analysis evidence where needed. Migration `20260823_0010` is additive, but its downgrade drops all GEO/AEO analysis history and is therefore disposable-environment-only unless explicit approval, a verified backup, and a tested recovery plan cover meaningful data. No external system has been modified by the local supplied/cached-observation slice.
