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

Full repository validation then passed: Ruff lint and format check, strict configured mypy, 968 tests passed with 7 PostgreSQL-only tests skipped because `GROWTH_OS_TEST_DATABASE_URL` was not configured, dependency audit reported no known vulnerabilities, offline Alembic `base -> head` upgrade and `20260823_0010 -> base` downgrade SQL rendered successfully, `git diff --check` passed, and the worktree was clean.

## Public-interface acceptance observation

The packaged FastAPI application was started over localhost with an isolated SQLite acceptance database and exercised through its real HTTP routes, rather than by calling analyzer functions directly. Observed behavior:

- `/health`, `/geo-intelligence`, and `/geo-intelligence.js` returned HTTP 200.
- The customer page displayed its plain-language purpose and explicitly disclosed that it does not contact external AI services.
- The public tenant/workspace APIs created an isolated customer context, and `POST .../geo-analyses` returned HTTP 201 for two cached observations.
- The response reported two prompts, one brand mention, one `OtherCo` mention, the supplied `example.org` citation domain, and live AI access as `unavailable` rather than zero or measured.
- Repeating the exact request returned the same durable analysis with `deduplicated: true`; changing the brand context created a distinct analysis.
- Listing returned both analyses, a mismatched tenant header returned HTTP 404, and a 2,049-character citation was rejected with HTTP 422 before persistence.

Rendered-browser automation was attempted through both the Jcode Firefox bridge and local Safari automation. Firefox was blocked because its Jcode extension was not installed/connected. Safari reached macOS permission gates that would require granting Terminal broader Accessibility control, which was declined rather than broadening machine access for this check. The network-level customer page and API acceptance passed, and commit `15a4a52` adds repeatable page, asset, cache/media header, route-presence, and OpenAPI request-bound coverage. The complete repository gate suite passed again with that integration test included; rendered-browser visual acceptance remains environment-blocked and is not claimed.

## Fresh real-network integration acceptance

After V1-004 was added, the packaged FastAPI application was started on `127.0.0.1` with an
isolated durable SQLite acceptance database and exercised through real TCP/HTTP requests. This
fresh run observed:

- HTTP 200 for health, `/geo-intelligence`, its JavaScript asset, and OpenAPI.
- Durable tenant/workspace creation and GEO analysis creation through the public API.
- One brand mention, one `OtherCo` mention, the supplied `example.org` citation domain, and live AI
  access reported as `unavailable` rather than a fabricated measurement.
- Exact-repeat deduplication returning the same analysis, list retrieval returning one item,
  cross-tenant access returning HTTP 404, and a 2,049-character citation returning HTTP 422.
- The stored GEO analysis crossing the next internal integration boundary and appearing as
  `geo_analysis` evidence in a subsequently generated V1-004 social strategy.

No external service was contacted. This strengthens the local public-interface and internal
integration evidence, but it does not prove live AI/search/connectors or rendered-browser visual
acceptance.

## Recovery and rollback notes

Migration `20260823_0010` is additive. Downgrade drops `geo_opportunities` and `geo_analyses`, which destroys local GEO/AEO analysis history. Use downgrade only in disposable environments or after an explicit backup and restore plan for meaningful data. Application rollback is to revert the GEO analyzer, API router wiring, UI assets/routes, tests, evidence, and migration before applying the downgrade.

## Limitations

- Supplied/cached observation only. No live AI answer checks, citation fetching, search, crawling, OAuth, connector use, scheduling, or writes.
- Visibility trends are deterministic baselines from the supplied batch, not measured longitudinal trend claims.
- V1 scorecard completion credit remains unchanged because V1-002 is still externally blocked.
