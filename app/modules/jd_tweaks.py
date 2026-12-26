"""Step 3 of the JD workflow: suggest profile tweaks and draft a cover note."""
import html
import re
from typing import List

from pydantic import BaseModel, ValidationError

from app.llm import ask_json
from app.modules.jd_parser import ParsedJD
from app.modules.match_score import MatchResult
from app.profile import load_profile, profile_evidence


class Tweaks(BaseModel):
    headline_suggestion: str
    about_additions: List[str]
    projects_to_feature: List[str]
    skills_to_highlight: List[str]
    learn_next: List[str]


class _CoverNote(BaseModel):
    cover_note: str
    evidence_titles: List[str] = []


TWEAKS_SYSTEM = """You suggest honest LinkedIn profile tweaks for a specific job description.
Return JSON with exactly these keys:
headline_suggestion (string, max 220 characters, based on the current headline and this JD),
about_additions (list of 2-3 short lines the user could add to About),
projects_to_feature (list of project names from the profile most relevant to this JD),
skills_to_highlight (list of matched skills worth showing first),
learn_next (list of missing skills with one short learning suggestion each).
Rules:
- Use ONLY the provided profile facts.
- Never invent a college, degree, project, tool, or responsibility.
- Do not describe a project beyond its listed highlights.
- Never claim or imply any missing skill. For missing skills, only suggest what to learn in learn_next."""

COVER_SYSTEM = """You write a short, simple, professional cover note (100-150 words).
Return JSON: {"cover_note": "...", "evidence_titles": ["..."]}
Rules:
- Address it to the company and role from the JD.
- Use ONLY the provided identity facts and retrieved evidence chunks.
- Mention the candidate's exact college name and exact degree string from the profile.
- Mention 2 relevant real projects from the retrieved chunks by exact name, and describe each project ONLY using its exact listed highlights—never invent or alter what a project does.
- Cite the chunk titles you used in evidence_titles.
- Mention matched skills only; never invent a college, degree, project, tool, or responsibility.
- No clichés. Sign with the candidate's name from the profile."""


def _full_profile_facts(profile: dict) -> str:
    """Format complete profile facts (name, education, batch, projects) for prompts."""
    edu = profile.get("education", {})
    batch = edu.get("batch", "")
    lines = [
        f"Name: {profile.get('name', 'Candidate')}",
        f"College: {edu.get('college', '')}",
        f"Degree: {edu.get('degree', '')}",
        f"Batch: {batch}",
        profile_evidence(profile),
    ]
    return "\n".join(lines)


def _check_tweaks_grounding(tweaks: Tweaks, profile: dict) -> None:
    """Verify projects_to_feature only contains real profile project names."""
    valid_projects = {p["name"] for p in profile.get("projects", [])}
    invalid = [p for p in tweaks.projects_to_feature if p not in valid_projects]
    if invalid:
        raise ValueError(f"Unlisted project(s) in tweaks: {', '.join(invalid)}")


def _check_cover_grounding(cover_note: str, profile: dict) -> None:
    """Verify cover note mentions real profile college/degree and at least one real project."""
    edu = profile.get("education", {})
    college = edu.get("college", "")
    degree = edu.get("degree", "")
    if college and college.lower() not in cover_note.lower():
        raise ValueError(f"Cover note missing profile college: {college}")
    if degree and degree.lower() not in cover_note.lower():
        raise ValueError(f"Cover note missing profile degree: {degree}")
    project_names = [p["name"] for p in profile.get("projects", [])]
    if project_names and not any(name.lower() in cover_note.lower() for name in project_names):
        raise ValueError("Cover note must mention real project(s) from the profile.")
    # Reject known fabricated project descriptions not present in profile highlights
    all_highlights = " ".join(
        h.lower() for p in profile.get("projects", []) for h in p.get("highlights", [])
    )
    for p in profile.get("projects", []):
        if p["name"].lower() in cover_note.lower():
            # Ensure at least one key term from the project's highlights appears
            terms = [w.strip(".,()") for w in " ".join(p.get("highlights", [])).lower().split() if len(w) > 4]
            if terms and not any(t in cover_note.lower() for t in terms):
                raise ValueError(f"Cover note description of {p['name']} is not supported by its highlights.")
            if "content and artifact" in cover_note.lower() and "content and artifact" not in all_highlights:
                raise ValueError("Cover note contains unsupported project description.")


def _ask_validated(system: str, user: str, model_cls, check_fn=None):
    """Call ask_json, validate with Pydantic and check_fn, retrying once on failure."""
    for attempt in range(2):
        try:
            obj = model_cls(**ask_json(system, user))
            if check_fn:
                check_fn(obj)
            return obj
        except (ValueError, ValidationError) as exc:
            if attempt == 1:
                raise RuntimeError(f"Grounding/validation failed: {exc}") from exc


def generate_tweaks(jd: ParsedJD, match: MatchResult, profile: dict) -> Tweaks:
    """Generate profile tweak suggestions grounded in the candidate's profile."""
    matched = [c.skill for c in match.required + match.nice_to_have if c.matched]
    missing = match.missing_required + match.missing_nice
    user = (
        f"Current headline: {profile['linkedin']['headline']}\n"
        f"Current about: {profile['linkedin']['about']}\n\n"
        f"Profile facts:\n{_full_profile_facts(profile)}\n\n"
        f"JD: {jd.company or 'Company'} - {jd.role}\n"
        f"Matched skills: {', '.join(matched) or 'None'}\n"
        f"Missing skills: {', '.join(missing) or 'None'}"
    )
    tweaks = _ask_validated(
        TWEAKS_SYSTEM, user, Tweaks, lambda t: _check_tweaks_grounding(t, profile)
    )
    tweaks.headline_suggestion = tweaks.headline_suggestion[:220]
    return tweaks


def _retrieve_evidence(jd: ParsedJD, profile: dict) -> tuple[str, list[str]]:
    """Retrieve top-k chunks (at least 2 project chunks when available) from the RAG store."""
    try:
        from app.rag.store import index_knowledge, search

        index_knowledge(profile=profile)
        query = f"{jd.role} {' '.join(jd.required_skills)} {' '.join(jd.responsibilities)}".strip()
        proj_chunks = search(query, k=2, type="project")
        other_chunks = search(query, k=4)
        seen = {c["title"] for c in proj_chunks}
        combined = list(proj_chunks)
        for c in other_chunks:
            if c["title"] not in seen and len(combined) < 4:
                combined.append(c)
                seen.add(c["title"])
        if combined:
            text = "\n\n".join(f"[{c['title']} ({c['type']})]\n{c['text']}" for c in combined)
            return text, [c["title"] for c in combined]
    except Exception:
        pass
    return profile_evidence(profile), [p["name"] for p in profile.get("projects", [])]


def generate_cover_note(jd: ParsedJD, profile: dict, return_evidence: bool = False):
    """Generate a 100-150 word cover note grounded in retrieved RAG chunks."""
    edu = profile.get("education", {})
    evidence_text, default_titles = _retrieve_evidence(jd, profile)
    user = (
        f"Target company: {jd.company or 'Hiring Team'}\n"
        f"Target role: {jd.role}\n"
        f"Required skills: {', '.join(jd.required_skills)}\n\n"
        f"Identity facts:\n"
        f"Name: {profile.get('name', 'Candidate')}\n"
        f"College: {edu.get('college', '')}\n"
        f"Degree: {edu.get('degree', '')}\n"
        f"Batch: {edu.get('batch', '')}\n\n"
        f"Retrieved evidence:\n{evidence_text}"
    )
    res = _ask_validated(
        COVER_SYSTEM,
        user,
        _CoverNote,
        lambda c: _check_cover_grounding(c.cover_note, profile),
    )
    titles = res.evidence_titles or default_titles
    return (res.cover_note, titles) if return_evidence else res.cover_note


def highlight_jd_keywords(jd_text: str, matched: List[str], missing: List[str]) -> str:
    """Return HTML with matched skills in green and missing skills in red inside the JD text."""
    escaped = html.escape(jd_text or "")
    for skill in sorted(set(matched), key=len, reverse=True):
        if skill.strip():
            escaped = re.sub(
                rf"(?i)\b({re.escape(html.escape(skill.strip()))})\b",
                r'<span style="background-color:#d4edda;color:#155724;padding:1px 4px;border-radius:3px;">\1</span>',
                escaped,
            )
    for skill in sorted(set(missing), key=len, reverse=True):
        if skill.strip():
            escaped = re.sub(
                rf"(?i)\b({re.escape(html.escape(skill.strip()))})\b",
                r'<span style="background-color:#f8d7da;color:#721c24;padding:1px 4px;border-radius:3px;">\1</span>',
                escaped,
            )
    return escaped.replace("\n", "<br>")


if __name__ == "__main__":
    from app.modules.jd_parser import parse_jd
    from app.modules.match_score import match_profile

    sample = """
    Capgemini - Software Engineer (Fresher), Chennai.
    We are looking for 2027 graduates with strong Java or Python, SQL, and
    knowledge of OOP and DBMS. Experience with REST APIs and Git is expected.
    Exposure to cloud (AWS/Azure) or machine learning is a plus.
    """
    profile = load_profile()
    jd = parse_jd(sample)
    match = match_profile(jd, profile)
    tweaks = generate_tweaks(jd, match, profile)
    note = generate_cover_note(jd, profile)
    print(tweaks.model_dump_json(indent=2))
    print("\nCover note:\n", note)
