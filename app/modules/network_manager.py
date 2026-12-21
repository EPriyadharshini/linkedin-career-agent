"""Network manager: draft grounded LinkedIn connection notes and follow-up DMs."""
from pydantic import BaseModel, ValidationError

from app.llm import ask_json
from app.profile import load_profile, profile_evidence


class OutreachDraft(BaseModel):
    connection_note: str
    follow_up_dm: str


SYSTEM = """You write short, polite LinkedIn outreach messages for a student.
Return JSON with exactly these keys:
connection_note (string, max 280 characters, for a LinkedIn connection request),
follow_up_dm (string, 60-100 words, polite message after connecting).
Rules:
- Use ONLY the provided profile facts, projects, and skills.
- Never invent a college, degree, project, tool, or experience.
- Be concise, respectful, and specific to the target company and role."""


def generate_outreach(
    company: str,
    role: str,
    contact_role: str = "Recruiter",
    profile: dict | None = None,
) -> OutreachDraft:
    """Generate a LinkedIn connection note and follow-up DM grounded in the profile."""
    if not company.strip() or not role.strip():
        raise ValueError("Company and role are required.")
    profile = profile or load_profile()
    edu = profile.get("education", {})
    user = (
        f"Target company: {company.strip()}\n"
        f"Target role: {role.strip()}\n"
        f"Contact role: {contact_role.strip()}\n"
        f"Name: {profile.get('name', 'Candidate')}\n"
        f"College: {edu.get('college', '')}\n"
        f"Degree: {edu.get('degree', '')}\n\n"
        f"Profile evidence:\n{profile_evidence(profile)}"
    )
    for attempt in range(2):
        try:
            draft = OutreachDraft(**ask_json(SYSTEM, user))
            draft.connection_note = draft.connection_note[:300]
            return draft
        except (ValueError, ValidationError) as exc:
            if attempt == 1:
                raise RuntimeError(f"Invalid outreach JSON: {exc}") from exc


if __name__ == "__main__":
    res = generate_outreach("Capgemini", "Software Engineer (Fresher)", "Recruiter")
    print("Connection note:\n", res.connection_note)
    print("\nFollow-up DM:\n", res.follow_up_dm)
