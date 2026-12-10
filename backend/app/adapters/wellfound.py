"""Wellfound job source adapter scaffold (ATS/partner integration only)."""

from app.adapters.base import AdapterCapability, BaseJobSourceAdapter
from app.core.exceptions import PartnerAccessRequiredError
from app.schemas.job import JobSearchQuery, NormalizedJobSchema


class WellfoundAdapter(BaseJobSourceAdapter):
    """Adapter placeholder for Wellfound (formerly AngelList Talent)."""

    capability = AdapterCapability(
        slug="wellfound",
        name="Wellfound",
        integration_type="ats_partner_feed",
        integration_status="partner_approval_required",
        is_enabled=False,
        has_public_api=False,
        requires_partner_approval=True,
        official_docs_url=None,
        notes=(
            "Wellfound does not provide a public job search REST API. "
            "Official integrations are limited to approved ATS partners."
        ),
    )

    async def fetch_jobs(self, query: JobSearchQuery) -> list[NormalizedJobSchema]:
        raise PartnerAccessRequiredError(
            self.capability.slug,
            "No public search API available; requires authorized ATS/partner feed.",
        )
