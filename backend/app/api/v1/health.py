"""Health and readiness endpoint for JobTrack backend."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.core.rate_limit import check_redis_connectivity
from app.db.session import check_database_connectivity
from app.schemas.common import HealthResponse, ServiceStatus
from app.services.storage.supabase_storage import SupabaseResumeStorage

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    """Return service health and dependency configuration readiness without exposing secrets."""
    _, db_status = check_database_connectivity()
    _, storage_status = SupabaseResumeStorage(settings).check_bucket_status()
    _, redis_status = await check_redis_connectivity(settings.redis_url)

    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(UTC),
        dependencies={
            "database": ServiceStatus(
                configured=settings.is_database_configured,
                status=db_status,
            ),
            "supabase_auth": ServiceStatus(
                configured=settings.is_supabase_configured,
                status="configured" if settings.is_supabase_configured else "not_configured",
            ),
            "supabase_storage": ServiceStatus(
                configured=settings.is_supabase_admin_configured,
                status=storage_status,
            ),
            "gemini_ai": ServiceStatus(
                configured=settings.is_gemini_configured,
                status="configured" if settings.is_gemini_configured else "not_configured",
            ),
            "redis": ServiceStatus(
                configured=settings.is_redis_configured,
                status=redis_status,
            ),
            "email": ServiceStatus(
                configured=settings.is_email_ready,
                status=(
                    f"verified:{settings.email_provider}"
                    if settings.is_email_ready
                    else "not_verified"
                ),
            ),
        },
    )
