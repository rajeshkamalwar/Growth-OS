from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from growth_os.db.models import AutonomyLevel, RiskLevel

CONFIDENCE = {"low": 35, "medium": 65, "high": 90}
RISK = {RiskLevel.READ_ONLY: 0, RiskLevel.LOW: 12, RiskLevel.MEDIUM: 30, RiskLevel.HIGH: 60}


@dataclass(frozen=True, slots=True)
class RecommendationDraft:
    domain: str
    fingerprint: str
    title: str
    recommendation: str
    status: str
    priority_score: int
    confidence: str
    risk_level: RiskLevel
    requires_approval: bool
    impact: int
    freshness: int
    cost: int
    policy_factor: int
    evidence: dict[str, Any]


def stable_hash(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


def _score(
    *, impact: int, freshness: int, cost: int, risk: RiskLevel, confidence: str, policy: int
) -> int:
    raw = (
        impact * 4 + freshness * 2 + CONFIDENCE.get(confidence, 50) + policy - cost * 2 - RISK[risk]
    )
    return max(0, min(100, raw // 2))


def approval_required(level: AutonomyLevel | None, risk: RiskLevel) -> bool:
    if risk in {RiskLevel.MEDIUM, RiskLevel.HIGH}:
        return True
    return level in {
        None,
        AutonomyLevel.OBSERVE_ONLY,
        AutonomyLevel.RECOMMEND_ONLY,
        AutonomyLevel.APPROVAL_REQUIRED,
    }


def build_growth_queue(
    *,
    goal: str | None,
    autonomy_level: AutonomyLevel | None,
    policy_paused: bool,
    killed: bool,
    seo_findings: list[dict[str, Any]],
    geo_opportunities: list[dict[str, Any]],
    social_items: list[dict[str, Any]],
    authority_items: list[dict[str, Any]],
) -> tuple[str, dict[str, Any], list[RecommendationDraft]]:
    now = datetime.now(UTC).isoformat()
    seo_findings = sorted(seo_findings, key=stable_hash)
    geo_opportunities = sorted(geo_opportunities, key=stable_hash)
    social_items = sorted(social_items, key=stable_hash)
    authority_items = sorted(authority_items, key=stable_hash)
    inputs = {
        "goal": goal or "",
        "autonomy_level": autonomy_level.value if autonomy_level else None,
        "policy_paused": policy_paused,
        "killed": killed,
        "seo": seo_findings,
        "geo": geo_opportunities,
        "social": social_items,
        "authority": authority_items,
    }
    input_hash = stable_hash(inputs)
    if killed or policy_paused:
        reason = "kill switch active" if killed else "workspace autonomy policy is paused"
        fp = stable_hash({"domain": "control", "reason": reason, "input_hash": input_hash})
        return (
            input_hash,
            {"generated_at": now, "decision": "paused_or_killed", "reason": reason},
            [
                RecommendationDraft(
                    domain="control",
                    fingerprint=fp,
                    title="No action while monitoring is paused",
                    recommendation=f"Do not perform growth work because {reason}.",
                    status="no_action",
                    priority_score=0,
                    confidence="high",
                    risk_level=RiskLevel.READ_ONLY,
                    requires_approval=False,
                    impact=0,
                    freshness=100,
                    cost=0,
                    policy_factor=-100,
                    evidence={"provenance": "autonomy_policy", "reason": reason},
                )
            ],
        )

    drafts: list[RecommendationDraft] = []
    for f in seo_findings:
        sev = str(f.get("severity", "low"))
        impact = {"high": 24, "medium": 16}.get(sev, 9)
        risk = RiskLevel.LOW
        confidence = str(f.get("confidence", "medium"))
        policy = 12 if autonomy_level == AutonomyLevel.LOW_RISK_AUTO else 0
        requires_approval = approval_required(autonomy_level, risk)
        fp = stable_hash({"domain": "seo", "source": f.get("fingerprint"), "title": f.get("title")})
        drafts.append(
            RecommendationDraft(
                "seo",
                fp,
                str(f.get("title")),
                str(f.get("recommendation")),
                "awaiting_approval" if requires_approval else "recommended",
                _score(
                    impact=impact,
                    freshness=90,
                    cost=8,
                    risk=risk,
                    confidence=confidence,
                    policy=policy,
                ),
                confidence,
                risk,
                requires_approval,
                impact,
                90,
                8,
                policy,
                {"provenance": "seo_findings", "source_id": str(f.get("id")), "payload": f},
            )
        )
    for g in geo_opportunities:
        pr = str(g.get("priority", "low"))
        impact = {"high": 22, "medium": 15}.get(pr, 8)
        risk = RiskLevel.READ_ONLY
        confidence = str(g.get("confidence", "medium"))
        requires_approval = approval_required(autonomy_level, risk)
        fp = stable_hash({"domain": "geo", "source": g.get("fingerprint"), "title": g.get("title")})
        drafts.append(
            RecommendationDraft(
                "geo",
                fp,
                str(g.get("title")),
                str(g.get("recommendation")),
                "awaiting_approval" if requires_approval else "recommended",
                _score(
                    impact=impact, freshness=85, cost=6, risk=risk, confidence=confidence, policy=5
                ),
                confidence,
                risk,
                requires_approval,
                impact,
                85,
                6,
                5,
                {"provenance": "geo_opportunities", "source_id": str(g.get("id")), "payload": g},
            )
        )
    for s in social_items:
        impact = 12 + min(12, int(s.get("engagement", 0)))
        risk = RiskLevel.MEDIUM
        fp = stable_hash(
            {
                "domain": "social",
                "source": s.get("id"),
                "channel": s.get("channel"),
                "status": s.get("status"),
            }
        )
        drafts.append(
            RecommendationDraft(
                "social",
                fp,
                f"Review {s.get('channel')} social draft/performance",
                str(
                    s.get(
                        "recommendation",
                        "Review social draft and supplied performance before any publish action.",
                    )
                ),
                "awaiting_approval",
                _score(
                    impact=impact, freshness=75, cost=10, risk=risk, confidence="medium", policy=-10
                ),
                "medium",
                risk,
                True,
                impact,
                75,
                10,
                -10,
                {
                    "provenance": "social_strategy_or_performance",
                    "source_id": str(s.get("id")),
                    "payload": s,
                },
            )
        )
    for a in authority_items:
        impact = max(8, min(25, int(a.get("priority_score", 50)) // 4))
        risk = RiskLevel.HIGH
        confidence = str(a.get("confidence", "medium"))
        fp = stable_hash(
            {"domain": "authority", "source": a.get("referring_domain"), "type": a.get("type")}
        )
        drafts.append(
            RecommendationDraft(
                "authority",
                fp,
                f"Review authority opportunity: {a.get('referring_domain')}",
                str(a.get("recommendation")),
                "awaiting_approval",
                _score(
                    impact=impact,
                    freshness=80,
                    cost=14,
                    risk=risk,
                    confidence=confidence,
                    policy=-25,
                ),
                confidence,
                risk,
                True,
                impact,
                80,
                14,
                -25,
                {
                    "provenance": "authority_opportunities",
                    "source_id": str(a.get("referring_domain")),
                    "payload": a,
                },
            )
        )
    if not drafts:
        fp = stable_hash({"domain": "control", "decision": "no_action", "input_hash": input_hash})
        drafts.append(
            RecommendationDraft(
                "control",
                fp,
                "No justified growth action found",
                "Keep monitoring. Current evidence does not justify action.",
                "no_action",
                0,
                "high",
                RiskLevel.READ_ONLY,
                False,
                0,
                100,
                0,
                0,
                {"provenance": "monitoring_cycle", "decision": "explicit_no_action"},
            )
        )
    drafts.sort(key=lambda d: (-d.priority_score, d.domain, d.fingerprint))
    return (
        input_hash,
        {
            "generated_at": now,
            "decision": "prioritized",
            "candidate_count": len(drafts),
            "external_writes": "disabled",
        },
        drafts,
    )
