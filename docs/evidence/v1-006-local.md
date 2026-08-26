# V1-006 Local Growth Orchestrator and Monitoring Evidence

Date: 2026-08-23

## Scope

Implemented and locally validated a practical tenant/workspace-scoped decision loop over persisted customer goal and autonomy policy plus existing SEO, GEO/AEO, social, and authority evidence. External writes remain disabled.

## Added behavior

- Additive monitoring-cycle and recommendation-history persistence in migration `20260823_0013`.
- Deterministic cross-domain priority scoring using impact, freshness, confidence, cost, risk, and policy factors.
- Evidence and source provenance on every queued recommendation.
- Approval-aware statuses for social and authority work, with read-only and low-risk handling bounded by autonomy policy.
- Stable normalized input ordering and input hashes for idempotent repeated monitoring.
- Change-set history and duplicate recommendation detection across cycles.
- Explicit no-action decisions for empty evidence and paused or killed operation.
- Workspace-effective pause/kill behavior that blocks later runs until explicit resume, with audit records.
- Tenant/workspace non-disclosure, OpenAPI coverage, and customer route at `/growth-orchestrator`.
- No external dispatch or provider write path.

## Validation

- Focused orchestrator tests: `2 passed`.
- Full repository tests: `978 passed, 7 skipped`; all skips require unavailable `GROWTH_OS_TEST_DATABASE_URL`.
- Full Ruff lint and format: passed.
- Strict mypy: passed for 45 source files.
- Dependency audit: no known vulnerabilities; editable local package skipped as expected.
- Packaging: wheel built successfully.
- PostgreSQL offline Alembic SQL: base through `20260823_0013` upgrade and `20260823_0013 -> 20260823_0012` downgrade rendered successfully.
- `git diff --check`: passed.
- Localhost HTTP: health, orchestrator customer HTML/JavaScript, and monitoring OpenAPI routes passed over real TCP.

## Independent review

A fresh read-only review found two medium issues: input ordering could make hashing nondeterministic, and per-cycle pause/kill did not block later changed-input cycles. The implementation now sorts all domain inputs by stable hash, checks the latest workspace cycle before collecting new work, blocks paused/killed reruns, exposes explicit resume, and includes regression tests. The verifier reported zero remaining actionable findings and reran focused tests successfully.

## Acceptance classification

**Locally validated.** This proves internal orchestration over locally stored evidence. It is not proof of continuous production scheduling, production connector health, durable external execution, PostgreSQL runtime operation, or approved provider actions. V1 completion credit remains unchanged beyond proven evidence.

## Deferred acceptance

- Production scheduler/worker runtime and connector-health acceptance require an authorized environment.
- PostgreSQL runtime acceptance requires `GROWTH_OS_TEST_DATABASE_URL`.
- Rendered-browser acceptance remains pending a browser environment.
- Every external write, spend, account change, publish, outreach, or site modification remains approval-gated and was not performed.

## Rollback

Pause monitoring, disable the orchestrator router/page, and revert logic, models, migration, tests, and evidence. Migration `20260823_0013` is additive, but downgrade drops monitoring cycles and recommendation history. Use it only in a disposable environment or after explicit approval, verified backup, and tested recovery for meaningful data.
