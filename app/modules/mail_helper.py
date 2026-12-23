"""Mail helper: classify recruiter/job-alert emails and draft replies (never auto-sends)."""
from pydantic import BaseModel, ValidationError

from app.llm import ask_json
from app.profile import load_profile, profile_evidence


class MailDraft(BaseModel):
    category: str  # recruiter / job_alert / interview_invite / other
    summary: str
    reply_draft: str


SYSTEM = """You classify a job-related email and draft a polite reply.
Return JSON: {"category": "recruiter|job_alert|interview_invite|other", "summary": str, "reply_draft": str}
Rules:
- Use ONLY the provided profile facts. Never invent skills, projects, or availability.
- Keep reply_draft concise and ready for the user to review and send manually."""


def analyze_email(subject: str, body: str, profile: dict | None = None) -> MailDraft:
    """Classify an email and draft a grounded reply (read/draft only, never sends)."""
    if not (subject or "").strip() and not (body or "").strip():
        raise ValueError("Email subject or body is required.")
    profile = profile or load_profile()
    user = (
        f"Subject: {subject.strip()}\n"
        f"Body:\n{(body or '').strip()[:3000]}\n\n"
        f"Candidate: {profile.get('name', 'Candidate')}\n"
        f"{profile_evidence(profile)}"
    )
    for attempt in range(2):
        try:
            return MailDraft(**ask_json(SYSTEM, user))
        except (ValueError, ValidationError) as exc:
            if attempt == 1:
                raise RuntimeError(f"Invalid mail draft JSON: {exc}") from exc
    raise RuntimeError("Failed to analyze email.")
