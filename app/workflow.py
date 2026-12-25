"""One-step JD analysis workflow: parse -> match -> tweaks -> cover note -> save."""
from app.db.database import get_user_profile, save_job
from app.modules.jd_parser import parse_jd
from app.modules.jd_tweaks import generate_cover_note, generate_tweaks
from app.modules.match_score import match_profile
from app.profile import load_profile


def run_jd_workflow(jd_text: str, save: bool = True, user_id: int = 1) -> dict:
    """Run the full JD analysis pipeline and optionally save to SQLite."""
    cleaned = (jd_text or "").strip()
    if len(cleaned) < 20:
        raise ValueError("Job description is too short (minimum 20 characters).")
    if len(cleaned) > 15000:
        raise ValueError("Job description is too long (maximum 15,000 characters).")
    try:
        profile = get_user_profile(user_id) or load_profile()
        jd = parse_jd(jd_text)
        match = match_profile(jd, profile)
        tweaks = generate_tweaks(jd, match, profile)
        cover_note, evidence_titles = generate_cover_note(jd, profile, return_evidence=True)
    except Exception as exc:
        raise RuntimeError(f"JD analysis failed: {exc}") from exc

    job_id = save_job(jd, match, tweaks, cover_note, jd_text, user_id=user_id) if save else None
    return {
        "jd": jd,
        "match": match,
        "tweaks": tweaks,
        "cover_note": cover_note,
        "evidence_titles": evidence_titles,
        "job_id": job_id,
    }


if __name__ == "__main__":
    sample = """
    Capgemini - Software Engineer (Fresher), Chennai.
    We are looking for 2027 graduates with strong Java or Python, SQL, and
    knowledge of OOP and DBMS. Experience with REST APIs and Git is expected.
    Exposure to cloud (AWS/Azure) or machine learning is a plus.
    You will build and test application features and work with the team.
    """
    res = run_jd_workflow(sample, save=False)
    print(f"Company: {res['jd'].company} | Role: {res['jd'].role}")
    print(f"Score: {res['match'].score}/100")
    print(f"Headline: {res['tweaks'].headline_suggestion}")
    print("\nCover note:\n", res["cover_note"])
