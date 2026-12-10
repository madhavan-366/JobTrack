"""Deterministic baseline matching combined with AI explanation hooks."""

from app.schemas.job import NormalizedJobSchema
from app.schemas.user import UserPreferencesIn


def compute_skill_overlap_score(
    candidate_skills: list[str],
    job: NormalizedJobSchema,
) -> tuple[float, list[str], list[str]]:
    """Compute case-insensitive skill overlap percentage, matched skills, and gaps."""
    candidate_map = {s.strip().lower(): s.strip() for s in candidate_skills if s.strip()}
    required_map = {s.strip().lower(): s.strip() for s in job.skills_required if s.strip()}

    if not required_map:
        return 0.0, [], []

    matched = [required_map[k] for k in required_map if k in candidate_map]
    missing = [required_map[k] for k in required_map if k not in candidate_map]
    score = round((len(matched) / len(required_map)) * 100.0, 2)
    return score, matched, missing


def compute_preference_alignment(
    preferences: UserPreferencesIn,
    job: NormalizedJobSchema,
) -> float:
    """Compute a 0-100 baseline alignment score against user preferences."""
    checks: list[bool] = []

    if preferences.work_modes and job.work_mode is not None:
        checks.append(job.work_mode in preferences.work_modes)
    if preferences.experience_levels and job.experience_level is not None:
        checks.append(job.experience_level in preferences.experience_levels)
    if preferences.employment_types and job.employment_type is not None:
        checks.append(job.employment_type in preferences.employment_types)
    if preferences.preferred_locations and job.location:
        loc_lower = job.location.lower()
        checks.append(any(pref.lower() in loc_lower for pref in preferences.preferred_locations))

    if not checks:
        return 0.0
    return round((sum(1 for ok in checks if ok) / len(checks)) * 100.0, 2)
