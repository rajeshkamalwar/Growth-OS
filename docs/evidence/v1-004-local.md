# V1-004 Local Social Strategy and Content Evidence

Date: 2026-08-23

## Scope

Implemented and validated the safe local V1-004 vertical for persisted customer business memory, previously stored website/GEO evidence, and customer-supplied fixture performance observations. This slice performs no social OAuth, live provider reads, account changes, scheduling, publishing, paid promotion, or other external writes.

## Added behavior

- Tenant- and workspace-scoped social strategies, content drafts, and dated performance observations through additive migration `20260823_0011`.
- Deterministic, deduplicated strategy generation from the persisted business profile and primary growth goal.
- Evidence-informed channel plans, content pillars, calendar dates, briefs, and drafts for LinkedIn, Instagram, Facebook, and X.
- Explicit separation of observed evidence from bounded inference, with no generated metric claims.
- Durable draft workflow states: `draft`, `in_review`, `approved`, and `rejected`, with constrained transitions.
- Idempotent fixture performance ingestion per tenant, workspace, provider, external key, and observation date, while retaining later dated observations.
- Audit events for performance ingestion, strategy creation, and draft status changes.
- Database constraints preventing cross-tenant and cross-workspace strategy/draft references.
- Plain-language customer page at `/social-strategy`, with clear disclosure that no account is connected and nothing is published.

## Focused validation

```text
.venv/bin/python -m ruff check src/growth_os/social.py src/growth_os/db/models.py src/growth_os/api/social_intelligence.py migrations/versions/20260823_0011_social_strategy_content.py tests/api/test_social_intelligence.py tests/db/test_social_constraints.py
All checks passed!

.venv/bin/python -m mypy src/growth_os/social.py src/growth_os/api/social_intelligence.py
Success: no issues found in 2 source files

.venv/bin/python -m pytest tests/api/test_social_intelligence.py tests/db/test_social_constraints.py -q
5 passed
```

The focused flow proved deterministic generation, observed-versus-inferred provenance, unsupported-channel rejection, duplicate-channel rejection, metric safety, idempotent repeated observations, retained dated performance history, durable strategy and draft state, invalid-transition denial, audit events, tenant non-disclosure, cross-workspace database integrity, customer page assets, and the OpenAPI route contract.

## Full repository validation

```text
Ruff lint: passed
Ruff format check: 120 files already formatted
Strict configured mypy: success, 41 source files
Pytest: 973 passed, 7 skipped
Dependency audit: no known vulnerabilities (local growth-os package is not on PyPI)
Alembic offline PostgreSQL base -> 20260823_0011 upgrade SQL: rendered
Alembic offline PostgreSQL 20260823_0011 -> 20260823_0010 downgrade SQL: rendered
Git diff check: passed
```

The seven skipped tests require `GROWTH_OS_TEST_DATABASE_URL`; no PostgreSQL service was configured for this run. SQLite foreign-key coverage exercised the new cross-workspace social draft constraint. No live social provider acceptance is claimed.

## Independent review

A fresh read-only review identified three actionable issues: a draft could reference another workspace in the same tenant at the database layer, performance deduplication discarded later observations for the same external post, and duplicate normalized channels were silently collapsed. The implementation now uses a tenant/workspace/strategy composite foreign key, includes observation date in performance identity, rejects duplicate channels, and includes regression tests for all three findings. A fresh verifier reported zero actionable findings and independently reran `git diff --check`, focused Ruff, focused mypy, and the five focused tests successfully.

## Real-network public-interface and integration acceptance

The packaged FastAPI application was started on `127.0.0.1` with an isolated durable SQLite
acceptance database and exercised through real TCP/HTTP requests. The run observed:

- HTTP 200 for health, `/social-strategy`, its JavaScript asset, and OpenAPI.
- Business profile and primary goal persistence followed by fixture performance ingestion.
- Case-normalized provider/channel values, exact-repeat performance deduplication, and retention of
  a later dated observation for the same external post.
- A two-channel strategy with two drafts, explicit `not_connected_or_authorized` publishing status,
  no metric claims, and both `geo_analysis` and `social_performance` evidence references.
- Exact-repeat strategy deduplication, duplicate-channel and unsupported-channel HTTP 422 responses,
  cross-tenant HTTP 404 non-disclosure, invalid direct approval HTTP 409, and successful
  `draft -> in_review -> approved` internal review transitions.

The final observed response contained two drafts and one internally approved draft. The acceptance
driver recorded `external_calls: none`. This proves the local public API and V1-001/V1-003 evidence
integration boundary, not a production social provider connection or scheduling/publishing path.

## Recovery and rollback

Migration `20260823_0011` is additive. Its downgrade drops social performance observations, drafts, strategies, and their audit-adjacent operational history. Use downgrade only in a disposable environment or after explicit approval, a verified backup, and a tested restore plan for meaningful data. Application rollback is to disable the social router/page, revert the generator, API, models, migration, tests, and evidence note, while leaving all external provider accounts untouched because none were accessed.

## Limitations and approval gate

- Performance evidence is customer-supplied fixture data, not an approved production social integration.
- No production-capable provider adapter was exercised against a sandbox or test account.
- No live read-only social connection was authorized or tested.
- No content was scheduled or published, and internal `approved` status does not authorize an external write.
- Rendered-browser visual acceptance was not performed; HTTP page/assets and public API contract coverage passed.
- V1 scorecard outcomes 8 and 9 remain uncredited. Roadmap completion requires approved production read-only ingestion and an approved sandbox/test-account scheduling or publishing exercise with policy, approval, pause, idempotency, provider result, verification, and retry evidence. Those actions require explicit human authorization and credentials.
