"""Default registry assembling all planned and active job platform adapters."""

from app.adapters.apna import ApnaAdapter
from app.adapters.base import AdapterRegistry
from app.adapters.foundit import FounditAdapter
from app.adapters.greenhouse import GreenhouseAdapter
from app.adapters.indeed_india import IndeedIndiaAdapter
from app.adapters.jobright import JobrightAdapter
from app.adapters.lever import LeverAdapter
from app.adapters.linkedin import LinkedInAdapter
from app.adapters.naukri import NaukriAdapter
from app.adapters.wellfound import WellfoundAdapter


def build_default_adapter_registry() -> AdapterRegistry:
    """Instantiate the registry with active public ATS adapters and partner-gated sources."""
    registry = AdapterRegistry()
    for adapter in (
        GreenhouseAdapter(),
        LeverAdapter(),
        NaukriAdapter(),
        LinkedInAdapter(),
        FounditAdapter(),
        IndeedIndiaAdapter(),
        ApnaAdapter(),
        WellfoundAdapter(),
        JobrightAdapter(),
    ):
        registry.register(adapter)
    return registry
