"""JWT-authenticated ASGI wrapper for JobTrack's Streamable HTTP MCP transport."""

from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import get_settings
from app.mcp_server.server import mcp
from app.services.mcp_context import mcp_authenticated_user, parse_user_from_token


class AuthenticatedMCPASGIApp:
    """Wraps MCP Streamable HTTP Starlette app with mandatory Supabase JWT auth."""

    def __init__(self, inner_app: ASGIApp) -> None:
        self._inner = inner_app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._inner(scope, receive, send)
            return

        settings = get_settings()
        if not settings.is_auth_verifier_configured:
            resp = JSONResponse(
                status_code=503,
                content={"error": {"code": "auth_not_configured", "message": "Auth not configured."}},
            )
            await resp(scope, receive, send)
            return

        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        auth_header = headers.get("authorization", "")
        if not auth_header.lower().startswith("bearer "):
            resp = JSONResponse(
                status_code=401,
                content={
                    "error": {
                        "code": "missing_bearer_token",
                        "message": "Authorization: Bearer <token> is required for MCP access.",
                    }
                },
            )
            await resp(scope, receive, send)
            return

        try:
            user = parse_user_from_token(auth_header, settings)
        except ValueError as exc:
            resp = JSONResponse(
                status_code=401,
                content={"error": {"code": "invalid_token", "message": str(exc)}},
            )
            await resp(scope, receive, send)
            return

        token_ctx = mcp_authenticated_user.set(user)
        try:
            await self._inner(scope, receive, send)
        finally:
            mcp_authenticated_user.reset(token_ctx)


def create_authenticated_mcp_http_app() -> AuthenticatedMCPASGIApp:
    """Build the stateless Streamable HTTP MCP app mounted at `/mcp`."""
    starlette_app = mcp.streamable_http_app(
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
        # FastAPI CORS + mandatory JWT Bearer auth enforce access control across Render/local hosts
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    return AuthenticatedMCPASGIApp(starlette_app)
