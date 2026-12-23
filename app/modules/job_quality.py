"""Job Quality & Freshness Engine: duplicate detection and posting freshness."""
from datetime import datetime, timezone
import re


def normalize_job_key(company: str, title: str, source: str) -> str:
    """Build a normalized deduplication key from company, title, and source."""
    def _clean(s: str) -> str:
        return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", "", (s or "").lower())).strip()

    return f"{_clean(source)}|{_clean(company)}|{_clean(title)}"


def assess_freshness(posted_at: str) -> dict:
    """Return freshness label without inventing missing dates."""
    raw = (posted_at or "").strip()
    if not raw:
        return {"status": "Unverified (no posting date)", "days_old": None, "warning": "Posting date not provided by source."}
    try:
        dt = datetime.strptime(raw[:10], "%Y-%m-%d").date()
        days = (datetime.now(timezone.utc).date() - dt).days
        if days <= 7:
            return {"status": "Fresh (<= 7 days)", "days_old": days, "warning": ""}
        if days <= 30:
            return {"status": "Recent (<= 30 days)", "days_old": days, "warning": ""}
        return {"status": f"Older ({days} days)", "days_old": days, "warning": "Listing may be expired; verify on original URL."}
    except ValueError:
        return {"status": "Unverified (invalid date)", "days_old": None, "warning": "Could not parse posting date."}
