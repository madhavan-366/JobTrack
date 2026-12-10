"""Foundit job source adapter scaffold (commercial ATS/partner API required)."""

from app.adapters.base import AdapterCapability, BaseJobSourceAdapter
from app.core.exceptions import PartnerAccessRequiredError
from app.schemas.job import JobSearchQuery, NormalizedJobSchema


class FounditAdapter(BaseJobSourceAdapter):
    """Adapter placeholder for Foundit (formerly Monster India)."""

    capability = AdapterCapability(
        slug="foundit",
        name="Foundit",
        integration_type="enterprise_partner_api",
        integration_status="partner_approval_required",
        is_enabled=False,
        has_public_api=False,
        requires_partner_approval=True,
        official_docs_url=None,
        notes=(
            "Foundit does not offer a public developer job search API. "
            "Integrations are restricted to commercial ATS/enterprise partnerships."
        ),
    )

    async def fetch_jobs(self, query: JobSearchQuery) -> list[NormalizedJobSchema]:
        raise PartnerAccessRequiredError(
            self.capability.slug,
            "Requires official Foundit enterprise/ATS partner provisioning.",
        )
