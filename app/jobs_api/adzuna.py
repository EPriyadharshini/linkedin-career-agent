"""Adzuna Jobs API client (country: in)."""
import os

from app.jobs_api.base import get_json, strip_html
from app.jobs_api.filters import check_fresher
from app.jobs_api.models import JobListing


def search(query: str, location: str | None = None, **opts) -> list[JobListing]:
    """Search Adzuna India jobs. Raises ValueError if ADZUNA_APP_ID/KEY are missing."""
    app_id = os.getenv("ADZUNA_APP_ID", "").strip()
    app_key = os.getenv("ADZUNA_APP_KEY", "").strip()
    if not app_id or not app_key:
        raise ValueError("ADZUNA_APP_ID and ADZUNA_APP_KEY are not set in .env.")

    params = {"app_id": app_id, "app_key": app_key, "what": query, "results_per_page": 20}
    if location and location.strip():
        params["where"] = location.strip()

    data = get_json("https://api.adzuna.com/v1/api/jobs/in/search/1", params=params, secrets=[app_id, app_key])
    results = []
    for j in data.get("results", []):
        title = j.get("title", "")
        desc = strip_html(j.get("description", ""))
        hint, kw = check_fresher(title, desc)
        results.append(
            JobListing(
                external_id=str(j.get("id", "")),
                source="adzuna",
                title=title,
                company=(j.get("company") or {}).get("display_name", ""),
                location=(j.get("location") or {}).get("display_name", ""),
                url=j.get("redirect_url", ""),
                posted_at=(j.get("created") or "")[:10],
                description=desc,
                fresher_hint=hint,
                matched_keyword=kw,
            )
        )
    return results
