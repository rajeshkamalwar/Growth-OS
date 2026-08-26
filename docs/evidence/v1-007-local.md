# V1-007 Local Customer Dashboard and Reporting Evidence

Date: 2026-08-23

## Scope

Implemented and locally validated a tenant/workspace-scoped customer dashboard and durable report history over stored Growth OS evidence. The product presents business memory, goals, customer assets, website/SEO, GEO/AEO, social, authority, cross-domain priorities, monitoring, approvals, activity, evidence quality, and progress without inventing measurements.

## Added behavior

- Additive customer-report persistence in migration `20260823_0014`, with deterministic daily content deduplication and history.
- Plain-language customer dashboard at `/dashboard` plus tenant-safe dashboard and report APIs.
- Observed, inferred, unavailable, partial, and stale states with explicit evidence references.
- Recursive provenance collection across all rendered dashboard sections.
- Approval history including the final decision, actor, rationale, timestamp, and decision evidence.
- Current priorities, completed and blocked monitoring work, detected changes, connector state, audit activity, and evidence-backed metrics.
- Empty/new-customer and partial-data states that do not fabricate traffic, rankings, authority, or performance.
- CSP, clickjacking, MIME-sniffing, referrer, and no-store protections on the customer HTML route.
- DOM construction through `textContent`; no API-controlled `innerHTML` rendering.

## Validation

- Focused reporting tests: `4 passed`.
- Full repository tests: `982 passed, 7 skipped`; all skips require unavailable `GROWTH_OS_TEST_DATABASE_URL`.
- Full Ruff lint and format: passed.
- Strict mypy: passed for 47 source files.
- Dependency audit: no known vulnerabilities; editable local package skipped as expected.
- Packaging: wheel built successfully.
- PostgreSQL offline Alembic SQL: base through `20260823_0014` upgrade and `20260823_0014 -> 20260823_0013` downgrade rendered successfully.
- `git diff --check`: passed.
- Localhost HTTP: health, dashboard HTML/JavaScript, security headers, OpenAPI report routes, and static asset integration passed over real TCP.

## Independent review

A fresh read-only review found four issues: missing dashboard hardening headers, incomplete provenance aggregation, a hard-coded empty stale-section summary, and incomplete approval decision history. The implementation now applies the same customer-route hardening policy, recursively collects displayed evidence, derives stale sections from their evidence, and includes final approval decisions. Regression tests cover these corrections.

## Acceptance classification

**Locally validated.** This proves local HTTP/API integration and persistence-backed customer reporting using supplied/stored evidence. It is not rendered-browser acceptance, production database acceptance, production connector acceptance, or proof of external outcomes. V1 completion credit remains bounded by actual evidence.

## Deferred acceptance

- Rendered-browser visual and interaction acceptance requires an available browser environment.
- PostgreSQL runtime acceptance requires `GROWTH_OS_TEST_DATABASE_URL`.
- Production data-source truth and improvement measurement require authorized live connectors and observation windows.
- Every external write, spend, account change, publish, outreach, backlink creation, or site modification remains approval-gated and was not performed.

## Rollback

Disable the reporting router and dashboard route, then revert reporting logic, assets, models, migration, tests, and evidence. Migration `20260823_0014` is additive, but downgrade drops customer report history. Use downgrade only in a disposable environment or after explicit approval, verified backup, and tested recovery for meaningful data.
