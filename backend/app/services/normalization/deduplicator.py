"""Cross-platform duplicate job detection utilities."""

import hashlib
import re


def _normalize_token(value: str | None) -> str:
    """Lowercase, strip punctuation, and collapse whitespace for stable matching."""
    if not value:
        return ""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", value.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def compute_job_fingerprint(
    title: str,
    company_name: str,
    location: str | None = None,
) -> str:
    """Compute a deterministic SHA-256 fingerprint for cross-platform deduplication.

    Jobs reposted across Naukri, LinkedIn, Indeed India, etc. with identical
    normalized (company, title, city/location) map to the same fingerprint so
    they can be linked to a canonical job record in Phase 2.
    """
    normalized_company = _normalize_token(company_name)
    normalized_title = _normalize_token(title)
    normalized_location = _normalize_token(location).split(" ")[0] if location else ""
    payload = f"{normalized_company}|{normalized_title}|{normalized_location}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
