# V1-002 local website and SEO intelligence evidence

Date: 2026-08-23

## Customer capability delivered locally

Growth OS now exposes `/website-intelligence`, a plain-language customer flow that resumes the
onboarded tenant/workspace, loads its connected website record, accepts one bounded customer-supplied
HTML observation, and returns a durable prioritized website-health analysis without crawling or
changing a website.

The tenant-safe public API accepts up to 25 same-origin page observations. It extracts existing
on-page evidence, records observed HTTP failures, metadata, headings, canonical/indexability,
language, and internal-link coverage signals, and produces evidence-backed findings with severity,
confidence, explanation, recommendation, and source URL. Internal targets omitted from the bounded
observation are reported as unknown rather than broken. Search Console, GA4, and SERP sources are
reported as unavailable rather than zero.

Identical input is content-hash deduplicated and returns the durable existing analysis. Analysis
creation writes one value-redacted audit event. Reads and repeated identical submissions do not add
a second analysis or completion audit. Tenant/workspace/site ownership is checked on every route,
and cross-tenant access is indistinguishable from missing data.

## Safety boundaries

This local vertical uses supplied HTML only. It performs no DNS, HTTP, robots retrieval, crawl,
connector OAuth, account modification, external write, website update, publishing, outreach,
deployment, or scheduled work. Existing acquisition and robots foundations remain unchanged.

The following roadmap completion evidence still requires explicit human authorization because it
crosses stated gates:

- read-only ingestion from a real customer website, Search Console, GA4, and basic SERP source,
  including any required credentials or provider setup;
- a production-capable site adapter exercised against a controlled non-live target, because it
  performs an external website write even when reversible and low risk.

## Automated evidence

- Deterministic analyzer tests cover priority order, connector uncertainty, HTTP failures,
  same-origin enforcement, page bounds, unknown internal-link status, and stable repeat output.
- API tests cover the customer flow, durable persistence, content-hash deduplication, redacted audit,
  wrong-site rejection, two-tenant header/path boundaries, missing resources, and stable errors.
- Web tests cover local assets, semantic status/error regions, safe text rendering, customer language,
  and explicit no-write/connector-unavailable messaging.
- Migration `20260823_0009` adds only tenant-scoped analysis and finding tables. Offline upgrade and
  full `head:base` downgrade SQL render successfully.
- Full repository validation passed: 961 tests passed and 7 PostgreSQL-only tests were skipped because
  no test database URL was configured. Ruff lint and formatting, strict mypy, dependency audit, and
  `git diff --check` passed.

## Rollback

Revert the API, UI, analyzer, and application wiring while retaining analysis evidence. The migration
downgrade drops analysis history, so use it only in disposable environments unless explicit approval,
a verified backup, and tested recovery plan cover meaningful data.
