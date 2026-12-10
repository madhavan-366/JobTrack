"""Compliant public Lever Postings API adapter."""

from datetime import UTC, datetime

import httpx

from app.adapters.base import AdapterCapability, BaseJobSourceAdapter
from app.adapters.helpers import (
    infer_employment_type,
    infer_experience_level,
    infer_skills,
    infer_work_mode,
)
from app.core.exceptions import JobTrackError
from app.schemas.job import JobSearchQuery, NormalizedJobSchema
from app.schemas.user import WorkMode
from app.services.normalization.normalizer import build_normalized_job


class LeverAdapter(BaseJobSourceAdapter):
    """Fetches public company job boards using Lever's official Postings JSON API."""

    capability = AdapterCapability(
        slug="lever",
        name="Lever ATS",
        integration_type="public_ats_api",
        integration_status="active",
        is_enabled=True,
        has_public_api=True,
        requires_partner_approval=False,
        official_docs_url="https://hire.lever.co/developer/postings",
        notes=(
            "Uses the official public Lever Postings JSON API (api.lever.co/v0/postings) "
            "for participating companies."
        ),
    )

    async def fetch_board_jobs(self, board_token: str, limit: int = 25) -> list[NormalizedJobSchema]:
        """Fetch and normalize jobs for a public Lever company slug."""
        url = f"https://api.lever.co/v0/postings/{board_token}"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(url, params={"mode": "json"})
        except httpx.HTTPError as exc:
            raise JobTrackError(
                f"Failed to connect to Lever board '{board_token}': {exc}",
                code="ats_network_error",
                status_code=502,
            ) from exc

        if resp.status_code == 404:
            raise JobTrackError(
                f"Lever board '{board_token}' was not found.",
                code="ats_board_not_found",
                status_code=404,
            )
        if resp.status_code >= 400:
            raise JobTrackError(
                f"Lever API returned status {resp.status_code}.",
                code="ats_upstream_error",
                status_code=502,
            )

        raw_jobs = resp.json()
        if not isinstance(raw_jobs, list):
            return []

        normalized: list[NormalizedJobSchema] = []
        for item in raw_jobs[:limit]:
            title = (item.get("text") or "").strip()
            apply_url = (item.get("hostedUrl") or item.get("applyUrl") or "").strip()
            ext_id = str(item.get("id") or "")
            if not title or not apply_url or not ext_id:
                continue

            categories = item.get("categories") or {}
            location = (categories.get("location") or "").strip() or None
            commitment = (categories.get("commitment") or "").strip()

            list_sections = "\n".join(
                f"{sec.get('text', '')}\n{sec.get('content', '')}"
                for sec in (item.get("lists") or [])
            )
            description = (
                (item.get("descriptionPlain") or "").strip()
                or (item.get("description") or "").strip()
                or title
            )
            if list_sections.strip():
                description = f"{description}\n\n{list_sections.strip()}"

            workplace = (item.get("workplaceType") or "").lower()
            work_mode = None
            if workplace in {"remote", "hybrid", "onsite"}:
                work_mode = WorkMode(workplace)
            else:
                work_mode = infer_work_mode(f"{title} {location or ''}")

            emp_type = infer_employment_type(title, commitment)
            exp_level = infer_experience_level(title, emp_type)
            skills = infer_skills(f"{title}\n{description}")

            posted_at = None
            created_ms = item.get("createdAt")
            if isinstance(created_ms, (int, float)):
                posted_at = datetime.fromtimestamp(created_ms / 1000.0, tz=UTC)

            job = build_normalized_job(
                source_slug=self.capability.slug,
                external_job_id=f"{board_token}:{ext_id}",
                title=title,
                company_name=board_token.replace("-", " ").title(),
                location=location,
                work_mode=work_mode,
                experience_level=exp_level,
                employment_type=emp_type,
                industry=categories.get("team"),
                skills_required=skills,
                description=description,
                apply_url=apply_url,
                raw_metadata={"board_token": board_token, "lever_id": ext_id},
            )
            job.posted_at = posted_at
            normalized.append(job)

        return normalized

    async def fetch_jobs(self, query: JobSearchQuery) -> list[NormalizedJobSchema]:
        _ = query
        return []
