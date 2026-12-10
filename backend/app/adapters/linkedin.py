"""LinkedIn job source adapter scaffold (Talent Solutions Partner API required)."""

from app.adapters.base import AdapterCapability, BaseJobSourceAdapter
from app.core.exceptions import PartnerAccessRequiredError
from app.schemas.job import JobSearchQuery, NormalizedJobSchema


class LinkedInAdapter(BaseJobSourceAdapter):
    """Adapter placeholder for LinkedIn Talent Solutions."""

    capability = AdapterCapability(
        slug="linkedin",
        name="LinkedIn",
        integration_type="partner_oauth_api",
        integration_status="partner_approval_required",
        is_enabled=False,
        has_public_api=False,
        requires_partner_approval=True,
        official_docs_url="https://learn.microsoft.com/en-us/linkedin/talent/job-postings/overview",
        notes=(
            "LinkedIn retired public job search endpoints. Official programmatic access requires "
            "LinkedIn Talent Solutions Partner approval and OAuth 2.0 partner provisioning."
        ),
    )

    async def fetch_jobs(self, query: JobSearchQuery) -> list[NormalizedJobSchema]:
        raise PartnerAccessRequiredError(
            self.capability.slug,
            "Requires approved LinkedIn Talent Solutions Partner credentials.",
        )
