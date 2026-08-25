from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date

OPPORTUNITY_TYPES = (
    "referring_domain",
    "directory",
    "resource",
    "mention",
    "broken_link",
    "replacement",
    "content_to_link",
    "backlink_gap",
)


@dataclass(frozen=True, slots=True)
class BacklinkEvidence:
    source_type: str
    source_id: str
    observed_on: date
    observed: bool
    payload: dict[str, object]


@dataclass(frozen=True, slots=True)
class AuthorityContext:
    company_name: str
    website_url: str
    objective: str
    competitors: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AuthorityResult:
    input_hash: str
    summary: dict[str, object]
    opportunities: tuple[dict[str, object], ...]
    outreach_drafts: tuple[dict[str, object], ...]


def _norm(v: object) -> str:
    return " ".join(str(v or "").strip().split())


def _as_int(v: object, default: int = 0) -> int:
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, int):
        return v
    if isinstance(v, (str, float)):
        try:
            return int(v)
        except ValueError:
            return default
    return default


def _priority(kind: str, payload: dict[str, object], observed: bool) -> tuple[int, str]:
    authority = _as_int(payload.get("authority_score") or payload.get("domain_rating"))
    relevance = _as_int(payload.get("relevance_score"), 50)
    score = min(
        100,
        max(
            1,
            authority // 2
            + relevance // 2
            + (15 if payload.get("movement") == "lost" else 0)
            + (12 if kind == "backlink_gap" else 0)
            + (8 if observed else 0),
        ),
    )
    return score, "high" if score >= 75 else "medium" if score >= 45 else "low"


def generate_authority_opportunities(
    *, context: AuthorityContext, evidence: tuple[BacklinkEvidence, ...]
) -> AuthorityResult:
    company = _norm(context.company_name)
    if not company or not _norm(context.objective):
        raise ValueError("persisted company name and primary growth goal are required")
    normalized = sorted(
        (
            {
                "source_type": e.source_type,
                "source_id": e.source_id,
                "observed_on": e.observed_on.isoformat(),
                "observed": e.observed,
                "payload": e.payload,
            }
            for e in evidence
        ),
        key=lambda x: (str(x["source_type"]), str(x["source_id"]), str(x["observed_on"])),
    )
    input_hash = hashlib.sha256(
        json.dumps(
            {
                "context": {
                    "company_name": company,
                    "website_url": context.website_url,
                    "objective": context.objective,
                    "competitors": context.competitors,
                },
                "evidence": normalized,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    by_domain: dict[str, list[BacklinkEvidence]] = {}
    for item in evidence:
        domain = _norm(
            item.payload.get("referring_domain")
            or item.payload.get("domain")
            or item.payload.get("source_domain")
        ).lower()
        if domain:
            by_domain.setdefault(domain, []).append(item)
    opportunities: list[dict[str, object]] = []
    for domain, rows in sorted(by_domain.items()):
        latest = sorted(rows, key=lambda r: r.observed_on)[-1]
        payload = latest.payload
        kind = _norm(payload.get("opportunity_type") or payload.get("kind") or "referring_domain")
        if kind not in OPPORTUNITY_TYPES:
            kind = "referring_domain"
        score, priority = _priority(kind, payload, latest.observed)
        movement = _norm(payload.get("movement") or "observed")
        competitor = _norm(payload.get("competitor") or payload.get("competitor_name"))
        opportunities.append(
            {
                "type": kind,
                "referring_domain": domain,
                "target_url": _norm(payload.get("target_url") or context.website_url),
                "competitor": competitor or None,
                "movement": movement,
                "observed": latest.observed,
                "confidence": "high"
                if latest.observed and score >= 75
                else "medium"
                if latest.observed or score >= 45
                else "low",
                "priority": priority,
                "priority_score": score,
                "explanation": (
                    "Prioritized from supplied "
                    f"{'observed' if latest.observed else 'inferred'} evidence for {domain}: "
                    f"{kind.replace('_', ' ')} with {movement} movement and "
                    f"{'competitor gap' if competitor else 'owned authority signal'}."
                ),
                "provenance": {
                    "source_type": latest.source_type,
                    "source_id": latest.source_id,
                    "observed_on": latest.observed_on.isoformat(),
                },
                "recommendation": (
                    f"Review {domain} for a safe, relevant authority opportunity. Prepare a "
                    "personalized brief, but do not send outreach without approval."
                ),
            }
        )
    opportunities.sort(
        key=lambda item: (-_as_int(item["priority_score"]), str(item["referring_domain"]))
    )
    drafts = tuple(
        {
            "referring_domain": item["referring_domain"],
            "brief": (
                f"Reviewable outreach brief for {item['referring_domain']} based only on "
                "supplied evidence."
            ),
            "draft": (
                f"Hello, we noticed a relevant resource opportunity involving {company}. "
                "Would you consider reviewing a useful replacement or addition for your audience?"
            ),
            "send_status": "never_sent_review_only",
            "risk_label": "approval_required_external_outreach",
            "risk_reason": (
                "This is a review-only draft. Sending outreach or creating a backlink is an "
                "external action that requires explicit human approval."
            ),
            "evidence": item["provenance"],
        }
        for item in opportunities[:5]
    )
    movement_keys = {
        (
            _norm(
                item.payload.get("referring_domain")
                or item.payload.get("domain")
                or item.payload.get("source_domain")
            ).lower(),
            _norm(item.payload.get("movement")).lower(),
            item.observed_on,
        )
        for item in evidence
        if _norm(item.payload.get("movement")).lower() in {"gained", "lost"}
    }
    summary = {
        "owned_referring_domains": len(
            [
                d
                for d, rows in by_domain.items()
                if not any(
                    _norm(r.payload.get("competitor") or r.payload.get("competitor_name"))
                    for r in rows
                )
            ]
        ),
        "competitor_gap_domains": len([item for item in opportunities if item["competitor"]]),
        "gained_links": sum(movement == "gained" for _, movement, _ in movement_keys),
        "lost_links": sum(movement == "lost" for _, movement, _ in movement_keys),
        "observed_vs_inferred": {
            "observed": len([e for e in evidence if e.observed]),
            "inferred": len([e for e in evidence if not e.observed]),
        },
        "external_side_effects": "none_no_live_crawling_no_outreach_sent",
    }
    return AuthorityResult(
        input_hash=input_hash,
        summary=summary,
        opportunities=tuple(opportunities),
        outreach_drafts=drafts,
    )
