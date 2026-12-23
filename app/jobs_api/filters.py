"""Rule-based fresher job filter (no LLM)."""

INCLUDE_KEYWORDS = (
    "fresher",
    "graduate",
    "entry level",
    "entry-level",
    "0-1 year",
    "0-2 year",
    "trainee",
    "associate",
    "2027",
    "intern",
)
EXCLUDE_KEYWORDS = ("senior", "sr.", "lead", "principal", "5+ year", "manager", "staff", "director")


def check_fresher(title: str, description: str = "") -> tuple[bool, str]:
    """Return (fresher_hint, matched_keyword) based on title and description."""
    text = f"{title} {description}".lower()
    if any(ex in title.lower() for ex in EXCLUDE_KEYWORDS):
        return False, ""
    for kw in INCLUDE_KEYWORDS:
        if kw in text:
            return True, kw
    return False, ""
