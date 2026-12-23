"""Career Intelligence Engine: analyze application history for recurring skill gaps and prep priorities."""
from collections import Counter
import json

from app.db.database import list_jobs


def analyze_career_history(jobs: list[dict] | None = None) -> dict:
    """Analyze saved jobs to identify recurring missing skills, score trends, and focus areas."""
    jobs = jobs if jobs is not None else list_jobs()
    if not jobs:
        return {
            "total_jobs": 0,
            "avg_score": 0.0,
            "top_missing_skills": [],
            "top_roles": [],
            "recommendations": ["Analyze a few job descriptions first to unlock career insights."],
        }

    scores = [j["match_score"] for j in jobs if j.get("match_score") is not None]
    avg_score = round(sum(scores) / len(scores), 1) if scores else 0.0

    missing_counter: Counter[str] = Counter()
    role_counter: Counter[str] = Counter()
    for j in jobs:
        if j.get("role"):
            role_counter[j["role"]] += 1
        try:
            for s in json.loads(j.get("missing_skills") or "[]"):
                if s:
                    missing_counter[s] += 1
        except Exception:
            pass

    top_missing = missing_counter.most_common(5)
    top_roles = role_counter.most_common(3)
    outcomes = {
        "total": len(jobs),
        "applied": sum(1 for j in jobs if j.get("status") == "Applied"),
        "interviews": sum(1 for j in jobs if j.get("status") == "Interview"),
        "offers": sum(1 for j in jobs if j.get("status") == "Offer"),
        "rejected": sum(1 for j in jobs if j.get("status") == "Rejected"),
        "pending": sum(1 for j in jobs if j.get("status") == "To apply"),
    }

    recs = []
    if top_missing:
        top_skill, count = top_missing[0]
        recs.append(f"Priority skill gap: '{top_skill}' appeared as missing in {count} job(s). Generate a 2-week roadmap for it.")
    if avg_score < 75 and scores:
        recs.append("Average match score is below 75%. Use Resume Check to align project bullets with JD keywords.")
    elif scores:
        recs.append(f"Strong average match score ({avg_score}/100). Focus on Interview Prep Packs for your top target roles.")

    return {
        "total_jobs": len(jobs),
        "avg_score": avg_score,
        "top_missing_skills": top_missing,
        "top_roles": top_roles,
        "outcomes": outcomes,
        "recommendations": recs,
    }
