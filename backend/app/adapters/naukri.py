"""Naukri job source adapter scaffold (commercial/ATS partner integration required)."""

from app.adapters.base import AdapterCapability, BaseJobSourceAdapter
from app.core.exceptions import PartnerAccessRequiredError
from app.schemas.job import JobSearchQuery, NormalizedJobSchema


class NaukriAdapter(BaseJobSourceAdapter):
    """Adapter placeholder for Naukri (Info Edge)."""

    capability = AdapterCapability(
        slug="naukri",
        name="Naukri",
        integration_type="enterprise_partner_api",
        integration_status="partner_approval_required",
        is_enabled=False,
        has_public_api=False,
        requires_partner_approval=True,
        official_docs_url=None,
        notes=(
            "Naukri does not provide a public self-serve job search API. "
            "Permitted integration requires an official Info Edge / Naukri enterprise or ATS partner agreement."
        ),
    )

    async def fetch_jobs(self, query: JobSearchQuery) -> list[NormalizedJobSchema]:
        raise PartnerAccessRequiredError(
            self.capability.slug,
            "Requires official Naukri enterprise/ATS partner credentials; unauthorized scraping is disabled.",
        )
