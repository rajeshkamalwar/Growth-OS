from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

ASSETS = Path(__file__).with_name("web_assets")


def create_web_router() -> APIRouter:
    router = APIRouter()

    @router.get("/onboarding", include_in_schema=False)
    async def onboarding() -> FileResponse:
        return FileResponse(
            ASSETS / "onboarding.html",
            headers={
                "Content-Security-Policy": (
                    "default-src 'self'; script-src 'self'; style-src 'self'; "
                    "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
                    "base-uri 'none'; frame-ancestors 'none'"
                ),
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
            },
        )

    @router.get("/onboarding.css", include_in_schema=False)
    async def onboarding_css() -> FileResponse:
        return FileResponse(ASSETS / "onboarding.css", media_type="text/css")

    @router.get("/onboarding.js", include_in_schema=False)
    async def onboarding_js() -> FileResponse:
        return FileResponse(ASSETS / "onboarding.js", media_type="text/javascript")

    @router.get("/website-intelligence", include_in_schema=False)
    async def website_intelligence() -> FileResponse:
        return FileResponse(
            ASSETS / "website_intelligence.html",
            media_type="text/html",
            headers={"Cache-Control": "no-store"},
        )

    @router.get("/website-intelligence.css", include_in_schema=False)
    async def website_intelligence_css() -> FileResponse:
        return FileResponse(ASSETS / "website_intelligence.css", media_type="text/css")

    @router.get("/website-intelligence.js", include_in_schema=False)
    async def website_intelligence_js() -> FileResponse:
        return FileResponse(ASSETS / "website_intelligence.js", media_type="text/javascript")

    @router.get("/geo-intelligence", include_in_schema=False)
    async def geo_intelligence() -> FileResponse:
        return FileResponse(
            ASSETS / "geo_intelligence.html",
            media_type="text/html",
            headers={"Cache-Control": "no-store"},
        )

    @router.get("/geo-intelligence.css", include_in_schema=False)
    async def geo_intelligence_css() -> FileResponse:
        return FileResponse(ASSETS / "geo_intelligence.css", media_type="text/css")

    @router.get("/geo-intelligence.js", include_in_schema=False)
    async def geo_intelligence_js() -> FileResponse:
        return FileResponse(ASSETS / "geo_intelligence.js", media_type="text/javascript")

    @router.get("/social-strategy", include_in_schema=False)
    async def social_strategy() -> FileResponse:
        return FileResponse(
            ASSETS / "social_strategy.html",
            media_type="text/html",
            headers={"Cache-Control": "no-store"},
        )

    @router.get("/social-strategy.css", include_in_schema=False)
    async def social_strategy_css() -> FileResponse:
        return FileResponse(ASSETS / "social_strategy.css", media_type="text/css")

    @router.get("/social-strategy.js", include_in_schema=False)
    async def social_strategy_js() -> FileResponse:
        return FileResponse(ASSETS / "social_strategy.js", media_type="text/javascript")

    @router.get("/authority-opportunities", include_in_schema=False)
    async def authority_opportunities() -> FileResponse:
        return FileResponse(
            ASSETS / "authority_opportunities.html",
            media_type="text/html",
            headers={"Cache-Control": "no-store"},
        )

    @router.get("/authority-opportunities.css", include_in_schema=False)
    async def authority_opportunities_css() -> FileResponse:
        return FileResponse(ASSETS / "authority_opportunities.css", media_type="text/css")

    @router.get("/authority-opportunities.js", include_in_schema=False)
    async def authority_opportunities_js() -> FileResponse:
        return FileResponse(ASSETS / "authority_opportunities.js", media_type="text/javascript")

    @router.get("/growth-orchestrator", include_in_schema=False)
    async def growth_orchestrator() -> FileResponse:
        return FileResponse(
            ASSETS / "growth_orchestrator.html",
            media_type="text/html",
            headers={"Cache-Control": "no-store"},
        )

    @router.get("/growth_orchestrator.css", include_in_schema=False)
    async def growth_orchestrator_css() -> FileResponse:
        return FileResponse(ASSETS / "growth_orchestrator.css", media_type="text/css")

    @router.get("/growth_orchestrator.js", include_in_schema=False)
    async def growth_orchestrator_js() -> FileResponse:
        return FileResponse(ASSETS / "growth_orchestrator.js", media_type="text/javascript")

    @router.get("/dashboard", include_in_schema=False)
    async def dashboard() -> FileResponse:
        return FileResponse(
            ASSETS / "dashboard.html",
            media_type="text/html",
            headers={
                "Cache-Control": "no-store",
                "Content-Security-Policy": (
                    "default-src 'self'; script-src 'self'; style-src 'self'; "
                    "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
                    "base-uri 'none'; frame-ancestors 'none'"
                ),
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
            },
        )

    @router.get("/dashboard.css", include_in_schema=False)
    async def dashboard_css() -> FileResponse:
        return FileResponse(ASSETS / "dashboard.css", media_type="text/css")

    @router.get("/dashboard.js", include_in_schema=False)
    async def dashboard_js() -> FileResponse:
        return FileResponse(ASSETS / "dashboard.js", media_type="text/javascript")

    return router
