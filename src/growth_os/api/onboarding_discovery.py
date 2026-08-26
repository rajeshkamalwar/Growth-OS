from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Literal
from urllib.parse import urljoin, urlsplit, urlunsplit

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from growth_os.acquisition import (
    FetchedHtml,
    FetchedRobots,
    HtmlFetchError,
    HtmlFetchErrorCode,
    RobotsFetchError,
    RobotsFetchErrorCode,
    _transport,
    fetch_html,
    fetch_robots,
)
from growth_os.api.errors import ApplicationError
from growth_os.robots.gate import RobotsGateDecision, evaluate_robots_gate

RobotsFetcher = Callable[..., Awaitable[FetchedRobots]]
HtmlFetcher = Callable[..., Awaitable[FetchedHtml]]
RobotsEvaluator = Callable[..., RobotsGateDecision]
Confidence = Literal["high", "medium", "low"]
EvidenceType = Literal["OBSERVED", "INFERRED"]
CandidateKind = Literal[
    "business_name", "business_description", "offering", "contact_page", "social_profile"
]

_MAX_TEXT = 500
_MAX_DESCRIPTION = 1_000
_MAX_ITEMS = 20
_MAX_DISCOVERY_PAGES = 5
_MAX_CONTEXT_CANDIDATES = 30
_SOCIAL_HOSTS = frozenset(
    {
        "facebook.com",
        "instagram.com",
        "linkedin.com",
        "tiktok.com",
        "x.com",
        "twitter.com",
        "youtube.com",
    }
)
_RELEVANT_PAGE_KINDS = ("about", "services", "products", "solutions", "pricing", "contact")
_GENERIC_NAMES = frozenset(
    {
        "about",
        "contact",
        "home",
        "homepage",
        "services",
        "solutions",
        "welcome",
        "welcome to our website",
    }
)
_GENERIC_DESCRIPTIONS = frozenset(
    {"welcome", "welcome to our site", "welcome to our website", "welcome to our website."}
)


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class DiscoveryRequest(StrictInput):
    website_url: str = Field(min_length=1, max_length=2048)


class DiscoveredText(BaseModel):
    value: str
    provenance: str
    confidence: Confidence


class DiscoveredLink(BaseModel):
    url: str
    label: str | None
    provenance: str
    confidence: Confidence


class BusinessContextCandidate(BaseModel):
    kind: CandidateKind
    value: str
    source_url: str
    provenance: str
    confidence: Confidence
    evidence_type: EvidenceType


class DiscoveryResponse(BaseModel):
    final_url: DiscoveredText
    title: DiscoveredText | None
    business_name_candidate: DiscoveredText | None
    meta_description: DiscoveredText | None
    h1s: list[DiscoveredText]
    public_social_links: list[DiscoveredLink]
    important_same_origin_links: list[DiscoveredLink]
    business_context_candidates: list[BusinessContextCandidate]
    inspected_pages: list[str]


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.h1_parts: list[list[str]] = []
        self.description: str | None = None
        self.links: list[tuple[str, str]] = []
        self._in_title = False
        self._current_h1: list[str] | None = None
        self._current_link: tuple[str, list[str]] | None = None
        self._ignored_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name.lower(): value for name, value in attrs if value is not None}
        lowered = tag.lower()
        if lowered in {"script", "style", "template", "noscript"}:
            self._ignored_depth += 1
            return
        if self._ignored_depth:
            return
        if lowered == "title":
            self._in_title = True
        elif lowered == "h1" and len(self.h1_parts) < _MAX_ITEMS:
            self._current_h1 = []
            self.h1_parts.append(self._current_h1)
        elif lowered == "meta" and self.description is None:
            name = (attributes.get("name") or "").casefold()
            if name == "description":
                self.description = _clean_text(attributes.get("content"), _MAX_DESCRIPTION)
        elif lowered == "a" and len(self.links) < 500:
            href = attributes.get("href")
            if href:
                self._current_link = (href, [])

    def handle_endtag(self, tag: str) -> None:
        lowered = tag.lower()
        if lowered in {"script", "style", "template", "noscript"}:
            if self._ignored_depth:
                self._ignored_depth -= 1
            return
        if self._ignored_depth:
            return
        if lowered == "title":
            self._in_title = False
        elif lowered == "h1":
            self._current_h1 = None
        elif lowered == "a" and self._current_link is not None:
            href, parts = self._current_link
            self.links.append((href, _clean_text(" ".join(parts), _MAX_TEXT) or ""))
            self._current_link = None

    def handle_data(self, data: str) -> None:
        if self._ignored_depth:
            return
        if self._in_title:
            self.title_parts.append(data)
        if self._current_h1 is not None:
            self._current_h1.append(data)
        if self._current_link is not None:
            self._current_link[1].append(data)


@dataclass(frozen=True, slots=True)
class _ParsedPage:
    fetched: FetchedHtml
    role: str
    title: str | None
    description: str | None
    h1s: tuple[str, ...]
    links: tuple[tuple[str, str], ...]


def _clean_text(value: str | None, limit: int) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(value.split()).strip()
    return cleaned[:limit] or None


def _normalize_website_url(raw_url: str) -> str:
    candidate = raw_url.strip()
    if not candidate or candidate.startswith("//"):
        raise ValueError("invalid website URL")
    if "://" not in candidate:
        candidate = f"https://{candidate}"
    try:
        normalized = str(_transport.normalize_url(candidate))
        parsed = urlsplit(normalized)
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", parsed.query, ""))
    except _transport.TransportError as exc:
        raise ValueError("invalid website URL") from exc


def _origin(value: str) -> tuple[str, str, int]:
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("invalid origin")
    return (
        parsed.scheme,
        parsed.hostname.lower().rstrip("."),
        parsed.port or (443 if parsed.scheme == "https" else 80),
    )


def _origin_root(value: str) -> str:
    parsed = urlsplit(value)
    host = parsed.hostname
    if not host:
        raise ValueError("invalid origin")
    port = parsed.port
    default_port = 443 if parsed.scheme == "https" else 80
    netloc = host if port in {None, default_port} else f"{host}:{port}"
    return urlunsplit((parsed.scheme, netloc, "/", "", ""))


def _target_path(value: str) -> str:
    parsed = urlsplit(value)
    path = parsed.path or "/"
    return f"{path}?{parsed.query}" if parsed.query else path


def _safe_public_link(raw_url: str, base_url: str) -> str | None:
    try:
        joined = urljoin(base_url, raw_url)
        parsed = urlsplit(joined)
    except ValueError:
        return None
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        return None
    try:
        port = parsed.port
    except ValueError:
        return None
    if port not in {None, 80, 443}:
        return None
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", parsed.query, ""))


def _host(value: str) -> str:
    return (urlsplit(value).hostname or "").lower().rstrip(".")


def _page_role(url: str, label: str | None = None) -> str | None:
    path_parts = [part.casefold() for part in urlsplit(url).path.split("/") if part]
    label_words = set((label or "").casefold().replace("-", " ").split())
    for role in _RELEVANT_PAGE_KINDS:
        if role in path_parts or role in label_words:
            return role
    return None


def _business_name(title: str | None, h1s: tuple[str, ...]) -> tuple[str, str, Confidence] | None:
    if h1s and h1s[0].casefold().rstrip(".!?") not in _GENERIC_NAMES:
        return h1s[0], "homepage h1[0]", "medium"
    if title:
        candidate = _clean_text(title.split("|")[0].split("—")[0].split("-")[0], _MAX_TEXT)
        if candidate and candidate.casefold().rstrip(".!?") not in _GENERIC_NAMES:
            return candidate, "homepage title segment", "low"
    return None


def _parse_page(fetched: FetchedHtml, *, role: str) -> _ParsedPage:
    parser = _PageParser()
    try:
        parser.feed(fetched.body)
        parser.close()
    except Exception as exc:
        raise ApplicationError(
            422, "website_content_unsupported", "We could not safely read this homepage."
        ) from exc
    h1s = tuple(
        cleaned
        for parts in parser.h1_parts
        if (cleaned := _clean_text(" ".join(parts), _MAX_TEXT)) is not None
    )
    return _ParsedPage(
        fetched=fetched,
        role=role,
        title=_clean_text(" ".join(parser.title_parts), _MAX_TEXT),
        description=parser.description,
        h1s=h1s,
        links=tuple(parser.links),
    )


def _homepage_links(page: _ParsedPage) -> tuple[list[DiscoveredLink], list[DiscoveredLink]]:
    page_origin = _origin(page.fetched.final_url)
    socials: list[DiscoveredLink] = []
    important: list[DiscoveredLink] = []
    seen: set[str] = set()
    for raw_url, raw_label in page.links:
        link = _safe_public_link(raw_url, page.fetched.final_url)
        if link is None or link in seen:
            continue
        label = _clean_text(raw_label, _MAX_TEXT)
        link_host = _host(link)
        if any(link_host == social or link_host.endswith(f".{social}") for social in _SOCIAL_HOSTS):
            socials.append(
                DiscoveredLink(
                    url=link,
                    label=label,
                    provenance="homepage anchor",
                    confidence="high",
                )
            )
            seen.add(link)
        elif _origin(link) == page_origin and _page_role(link, label) is not None:
            important.append(
                DiscoveredLink(
                    url=link,
                    label=label,
                    provenance="homepage same-origin anchor",
                    confidence="medium",
                )
            )
            seen.add(link)
        if len(socials) >= _MAX_ITEMS and len(important) >= _MAX_ITEMS:
            break
    return socials[:_MAX_ITEMS], important[:_MAX_ITEMS]


def _context_candidates(
    pages: list[_ParsedPage], socials: list[DiscoveredLink]
) -> list[BusinessContextCandidate]:
    candidates: list[BusinessContextCandidate] = []
    seen: set[tuple[str, str]] = set()

    def add(candidate: BusinessContextCandidate) -> None:
        key = (candidate.kind, candidate.value.casefold())
        if key not in seen and len(candidates) < _MAX_CONTEXT_CANDIDATES:
            seen.add(key)
            candidates.append(candidate)

    homepage = pages[0]
    name = _business_name(homepage.title, homepage.h1s)
    if name:
        add(
            BusinessContextCandidate(
                kind="business_name",
                value=name[0],
                source_url=homepage.fetched.final_url,
                provenance=name[1],
                confidence=name[2],
                evidence_type="INFERRED",
            )
        )
    for page in pages:
        page_label = "homepage" if page.role == "homepage" else f"{page.role} page"
        if page.description:
            confidence: Confidence = "high" if page.role == "homepage" else "medium"
            if page.description.casefold() in _GENERIC_DESCRIPTIONS:
                confidence = "low"
            add(
                BusinessContextCandidate(
                    kind="business_description",
                    value=page.description,
                    source_url=page.fetched.final_url,
                    provenance=f"{page_label} meta description",
                    confidence=confidence,
                    evidence_type="OBSERVED",
                )
            )
        if page.role in {"services", "products", "solutions", "pricing"}:
            for index, h1 in enumerate(page.h1s[:3]):
                add(
                    BusinessContextCandidate(
                        kind="offering",
                        value=h1,
                        source_url=page.fetched.final_url,
                        provenance=f"{page.role} page h1[{index}]",
                        confidence="medium",
                        evidence_type="INFERRED",
                    )
                )
        if page.role == "contact":
            add(
                BusinessContextCandidate(
                    kind="contact_page",
                    value=page.fetched.final_url,
                    source_url=page.fetched.final_url,
                    provenance="contact page final URL",
                    confidence="high",
                    evidence_type="OBSERVED",
                )
            )
    for social in socials:
        add(
            BusinessContextCandidate(
                kind="social_profile",
                value=social.url,
                source_url=homepage.fetched.final_url,
                provenance=social.provenance,
                confidence=social.confidence,
                evidence_type="OBSERVED",
            )
        )
    return candidates


def _response(pages: list[_ParsedPage]) -> DiscoveryResponse:
    homepage = pages[0]
    socials, important = _homepage_links(homepage)
    name = _business_name(homepage.title, homepage.h1s)
    return DiscoveryResponse(
        final_url=DiscoveredText(
            value=homepage.fetched.final_url,
            provenance="acquisition final URL",
            confidence="high",
        ),
        title=(
            DiscoveredText(value=homepage.title, provenance="homepage title", confidence="high")
            if homepage.title
            else None
        ),
        business_name_candidate=(
            DiscoveredText(value=name[0], provenance=name[1], confidence=name[2]) if name else None
        ),
        meta_description=(
            DiscoveredText(
                value=homepage.description,
                provenance="homepage meta description",
                confidence="high",
            )
            if homepage.description
            else None
        ),
        h1s=[
            DiscoveredText(value=item, provenance=f"homepage h1[{index}]", confidence="high")
            for index, item in enumerate(homepage.h1s[:_MAX_ITEMS])
        ],
        public_social_links=socials,
        important_same_origin_links=important,
        business_context_candidates=_context_candidates(pages, socials),
        inspected_pages=[page.fetched.final_url for page in pages],
    )


def _acquisition_error(error: RobotsFetchError | HtmlFetchError) -> ApplicationError:
    code = error.code
    invalid = {
        RobotsFetchErrorCode.INVALID_URL,
        RobotsFetchErrorCode.DISALLOWED_PORT,
        RobotsFetchErrorCode.DISALLOWED_ADDRESS,
        HtmlFetchErrorCode.INVALID_URL,
        HtmlFetchErrorCode.DISALLOWED_PORT,
        HtmlFetchErrorCode.DISALLOWED_ADDRESS,
    }
    if code in invalid:
        return ApplicationError(
            422, "website_url_not_public", "Enter a valid public website address."
        )
    if code in {
        HtmlFetchErrorCode.UNSUPPORTED_CONTENT_TYPE,
        HtmlFetchErrorCode.UNSUPPORTED_CHARSET,
        HtmlFetchErrorCode.BODY_TOO_LARGE,
    }:
        return ApplicationError(
            422, "website_content_unsupported", "We could not safely read this homepage."
        )
    return ApplicationError(
        422,
        "website_unavailable",
        "We could not reach this website safely. Check the address and try again.",
    )


async def _fetch_robots_gate(
    *,
    site_url: str,
    target_url: str,
    robots_fetcher: RobotsFetcher,
    robots_evaluator: RobotsEvaluator,
) -> tuple[FetchedRobots | None, RobotsGateDecision]:
    try:
        fetched = await robots_fetcher(site_url=site_url)
        gate = robots_evaluator(
            fetched_robots=fetched, fetch_error_code=None, target_path=_target_path(target_url)
        )
        return fetched, gate
    except RobotsFetchError as exc:
        if exc.code in {
            RobotsFetchErrorCode.INVALID_URL,
            RobotsFetchErrorCode.DISALLOWED_PORT,
            RobotsFetchErrorCode.DISALLOWED_ADDRESS,
        }:
            raise _acquisition_error(exc) from exc
        try:
            gate = robots_evaluator(
                fetched_robots=None,
                fetch_error_code=exc.code,
                target_path=_target_path(target_url),
            )
        except Exception as gate_exc:
            raise _acquisition_error(exc) from gate_exc
        return None, gate


def create_onboarding_discovery_router(
    *,
    robots_fetcher: RobotsFetcher = fetch_robots,
    robots_evaluator: RobotsEvaluator = evaluate_robots_gate,
    html_fetcher: HtmlFetcher = fetch_html,
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/onboarding", tags=["onboarding"])

    @router.post("/discover", response_model=DiscoveryResponse)
    async def discover(payload: DiscoveryRequest) -> DiscoveryResponse:
        try:
            normalized_url = _normalize_website_url(payload.website_url)
            initial_robots, gate = await _fetch_robots_gate(
                site_url=normalized_url,
                target_url=normalized_url,
                robots_fetcher=robots_fetcher,
                robots_evaluator=robots_evaluator,
            )
        except (TypeError, ValueError) as exc:
            raise ApplicationError(
                422, "website_url_not_public", "Enter a valid public website address."
            ) from exc
        if not gate.allowed:
            raise ApplicationError(
                403,
                "website_discovery_denied",
                "This website does not allow automated homepage discovery.",
            )
        try:
            homepage_fetch = await html_fetcher(url=normalized_url)
        except HtmlFetchError as exc:
            raise _acquisition_error(exc) from exc
        except (TypeError, ValueError) as exc:
            raise ApplicationError(
                422, "website_url_not_public", "Enter a valid public website address."
            ) from exc

        homepage = _parse_page(homepage_fetch, role="homepage")
        pages = [homepage]
        _, important = _homepage_links(homepage)
        canonical_origin = _origin(homepage_fetch.final_url)
        initial_origin = _origin(normalized_url)
        canonical_robots = initial_robots if canonical_origin == initial_origin else None
        canonical_gate_available = canonical_origin == initial_origin
        html_requests = 1

        if not canonical_gate_available:
            canonical_robots, canonical_gate = await _fetch_robots_gate(
                site_url=_origin_root(homepage_fetch.final_url),
                target_url=homepage_fetch.final_url,
                robots_fetcher=robots_fetcher,
                robots_evaluator=robots_evaluator,
            )
            canonical_gate_available = canonical_gate.allowed
            if not canonical_gate_available:
                raise ApplicationError(
                    403,
                    "website_discovery_denied",
                    "This website does not allow automated homepage discovery.",
                )

        if canonical_gate_available:
            for link in important:
                if html_requests >= _MAX_DISCOVERY_PAGES:
                    break
                role = _page_role(link.url, link.label)
                if role is None:
                    continue
                try:
                    target_gate = robots_evaluator(
                        fetched_robots=canonical_robots,
                        fetch_error_code=None,
                        target_path=_target_path(link.url),
                    )
                except Exception:
                    continue
                if not target_gate.allowed:
                    continue
                html_requests += 1
                try:
                    fetched = await html_fetcher(url=link.url)
                except (HtmlFetchError, TypeError, ValueError):
                    continue
                try:
                    if _origin(fetched.final_url) != canonical_origin:
                        continue
                    final_gate = robots_evaluator(
                        fetched_robots=canonical_robots,
                        fetch_error_code=None,
                        target_path=_target_path(fetched.final_url),
                    )
                    if not final_gate.allowed:
                        continue
                    final_role = _page_role(fetched.final_url)
                    if final_role is None:
                        continue
                    pages.append(_parse_page(fetched, role=final_role))
                except (ApplicationError, TypeError, ValueError):
                    continue

        return _response(pages)

    return router


__all__ = ["DiscoveryResponse", "create_onboarding_discovery_router"]
