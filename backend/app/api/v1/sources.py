"""Job source capability registry endpoints (honest status, no fabricated listings)."""

from fastapi import APIRouter

from app.adapters.registry import build_default_adapter_registry
from app.schemas.job import JobSourceStatusOut

router = APIRouter(prefix="/sources", tags=["Job Sources"])

_registry = build_default_adapter_registry()


@router.get("", response_model=list[JobSourceStatusOut])
def list_job_sources() -> list[JobSourceStatusOut]:
    """Return all seven target job sources and their honest integration status."""
    return _registry.list_capabilities()
