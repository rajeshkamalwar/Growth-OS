# V1-001 acceptance evidence

Date: 2026-08-23

## Automated product evidence

- Focused onboarding, aggregate, profile, audit, foundation, and web tests: 38 passed.
- Full API and database test selection: 277 passed, 7 skipped. The skipped tests require the
  optional PostgreSQL integration-test URL; no tests were disabled by this change.
- Offline Alembic `upgrade head` SQL includes one nullable `locations_markets VARCHAR(4000)`
  column. Offline `downgrade head:base` SQL drops that column before earlier disposable-only
  downgrades. Upgrade rewrites or deletes no existing data.
- Ruff lint/format and strict mypy passed after the implementation changes.
- `pip-audit` could not query PyPI because outbound DNS/network access is blocked in this
  environment. It did not produce a vulnerability result.

The two-tenant aggregate tests demonstrate that exact stored website, profile,
locations/markets, goal, ordered competitors, paused autonomy preference, and onboarding status
are returned together. Missing and cross-tenant workspace IDs return the same stable not-found
envelope. Aggregate reads create no audit event. Mutation tests demonstrate value-redacted audit
details and transaction-coupled rollback behavior.

## Browser acceptance gap

Browser acceptance is not complete in this environment. The managed sandbox denied binding the
local FastAPI test server with `EPERM`. Isolated Playwright using the host Chrome binary then
aborted before loading a page, and the sandbox denied browser process control. Therefore no
screenshots or claims for the 320, 768, 1024, and 1440 widths, keyboard order, visible focus,
runtime accessibility tree, live loading/error/empty/success states, or console cleanliness are
recorded here.

The full `pytest` invocation also reached 942 passing tests and 7 expected PostgreSQL skips, but
9 unrelated development-handoff controller tests failed because the sandbox denied the `ps`
subprocess and GitHub CLI network access. The narrower product API/database selection above is
green; the full-suite gate is still recorded as not passing.

Outcomes 1 and 2 in `docs/V1-SCORECARD.md` remain `Remaining`, and README/current-task/scorecard
completion updates are intentionally withheld until this browser gap and the PostgreSQL-backed
end-to-end acceptance can be executed on a capable host.

## Required follow-up on a capable host

1. Run the app against an isolated migrated PostgreSQL test database.
2. Complete and revisit the eight-step onboarding journey for two tenants in headless Chrome.
3. Capture redacted screenshots at 320, 768, 1024, and 1440 widths.
4. Verify keyboard order, visible focus, labels, headings, live-region states, reduced motion,
   network responses, and zero console errors or warnings.
5. Rerun the full repository gates and only then update README, current task, and scorecard.
