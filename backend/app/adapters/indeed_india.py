"""Indeed India job source adapter scaffold (Job Sync Partner API / retired Publisher API)."""

from app.adapters.base import AdapterCapability, BaseJobSourceAdapter
from app.core.exceptions import PartnerAccessRequiredError
from app.schemas.job import JobSearchQuery, NormalizedJobSchema


class IndeedIndiaAdapter(BaseJobSourceAdapter):
    """Adapter placeholder for Indeed India."""

    capability = AdapterCapability(
        slug="indeed_india",
        name="Indeed India",
        integration_type="partner_graphql_api",
        integration_status="partner_approval_required",
        is_enabled=False,
        has_public_api=False,
        requires_partner_approval=True,
        official_docs_url="https://docs.indeed.com/job-sync-api/",
        notes=(
            "Indeed retired its legacy public Publisher job search API. "
            "Current official APIs (e.g., Indeed Job Sync API) require approved partner onboarding and OAuth 2.0."
        ),
    )

    async def fetch_jobs(self, query: JobSearchQuery) -> list[NormalizedJobSchema]:
        raise PartnerAccessRequiredError(
            self.capability.slug,
            "Indeed Publisher API is retired; partner onboarding via Indeed Partner Console is required.",
        )
