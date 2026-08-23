# Growth OS V1 Customer-Capability Roadmap

## Purpose and operating boundaries

This roadmap replaces the completed PRODUCT-015 micro-milestone sequence with eight substantial,
customer-visible vertical milestones. It is authorized by PLANNING-025
([GitHub issue #113](https://github.com/rajeshkamalwar/Growth-OS/issues/113)) and is measured by
the [V1 scorecard](../docs/V1-SCORECARD.md). Internal classes, helpers, migrations, and tests are
implementation details inside these milestones, not roadmap milestones.

The delivery path is:

`onboarding/memory -> website/SEO -> GEO/social/backlink -> cross-domain prioritization/monitoring -> reporting/dashboard -> acceptance`

Roadmap authorization permits repository work for reversible low-risk work and explicitly covered
medium-risk work through the task-branch, full-gate, fresh-review, draft-PR sequence in
[`AGENTS.md`](../AGENTS.md). It never authorizes production deployment or an external action.
Authentication/authorization architecture, tenant-isolation architecture, destructive migrations,
secrets, production infrastructure or deployment, material security tradeoffs, spending money,
external writes, live website modification, social publishing, outreach or email, real backlink
creation, and third-party account modification require explicit human approval at the point of use.

Development-tooling expansion is frozen after DEVOPS-006. Infrastructure work is allowed only for
a demonstrated product-delivery blocker and should remain below 10% of sprint effort.

## A. V1-001 — Business onboarding and persistent memory

**Customer outcome.** A customer can establish one tenant-safe workspace, connect a website record,
describe the business and primary goal, record competitors and autonomy preferences, and return to
find that context intact and understandable.

**Substantial in-scope capability.** Deliver a coherent onboarding journey over the existing durable
business-profile, goal, site, competitor, autonomy-policy, completeness, audit, and memory
foundations. Add only the minimum APIs/UI and additive persistence required to make the journey
usable; preserve supplied intent separately from measured evidence.

**Dependencies.** Existing multi-tenant workspace and PRODUCT-001 through PRODUCT-015 foundations.
No later V1 milestone is required.

**Acceptance criteria.** An end-to-end test for two tenants proves that a non-technical customer can
complete, revisit, and update onboarding; tenant/workspace ownership is enforced; required and
missing inputs are plain-language and accurate; durable memory returns the correct business context;
autonomy remains paused or approval-bound by default; and redacted audit evidence covers mutations.

**Verification evidence.** Automated API, persistence, authorization-boundary, audit-redaction, and
two-tenant isolation tests; a browser-level onboarding acceptance recording or screenshots; migration
upgrade/downgrade rendering and recovery notes; and the reviewed PR SHA linked from the scorecard.

**Risk classification and gates.** Low risk for reversible presentation and tests; medium risk for
explicitly scoped additive APIs/tables. Any authentication/authorization or tenant-isolation
architecture change, destructive migration, secret, or third-party account connection stops for
human approval.

**Non-goals.** Connector OAuth, monitoring, recommendations, external writes, readiness claims based
only on stored records, billing, and production deployment.

**Rollback.** Revert UI/API changes first while retaining additive customer data. Run a downgrade
only in disposable environments unless a human-approved backup and recovery plan covers meaningful
data.

## B. V1-002 — Website and SEO intelligence engine

**Customer outcome.** A customer receives source-backed website health, search performance, and
prioritized SEO opportunities without needing SEO tooling expertise.

**Substantial in-scope capability.** Build a bounded website observation pipeline using crawl and
on-page evidence plus read-only Search Console, GA4, and SERP inputs; normalize daily snapshots;
detect technical, metadata, internal-link, content-decay, and keyword/page opportunities; explain
recommendations with provenance and confidence; and execute permitted low-risk metadata or
internal-link updates through a policy-controlled, idempotent site-adapter boundary with audit,
verification, pause, and rollback controls.

**Dependencies.** V1-001 business/site context and persistent memory.

**Acceptance criteria.** A fixture-backed end-to-end run ingests a representative site and cached or
sandboxed source results, produces deterministic tenant-scoped snapshots and actionable SEO
findings, distinguishes unavailable/unknown data from zero, deduplicates repeat runs, and never
changes a live site without explicit human approval. A production-capable site adapter exercised
against a controlled non-live target must prove that an allowed low-risk update executes once, is
verified, is auditable and reversible, and that denied, paused, duplicate, or approval-required
actions do not execute. Completion credit also requires separately approved read-only acceptance
evidence that one customer can connect and ingest its website, Search Console, GA4, and basic SERP
sources. Fixtures remain required test coverage but are not sufficient completion evidence.

**Verification evidence.** Parser, connector-contract, snapshot, opportunity, provenance,
idempotency, policy/approval, execution, post-write verification, rollback, failure, and two-tenant
isolation tests; controlled-target adapter acceptance; representative report fixtures; browser/API
acceptance output; connector-permission inventory; redacted evidence from the approved read-only
integration acceptance; and reviewed PR SHAs.

**Risk classification and gates.** Low risk for offline analysis and read-only integrations; medium
risk for new connector endpoints, jobs, or additive tables expressly included here. OAuth/account
modification, secrets, production infrastructure, crawling production targets without permission,
and any live website write require explicit human approval.

**Non-goals.** Fabricated rankings or traffic, black-hat SEO, unbounded crawling, unrestricted or
approval-bypassing website changes, paid tools without approval, and production deployment.

**Rollback.** Disable scheduled ingestion, revert consumers/endpoints, and retain evidence snapshots.
Remove additive data only under an approved recovery plan; connector credentials are never created or
changed by roadmap authorization.

## C. V1-003 — GEO/AEO intelligence

**Customer outcome.** A customer can see how the brand and competitors appear in answer engines,
including the prompts, mentions, cited sources, uncertainty, and practical improvement opportunities.

**Substantial in-scope capability.** Manage bounded tracked prompts derived from approved business
context, ingest or run approved read-only observations, capture answer/mention/citation provenance,
compare competitors, trend snapshots, and produce evidence-backed GEO/AEO opportunities.

**Dependencies.** V1-001 context and V1-002 evidence/provenance and snapshot patterns.

**Acceptance criteria.** An end-to-end fixture or approved sandbox run tracks a bounded prompt set,
captures source and observation time, reports brand/competitor presence without treating absence as
proof, trends repeated observations, and generates no unsupported visibility claim or external write.

**Verification evidence.** Prompt-boundary, provider-adapter, citation, trend, uncertainty,
idempotency, failure, and tenant-isolation tests; fixture-based customer report; provenance audit;
and reviewed PR SHAs.

**Risk classification and gates.** Low risk for offline/fixture analysis and read-only approved
queries; medium risk for expressly scoped jobs or storage. Provider account changes, secrets,
spending, material security tradeoffs, external publishing, and production deployment require human
approval.

**Non-goals.** Claiming universal AI visibility, prompt spam, answer-engine manipulation, invented
citations, external content changes, or replacing SEO evidence.

**Rollback.** Stop observations, revert the GEO/AEO consumer and presentation layers, and retain
source records for audit; delete durable observations only with approved recovery handling.

## D. V1-004 — Social strategy and content engine

**Customer outcome.** A customer receives an evidence-informed social strategy, channel plan, and
reviewable content drafts tied to business goals, with clear publishing and approval status.

**Substantial in-scope capability.** Use business memory and observed performance to create bounded
strategies, calendars, briefs, and drafts; ingest read-only performance from at least one social
provider where approved; support internal review/approval state; and schedule or publish permitted
content through a policy-controlled, idempotent production-provider adapter with audit,
verification, pause, and failure/retry controls.

**Dependencies.** V1-001 memory and V1-002 evidence conventions. It may proceed in parallel with
V1-003 after those dependencies are met.

**Acceptance criteria.** An end-to-end test generates channel-appropriate drafts from traceable
customer inputs, prevents unsupported metric claims, preserves draft/review/approval state, and
ingests fixture performance idempotently. A production-capable provider adapter exercised against
an approved sandbox or test account must prove that allowed content is scheduled or published once,
the provider result and audit evidence are captured, and denied, paused, duplicate, or
approval-required actions do not execute. Completion credit also requires separately approved
read-only acceptance evidence that one customer can connect and ingest observed performance through
at least one production social integration; fixtures are not sufficient completion evidence. Every
live customer scheduling or publishing call requires separate explicit human authorization and
configured policy.

**Verification evidence.** Strategy, provenance, content-safety, workflow-state, provider-contract,
idempotency, policy/approval, schedule/publish, provider-result, retry, audit, and tenant-isolation
tests; approved sandbox/test-account adapter acceptance; representative customer review flow;
redacted evidence from the approved production social read-only acceptance; and reviewed PR SHAs.

**Risk classification and gates.** Low risk for internal drafts and fixture/read-only analysis;
medium risk for included additive APIs, jobs, or provider adapter. Social account modification,
secrets, spending, scheduling/publishing, other external writes, and production deployment are human
gates.

**Non-goals.** Unrestricted or approval-bypassing publishing, engagement bots,
deceptive/generated evidence, high-volume posting, paid promotion, or third-party account
administration.

**Rollback.** Disable generation/ingestion, revert workflow consumers and UI, preserve drafts and
audit history, and leave all provider accounts untouched.

## E. V1-005 — Backlink and competitive opportunity engine

**Customer outcome.** A customer can understand backlink movement and prioritized competitive
authority opportunities and can review safe outreach drafts without outreach being sent.

**Substantial in-scope capability.** Ingest bounded read-only backlink/competitor evidence, normalize
and deduplicate referring-domain changes, discover and score explainable prospects, and generate
customer-reviewable outreach briefs/drafts with provenance and risk labels.

**Dependencies.** V1-001 competitors and memory plus V1-002 evidence/provenance patterns. It may
proceed in parallel with V1-003 and V1-004 after those dependencies are met.

**Acceptance criteria.** An end-to-end fixture or approved read-only run detects gained/lost links,
separates observed facts from inferred opportunity, ranks bounded prospects with reasons, generates
drafts without sending them, deduplicates repeat data, and isolates tenants.

**Verification evidence.** Provider-contract, normalization, deduplication, scoring, provenance,
draft-safety, no-send, failure, audit, and tenant-isolation tests; representative opportunity review;
and reviewed PR SHAs.

**Risk classification and gates.** Low risk for fixture/offline analysis and drafts; medium risk for
expressly scoped read-only integrations, jobs, or tables. Spending, provider-account changes,
outreach/email, real backlink creation, external writes, and production deployment require explicit
human approval.

**Non-goals.** Buying links, mass prospecting, spam, automatic outreach, black-hat schemes, claiming
causality from correlation, or modifying third-party sites.

**Rollback.** Stop ingestion/generation, revert consumers and UI, retain evidence/audit records, and
make no external-contact or backlink recovery because none is authorized.

## F. V1-006 — Growth orchestrator and continuous monitoring

**Customer outcome.** A customer sees one continuously refreshed, goal-aware queue of the most
important growth work across SEO, GEO/AEO, social, and authority instead of disconnected tool output.

**Substantial in-scope capability.** Orchestrate domain observations into a tenant-scoped continuous
loop; prioritize with evidence, impact, confidence, freshness, cost, and policy; schedule idempotent
monitoring; expose connector/job health; maintain approvals, action ledger, pause/kill behavior,
budgets, retries, and no-action decisions.

**Dependencies.** V1-001 and V1-002, plus accepted outputs from V1-003, V1-004, and V1-005.

**Acceptance criteria.** An end-to-end multi-domain scenario deterministically prioritizes justified
work, records why work or no-action was chosen, runs repeat monitoring without duplicate effects,
recovers safely from partial failure, honors pause/cost/approval policy, and cannot cross tenant or
external-action boundaries.

**Verification evidence.** Cross-domain ranking, scheduler, retry, idempotency, concurrency,
pause/kill, cost-limit, approval, ledger, failure-recovery, no-action, and two-tenant acceptance tests;
operational health evidence; and reviewed PR SHAs.

**Risk classification and gates.** Medium risk for authorized internal orchestration, monitoring
jobs, and additive state. Authentication/authorization or tenant-isolation architecture, durable
external execution, destructive migrations, secrets, production infrastructure, spending, material
security tradeoffs, and every external action require human approval.

**Non-goals.** Unrestricted agents, guaranteed action every cycle, autonomous production changes,
deployment, bypassed approvals, or new development tooling absent a demonstrated delivery blocker.

**Rollback.** Pause the orchestrator and schedules, revert dispatch consumers, preserve ledger and
evidence for audit, and recover additive state non-destructively. Any external-action adapter remains
disabled unless separately approved.

## G. V1-007 — Evidence-backed reporting and customer dashboard

**Customer outcome.** A non-technical customer can understand current growth health, what the system
observed and did, approvals needed, results, and next actions from one truthful dashboard and daily
report.

**Substantial in-scope capability.** Deliver tenant-safe dashboard views and a daily report over
canonical evidence, snapshots, recommendations, action ledger, approvals, connector health, and
orchestrator priorities. Clearly label source, time, status, uncertainty, supplied intent, observed
fact, inference, and unavailable data.

**Dependencies.** V1-001 through V1-006, especially canonical evidence and prioritized work.

**Acceptance criteria.** An end-to-end customer scenario renders current multi-domain status,
changes, actions/no-actions, provenance, approvals, and next work; every metric traces to stored
evidence; stale/missing/error states are explicit; tenant leakage is absent; and the daily report is
repeatable without duplicate delivery or fabricated claims.

**Verification evidence.** Query/API, provenance, metric calculation, timezone, stale/missing/error,
idempotency, accessibility, responsive browser, audit, and two-tenant tests; visual acceptance
artifacts; report fixtures; and reviewed PR SHAs.

**Risk classification and gates.** Low risk for reversible read-only UI/report rendering; medium risk
for expressly scoped APIs, jobs, or tables. Email/report delivery, customer publication, secrets,
production infrastructure/deployment, and any external write require human approval.

**Non-goals.** Vanity metrics without provenance, fabricated attribution, guaranteed business
outcomes, autonomous email delivery, production deployment, billing, or full white-labeling.

**Rollback.** Revert dashboard/report consumers and disable generation/delivery jobs while preserving
canonical evidence and audit history; no customer delivery occurs without separate approval.

## H. V1-008 — V1 hardening and end-to-end acceptance

**Customer outcome.** One representative customer can safely complete the full V1 journey and trust
that failures, boundaries, evidence, and recovery behave as promised.

**Substantial in-scope capability.** Close only demonstrated gaps in the preceding verticals; run the
15-outcome acceptance suite across onboarding, memory, intelligence domains, orchestration,
monitoring, reporting, dashboard, safety, and recovery; harden accessibility, performance,
observability, security, failure handling, and operator/customer documentation.

**Dependencies.** V1-001 through V1-007 accepted individually.

**Acceptance criteria.** All 15 scorecard outcomes pass end to end with linked evidence; full local
and CI gates pass; recovery and pause behavior are exercised; tenant, auth, approval, cost, audit,
and evidence boundaries hold; and no blocking independent review finding remains. Any read-only
integration acceptance required for completion credit must be separately approved and executed;
approval-gated publishing, outreach, live-site modification, or other external-write acceptance
steps remain unexecuted unless separately authorized.

**Verification evidence.** Versioned acceptance matrix and artifacts, full test/lint/format/type/
security/dependency/migration gates, performance and accessibility results, failure/recovery drill,
fresh product/architecture/security review, known-limitations record, rollback rehearsal, and final
merge SHAs in the scorecard.

**Risk classification and gates.** Low/medium reversible hardening follows repository gates. Any
production deployment, production infrastructure, live website modification, social publishing,
outreach/email, backlink creation, spending, secrets, account changes, destructive migration,
material security tradeoff, or auth/tenant architecture change requires explicit human approval.

**Non-goals.** Expanding V1, hiding failed outcomes, weakening gates, adding speculative tooling,
deploying production, or treating approval-gated external tests as pre-approved.

**Rollback.** Revert individual hardening changes or the milestone PR, preserve evidence and durable
customer data, pause all jobs, and follow each component's tested recovery notes. The planning
roadmap itself can be reversed by reverting its documentation merge.
