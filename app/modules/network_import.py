"""LinkedIn CSV export parsing and local network analytics (no scraping)."""
import csv
from datetime import datetime, timedelta, timezone
import io

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


def _decode_csv(file_bytes: bytes) -> list[list[str]]:
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError("File exceeds 5 MB limit.")
    text = file_bytes.decode("utf-8-sig", errors="replace")
    return list(csv.reader(io.StringIO(text)))


def _parse_connected_on(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return ""
    for fmt in ("%d %b %Y", "%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(raw, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return raw


def parse_connections_csv(file_bytes: bytes) -> list[dict]:
    """Parse LinkedIn Connections.csv, skipping top note lines and omitting email."""
    rows = _decode_csv(file_bytes)
    header_idx = None
    for i, row in enumerate(rows[:10]):
        lowered = [c.strip().lower() for c in row]
        if "first name" in lowered and ("url" in lowered or "profile url" in lowered):
            header_idx = i
            break
    if header_idx is None:
        raise ValueError("Invalid Connections.csv: missing 'First Name' and 'URL' columns.")

    headers = [c.strip().lower() for c in rows[header_idx]]
    col = {h: idx for idx, h in enumerate(headers)}
    url_key = "url" if "url" in col else "profile url"

    results = []
    for row in rows[header_idx + 1 :]:
        if not row or len(row) <= col[url_key]:
            continue
        profile_url = row[col[url_key]].strip()
        if not profile_url:
            continue
        results.append(
            {
                "first_name": row[col["first name"]].strip() if "first name" in col and col["first name"] < len(row) else "",
                "last_name": row[col["last name"]].strip() if "last name" in col and col["last name"] < len(row) else "",
                "profile_url": profile_url,
                "company": row[col["company"]].strip() if "company" in col and col["company"] < len(row) else "",
                "position": row[col["position"]].strip() if "position" in col and col["position"] < len(row) else "",
                "connected_on": _parse_connected_on(
                    row[col["connected on"]] if "connected on" in col and col["connected on"] < len(row) else ""
                ),
            }
        )
    return results


def classify_role(position: str) -> str:
    """Group a position title into Recruiter/HR, Engineer, Student, Manager, or Other."""
    pos = (position or "").lower()
    if any(k in pos for k in ("recruit", "talent", "hr", "human resource", "hiring")):
        return "Recruiter/HR"
    if any(k in pos for k in ("engineer", "developer", "sde", "swe", "programmer", "architect", "data scientist", "ml")):
        return "Engineer"
    if any(k in pos for k in ("student", "intern", "undergrad", "b.tech", "b.e", "fresher")):
        return "Student"
    if any(k in pos for k in ("manager", "lead", "director", "head", "vp")):
        return "Manager"
    return "Other"


def compute_network_insights(connections: list[dict]) -> dict:
    """Compute summary counts, top companies, role breakdown, and insight text."""
    total = len(connections)
    cutoff = (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y-%m-%d")
    new_30d = sum(1 for c in connections if c.get("connected_on", "") >= cutoff)

    companies: dict[str, int] = {}
    roles: dict[str, int] = {"Recruiter/HR": 0, "Engineer": 0, "Student": 0, "Manager": 0, "Other": 0}
    for c in connections:
        comp = (c.get("company") or "").strip()
        if comp:
            companies[comp] = companies.get(comp, 0) + 1
        roles[classify_role(c.get("position", ""))] += 1

    top_companies = sorted(companies.items(), key=lambda x: x[1], reverse=True)[:10]
    student_pct = round(100 * roles["Student"] / total) if total else 0
    insight = f"{student_pct}% of your network are students, only {roles['Recruiter/HR']} are recruiters."
    return {
        "total": total,
        "new_30d": new_30d,
        "top_companies": top_companies,
        "roles": roles,
        "insight": insight,
    }


def search_ideas(company: str, roles: str = "") -> list[str]:
    """Generate manual LinkedIn search query ideas for a target company."""
    comp = company.strip()
    if not comp:
        return []
    ideas = [
        f"{comp} talent acquisition",
        f"{comp} recruiter",
        f"{comp} software engineer",
    ]
    for r in [x.strip() for x in roles.split(",") if x.strip()][:2]:
        ideas.append(f"{comp} {r}")
    return ideas


def parse_following_csv(file_bytes: bytes) -> list[dict]:
    """Parse LinkedIn Following.csv flexibly."""
    rows = _decode_csv(file_bytes)
    if not rows:
        return []
    headers = [c.strip().lower() for c in rows[0]]
    results = []
    for row in rows[1:]:
        if not any(c.strip() for c in row):
            continue
        item = {headers[i]: row[i].strip() for i in range(min(len(headers), len(row)))}
        name = item.get("organization") or item.get("name") or item.get("company") or row[0].strip()
        results.append({"name": name, "raw": " | ".join(c.strip() for c in row if c.strip())})
    return results


def find_unfollow_candidates(following: list[dict], keywords: list[str]) -> list[dict]:
    """Mark accounts with no keyword match as unfollow candidates (rule-based)."""
    kw = [k.lower().strip() for k in keywords if k.strip()]
    out = []
    for item in following:
        text = f"{item.get('name', '')} {item.get('raw', '')}".lower()
        matched = any(k in text for k in kw)
        out.append({**item, "unfollow_candidate": not matched})
    return out
