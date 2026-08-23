# V1 Deferred Acceptance Register

Date: 2026-08-23

This is the single consolidated register for acceptance that cannot be completed safely in the current local environment. These gates do not block local V1 construction. They do block final acceptance where the scorecard requires real providers, PostgreSQL, rendered-browser behavior, or controlled external writes.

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
| PostgreSQL runtime | PostgreSQL test environment | Run the complete migration chain, constraint/tenant-boundary suite, rollback rehearsal, persistence restart, and V1 acceptance scenario against PostgreSQL | `GROWTH_OS_TEST_DATABASE_URL` for an isolated disposable database | Medium | No | Yes |
| Rendered-browser customer acceptance | Connected browser bridge | Complete the full customer journey in a real browser at supported viewports, verify interaction, accessibility basics, responsive layout, CSP/no console errors, and evidence drill-down | Firefox bridge extension installed and connected, or equivalent supported browser environment | Low | No | Yes |
| Production scheduling and continuous runtime | Authorized worker/scheduler environment | Run multiple scheduled cycles across an observation window, prove recovery after restart, retries, pause/kill/resume, connector health, duplicate prevention, and daily report cadence | Non-production staging runtime with scheduler/worker and provider test accounts | Medium | No | Yes, outcomes 13 and 15 |
| Production deployment | Explicit deployment approval | Run deployment, smoke, rollback, observability, and recovery checks in the authorized environment | Approved production or staging infrastructure and deployment authorization | High | No | Yes for production-readiness claims, not for local V1 readiness |

## Rendered-browser setup attempted

The installed browser bridge was checked and repair was attempted. The Firefox extension was not connected. The remaining human action is to install/approve `/Users/rudra/.jcode/browser/browser-agent-bridge.xpi` in Firefox, then rerun browser acceptance. Static assets, HTTP routes, API integration, and security headers were validated locally, but this is not rendered-browser acceptance.

## Local environment closure instructions

- PostgreSQL: provide an isolated disposable PostgreSQL database and export its uncommitted URL as `GROWTH_OS_TEST_DATABASE_URL` using the `postgresql+asyncpg://` driver. On a clean Homebrew setup, the minimum path is `brew install postgresql@16`, `brew services start postgresql@16`, add its `bin` directory to `PATH`, create `growth_os_v1_acceptance`, and export the test URL. Do not point this variable at an unknown or production database.
- Firefox: click **Add** on the open extension prompt, or open `about:addons`, choose **Install Add-on From File…**, select `/Users/rudra/.jcode/browser/browser-agent-bridge.xpi`, and approve installation. Then rerun the browser bridge status check and rendered journey.

## Prohibited inference

No deferred item may be represented as externally validated or fully accepted until its exact test passes with linked evidence. No credentials, spending, publishing, outreach, backlink creation, website modification, third-party account change, deployment, or destructive operation was performed during local V1 completion.
