"""Compliant public Greenhouse Job Board API adapter."""

from datetime import datetime

import httpx

from app.adapters.base import AdapterCapability, BaseJobSourceAdapter
from app.adapters.helpers import (
    infer_employment_type,
    infer_experience_level,
    infer_skills,
    infer_work_mode,
    strip_html,
)
from app.core.exceptions import JobTrackError
from app.schemas.job import JobSearchQuery, NormalizedJobSchema
from app.services.normalization.normalizer import build_normalized_job


class GreenhouseAdapter(BaseJobSourceAdapter):
    """Fetches public company job boards using Greenhouse's official Job Board JSON API."""

    capability = AdapterCapability(
        slug="greenhouse",
        name="Greenhouse ATS",
        integration_type="public_ats_api",
        integration_status="active",
        is_enabled=True,
        has_public_api=True,
        requires_partner_approval=False,
        official_docs_url="https://developers.greenhouse.io/job-board.html",
        notes=(
            "Uses the official public Greenhouse Job Board JSON API "
            "(boards-api.greenhouse.io) for participating companies."
        ),
    )

    async def fetch_board_jobs(self, board_token: str, limit: int = 25) -> list[NormalizedJobSchema]:
        """Fetch and normalize jobs for a public Greenhouse board token."""
        url = f"https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(url, params={"content": "true"})
        except httpx.HTTPError as exc:
            raise JobTrackError(
                f"Failed to connect to Greenhouse board '{board_token}': {exc}",
                code="ats_network_error",
                status_code=502,
            ) from exc

        if resp.status_code == 404:
            raise JobTrackError(
                f"Greenhouse board '{board_token}' was not found.",
                code="ats_board_not_found",
                status_code=404,
            )
        if resp.status_code >= 400:
            raise JobTrackError(
                f"Greenhouse API returned status {resp.status_code}.",
                code="ats_upstream_error",
                status_code=502,
            )

        payload = resp.json()
        raw_jobs = payload.get("jobs", [])[:limit]
        normalized: list[NormalizedJobSchema] = []

        for item in raw_jobs:
            title = (item.get("title") or "").strip()
            apply_url = (item.get("absolute_url") or "").strip()
            ext_id = str(item.get("id") or "")
            if not title or not apply_url or not ext_id:
                continue

            location = ((item.get("location") or {}).get("name") or "").strip() or None
            description = strip_html(item.get("content") or "") or title
            emp_type = infer_employment_type(title)
            exp_level = infer_experience_level(title, emp_type)
            work_mode = infer_work_mode(f"{title} {location or ''} {description[:400]}")
            skills = infer_skills(f"{title}\n{description}")

            posted_at = None
            raw_updated = item.get("updated_at")
            if raw_updated:
                try:
                    posted_at = datetime.fromisoformat(raw_updated)
                except ValueError:
                    posted_at = None

            job = build_normalized_job(
                source_slug=self.capability.slug,
                external_job_id=f"{board_token}:{ext_id}",
                title=title,
                company_name=board_token.replace("-", " ").title(),
                location=location,
                work_mode=work_mode,
                experience_level=exp_level,
                employment_type=emp_type,
                skills_required=skills,
                description=description,
                apply_url=apply_url,
                raw_metadata={"board_token": board_token, "greenhouse_id": ext_id},
            )
            job.posted_at = posted_at
            normalized.append(job)

        return normalized

    async def fetch_jobs(self, query: JobSearchQuery) -> list[NormalizedJobSchema]:
        """Board token must be provided via sync-ats; generic un-scoped fetch is empty."""
        _ = query
        return []
