"""Resume ATS & keyword check plus grounded project bullet tailoring."""
import re
from typing import Dict, List

from pydantic import BaseModel, ValidationError

from app.llm import ask_json
from app.modules.jd_parser import ParsedJD
from app.profile import load_profile, profile_evidence


class ResumeCheckResult(BaseModel):
    matched_keywords: List[str]
    missing_keywords: List[str]
    ats_warnings: List[str]
    tailored_bullets: Dict[str, List[str]]


SYSTEM = """You tailor existing project resume bullets to emphasize keywords from a job description.
Return JSON: {"tailored_bullets": {"Project Name": ["bullet 1", "bullet 2"]}}
Rules:
- Use ONLY the provided project names, tech, and highlights from profile.json.
- Never invent a project, tool, metric, or responsibility not in the profile.
- Keep each bullet concise (1 line, action-oriented)."""


def redact_pii(text: str) -> str:
    """Redact emails and phone numbers before sending text to external LLMs."""
    out = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[EMAIL]", text or "")
    out = re.sub(r"(\+?\d[\d\s\-()]{7,}\d)", "[PHONE]", out)
    return out


def _ats_checks(resume_text: str) -> List[str]:
    warnings = []
    words = len(resume_text.split())
    if words < 100:
        warnings.append("Resume text looks short (< 100 words).")
    if words > 900:
        warnings.append("Resume text is long (> 900 words); consider keeping it to 1 page for fresher roles.")
    if "@" not in resume_text:
        warnings.append("No email address detected.")
    if "github" not in resume_text.lower():
        warnings.append("No GitHub link/mention detected.")
    return warnings


def check_resume(resume_text: str, jd: ParsedJD, profile: dict | None = None) -> ResumeCheckResult:
    """Compare resume text against a ParsedJD and tailor real project bullets."""
    cleaned = (resume_text or "").strip()
    if len(cleaned) < 30:
        raise ValueError("Resume text is too short (minimum 30 characters).")

    profile = profile or load_profile()
    lower_res = cleaned.lower()
    all_skills = jd.required_skills + jd.nice_to_have_skills
    matched = [s for s in all_skills if s.lower() in lower_res]
    missing = [s for s in all_skills if s.lower() not in lower_res]
    warnings = _ats_checks(cleaned)

    user = (
        f"Target role: {jd.role}\n"
        f"JD skills: {', '.join(all_skills)}\n\n"
        f"Real profile projects & evidence:\n{profile_evidence(profile)}"
    )
    tailored: Dict[str, List[str]] = {}
    for attempt in range(2):
        try:
            data = ask_json(SYSTEM, user)
            tailored = data.get("tailored_bullets", {})
            break
        except (ValueError, ValidationError) as exc:
            if attempt == 1:
                raise RuntimeError(f"Invalid bullet tailoring JSON: {exc}") from exc

    return ResumeCheckResult(
        matched_keywords=matched,
        missing_keywords=missing,
        ats_warnings=warnings,
        tailored_bullets=tailored,
    )
