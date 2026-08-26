from __future__ import annotations

from collections.abc import Awaitable, Callable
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
    fetch_html,
    fetch_robots,
)
from growth_os.api.errors import ApplicationError
from growth_os.robots.gate import RobotsGateDecision, evaluate_robots_gate

RobotsFetcher = Callable[..., Awaitable[FetchedRobots]]
HtmlFetcher = Callable[..., Awaitable[FetchedHtml]]
RobotsEvaluator = Callable[..., RobotsGateDecision]
Confidence = Literal["high", "medium", "low"]

_MAX_TEXT = 500
_MAX_DESCRIPTION = 1_000
_MAX_ITEMS = 20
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
_IMPORTANT_PATH_WORDS = frozenset(
    {"about", "contact", "services", "products", "pricing", "team", "company", "solutions"}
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


class DiscoveryResponse(BaseModel):
    final_url: DiscoveredText
    title: DiscoveredText | None
    business_name_candidate: DiscoveredText | None
    meta_description: DiscoveredText | None
    h1s: list[DiscoveredText]
    public_social_links: list[DiscoveredLink]
    important_same_origin_links: list[DiscoveredLink]


class _HomepageParser(HTMLParser):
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


def _clean_text(value: str | None, limit: int) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(value.split()).strip()
    return cleaned[:limit] or None


def _host(value: str) -> str:
    host = (urlsplit(value).hostname or "").lower().rstrip(".")
    return host[4:] if host.startswith("www.") else host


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


def _business_name(title: str | None, h1s: list[str]) -> tuple[str, str, Confidence] | None:
    if h1s:
        return h1s[0], "homepage h1[0]", "medium"
    if title:
        candidate = _clean_text(title.split("|")[0].split("—")[0].split("-")[0], _MAX_TEXT)
        if candidate:
            return candidate, "homepage title segment", "low"
    return None


def _parse_homepage(fetched: FetchedHtml) -> DiscoveryResponse:
    parser = _HomepageParser()
    try:
        parser.feed(fetched.body)
        parser.close()
    except Exception as exc:
        raise ApplicationError(
            422, "website_content_unsupported", "We could not safely read this homepage."
        ) from exc

    title = _clean_text(" ".join(parser.title_parts), _MAX_TEXT)
    h1_values = [
        cleaned
        for parts in parser.h1_parts
        if (cleaned := _clean_text(" ".join(parts), _MAX_TEXT)) is not None
    ]
    name = _business_name(title, h1_values)
    origin_host = _host(fetched.final_url)
    socials: list[DiscoveredLink] = []
    important: list[DiscoveredLink] = []
    seen: set[str] = set()
    for raw_url, raw_label in parser.links:
        link = _safe_public_link(raw_url, fetched.final_url)
        if link is None or link in seen:
            continue
        link_host = _host(link)
        label = _clean_text(raw_label, _MAX_TEXT)
        if any(link_host == social or link_host.endswith(f".{social}") for social in _SOCIAL_HOSTS):
            socials.append(
                DiscoveredLink(
                    url=link, label=label, provenance="homepage anchor", confidence="high"
                )
            )
            seen.add(link)
        elif link_host == origin_host:
            path_words = {part.casefold() for part in urlsplit(link).path.split("/") if part}
            label_words = set((label or "").casefold().split())
            if path_words & _IMPORTANT_PATH_WORDS or label_words & _IMPORTANT_PATH_WORDS:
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

    return DiscoveryResponse(
        final_url=DiscoveredText(
            value=fetched.final_url, provenance="acquisition final URL", confidence="high"
        ),
        title=(
            DiscoveredText(value=title, provenance="homepage title", confidence="high")
            if title
            else None
        ),
        business_name_candidate=(
            DiscoveredText(value=name[0], provenance=name[1], confidence=name[2]) if name else None
        ),
        meta_description=(
            DiscoveredText(
                value=parser.description, provenance="homepage meta description", confidence="high"
            )
            if parser.description
            else None
        ),
        h1s=[
            DiscoveredText(value=item, provenance=f"homepage h1[{index}]", confidence="high")
            for index, item in enumerate(h1_values[:_MAX_ITEMS])
        ],
        public_social_links=socials[:_MAX_ITEMS],
        important_same_origin_links=important[:_MAX_ITEMS],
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
            robots = await robots_fetcher(site_url=payload.website_url)
            gate = robots_evaluator(fetched_robots=robots, fetch_error_code=None, target_path="/")
        except RobotsFetchError as exc:
            if exc.code in {
                RobotsFetchErrorCode.INVALID_URL,
                RobotsFetchErrorCode.DISALLOWED_PORT,
                RobotsFetchErrorCode.DISALLOWED_ADDRESS,
            }:
                raise _acquisition_error(exc) from exc
            try:
                gate = robots_evaluator(
                    fetched_robots=None, fetch_error_code=exc.code, target_path="/"
                )
            except Exception as gate_exc:
                raise _acquisition_error(exc) from gate_exc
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
            fetched = await html_fetcher(url=payload.website_url)
        except HtmlFetchError as exc:
            raise _acquisition_error(exc) from exc
        except (TypeError, ValueError) as exc:
            raise ApplicationError(
                422, "website_url_not_public", "Enter a valid public website address."
            ) from exc
        return _parse_homepage(fetched)

    return router


__all__ = ["DiscoveryResponse", "create_onboarding_discovery_router"]
