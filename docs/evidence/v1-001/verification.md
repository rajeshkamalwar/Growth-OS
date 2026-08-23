# V1-001 acceptance evidence

Date: 2026-08-23

## Customer journey and durable memory

Host Chrome completed the eight-step onboarding journey against the FastAPI application and a
fresh, fully migrated disposable PostgreSQL database. Two distinct tenants completed onboarding.
The first tenant was reloaded from browser navigation state, and the exact website, business
profile, locations/markets, primary goal, active competitors, paused autonomy preference, and
completion state were restored from PostgreSQL through the aggregate business-context endpoint.

The revisit flow changed the active competitor set. The removed competitor was tenant/workspace-
scoped, value-redacted in audit details, retained as a reversible soft archive, excluded from the
default catalog and aggregate memory, and available through the explicit archived-inclusive read.
No meaningful customer row was deleted. A request for tenant one's aggregate using tenant two's
context returned the same 404 boundary as a missing workspace.

Browser states were exercised independently: blank inputs, a delayed resume loader, a disabled
`Saving…` state, a successful saved/resume state, and a forced redacted API failure with retry focus.
Completing setup left autonomy paused and made no connector call, crawl, recommendation, external
write, or deployment.

## Browser and accessibility evidence

Chrome verified semantic headings and landmarks, programmatic labels for every text control, live
status and alert regions, step-heading focus after navigation, keyboard order through the visible
controls, visible focus outlines, and reduced-motion preference handling. Normal onboarding and
asset requests produced zero console warnings/errors, page errors, failed requests, or HTTP error
responses. The deliberate cross-tenant boundary check produced the expected 404 and was recorded
separately from the clean normal-flow trace.

No horizontal overflow or overlapping action controls remained at any required viewport after
visual inspection:

- [320 px](onboarding-320.png)
- [768 px](onboarding-768.png)
- [1024 px](onboarding-1024.png)
- [1440 px](onboarding-1440.png)

The screenshots contain representative synthetic data only.

## Automated and PostgreSQL evidence

- Default full repository suite: 956 passed, with 7 PostgreSQL-only cases skipped because the
  optional test URL was absent.
- Full repository suite against a separate disposable PostgreSQL server: 963 passed with no skips,
  including every database integration case.
- Focused onboarding, aggregate-memory, archive/restore, audit, and web tests passed as part of the
  full suite.
- Ruff lint and format checks passed; strict mypy passed for all 35 source files.
- `pip-audit` reported no known vulnerabilities; only the local editable `growth-os` package was
  unauditable because it is not a published PyPI distribution.
- Offline Alembic upgrade and `head:base` downgrade SQL rendered successfully.
- On a disposable PostgreSQL server, migrations upgraded from base through `20260823_0008`,
  downgraded `20260823_0008` to `20260823_0007`, and re-upgraded to head successfully.
- `git diff --check` passed.

Automated two-tenant API tests additionally prove aggregate and mutation scoping, indistinguishable
missing/cross-tenant responses, deterministic bounded lists, strict inputs, stable error envelopes,
redacted audits, no audit on reads or failed writes, and transaction-coupled audit rollback.

## Migration and rollback

Migration `20260823_0007` adds only the nullable bounded `locations_markets` column. Migration
`20260823_0008` adds only the non-null `is_archived` competitor flag with a false database default.
Neither upgrade rewrites or deletes existing customer data.

Preferred rollback is to revert the UI/API consumers while retaining both additive fields. The
`0008` downgrade discards archive-state metadata and the `0007` downgrade drops locations/markets;
therefore either downgrade is restricted to disposable environments unless a separate explicit
approval, verified backup, and tested recovery plan cover meaningful data.

## Acceptance result

V1 scorecard outcomes 1 and 2 have passed end-to-end acceptance. Completion credit remains pending
until PR #116 has a zero-finding independent review and a reviewed merge SHA, as required by the
scorecard update rule.
