"""Apna job source adapter scaffold (no public developer API)."""

from app.adapters.base import AdapterCapability, BaseJobSourceAdapter
from app.core.exceptions import PartnerAccessRequiredError
from app.schemas.job import JobSearchQuery, NormalizedJobSchema


class ApnaAdapter(BaseJobSourceAdapter):
    """Adapter placeholder for Apna."""

    capability = AdapterCapability(
        slug="apna",
        name="Apna",
        integration_type="enterprise_partner_api",
        integration_status="partner_approval_required",
        is_enabled=False,
        has_public_api=False,
        requires_partner_approval=True,
        official_docs_url=None,
        notes=(
            "Apna does not publish a self-serve public job search API. "
            "Integration depends on direct B2B/partner API authorization."
        ),
    )

    async def fetch_jobs(self, query: JobSearchQuery) -> list[NormalizedJobSchema]:
        raise PartnerAccessRequiredError(
            self.capability.slug,
            "Requires direct Apna B2B partner authorization.",
        )
