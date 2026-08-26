# Growth OS V1 Customer-Outcome Scorecard

## Completion

**Overall V1 completion: `0 / 15 = 0%`.** The denominator is the sprint directive's 15
definition-of-done customer outcomes. An outcome earns credit only after its end-to-end acceptance
check passes with linked evidence. Reusable foundations and partial verticals earn no fractional or
completion credit.

- **Current milestone:** V1-008 — complete local customer workflow validated; gated external
  acceptance remains
- **Next milestone:** close the consolidated deferred acceptance register in authorized environments
- **Last evidence date:** 2026-08-23
- **DEVOPS-006 merge:** `8b18052fead4ed2d0a49ec1899d44531e61bdef7`
  ([PR #111](https://github.com/rajeshkamalwar/Growth-OS/pull/111))
- **PRODUCT-015 merge:** `5e58f35f2196c19974feb98cd9ac2a484d5b7048`
  ([PR #112](https://github.com/rajeshkamalwar/Growth-OS/pull/112))

## Definition-of-done outcomes

| # | Customer outcome | Roadmap owner | Status | Completion evidence |
|---:|---|---|---|---|
| 1 | Complete a plain-language business, website, goal, competitor, and autonomy onboarding journey. | V1-001 | Acceptance passed — merge pending | [Browser/PostgreSQL evidence](evidence/v1-001/verification.md); [PR #116](https://github.com/rajeshkamalwar/Growth-OS/pull/116) awaiting reviewed merge SHA |
| 2 | Return to durable, correct, tenant-safe business memory that later capabilities can use. | V1-001 | Acceptance passed — merge pending | [Two-tenant durable-memory evidence](evidence/v1-001/verification.md); [PR #116](https://github.com/rajeshkamalwar/Growth-OS/pull/116) awaiting reviewed merge SHA |
| 3 | See trustworthy website, Search Console, GA4, SERP, and connector/snapshot status. | V1-002 | Remaining | End-to-end check not yet passed |
| 4 | Receive source-backed technical and on-page SEO health findings. | V1-002 | Remaining | End-to-end check not yet passed |
| 5 | Receive prioritized metadata, internal-link, content-decay, and keyword/page opportunities. | V1-002 | Remaining | End-to-end check not yet passed |
| 6 | Execute permitted low-risk SEO updates through policy, approval, audit, verification, pause, idempotency, and rollback controls. | V1-002 | Remaining | End-to-end check not yet passed |
| 7 | Track GEO/AEO prompts, brand/competitor mentions, citations, trends, and opportunities. | V1-003 | Remaining | End-to-end check not yet passed |
| 8 | Receive an evidence-informed social strategy, channel plan, calendar, and content drafts. | V1-004 | Remaining | End-to-end check not yet passed |
| 9 | Schedule or publish permitted social content through policy, approval, audit, pause, idempotency, and provider-result controls, and ingest observed performance. | V1-004 | Remaining | End-to-end check not yet passed |
| 10 | Monitor backlink movement and receive prioritized competitive authority opportunities. | V1-005 | Remaining | End-to-end check not yet passed |
| 11 | Review provenance-backed outreach briefs/drafts without automatic sending or link creation. | V1-005 | Remaining | End-to-end check not yet passed |
| 12 | Receive one evidence-, goal-, risk-, cost-, and policy-aware priority queue across growth domains. | V1-006 | Remaining | End-to-end check not yet passed |
| 13 | Rely on continuous idempotent monitoring with health, pause/kill, approval, audit, and recovery controls. | V1-006 | Remaining | End-to-end check not yet passed |
| 14 | Understand truthful multi-domain status, actions, approvals, provenance, and next work in a customer dashboard. | V1-007 | Remaining | End-to-end check not yet passed |
| 15 | Receive a repeatable daily evidence-backed report and pass the complete safe V1 customer journey. | V1-007 / V1-008 | Remaining | End-to-end check not yet passed |

## Fully completed customer capabilities

V1-001 outcomes 1 and 2 have passed their end-to-end checks, but they do not receive completion
credit until the exact accepted head has a zero-finding independent review and merges. This keeps
the numerator at zero until the scorecard can link the required reviewed merge SHA.

## Partial and reusable foundations

These foundations reduce implementation work but contribute **zero completion credit**:

- Tenant/workspace, site, pagination, error, health/readiness, and audit foundations.
- Durable business profile, primary growth goal, autonomy preference, reversible competitor catalog,
  onboarding-completeness records, aggregate business memory, and the accepted onboarding journey
  pending reviewed merge.
- Offline on-page evidence extraction and bounded robots acquisition/caching policy substrates,
  including the completed PRODUCT-015 selector.
- Tenant-safe durable supplied-HTML website analyses, deterministic prioritized SEO findings,
  unknown-versus-zero connector states, deduplication, redacted audit, and customer presentation.
  This remains partial and earns no completion credit until the roadmap's approved real connector
  and controlled-target adapter acceptance passes. See
  [local V1-002 evidence](evidence/v1-002-local.md).
- Tenant-safe local social strategies, evidence-informed channel plans and calendars, reviewable
  content drafts, constrained internal review state, dated fixture-performance ingestion,
  deduplication, provenance, audit records, and customer presentation. This remains partial and
  earns no completion credit until approved production read-only ingestion and approved
  sandbox/test-account provider execution pass. See
  [local V1-004 evidence](evidence/v1-004-local.md).
- Tenant-safe local GEO/AEO observations and opportunity reasoning using supplied/cached evidence,
  with explicit live-provider-unavailable states. See [local V1-003 evidence](evidence/v1-003-local.md).
- Tenant-safe local authority/backlink evidence, competitive opportunities, provenance, confidence,
  history, dedupe, and review-only outreach drafts. See [local V1-005 evidence](evidence/v1-005-local.md).
- Deterministic cross-domain orchestration, monitoring history, dedupe, pause/kill/resume, approvals,
  and auditability over stored local evidence. See [local V1-006 evidence](evidence/v1-006-local.md).
- Plain-language customer dashboard and durable evidence-backed report history across the V1 domains.
  See [local V1-007 evidence](evidence/v1-007-local.md).
- A passing representative local V1 workflow covering positive and failure paths across onboarding,
  intelligence domains, prioritization, controls, reporting, and customer routes. This remains
  uncredited because external/runtime acceptance requirements are pending. See
  [local V1-008 evidence](evidence/v1-008-local.md) and the
  [deferred acceptance register](DEFERRED-ACCEPTANCE.md).
- Deterministic development handoff, gate, review, recovery, and bounded auto-merge infrastructure
  through DEVOPS-006.
- Existing unit/integration, tenant-boundary, migration, lint, formatting, typing, and dependency
  security verification foundations.

Foundations alone do not prove a live intelligence domain, continuous orchestrator, customer
dashboard, daily report, or full V1 acceptance. V1-001's separate browser/PostgreSQL acceptance is
recorded above but remains uncredited until merge.

## Remaining customer capabilities

Thirteen outcomes remain unaccepted. Two have passed acceptance but remain uncredited pending the
reviewed V1-001 merge. Delivery order and detailed boundaries are defined in the
[V1 customer-capability roadmap](../plans/V1-CAPABILITY-ROADMAP.md).

## Blockers

V1-002 completion is blocked at its explicit external-action boundary. Local supplied-evidence
analysis is validated, but roadmap acceptance requires approved real read-only website/Search
Console/GA4/SERP ingestion and one reversible write against a controlled non-live site-adapter target.

V1-004 has also reached its local external-action boundary. Local strategy, draft-review, and
fixture-performance behavior is validated, but completion requires approved production social
read-only ingestion and an approved sandbox/test-account scheduling or publishing exercise through
the provider and control-plane path.

## High-risk gates awaiting approval

Approval is required before providing connector credentials or accessing real customer data sources,
and before exercising any site adapter that writes to an external target, including a controlled
non-live target. No such access or write has occurred.

Future milestones identify gates, but they are not pre-approved: authentication/authorization or
tenant-isolation architecture, destructive migrations, secrets, production infrastructure or
deployment, material security tradeoffs, spending, external writes, live website modification,
social publishing, outreach/email, real backlink creation, and third-party account modification all
require explicit human approval when encountered. Roadmap or merge authorization never grants
production deployment or external-action permission.

## Update rule

Update this scorecard only from acceptance evidence. For each credited outcome, link the passing
end-to-end check and reviewed merge SHA, advance the numerator by one, recalculate
`completed / 15 * 100`, update the evidence date, and preserve partial foundations separately.
Fixture or sandbox coverage alone cannot credit outcomes that require core or production connector
operation; link separately approved, redacted read-only integration acceptance evidence for those
outcomes. Outcomes 6 and 9 additionally require controlled-target evidence from a production-capable
adapter proving the permitted external-action path and its policy controls; fixtures alone are not
sufficient. This evidence requirement does not authorize account changes, live customer website
modification or social scheduling/publishing, secrets, other external writes, or production
deployment; each live external action requires separate explicit human approval.
