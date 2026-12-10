"""Jobright job source adapter scaffold (no public developer API)."""

from app.adapters.base import AdapterCapability, BaseJobSourceAdapter
from app.core.exceptions import PartnerAccessRequiredError
from app.schemas.job import JobSearchQuery, NormalizedJobSchema


class JobrightAdapter(BaseJobSourceAdapter):
    """Adapter placeholder for Jobright."""

    capability = AdapterCapability(
        slug="jobright",
        name="Jobright",
        integration_type="no_public_api",
        integration_status="partner_approval_required",
        is_enabled=False,
        has_public_api=False,
        requires_partner_approval=True,
        official_docs_url=None,
        notes=(
            "Jobright is a consumer AI job copilot without a public developer API. "
            "Jobs from Jobright can only be tracked via authorized feeds or user-imported links."
        ),
    )

    async def fetch_jobs(self, query: JobSearchQuery) -> list[NormalizedJobSchema]:
        raise PartnerAccessRequiredError(
            self.capability.slug,
            "Jobright does not offer a public developer API.",
        )
