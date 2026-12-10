"""Base interface and registry for independent job platform adapters."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.schemas.job import JobSearchQuery, JobSourceStatusOut, NormalizedJobSchema


@dataclass(frozen=True)
class AdapterCapability:
    """Honest integration status and capability metadata for a job source."""

    slug: str
    name: str
    integration_type: str
    integration_status: str
    is_enabled: bool
    has_public_api: bool
    requires_partner_approval: bool
    official_docs_url: str | None
    notes: str

    def to_schema(self) -> JobSourceStatusOut:
        return JobSourceStatusOut(
            slug=self.slug,
            name=self.name,
            integration_type=self.integration_type,
            integration_status=self.integration_status,
            is_enabled=self.is_enabled,
            has_public_api=self.has_public_api,
            requires_partner_approval=self.requires_partner_approval,
            official_docs_url=self.official_docs_url,
            notes=self.notes,
        )


class BaseJobSourceAdapter(ABC):
    """Abstract contract every job platform adapter must implement."""

    capability: AdapterCapability

    @abstractmethod
    async def fetch_jobs(self, query: JobSearchQuery) -> list[NormalizedJobSchema]:
        """Fetch and normalize jobs using only permitted APIs or partner feeds."""


class AdapterRegistry:
    """Central registry of independent source adapters."""

    def __init__(self) -> None:
        self._adapters: dict[str, BaseJobSourceAdapter] = {}

    def register(self, adapter: BaseJobSourceAdapter) -> None:
        self._adapters[adapter.capability.slug] = adapter

    def get(self, slug: str) -> BaseJobSourceAdapter | None:
        return self._adapters.get(slug)

    def list_capabilities(self) -> list[JobSourceStatusOut]:
        return [adapter.capability.to_schema() for adapter in self._adapters.values()]
