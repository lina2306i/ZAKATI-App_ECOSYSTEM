from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.routing import Match, Mount
from starlette.types import Scope

from app.api.admin import router as admin_router
from app.api.asnaf import router as asnaf_router
from app.api.assets import router as assets_router
from app.api.assistant import router as assistant_router
from app.api.auth import router as auth_router
from app.api.banking import router as banking_router
from app.api.documents import router as documents_router
from app.api.finance import router as finance_router
from app.api.health import router as health_router
from app.api.institution import router as institution_router
from app.api.notifications import router as notifications_router
from app.api.notifications_mcp import router as notifications_mcp_router
from app.api.oauth import router as oauth_router
from app.api.partner import router as partner_router
from app.api.profile import router as profile_router
from app.api.zakat import router as zakat_router
from app.core.config import get_settings
from app.mcp.server import McpAuthAuditMiddleware, mcp_server


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    if settings.mcp_enabled:
        async with mcp_server.session_manager.run():
            yield
    else:
        yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        description=(
            "Zakati — plateforme intelligente de calcul et d'orientation éthique de la Zakat. "
            "Données officielles via Zakati API CDN."
        ),
        version="0.2.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        if settings.app_env == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(profile_router)
    app.include_router(finance_router)
    app.include_router(assets_router)
    app.include_router(zakat_router)
    app.include_router(asnaf_router)
    app.include_router(assistant_router)
    app.include_router(admin_router)
    app.include_router(institution_router)
    app.include_router(partner_router)
    app.include_router(documents_router)
    app.include_router(notifications_router)
    app.include_router(banking_router)
    if settings.mcp_enabled:
        app.include_router(oauth_router)
        app.include_router(notifications_mcp_router)

        class _ExactMount(Mount):
            def matches(self, scope: Scope) -> tuple[Match, Scope]:
                if scope.get("type") == "http" and scope.get("path") == self.path:
                    new_scope = dict(scope)
                    new_scope["path"] = self.path + "/"
                    return super().matches(new_scope)
                return super().matches(scope)

        app.router.routes.append(
            _ExactMount("/mcp", app=McpAuthAuditMiddleware(mcp_server.streamable_http_app()))
        )
    return app


app = create_app()
