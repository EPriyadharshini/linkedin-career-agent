"""Remotive public remote jobs API client."""
from app.jobs_api.base import get_json, strip_html
from app.jobs_api.filters import check_fresher
from app.jobs_api.models import JobListing


def search(query: str, location: str | None = None, **opts) -> list[JobListing]:
    """Search Remotive remote jobs."""
    data = get_json("https://remotive.com/api/remote-jobs", params={"search": query})
    loc_q = (location or "").strip().lower()

    results = []
    for j in data.get("jobs", []):
        title = j.get("title", "")
        loc = j.get("candidate_required_location", "")
        if loc_q and loc_q not in loc.lower():
            continue
        desc = strip_html(j.get("description", ""))
        hint, kw = check_fresher(title, desc)
        results.append(
            JobListing(
                external_id=str(j.get("id", "")),
                source="remotive",
                title=title,
                company=j.get("company_name", ""),
                location=loc,
                url=j.get("url", ""),
                posted_at=(j.get("publication_date") or "")[:10],
                description=desc,
                fresher_hint=hint,
                matched_keyword=kw,
            )
        )
    return results
