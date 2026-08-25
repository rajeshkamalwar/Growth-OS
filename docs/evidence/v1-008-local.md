# V1-008 Local Hardening and End-to-End Acceptance Evidence

Date: 2026-08-23

## Scope

Constructed and passed one realistic local customer workflow spanning onboarding/business memory, goal and autonomy policy, website/SEO supplied evidence, GEO/AEO cached evidence, social strategy and fixture performance, backlink/authority evidence, cross-domain monitoring, approval boundaries, evidence-backed reporting, and customer routes. Subsequent closure passed isolated PostgreSQL runtime and equivalent real-Firefox rendered-browser acceptance. Live-provider, controlled external-action, continuous staging, reviewed-merge, and production evidence remain pending.

## End-to-end scenario passed

`tests/api/test_v1_acceptance.py` proves, through public ASGI HTTP APIs:

- two tenant/workspace customer setups, durable business memory, goals, autonomy policy, sites, connector unknown state, and cross-tenant denial;
- supplied website analysis with source status, deterministic dedupe, malformed cross-origin rejection, noindex and broken-page findings;
- robots denial, acquisition timeout fail-closed behavior, and stale-cache refresh requirement;
- cached GEO observations with live-provider-unavailable truth, provenance, and deterministic dedupe;
- fixture social performance, malformed metric rejection, strategy/draft generation, review-state boundaries, and no publishing authorization;
- fixture backlink evidence, malformed evidence rejection, authority prioritization, review-only outreach drafts, and deterministic dedupe;
- cross-domain monitoring priority creation, repeated-cycle dedupe, pause blocking, explicit resume, and approval-aware recommendations;
- idempotent execution-job creation, conflicting duplicate rejection, high-risk proposal approval requirement, final approval decision history, failed-job retry boundaries, and auditability;
- daily report persistence/dedupe, dashboard provenance, customer-visible approvals, route security headers, OpenAPI contracts, and customer asset availability.

## Defect found and fixed

The acceptance scenario exposed nondeterministic latest-record selection when multiple analyses or monitoring updates shared timestamps. Dashboard queries now use deterministic ID tie-breakers and select monitoring by `updated_at`, then `created_at`, then ID. This ensures a just-paused/resumed cycle is reflected instead of an arbitrary same-timestamp row.

The final exact-head acceptance review found and fixed two additional regressions. SEO and GEO recommendations that require approval now use the customer-visible `awaiting_approval` state instead of `recommended`. Monitoring completion and control audit events now carry their workspace identifier and precise UTC timestamps, so the tenant-scoped customer activity history can include the latest pause, kill, resume, and completion events deterministically.

## Validation

- Focused V1 acceptance: `1 passed`.
- Full repository suite: `983 passed, 7 skipped`; all seven skips require unavailable `GROWTH_OS_TEST_DATABASE_URL`.
- Full Ruff lint and format: passed across 139 files.
- Strict mypy: passed for 47 source files.
- Dependency audit: no known vulnerabilities; editable local package skipped as expected.
- Packaging: wheel built successfully.
- Alembic: complete offline upgrade SQL through head and `20260823_0014 -> 20260823_0013` rollback SQL rendered successfully.
- `git diff --check`: passed.
- Localhost HTTP: health, onboarding, website intelligence, GEO intelligence, social strategy, authority opportunities, orchestrator, dashboard, static assets, and relevant OpenAPI contracts passed over real TCP.
- A separate real-TCP workflow against an isolated file-backed SQLite runtime called the public HTTP APIs from tenant/workspace creation through website, GEO, social, backlink/authority, monitoring dedupe, pause/block/resume, execution-job idempotency, high-risk approval enforcement and decision history, failed-job retry, malformed GEO/backlink rejection, same-tenant cross-workspace report denial, cross-tenant denial, reporting, dashboard CSP/clickjacking headers, and OpenAPI contracts. It produced 6 website findings, 3 GEO opportunities, 1 authority opportunity, 12 cross-domain recommendations, and 50 report evidence references. No approved local proposal dispatched an external action. This strengthens public-interface and process-boundary evidence but remains a synthetic local runtime, not PostgreSQL, rendered-browser, live-provider, or production acceptance.
- The localhost API process was then stopped and restarted against the same isolated file-backed database. Business memory, the single report history entry, 50 dashboard provenance references, monitoring-cycle identity, and report identity remained durable; repeated monitoring and report requests were still deduplicated after restart. This validates local process-restart persistence through public APIs, not PostgreSQL or production recovery.
- The default production-configured API was also started without PostgreSQL available. Over real TCP, `/health` remained `200` while `/ready` truthfully returned `503` with `database: unavailable`. This validates the liveness/readiness dependency boundary and does not count as PostgreSQL runtime acceptance.
- The built wheel was installed with its declared runtime dependencies into a fresh supported-Python scratch environment and the same real-TCP workflow passed against the installed artifact. The installer rejected macOS Python 3.9 as below the declared `>=3.12` requirement; installation and the full public workflow succeeded under supported Python. The test-only `aiosqlite` adapter was installed separately because the production package correctly targets PostgreSQL. This validates wheel contents, dependency metadata, importability, and packaged public behavior, not PostgreSQL runtime acceptance.
- Browser bridge setup was attempted but the Firefox extension did not connect. Equivalent rendered-browser acceptance subsequently passed through local Playwright Firefox.
- Final closure verification after the exact-head fixes: focused orchestrator/reporting/V1 acceptance tests `7 passed`; full suite `983 passed, 7 skipped`; Ruff, format, strict mypy, dependency audit, upgrade/rollback SQL rendering, `git diff --check`, wheel build, and installed-wheel public HTTP smoke all passed. An independent read-only review reported no remaining actionable findings in the closure diff.
- PostgreSQL closure inspection found no configured `GROWTH_OS_TEST_DATABASE_URL`, PostgreSQL client/server binaries, running service, listener, container runtime, or project provisioning script. No unknown database was touched.
- Browser closure inspection found the native host configured but the Firefox bridge extension awaiting human installation/approval at `/Users/rudra/.jcode/browser/browser-agent-bridge.xpi`.
- PostgreSQL closure then passed against the isolated disposable database: the full suite reported `991 passed, 0 skipped`, with migration upgrade/rollback/re-upgrade, constraints, tenant isolation, restart persistence, dedupe, and public API integration exercised.
- Equivalent real-Firefox closure rendered all seven customer routes at four supported viewports. It produced `28` screenshots and `0` failures across route status and hardened headers, dashboard/orchestrator interaction, PostgreSQL-backed onboarding restoration, keyboard focus, semantic/accessibility basics, responsive overflow, console errors, and unhandled page errors.
- Packaging closure built a supported-Python wheel, verified required web assets, and passed all seven installed-wheel public routes with their security headers. Ruff, format, strict mypy, `git diff --check`, and dependency audit also passed.

## Security and tenant boundaries

- Cross-tenant and cross-workspace access remain non-disclosing (`404`).
- Every persistence query exercised by the V1 workflow is tenant/workspace scoped.
- High-risk work remains approval-required; the local approval record did not dispatch an external action.
- Social publishing, outreach, backlink creation, site modification, credentials, spending, account changes, and production deployment were not performed.
- Customer dashboard content uses DOM `textContent` and hardening headers; equivalent real-Firefox verification passed at all four tested viewports.

## Acceptance classification and score

- V1-005 authority vertical: **locally validated**.
- V1-006 orchestrator vertical: **locally validated**.
- V1-007 customer product vertical: **locally validated**.
- V1-008 local workflow: **locally validated**.
- Roadmap score: **0 / 15 = 0%**, unchanged under `docs/V1-SCORECARD.md` because required reviewed merge, live connector, controlled external-action, and continuous-runtime evidence remains absent. PostgreSQL runtime and rendered-browser evidence are now present.
- Product status: **ACCEPTANCE PENDING**. The local implementation is ready for the deferred acceptance environments, but V1 is not fully accepted.

## Deferred acceptance

The single detailed register is [`docs/DEFERRED-ACCEPTANCE.md`](../DEFERRED-ACCEPTANCE.md). It includes the missing dependency, exact remaining test, required account/environment, risk, and whether each item blocks local construction or final acceptance.

## Rollback

Revert the V1-008 test/evidence and deterministic reporting ordering change. No new migration or external state was introduced in V1-008. Earlier additive migrations retain their vertical-specific rollback and recovery notes; downgrades that drop meaningful report, monitoring, authority, or other evidence require explicit approval, verified backup, and tested recovery.
