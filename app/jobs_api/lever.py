"""Lever public postings API client."""
from app.jobs_api.base import get_json, strip_html
from app.jobs_api.filters import check_fresher
from app.jobs_api.models import JobListing


def search(query: str, location: str | None = None, company_slug: str = "", **opts) -> list[JobListing]:
    """Fetch open postings from a Lever company slug and filter locally."""
    slug = company_slug.strip()
    if not slug:
        raise ValueError("Lever company slug is required.")
    data = get_json(f"https://api.lever.co/v0/postings/{slug}", params={"mode": "json"})
    q_terms = [t.lower() for t in query.split() if t.strip()]
    loc_q = (location or "").strip().lower()

    results = []
    for j in data if isinstance(data, list) else []:
        title = j.get("text", "")
        loc = (j.get("categories") or {}).get("location", "")
        desc = strip_html(j.get("descriptionPlain") or j.get("description", ""))
        hay = f"{title} {desc}".lower()
        if q_terms and not any(t in hay for t in q_terms):
            continue
        if loc_q and loc_q not in loc.lower():
            continue
        hint, kw = check_fresher(title, desc)
        results.append(
            JobListing(
                external_id=str(j.get("id", "")),
                source="lever",
                title=title,
                company=slug,
                location=loc,
                url=j.get("hostedUrl", ""),
                posted_at="",
                description=desc,
                fresher_hint=hint,
                matched_keyword=kw,
            )
        )
    return results
