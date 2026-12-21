"""Post planner: draft grounded LinkedIn posts from the user's real profile."""
from typing import List

from pydantic import BaseModel, ValidationError

from app.llm import ask_json
from app.profile import load_profile, profile_evidence


class PostDraft(BaseModel):
    topic: str
    hook: str
    body: str
    hashtags: List[str]


SYSTEM = """You write a concise, authentic LinkedIn post for a B.Tech AI & Data Science student.
Return JSON with exactly these keys:
topic (string), hook (1-line opening), body (80-140 words, clear and practical),
hashtags (list of 3-5 relevant hashtags).
Rules:
- Use ONLY the provided profile facts, projects, and skills.
- Never invent a college, degree, project, tool, metric, or experience.
- Keep the tone natural and helpful, with no clichés."""


def generate_post(topic: str, profile: dict | None = None) -> PostDraft:
    """Generate a LinkedIn post draft grounded in the candidate's profile."""
    if not topic or not topic.strip():
        raise ValueError("Topic cannot be empty.")
    profile = profile or load_profile()
    edu = profile.get("education", {})
    user = (
        f"Topic: {topic.strip()}\n"
        f"Name: {profile.get('name', 'Candidate')}\n"
        f"College: {edu.get('college', '')}\n"
        f"Degree: {edu.get('degree', '')}\n\n"
        f"Profile evidence:\n{profile_evidence(profile)}"
    )
    for attempt in range(2):
        try:
            return PostDraft(**ask_json(SYSTEM, user))
        except (ValueError, ValidationError) as exc:
            if attempt == 1:
                raise RuntimeError(f"Invalid post draft JSON: {exc}") from exc


if __name__ == "__main__":
    draft = generate_post("What I learned building TestGen with Python and Gemini API")
    print(draft.model_dump_json(indent=2))
