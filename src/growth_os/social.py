from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta

SUPPORTED_CHANNELS = ("linkedin", "instagram", "facebook", "x")


@dataclass(frozen=True, slots=True)
class SocialContext:
    company_name: str
    business_description: str
    products_services: str
    target_audience: str
    positioning: str
    brand_voice: str
    objective: str
    success_definition: str


@dataclass(frozen=True, slots=True)
class SocialEvidence:
    source_type: str
    source_id: str
    summary: dict[str, object]
    observed: bool


@dataclass(frozen=True, slots=True)
class SocialDraftPlan:
    channel: str
    scheduled_for: date
    content_pillar: str
    brief: str
    body: str
    call_to_action: str
    evidence: dict[str, object]


@dataclass(frozen=True, slots=True)
class SocialStrategyResult:
    input_hash: str
    strategy: dict[str, object]
    drafts: tuple[SocialDraftPlan, ...]


def _normalize(value: str) -> str:
    return " ".join(value.strip().split())


def _sentence(value: str, fallback: str) -> str:
    cleaned = _normalize(value)
    if not cleaned:
        return fallback
    return cleaned.rstrip(".!?") + "."


def generate_social_strategy(
    *,
    context: SocialContext,
    channels: tuple[str, ...],
    start_date: date,
    evidence: tuple[SocialEvidence, ...] = (),
) -> SocialStrategyResult:
    supplied_channels = tuple(item.strip().lower() for item in channels if item.strip())
    normalized_channels = tuple(dict.fromkeys(supplied_channels))
    if not normalized_channels or len(normalized_channels) > 4:
        raise ValueError("provide between 1 and 4 channels")
    if len(normalized_channels) != len(supplied_channels):
        raise ValueError("channels must be unique")
    unsupported = sorted(set(normalized_channels) - set(SUPPORTED_CHANNELS))
    if unsupported:
        raise ValueError(f"unsupported channels: {', '.join(unsupported)}")
    company_name = _normalize(context.company_name)
    objective = _normalize(context.objective)
    if not company_name or not objective:
        raise ValueError("persisted company name and primary growth goal are required")

    normalized_context = {
        "company_name": company_name.casefold(),
        "business_description": _normalize(context.business_description),
        "products_services": _normalize(context.products_services),
        "target_audience": _normalize(context.target_audience),
        "positioning": _normalize(context.positioning),
        "brand_voice": _normalize(context.brand_voice),
        "objective": objective,
        "success_definition": _normalize(context.success_definition),
    }
    normalized_evidence = sorted(
        (
            {
                "source_type": item.source_type,
                "source_id": item.source_id,
                "summary": item.summary,
                "observed": item.observed,
            }
            for item in evidence
        ),
        key=lambda item: (str(item["source_type"]), str(item["source_id"])),
    )
    hash_payload = {
        "context": normalized_context,
        "channels": normalized_channels,
        "start_date": start_date.isoformat(),
        "evidence": normalized_evidence,
    }
    input_hash = hashlib.sha256(
        json.dumps(hash_payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()

    audience = _normalize(context.target_audience) or "the intended customer audience"
    offer = (
        _normalize(context.products_services)
        or _normalize(context.business_description)
        or "the offer"
    )
    voice = _normalize(context.brand_voice) or "clear, useful, and credible"
    pillars = (
        "customer problem education",
        "practical guidance",
        "offer clarity",
        "trust and proof",
    )
    channel_roles = {
        "linkedin": "Build professional authority with specific, useful guidance.",
        "instagram": "Make the customer problem and solution easy to understand visually.",
        "facebook": "Create approachable education and conversation for the customer community.",
        "x": "Share concise expertise and timely, useful points of view.",
    }
    evidence_refs = [
        {
            "source_type": item.source_type,
            "source_id": item.source_id,
            "observed": item.observed,
        }
        for item in evidence
    ]
    drafts: list[SocialDraftPlan] = []
    for index, channel in enumerate(normalized_channels):
        pillar = pillars[index % len(pillars)]
        scheduled_for = start_date + timedelta(days=index * 2)
        intro = {
            "linkedin": f"A useful way for {audience} to make progress on {objective.lower()}:",
            "instagram": f"Trying to improve {objective.lower()}? Start here:",
            "facebook": f"For {audience}, one practical step toward {objective.lower()} is simple:",
            "x": (
                f"One practical idea for {audience}: improve {objective.lower()} "
                "by starting with clarity."
            ),
        }[channel]
        body = (
            f"{intro}\n\nExplain the customer problem in plain language, show how {offer} helps, "
            f"and give one action the reader can use today. Keep the tone {voice.lower()}."
        )
        drafts.append(
            SocialDraftPlan(
                channel=channel,
                scheduled_for=scheduled_for,
                content_pillar=pillar,
                brief=(
                    f"Create a {channel} post that supports the primary goal without "
                    "unsupported claims."
                ),
                body=body,
                call_to_action=(
                    "Invite the reader to learn more or share the problem they are solving."
                ),
                evidence={
                    "basis": "inference_from_persisted_business_memory",
                    "company_name": company_name,
                    "objective": objective,
                    "evidence_refs": evidence_refs,
                    "metric_claims": "none",
                },
            )
        )

    strategy = {
        "goal": objective,
        "audience": audience,
        "positioning": _sentence(
            context.positioning, f"Present {company_name} clearly and credibly"
        ),
        "brand_voice": voice,
        "content_pillars": list(pillars),
        "channel_plan": [
            {"channel": channel, "role": channel_roles[channel], "cadence": "one draft per week"}
            for channel in normalized_channels
        ],
        "calendar_start": start_date.isoformat(),
        "draft_count": len(drafts),
        "evidence": normalized_evidence,
        "evidence_note": (
            "Observed records are identified with observed=true. Strategy and drafts are bounded "
            "inferences from persisted customer context and do not claim measured outcomes."
        ),
        "publishing_status": "not_connected_or_authorized",
    }
    return SocialStrategyResult(input_hash=input_hash, strategy=strategy, drafts=tuple(drafts))
