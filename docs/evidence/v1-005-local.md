# V1-005 Local Backlink and Competitive Opportunity Evidence

Date: 2026-08-23

## Scope

Implemented and locally validated the safe V1-005 vertical using persisted business memory, workspace competitors, and bounded customer-supplied or fixture backlink evidence. No provider account, uncontrolled crawler, outreach, email, backlink creation, payment, or third-party write was used.

## Added behavior

- Additive tenant/workspace-scoped backlink evidence observations and authority analysis history in migration `20260823_0012`.
- Idempotent evidence ingestion keyed by tenant, workspace, provider, external key, and observation date, while retaining later observations.
- Deterministic gained/lost movement summaries with canonical cross-provider movement deduplication.
- Prioritized referring-domain, directory, resource, mention, broken-link, replacement-content, content-to-link, and competitor backlink-gap opportunities where supplied evidence identifies them.
- Explicit observed-versus-inferred labels, confidence, provenance, recommendations, and bounded scoring reasons.
- Review-only outreach briefs with provenance, explicit approval-required risk labels, and `never_sent_review_only` status.
- Audit records for evidence ingestion and analysis generation.
- Plain-language customer route at `/authority-opportunities` and OpenAPI-backed APIs.
- Customer rendering uses DOM text nodes rather than HTML interpolation for supplied evidence.

## Validation

- Focused tests: `3 passed`.
- Full repository tests after review fixes: `976 passed, 7 skipped`; all skips require unavailable `GROWTH_OS_TEST_DATABASE_URL`.
- Ruff lint and format: passed for the full repository.
- Strict mypy: passed for 43 source files.
- Dependency audit: no known vulnerabilities; editable local package skipped as expected.
- Packaging: wheel built successfully.
- PostgreSQL offline Alembic SQL: base through `20260823_0012` upgrade and `20260823_0012 -> 20260823_0011` downgrade rendered successfully.
- `git diff --check`: passed.
- Localhost HTTP: health, customer HTML, JavaScript, and OpenAPI authority routes returned successfully over real TCP on `127.0.0.1`.

## Independent review

A fresh read-only review identified three actionable issues: unsafe `innerHTML` rendering of supplied evidence, inflated movement counts across duplicate provider rows, and missing outreach draft risk labels. The implementation now renders with `textContent`, deduplicates canonical movement keys, includes explicit approval-required risk labels and reasons, and has regression coverage for all three.

## Acceptance classification

**Locally validated.** This proves the complete fixture/supplied-evidence customer vertical, not a production backlink provider connection or real external observation. Roadmap completion credit remains unchanged pending any mandatory external acceptance and reviewed merge evidence.

## Deferred acceptance

- Production/read-only backlink provider ingestion remains pending credentials, account access, and explicit authorization.
- PostgreSQL runtime acceptance remains pending `GROWTH_OS_TEST_DATABASE_URL`.
- Rendered-browser acceptance remains pending an available browser environment.
- Outreach, email, backlink creation, paid data, third-party changes, and production deployment remain approval-gated and were not performed.

## Rollback

Disable the authority router/page and revert domain logic, models, migration, tests, and documentation while retaining evidence and audit history where required. Migration `20260823_0012` is additive, but its downgrade drops authority observations and analysis history. Use downgrade only in a disposable environment or after explicit approval, verified backup, and tested recovery for meaningful data.
