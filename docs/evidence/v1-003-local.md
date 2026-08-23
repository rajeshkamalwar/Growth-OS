# V1-003 Local GEO/AEO Intelligence Evidence

Date: 2026-08-23

## Scope

Implemented the smallest safe local V1-003 vertical for supplied or cached AI-answer observations only. It performs no external AI, search, website, connector, or account access and no external writes.

## Added behavior

- Tenant-scoped `geo_analyses` and `geo_opportunities` persistence with additive migration `20260823_0010`.
- Deterministic analysis for tracked prompts, brand mentions, competitor mentions, supplied citations, visibility trend, opportunities, provenance, and confidence.
- Input-hash deduplication per tenant/workspace and audit event `geo_analysis.completed`.
- API endpoints under `/api/v1/tenants/{tenant_id}/workspaces/{workspace_id}/geo-analyses`.
- Plain-language local page at `/geo-intelligence`.

## Validation

```text
.venv/bin/python -m ruff check src/growth_os/geo.py src/growth_os/api/geo_intelligence.py tests/api/test_geo_intelligence.py migrations/versions/20260823_0010_geo_aeo_intelligence.py
All checks passed!

.venv/bin/python -m mypy src/growth_os/geo.py src/growth_os/api/geo_intelligence.py
Success: no issues found in 2 source files

.venv/bin/python -m pytest tests/api/test_geo_intelligence.py tests/api/test_website_intelligence.py tests/test_seo.py -q
7 passed in 0.50s
```

`pytest` without the venv was unavailable in this shell, so validation used the repository virtualenv.

After independent review identified context-hash and citation-bound defects, commit `dc0045f` corrected both. A fresh verifier found zero actionable findings and confirmed regression coverage for brand/competitor hash divergence, stable normalized context, API deduplication behavior, and citation acceptance/rejection at the 2,048-character boundary.

Full repository validation then passed: Ruff lint and format check, strict configured mypy, 967 tests passed with 7 PostgreSQL-only tests skipped because `GROWTH_OS_TEST_DATABASE_URL` was not configured, dependency audit reported no known vulnerabilities, offline Alembic `base -> head` upgrade and `20260823_0010 -> base` downgrade SQL rendered successfully, `git diff --check` passed, and the worktree was clean.

## Recovery and rollback notes

Migration `20260823_0010` is additive. Downgrade drops `geo_opportunities` and `geo_analyses`, which destroys local GEO/AEO analysis history. Use downgrade only in disposable environments or after an explicit backup and restore plan for meaningful data. Application rollback is to revert the GEO analyzer, API router wiring, UI assets/routes, tests, evidence, and migration before applying the downgrade.

## Limitations

- Supplied/cached observation only. No live AI answer checks, citation fetching, search, crawling, OAuth, connector use, scheduling, or writes.
- Visibility trends are deterministic baselines from the supplied batch, not measured longitudinal trend claims.
- V1 scorecard completion credit remains unchanged because V1-002 is still externally blocked.
