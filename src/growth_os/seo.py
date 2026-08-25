from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from growth_os.db.models import SeoFindingSeverity
from growth_os.evidence import extract_on_page_evidence

_MAX_PAGES = 25
_MAX_HTML = 1_000_000


@dataclass(frozen=True, slots=True)
class PageInput:
    url: str
    html: str
    status_code: int = 200


@dataclass(frozen=True, slots=True)
class FindingDraft:
    category: str
    severity: SeoFindingSeverity
    title: str
    explanation: str
    recommendation: str
    source_url: str
    evidence: dict[str, object]
    confidence: str = "high"

    @property
    def fingerprint(self) -> str:
        value = f"{self.category}\0{self.title}\0{self.source_url}"
        return hashlib.sha256(value.encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class AnalysisResult:
    input_hash: str
    health_score: int
    summary: dict[str, object]
    findings: tuple[FindingDraft, ...]


class _StructureParser(HTMLParser):
    def __init__(self, source_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.source_url = source_url
        self.links: list[str] = []
        self.heading_levels: list[int] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name.casefold(): value for name, value in attrs}
        normalized = tag.casefold()
        if normalized == "a" and attributes.get("href"):
            self.links.append(urljoin(self.source_url, attributes["href"] or ""))
        if len(normalized) == 2 and normalized[0] == "h" and normalized[1].isdigit():
            level = int(normalized[1])
            if 1 <= level <= 6:
                self.heading_levels.append(level)


def _origin(url: str) -> tuple[str, str, int | None]:
    parsed = urlsplit(url)
    if parsed.scheme.casefold() not in {"http", "https"} or not parsed.hostname:
        raise ValueError("page URL must be absolute HTTP(S)")
    return parsed.scheme.casefold(), parsed.hostname.casefold(), parsed.port


def _finding(
    category: str,
    severity: SeoFindingSeverity,
    title: str,
    explanation: str,
    recommendation: str,
    page: PageInput,
    evidence: dict[str, object],
) -> FindingDraft:
    return FindingDraft(
        category=category,
        severity=severity,
        title=title,
        explanation=explanation,
        recommendation=recommendation,
        source_url=page.url,
        evidence=evidence,
    )


def analyze_pages(*, site_url: str, pages: tuple[PageInput, ...]) -> AnalysisResult:
    if not pages or len(pages) > _MAX_PAGES:
        raise ValueError("provide between 1 and 25 pages")
    site_origin = _origin(site_url)
    normalized_inputs: list[dict[str, object]] = []
    findings: list[FindingDraft] = []
    known_urls = {page.url.split("#", 1)[0] for page in pages}
    internal_links = 0
    unknown_internal_targets: set[tuple[str, str]] = set()

    for page in pages:
        if _origin(page.url) != site_origin:
            raise ValueError("every page must use the connected site's origin")
        if len(page.html) > _MAX_HTML:
            raise ValueError("page HTML exceeds the 1,000,000 character limit")
        if not 100 <= page.status_code <= 599:
            raise ValueError("status_code must be between 100 and 599")
        normalized_inputs.append(
            {"url": page.url, "status_code": page.status_code, "html": page.html}
        )
        if page.status_code >= 400:
            findings.append(
                _finding(
                    "availability",
                    SeoFindingSeverity.HIGH,
                    f"Page returns HTTP {page.status_code}",
                    (
                        "The supplied observation shows this page did not return a successful "
                        "response."
                    ),
                    (
                        "Restore the page or redirect it to the closest useful destination, then "
                        "verify it again."
                    ),
                    page,
                    {"status_code": page.status_code, "observed": True},
                )
            )
            continue

        evidence = extract_on_page_evidence(source_url=page.url, html=page.html)
        parser = _StructureParser(page.url)
        parser.feed(page.html)
        parser.close()

        if evidence.title is None:
            findings.append(
                _finding(
                    "metadata",
                    SeoFindingSeverity.HIGH,
                    "Missing page title",
                    "No title element with usable text was found.",
                    "Add a concise, unique title that describes this page's primary topic.",
                    page,
                    {"title": None, "observed": True},
                )
            )
        elif not 30 <= len(evidence.title) <= 60:
            findings.append(
                _finding(
                    "metadata",
                    SeoFindingSeverity.LOW,
                    "Page title length needs review",
                    "The observed title is outside the common 30–60 character review range.",
                    "Rewrite the title for clarity and intent rather than truncation alone.",
                    page,
                    {"title_length": len(evidence.title), "observed": True},
                )
            )
        if evidence.meta_description is None:
            findings.append(
                _finding(
                    "metadata",
                    SeoFindingSeverity.MEDIUM,
                    "Missing meta description",
                    "No usable meta description was found.",
                    (
                        "Add a specific summary that helps a searcher understand why this page is "
                        "relevant."
                    ),
                    page,
                    {"meta_description": None, "observed": True},
                )
            )
        if not evidence.h1_texts:
            findings.append(
                _finding(
                    "content_structure",
                    SeoFindingSeverity.MEDIUM,
                    "Missing primary heading",
                    "No H1 heading was observed.",
                    "Add one clear primary heading aligned with the page's main purpose.",
                    page,
                    {"h1_count": 0, "observed": True},
                )
            )
        elif len(evidence.h1_texts) > 1:
            findings.append(
                _finding(
                    "content_structure",
                    SeoFindingSeverity.LOW,
                    "Multiple primary headings",
                    "More than one H1 was observed. This may make the page structure less clear.",
                    (
                        "Review heading hierarchy and keep one obvious primary page heading where "
                        "practical."
                    ),
                    page,
                    {"h1_count": len(evidence.h1_texts), "observed": True},
                )
            )
        if evidence.canonical_url is None:
            findings.append(
                _finding(
                    "indexability",
                    SeoFindingSeverity.LOW,
                    "Canonical URL not declared",
                    "No canonical link was observed in the supplied HTML.",
                    (
                        "Declare the preferred canonical URL when duplicate or parameterized "
                        "versions may exist."
                    ),
                    page,
                    {"canonical_url": None, "observed": True},
                )
            )
        if evidence.robots and "noindex" in evidence.robots.casefold().replace(" ", ""):
            findings.append(
                _finding(
                    "indexability",
                    SeoFindingSeverity.HIGH,
                    "Page requests noindex",
                    "The page's robots metadata contains a noindex directive.",
                    (
                        "Confirm this exclusion is intentional. Remove noindex only if the page "
                        "should appear in search."
                    ),
                    page,
                    {"robots": evidence.robots, "observed": True},
                )
            )
        if not evidence.html_lang:
            findings.append(
                _finding(
                    "technical",
                    SeoFindingSeverity.LOW,
                    "Document language not declared",
                    "The HTML element has no usable lang attribute.",
                    (
                        "Set the document language so search engines and assistive technology can "
                        "interpret the page correctly."
                    ),
                    page,
                    {"html_lang": None, "observed": True},
                )
            )
        heading_skips = any(
            current > previous + 1
            for previous, current in zip(
                parser.heading_levels, parser.heading_levels[1:], strict=False
            )
        )
        if heading_skips:
            findings.append(
                _finding(
                    "content_structure",
                    SeoFindingSeverity.LOW,
                    "Heading levels may skip",
                    "The observed heading sequence contains a level jump.",
                    "Use a logical nested heading structure that reflects content sections.",
                    page,
                    {"heading_levels": parser.heading_levels, "observed": True},
                )
            )
        for link in parser.links:
            try:
                if _origin(link) != site_origin:
                    continue
            except ValueError:
                continue
            internal_links += 1
            target = link.split("#", 1)[0]
            if target not in known_urls:
                unknown_internal_targets.add((page.url, target))

    for source_url, target_url in sorted(unknown_internal_targets)[:20]:
        page = next(item for item in pages if item.url == source_url)
        findings.append(
            _finding(
                "internal_links",
                SeoFindingSeverity.LOW,
                "Internal link target was not included in this bounded observation",
                (
                    "The page links to an internal URL that was not part of the supplied page set. "
                    "Its status is unknown, not broken."
                ),
                (
                    "Include this target in a future authorized observation before deciding "
                    "whether the link needs repair."
                ),
                page,
                {"target_url": target_url, "availability": "unknown", "observed": True},
            )
        )

    severity_weights = {
        SeoFindingSeverity.HIGH: 12,
        SeoFindingSeverity.MEDIUM: 7,
        SeoFindingSeverity.LOW: 3,
    }
    score = max(0, 100 - sum(severity_weights[item.severity] for item in findings))
    counts = {
        severity.value: sum(item.severity is severity for item in findings)
        for severity in SeoFindingSeverity
    }
    payload = json.dumps(normalized_inputs, sort_keys=True, separators=(",", ":"))
    return AnalysisResult(
        input_hash=hashlib.sha256(payload.encode()).hexdigest(),
        health_score=score,
        summary={
            "pages_observed": len(pages),
            "findings_total": len(findings),
            "findings_by_severity": counts,
            "internal_links_observed": internal_links,
            "source_status": {
                "website_html": "available",
                "search_console": "unavailable",
                "ga4": "unavailable",
                "serp": "unavailable",
            },
            "scope_note": (
                "Results use only the supplied bounded HTML observations. Unknown connector data "
                "is never treated as zero."
            ),
        },
        findings=tuple(
            sorted(
                findings,
                key=lambda item: (
                    {
                        SeoFindingSeverity.HIGH: 0,
                        SeoFindingSeverity.MEDIUM: 1,
                        SeoFindingSeverity.LOW: 2,
                    }[item.severity],
                    item.category,
                    item.source_url,
                    item.title,
                ),
            )
        ),
    )
