"""Shared pagination, health, and response envelope schemas."""

from datetime import datetime

from pydantic import BaseModel, Field


class PaginationMeta(BaseModel):
    """Standard pagination metadata for list endpoints."""

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    total_items: int = Field(default=0, ge=0)
    total_pages: int = Field(default=0, ge=0)


class PaginatedResponse[T](BaseModel):
    """Generic paginated response wrapper."""

    items: list[T]
    pagination: PaginationMeta


class ServiceStatus(BaseModel):
    """Readiness status for an external dependency."""

    configured: bool
    status: str


class HealthResponse(BaseModel):
    """Backend health and configuration readiness payload."""

    status: str
    service: str
    version: str
    environment: str
    timestamp: datetime
    dependencies: dict[str, ServiceStatus]
