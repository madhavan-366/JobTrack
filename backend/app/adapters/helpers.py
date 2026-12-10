"""Text extraction and inference helpers for permitted ATS job payloads."""

import html
import re

from app.schemas.user import EmploymentType, ExperienceLevel, WorkMode

COMMON_SKILLS = [
    "Python",
    "FastAPI",
    "Django",
    "Flask",
    "JavaScript",
    "TypeScript",
    "React",
    "Next.js",
    "Node.js",
    "PostgreSQL",
    "SQL",
    "MongoDB",
    "Redis",
    "Docker",
    "Kubernetes",
    "AWS",
    "GCP",
    "Azure",
    "Go",
    "Java",
    "C++",
    "GraphQL",
    "REST",
    "Tailwind",
    "Git",
    "Linux",
    "CI/CD",
    "Terraform",
    "Machine Learning",
    "PyTorch",
]


def strip_html(raw_html: str) -> str:
    """Convert HTML job descriptions into clean readable plain text."""
    unescaped = html.unescape(raw_html or "")
    text = re.sub(r"<(br|p|div|li|tr|h[1-6])[^>]*>", "\n", unescaped, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def infer_skills(text: str) -> list[str]:
    """Extract canonical skill tokens mentioned in a job title/description."""
    if not text:
        return []
    found: list[str] = []
    for skill in COMMON_SKILLS:
        pattern = rf"(?<![a-zA-Z0-9]){re.escape(skill)}(?![a-zA-Z0-9])"
        if re.search(pattern, text, flags=re.IGNORECASE):
            found.append(skill)
    return found


def infer_work_mode(text: str) -> WorkMode | None:
    lower = (text or "").lower()
    if "remote" in lower:
        return WorkMode.REMOTE
    if "hybrid" in lower:
        return WorkMode.HYBRID
    if "onsite" in lower or "on-site" in lower or "in-office" in lower:
        return WorkMode.ONSITE
    return None


def infer_employment_type(title: str, commitment: str = "") -> EmploymentType:
    combined = f"{title} {commitment}".lower()
    if "intern" in combined:
        return EmploymentType.INTERNSHIP
    return EmploymentType.FULL_TIME


def infer_experience_level(title: str, employment_type: EmploymentType) -> ExperienceLevel:
    lower = (title or "").lower()
    if employment_type == EmploymentType.INTERNSHIP or "intern" in lower:
        return ExperienceLevel.INTERNSHIP
    if any(tok in lower for tok in ("fresher", "junior", "entry", "graduate", "new grad", "associate")):
        return ExperienceLevel.FRESHER
    return ExperienceLevel.EXPERIENCED
