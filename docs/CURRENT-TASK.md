# Current Task

## Task ID

V1-008 — V1 Hardening and End-to-End Acceptance

## Status: V1-008 locally validated; self-hosted deployment preparation in progress

V1-008 now provides a passing realistic local customer journey across onboarding/business memory, goal and policy, website/SEO, GEO/AEO, social, authority/backlinks, cross-domain orchestration, monitoring pause/resume, approval boundaries, reporting, and dashboard integration. Evidence is recorded in [`docs/evidence/v1-008-local.md`](evidence/v1-008-local.md).

Local construction is complete through V1-008. Isolated PostgreSQL runtime acceptance and equivalent real-Firefox rendered-browser acceptance have now passed. The roadmap score remains `0 / 15` under the existing scorecard rule because live connectors, controlled external-action exercises, and continuous staging runtime remain pending. The consolidated register is [`docs/DEFERRED-ACCEPTANCE.md`](DEFERRED-ACCEPTANCE.md).

## Preserved prior evidence

- V1-005 local authority evidence: [`docs/evidence/v1-005-local.md`](evidence/v1-005-local.md).
- V1-006 local orchestrator evidence: [`docs/evidence/v1-006-local.md`](evidence/v1-006-local.md).
- V1-007 local reporting evidence: [`docs/evidence/v1-007-local.md`](evidence/v1-007-local.md).
- V1-008 local end-to-end evidence: [`docs/evidence/v1-008-local.md`](evidence/v1-008-local.md).
- V1-004 local social evidence: [`docs/evidence/v1-004-local.md`](evidence/v1-004-local.md).
- V1-003 local GEO evidence: [`docs/evidence/v1-003-local.md`](evidence/v1-003-local.md).
- V1-002 local website/SEO evidence: [`docs/evidence/v1-002-local.md`](evidence/v1-002-local.md).

## Remaining acceptance target

Close the consolidated deferred gates only in explicitly authorized environments. Do not promote any capability beyond its linked evidence and do not perform external writes, spending, account changes, deployment, outreach, publishing, backlink creation, or site modification without the required approval.

## Deferred acceptance register

Live website/search/analytics/SERP/GEO/social/backlink connectors, controlled external writes, production scheduling, outreach, publishing, staging deployment evidence, and production deployment remain pending where authorization or environment is unavailable. PostgreSQL runtime, migration cleanliness, independent review, and equivalent real-Firefox rendered-browser acceptance are closed locally. These remaining gates do not block current local construction.

The approved Alembic metadata alignment is complete at revision `20260825_0015`. The two missing enum-integrity checks are validated, downgrade/re-upgrade is verified without data transformation, the full migration chain passes, and `alembic check` is clean.

Growth OS is intended for an operator-controlled self-hosted VPS. GitHub hosted CI is optional and currently externally blocked by account billing; it is not a V1 release blocker. Local acceptance, independent review, staging validation, backup/restore evidence, and the approved VPS release procedure are the release gates. Production deployment remains explicitly unauthorized until separately approved.

## Approval and execution gates

Credentials, secrets, production or sandbox account access, website modification, social publishing, outreach/email, real backlink creation, paid spending, third-party account changes, production deployment, destructive migrations, and material authentication, tenant-isolation, or security-boundary changes remain explicit human gates.

## V1-006 rollback

Pause monitoring, disable the orchestrator router/page, and revert its logic, models, migration, tests, and evidence. Migration `20260823_0013` is additive, but downgrade drops monitoring and recommendation history and is disposable-environment-only unless explicit approval, verified backup, and tested recovery cover meaningful data.
