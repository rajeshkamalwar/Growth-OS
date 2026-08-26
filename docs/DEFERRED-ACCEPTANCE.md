# V1 Deferred Acceptance Register

Date: 2026-08-23

This is the single consolidated register for acceptance that cannot be completed safely in the current local environment. These gates do not block local V1 construction. They do block final acceptance where the scorecard requires real providers, controlled external writes, continuous runtime, or deployment evidence. PostgreSQL, migration-cleanliness, independent-review, and rendered-browser gates are recorded as locally closed below. GitHub hosted CI is optional source-control automation and is not a self-hosted V1 release gate.

| Capability | Missing dependency | Exact test still required | Required credential/account/environment | Risk | Blocks local implementation | Blocks final V1 acceptance |
|---|---|---|---|---|---|---|
| Search Console status and evidence | Authorized live read-only connector | Connect a controlled property, ingest query/page/index evidence, verify freshness/provenance/failure states and tenant isolation | Read-only Search Console test property and OAuth credentials | Medium | No | Yes, outcomes 3-5 |
| GA4 status and evidence | Authorized live read-only connector | Ingest a controlled property's observed acquisition/conversion data and verify unknown-vs-zero, freshness, provenance, and failure handling | Read-only GA4 test property and OAuth credentials | Medium | No | Yes, outcome 3 and improvement claims |
| SERP intelligence | Authorized provider | Run controlled keywords through the production-capable adapter and verify rankings, rate/failure handling, cache provenance, and no fabricated results | SERP sandbox/test credentials, with spending approval if billable | Medium or high if paid | No | Yes, outcomes 3-5 |
| Live GEO/search/AI observations | Authorized provider | Execute representative prompts through the production connector and verify mentions, citations, trends, errors, provenance, and tenant isolation | Approved search/AI test credentials and account | Medium or high if paid | No | Yes, outcome 7 |
| Production social read-only ingestion | Authorized provider account | Ingest observed posts/performance through the production adapter and verify provenance, pagination, retries, dedupe, and partial failure | Read-only sandbox/test social account credentials | Medium | No | Yes, outcome 9 |
| Social scheduling/publishing | Explicit external-write approval | Schedule or publish one reversible sandbox/test post through policy, approval, audit, pause, idempotency, provider result, and rollback controls | Approved sandbox/test social account and explicit publishing approval | High | No | Yes, outcome 9 |
| Controlled website write | Explicit external-write approval and adapter target | Apply one reversible low-risk SEO update to a controlled non-live target and verify policy, approval, audit, idempotency, verification, pause, and rollback | Controlled non-live site, adapter credentials, explicit write approval | High | No | Yes, outcome 6 |
| Live backlink/competitive sources | Authorized read-only provider | Ingest real backlink/referring-domain/competitor evidence and verify movement, gaps, metrics, provenance, freshness, failure handling, and dedupe | Read-only backlink provider test credentials, with spending approval if billable | Medium or high if paid | No | Yes, outcome 10 |
| Outreach or backlink creation | Explicit external-action approval | If required by a later acceptance scope, execute a controlled reversible sandbox outreach/link workflow with approval, audit, provider result, and stop controls | Approved sandbox account and explicit outreach/link-creation approval | High | No | No for review-only outcome 11; any real-action claim remains pending |
| Production scheduling and continuous runtime | Authorized worker/scheduler environment | Run multiple scheduled cycles across an observation window, prove recovery after restart, retries, pause/kill/resume, connector health, duplicate prevention, and daily report cadence | Non-production staging runtime with scheduler/worker and provider test accounts | Medium | No | Yes, outcomes 13 and 15 |
| Production deployment | Explicit deployment approval | Run deployment, smoke, rollback, observability, and recovery checks in the authorized environment | Approved production or staging infrastructure and deployment authorization | High | No | Yes for production-readiness claims, not for local V1 readiness |

## Locally closed environment gates

- **PostgreSQL runtime: closed locally.** Against the isolated disposable `growth_os_v1_acceptance` database, the complete migration/constraint/tenant-boundary and V1 suite passed with `991 passed, 0 skipped`; rollback/re-upgrade, restart persistence, dedupe, and public-interface integration behavior passed.
- **Rendered browser: closed locally.** The Jcode Firefox bridge extension remained unavailable, so the approved equivalent local Playwright Firefox path was used. Seven customer routes rendered across 320, 768, 1024, and 1440 pixel viewports: `28` pages, `28` screenshots, and `0` failures. Route interaction, PostgreSQL-backed onboarding restoration, dashboard refresh, orchestrator monitoring creation, keyboard focus, basic accessibility, responsive overflow, security headers, and console/page errors were checked. The installed-wheel public routes also passed `7 / 7`.
- **Migration cleanliness: closed locally.** Approved revision `20260825_0015` adds only the two missing enum-integrity constraints. Disposable-database preflight, upgrade, downgrade, re-upgrade, fresh full-chain migration, data-preservation checks, and `alembic check` passed.
- **Independent review: closed locally.** A fresh read-only reviewer found no blocking issue in the exact schema-alignment checkpoint.
- GitHub hosted CI is optional and externally blocked by account billing. It is not a V1 release blocker for the operator-controlled self-hosted workflow.

## Local environment closure instructions

- PostgreSQL reruns must continue to use an isolated disposable database and an uncommitted `GROWTH_OS_TEST_DATABASE_URL`; never point acceptance at an unknown or production database.
- The native Jcode Firefox bridge may still be repaired separately, but it is no longer an acceptance blocker because equivalent real-Firefox acceptance passed.

## Prohibited inference

No deferred item may be represented as externally validated or fully accepted until its exact test passes with linked evidence. No credentials, spending, publishing, outreach, backlink creation, website modification, third-party account change, deployment, or destructive operation was performed during local V1 completion.
