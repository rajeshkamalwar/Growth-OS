from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass

from growth_os.db.models import GeoOpportunityPriority

_MAX_PROMPTS = 25
_MAX_TEXT = 50_000


def _normalized_context_value(value: str) -> str:
    return " ".join(value.strip().split()).casefold()


@dataclass(frozen=True, slots=True)
class GeoPromptObservationInput:
    prompt: str
    response_text: str
    provider: str = "cached"
    observed_at: str | None = None
    citations: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class GeoOpportunityDraft:
    opportunity_type: str
    priority: GeoOpportunityPriority
    title: str
    explanation: str
    recommendation: str
    evidence: dict[str, object]
    confidence: str

    @property
    def fingerprint(self) -> str:
        value = (
            f"{self.opportunity_type}\0{self.title}\0{json.dumps(self.evidence, sort_keys=True)}"
        )
        return hashlib.sha256(value.encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class GeoAnalysisResult:
    input_hash: str
    visibility_score: int
    summary: dict[str, object]
    opportunities: tuple[GeoOpportunityDraft, ...]


def _count_phrase(text: str, phrase: str) -> int:
    return len(re.findall(rf"(?<![\w]){re.escape(phrase)}(?![\w])", text, flags=re.I))


def _citation_domains(citations: tuple[str, ...]) -> list[str]:
    domains: list[str] = []
    for citation in citations:
        match = re.match(r"https?://([^/]+)", citation.strip(), flags=re.I)
        domains.append(match.group(1).lower() if match else citation.strip()[:80])
    return sorted(set(item for item in domains if item))


def analyze_geo_observations(
    *,
    brand_name: str,
    competitors: tuple[str, ...],
    observations: tuple[GeoPromptObservationInput, ...],
) -> GeoAnalysisResult:
    brand = brand_name.strip()
    if not brand:
        raise ValueError("brand_name is required")
    if not observations or len(observations) > _MAX_PROMPTS:
        raise ValueError("provide between 1 and 25 prompt observations")
    normalized_competitors = sorted(
        {
            normalized_competitor
            for item in competitors
            if (normalized_competitor := _normalized_context_value(item))
        }
    )
    input_context = {
        "brand_name": _normalized_context_value(brand),
        "competitors": normalized_competitors,
    }

    normalized_observations: list[dict[str, object]] = []
    opportunities: list[GeoOpportunityDraft] = []
    brand_mentions = 0
    competitor_mentions = {item.strip(): 0 for item in competitors if item.strip()}
    citation_domains: set[str] = set()
    prompts_with_brand = 0
    prompts_with_citations = 0

    for item in observations:
        prompt = item.prompt.strip()
        provider = item.provider.strip() or "cached"
        if not prompt:
            raise ValueError("prompt text is required")
        if len(item.response_text) > _MAX_TEXT:
            raise ValueError("response_text exceeds the 50,000 character limit")
        text = item.response_text
        prompt_brand_mentions = _count_phrase(text, brand)
        brand_mentions += prompt_brand_mentions
        if prompt_brand_mentions:
            prompts_with_brand += 1
        prompt_competitors: dict[str, int] = {}
        for competitor in competitor_mentions:
            count = _count_phrase(text, competitor)
            competitor_mentions[competitor] += count
            if count:
                prompt_competitors[competitor] = count
        domains = _citation_domains(item.citations)
        citation_domains.update(domains)
        if domains:
            prompts_with_citations += 1
        normalized_observations.append(
            {
                "prompt": prompt,
                "provider": provider,
                "response_text": text,
                "citations": sorted(item.citations),
                "observed_at": item.observed_at,
            }
        )
        if prompt_brand_mentions == 0:
            opportunities.append(
                GeoOpportunityDraft(
                    "brand_visibility_gap",
                    GeoOpportunityPriority.HIGH,
                    "Brand is absent from a tracked AI answer",
                    "The supplied cached answer did not mention the brand for this tracked prompt.",
                    "Create or improve source-backed content that directly answers this prompt "
                    "and clearly connects the brand to the topic.",
                    {"prompt": prompt, "brand_name": brand, "observed": True, "provider": provider},
                    "high",
                )
            )
        if prompt_competitors and prompt_brand_mentions == 0:
            opportunities.append(
                GeoOpportunityDraft(
                    "competitor_visibility_gap",
                    GeoOpportunityPriority.MEDIUM,
                    "Competitors appear where the brand is absent",
                    "The supplied answer mentioned competitors but not the brand.",
                    "Compare the cited/source material behind the answer and build an "
                    "evidence-backed page that addresses the same user intent.",
                    {"prompt": prompt, "competitor_mentions": prompt_competitors, "observed": True},
                    "medium",
                )
            )
        if not domains:
            opportunities.append(
                GeoOpportunityDraft(
                    "citation_gap",
                    GeoOpportunityPriority.LOW,
                    "Answer has no supplied citations",
                    "No citations were supplied with this cached observation, so source "
                    "visibility cannot be confirmed.",
                    "Repeat with a citation-capable observation or add authoritative source "
                    "pages that AI systems can cite.",
                    {"prompt": prompt, "citations_supplied": 0, "observed": True},
                    "medium",
                )
            )

    visibility_rate = prompts_with_brand / len(observations)
    citation_rate = prompts_with_citations / len(observations)
    score = round((visibility_rate * 75) + (citation_rate * 25))
    payload = json.dumps(
        {"input_context": input_context, "observations": normalized_observations},
        sort_keys=True,
        separators=(",", ":"),
    )
    trend = "baseline"
    if visibility_rate == 0:
        trend = "not_visible_in_supplied_observations"
    elif visibility_rate < 0.5:
        trend = "limited_visibility"
    elif visibility_rate < 1:
        trend = "partial_visibility"
    else:
        trend = "visible_in_all_supplied_observations"
    return GeoAnalysisResult(
        hashlib.sha256(payload.encode()).hexdigest(),
        score,
        {
            "tracked_prompts": len(observations),
            "brand_mentions": brand_mentions,
            "competitor_mentions": competitor_mentions,
            "citation_domains": sorted(citation_domains),
            "prompts_with_brand": prompts_with_brand,
            "prompts_with_citations": prompts_with_citations,
            "visibility_trend": trend,
            "input_context": input_context,
            "source_status": {
                "live_ai_access": "unavailable",
                "supplied_cached_observations": "available",
            },
            "scope_note": (
                "Results use only supplied or cached AI-answer observations. No external "
                "model, search, or website access is performed."
            ),
        },
        tuple(
            sorted(
                opportunities,
                key=lambda o: (
                    {
                        GeoOpportunityPriority.HIGH: 0,
                        GeoOpportunityPriority.MEDIUM: 1,
                        GeoOpportunityPriority.LOW: 2,
                    }[o.priority],
                    o.opportunity_type,
                    o.title,
                ),
            )
        ),
    )
