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

    return router
