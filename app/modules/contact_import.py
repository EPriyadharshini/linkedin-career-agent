"""Multi-source contact CSV import with preview, validation, and column mapping."""
import csv
import io
from urllib.parse import quote_plus

from app.db.database import (
    _find_duplicate_contact,
    _connect,
    add_contact,
    init_db,
    validate_contact_data,
)

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_ROWS = 5000

CONTACT_FIELDS = (
    "name",
    "first_name",
    "last_name",
    "company",
    "job_title",
    "skills",
    "profile_url",
    "email",
    "location",
    "connection_status",
    "source_id",
)


def decode_csv_bytes(file_bytes: bytes) -> list[list[str]]:
    """Decode UTF-8/BOM CSV bytes within 5 MB and 5,000-row limits."""
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError("File exceeds 5 MB limit.")
    text = file_bytes.decode("utf-8-sig", errors="replace")
    rows = list(csv.reader(io.StringIO(text)))
    if len(rows) > MAX_ROWS + 10:
        raise ValueError(f"File exceeds {MAX_ROWS} rows limit.")
    return rows


def detect_linkedin_connections(rows: list[list[str]]) -> int | None:
    """Return header row index if this is a LinkedIn Connections.csv export, else None."""
    for i, row in enumerate(rows[:10]):
        lowered = [c.strip().lower() for c in row]
        if "first name" in lowered and ("url" in lowered or "profile url" in lowered):
            return i
    return None


def preview_linkedin_connections(rows: list[list[str]], header_idx: int) -> dict:
    """Build a preview dict for LinkedIn Connections.csv without writing to DB."""
    headers = [c.strip().lower() for c in rows[header_idx]]
    col = {h: idx for idx, h in enumerate(headers)}
    url_key = "url" if "url" in col else "profile url"

    mapped_rows = []
    for row in rows[header_idx + 1 :]:
        if not any(c.strip() for c in row):
            continue
        fn = row[col["first name"]].strip() if "first name" in col and col["first name"] < len(row) else ""
        ln = row[col["last name"]].strip() if "last name" in col and col["last name"] < len(row) else ""
        email = row[col["email address"]].strip() if "email address" in col and col["email address"] < len(row) else ""
        mapped_rows.append(
            {
                "name": f"{fn} {ln}".strip(),
                "company": row[col["company"]].strip() if "company" in col and col["company"] < len(row) else "",
                "job_title": row[col["position"]].strip() if "position" in col and col["position"] < len(row) else "",
                "profile_url": row[col[url_key]].strip() if col[url_key] < len(row) else "",
                "email": email,
                "email_origin": "shared_by_contact" if email else "",
                "source": "LinkedIn export",
                "connection_status": "Connected",
            }
        )
    return _build_preview(mapped_rows)


def preview_generic_csv(
    headers: list[str],
    data_rows: list[list[str]],
    mapping: dict[str, str],
    source: str,
    email_origin: str = "",
) -> dict:
    """Build a preview dict for a generic CSV using user-selected column mapping."""
    col = {h: idx for idx, h in enumerate(headers)}
    mapped_rows = []
    for row in data_rows:
        if not any(c.strip() for c in row):
            continue

        def _get(field: str) -> str:
            h = mapping.get(field, "")
            if h and h in col and col[h] < len(row):
                return row[col[h]].strip()
            return ""

        name = _get("name") or f"{_get('first_name')} {_get('last_name')}".strip()
        email = _get("email")
        mapped_rows.append(
            {
                "name": name,
                "company": _get("company"),
                "job_title": _get("job_title"),
                "skills": _get("skills"),
                "profile_url": _get("profile_url"),
                "email": email,
                "email_origin": email_origin if email else "",
                "location": _get("location"),
                "connection_status": _get("connection_status") or "Not contacted",
                "source": source.strip() or "CSV import",
                "source_id": _get("source_id"),
            }
        )
    return _build_preview(mapped_rows)


def _build_preview(mapped_rows: list[dict]) -> dict:
    """Validate rows and check duplicates without modifying the database."""
    init_db()
    valid = []
    invalid = []
    duplicates = 0

    with _connect() as conn:
        for idx, r in enumerate(mapped_rows[:MAX_ROWS], start=1):
            try:
                clean = validate_contact_data(r)
                dup = _find_duplicate_contact(conn, clean)
                if dup:
                    duplicates += 1
                valid.append(r)
            except ValueError as exc:
                invalid.append({"row": idx, "reason": str(exc)})

    return {
        "total": len(mapped_rows),
        "valid_rows": valid,
        "valid_count": len(valid),
        "invalid_rows": invalid,
        "invalid_count": len(invalid),
        "duplicates_count": duplicates,
        "preview": valid[:20],
    }


def commit_import(valid_rows: list[dict]) -> dict:
    """Write validated rows to SQLite and return created/updated/skipped counts."""
    counts = {"created": 0, "updated": 0, "skipped": 0}
    for r in valid_rows:
        _, status = add_contact(r)
        counts[status] += 1
    return counts


def linkedin_search_links(company: str, roles: str = "", college: str = "Saveetha Engineering College") -> list[tuple[str, str]]:
    """Build manual LinkedIn search URLs (never fetched or scraped by the app)."""
    comp = company.strip()
    if not comp:
        return []
    links = [
        (f"People at {comp}", f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(comp)}"),
        (
            f"{comp} Recruiters",
            f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(comp + ' recruiter talent acquisition')}",
        ),
        (
            f"{college} Alumni at {comp}",
            f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(college + ' ' + comp)}",
        ),
    ]
    for r in [x.strip() for x in roles.split(",") if x.strip()][:2]:
        links.append(
            (f"{comp} {r}", f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(comp + ' ' + r)}")
        )
    return links
