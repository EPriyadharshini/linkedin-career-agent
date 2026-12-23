"""Application form Q&A helper: draft grounded answers for job portal questions."""
from pydantic import BaseModel, ValidationError

from app.llm import ask_json
from app.profile import load_profile, profile_evidence


class _Answer(BaseModel):
    answer: str


SYSTEM = """You draft concise, honest answers (60-120 words) to job application form questions.
Return JSON: {"answer": "..."}
Rules:
- Use ONLY the provided profile facts, college, degree, projects, and skills.
- Never invent a project, tool, metric, internship, or experience not in the profile.
- Keep the tone clear, direct, and ready for the candidate to review and copy."""


def draft_application_answer(
    question: str,
    company: str = "",
    role: str = "",
    profile: dict | None = None,
) -> str:
    """Draft a grounded answer for a job application form question."""
    q = (question or "").strip()
    if len(q) < 5:
        raise ValueError("Please enter a valid application question.")
    profile = profile or load_profile()
    edu = profile.get("education", {})
    user = (
        f"Company: {company.strip() or 'Company'}\n"
        f"Role: {role.strip() or 'Software Engineer'}\n"
        f"Question: {q}\n\n"
        f"Name: {profile.get('name', 'Candidate')}\n"
        f"College: {edu.get('college', '')}\n"
        f"Degree: {edu.get('degree', '')}\n"
        f"Batch: {edu.get('batch', '')}\n"
        f"{profile_evidence(profile)}"
    )
    for attempt in range(2):
        try:
            return _Answer(**ask_json(SYSTEM, user)).answer
        except (ValueError, ValidationError) as exc:
            if attempt == 1:
                raise RuntimeError(f"Invalid Q&A JSON: {exc}") from exc
    raise RuntimeError("Failed to draft application answer.")
