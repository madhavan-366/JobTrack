"""FastAPI application entrypoint for JobTrack (REST API + Streamable HTTP MCP)."""

import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.api.v1.health import health_check
from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.rate_limit import SlidingWindowRateLimitMiddleware
from app.mcp_server.http_transport import create_authenticated_mcp_http_app
from app.mcp_server.server import mcp
from app.schemas.common import HealthResponse
from app.services.scheduler_service import BackgroundSchedulerRunner

request_logger = logging.getLogger("jobtrack.http")


class SecurityAndRequestLogMiddleware(BaseHTTPMiddleware):
    """Attach request IDs, security headers, and safe structured access logs."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        request_id = request.headers.get("x-request-id") or str(uuid4())
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000.0, 2)

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        request_logger.info(
            "%s %s -> %d (%.2fms) req_id=%s",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            request_id,
        )
        return response


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()
    configure_logging(settings.log_level)
    scheduler = BackgroundSchedulerRunner(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        scheduler.start()
        async with mcp.session_manager.run():
            try:
                yield
            finally:
                await scheduler.stop()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Multi-user AI-powered job discovery and resume-matching platform API.",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(
        SlidingWindowRateLimitMiddleware,
        requests_per_minute=settings.rate_limit_requests_per_minute,
        redis_url=settings.redis_url,
    )
    app.add_middleware(SecurityAndRequestLogMiddleware)

    register_exception_handlers(app)
    app.include_router(api_v1_router)
    app.mount("/mcp", create_authenticated_mcp_http_app())

    @app.get("/health", response_model=HealthResponse, tags=["Health"])
    async def root_health() -> HealthResponse:
        """Root health endpoint for Render and load-balancer checks."""
        return await health_check(settings=settings)

    return app


app = create_app()
