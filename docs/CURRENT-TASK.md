# Current Task

## Task ID

V1-002 — Website and SEO intelligence engine

## Status: local supplied-evidence vertical validated — external acceptance approval required

The local V1-002 vertical now provides tenant-safe, durable, idempotent website and SEO intelligence
from bounded customer-supplied same-origin HTML observations. It produces source-backed prioritized
findings, explicitly reports unavailable connector data, and exposes a plain-language customer page
at `/website-intelligence`. Evidence is recorded in
[`docs/evidence/v1-002-local.md`](evidence/v1-002-local.md).

This validated slice performs no live crawl, connector OAuth, external account access, website write,
or scheduled work. Full V1-002 roadmap acceptance cannot proceed without explicit authorization for
real read-only website/Search Console/GA4/SERP ingestion and for one reversible write against a
controlled non-live site-adapter target.

## Next implementation target

After authorization, exercise approved read-only customer ingestion and a controlled non-live
site-adapter target through the existing policy, approval, audit, pause, idempotency, verification,
and rollback foundations. Do not treat the supplied-evidence vertical as proof of live connector or
external-write behavior.

## Approval and execution gates

Reversible low-risk work and roadmap-authorized medium-risk development may proceed autonomously
through all repository checks and a separate read-only review. Auto-merge applies only when every
condition in `AGENTS.md` and the active milestone is satisfied. It authorizes merge only, never
deployment or external/customer-facing action.

Explicit human approval remains required for authentication/authorization architecture,
tenant-isolation architecture, destructive migrations, secrets, production infrastructure or
deployment, material security tradeoffs, spending money, external writes, live website
modification, social publishing, outreach/email, real backlink creation, and third-party account
modification. V1-002 is currently stopped at this boundary before real connector credentials,
approved live read-only ingestion, or a controlled-target website write.

## Rollback

Revert the website-intelligence UI/API/analyzer consumers while retaining analysis evidence.
Migration `20260823_0009` is additive, but its downgrade drops all analysis history and is therefore
disposable-environment-only unless explicit approval, a verified backup, and a tested recovery plan
cover meaningful data. No external system has been modified by the local supplied-evidence slice.
