"""Supabase JWT authentication dependencies (supports ES256/RS256 JWKS and HS256)."""

from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient

from app.core.config import Settings, get_settings

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified user identity extracted from a Supabase Auth JWT."""

    user_id: UUID
    email: str | None = None
    role: str = "authenticated"


@lru_cache
def _get_jwk_client(jwks_url: str) -> PyJWKClient:
    """Return a cached PyJWKClient for Supabase asymmetric token verification."""
    return PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)


def verify_supabase_token(token: str, settings: Settings) -> dict:
    """Verify a Supabase JWT using JWKS (ES256/RS256) or HS256 secret fallback."""
    header = jwt.get_unverified_header(token)
    alg = header.get("alg", "")

    if alg in {"ES256", "RS256"}:
        if not settings.supabase_url:
            raise jwt.InvalidTokenError("SUPABASE_URL is required for JWKS verification.")
        jwks_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
        signing_key = _get_jwk_client(jwks_url).get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=[alg],
            audience="authenticated",
        )

    if alg == "HS256":
        if not settings.supabase_jwt_secret:
            raise jwt.InvalidTokenError("SUPABASE_JWT_SECRET is required for HS256 tokens.")
        return jwt.decode(
            token,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            audience="authenticated",
        )

    raise jwt.InvalidAlgorithmError(f"Unsupported JWT algorithm: {alg}")


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthenticatedUser:
    """Validate Supabase Bearer JWT and return the authenticated user context."""
    if not settings.is_auth_verifier_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured on this server.",
        )

    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication bearer token.",
        )

    try:
        payload = verify_supabase_token(credentials.credentials, settings)
        subject = payload.get("sub")
        if not subject:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token missing user subject claim.",
            )
        return AuthenticatedUser(
            user_id=UUID(subject),
            email=payload.get("email"),
            role=payload.get("role", "authenticated"),
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc
