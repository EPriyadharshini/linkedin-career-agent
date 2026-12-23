"""Company-wise interview prep pack grounded in the candidate's real profile."""
from typing import List

from pydantic import BaseModel, ValidationError

from app.llm import ask_json
from app.profile import load_profile, profile_evidence


class PrepQuestion(BaseModel):
    question: str
    answer_outline: str


class PrepPack(BaseModel):
    intro_pitch: str
    core_topics: List[str]
    questions: List[PrepQuestion]


SYSTEM = """You create a concise interview prep pack for a fresher candidate.
Return JSON with exactly these keys:
intro_pitch (60-second "Tell me about yourself" pitch grounded in the profile),
core_topics (list of 5-8 CS/technical topics to revise for this role),
questions (list of 6-10 objects with {"question": str, "answer_outline": str} using ONLY the candidate's real projects and skills).
Rules:
- Use ONLY the provided profile facts, college, degree, projects, and skills.
- Never invent a project, tool, metric, or experience."""


def generate_prep_pack(
    company: str,
    role: str,
    jd_text: str = "",
    profile: dict | None = None,
) -> PrepPack:
    """Generate an interview prep pack for a target company and role."""
    if not role.strip():
        raise ValueError("Role is required.")
    profile = profile or load_profile()
    edu = profile.get("education", {})
    user = (
        f"Company: {company.strip() or 'Company'}\n"
        f"Role: {role.strip()}\n"
        f"JD excerpt:\n{(jd_text or '')[:2000]}\n\n"
        f"Name: {profile.get('name', 'Candidate')}\n"
        f"College: {edu.get('college', '')}\n"
        f"Degree: {edu.get('degree', '')}\n"
        f"{profile_evidence(profile)}"
    )
    for attempt in range(2):
        try:
            return PrepPack(**ask_json(SYSTEM, user, max_tokens=2000))
        except (ValueError, ValidationError) as exc:
            if attempt == 1:
                raise RuntimeError(f"Invalid prep pack JSON: {exc}") from exc
    raise RuntimeError("Failed to generate interview prep pack.")
