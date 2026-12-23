"""Greenhouse public job board API client."""
from app.jobs_api.base import get_json, strip_html
from app.jobs_api.filters import check_fresher
from app.jobs_api.models import JobListing


def search(query: str, location: str | None = None, board_token: str = "", **opts) -> list[JobListing]:
    """Fetch open jobs from a Greenhouse board and filter locally by query/location."""
    token = board_token.strip()
    if not token:
        raise ValueError("Greenhouse board token is required.")
    data = get_json(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs", params={"content": "true"})
    q_terms = [t.lower() for t in query.split() if t.strip()]
    loc_q = (location or "").strip().lower()

    results = []
    for j in data.get("jobs", []):
        title = j.get("title", "")
        loc = (j.get("location") or {}).get("name", "")
        desc = strip_html(j.get("content", ""))
        hay = f"{title} {desc}".lower()
        if q_terms and not any(t in hay for t in q_terms):
            continue
        if loc_q and loc_q not in loc.lower():
            continue
        hint, kw = check_fresher(title, desc)
        results.append(
            JobListing(
                external_id=str(j.get("id", "")),
                source="greenhouse",
                title=title,
                company=token,
                location=loc,
                url=j.get("absolute_url", ""),
                posted_at=(j.get("updated_at") or "")[:10],
                description=desc,
                fresher_hint=hint,
                matched_keyword=kw,
            )
        )
    return results
