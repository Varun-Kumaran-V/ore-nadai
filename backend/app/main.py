"""FastAPI and WebSocket entrypoint for Public-Service Navigator."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.rest_admin import router as admin_router
from app.api.ws_citizen import Loop1Runtime
from app.api.ws_citizen import router as citizen_ws_router
from app.config import get_settings


def create_app(runtime: Loop1Runtime | None = None) -> FastAPI:
    """Create and configure the FastAPI application with CORS and Loop 1/Loop 2 routes."""
    settings = get_settings()
    application = FastAPI(
        title="Public-Service Navigator API",
        version="0.1.0",
        description="Voice-first public-service navigator using a Two-Loop Agentic Architecture.",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    if runtime is not None:
        application.state.loop1_runtime = runtime

    application.include_router(admin_router, prefix="/api/admin", tags=["admin"])
    application.include_router(admin_router, prefix="/admin", tags=["admin-alias"])
    application.include_router(citizen_ws_router, tags=["citizen-ws"])

    @application.get("/health", tags=["health"])
    async def health_check() -> dict[str, str]:
        """Return basic service health and environment status."""
        return {
            "status": "ok",
            "env": settings.app_env,
            "currency": settings.default_currency,
            "mock_speech_mode": str(settings.mock_speech_mode).lower(),
        }

    return application


app = create_app()
