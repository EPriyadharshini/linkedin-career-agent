"""SQLite job tracker storage."""
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
from pathlib import Path
import secrets
import sqlite3

DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "tracker.db"
VALID_STATUSES = ("To apply", "Applied", "Interview", "Offer", "Rejected")


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the jobs table if it does not already exist."""
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY,
                company TEXT,
                role TEXT,
                location TEXT,
                match_score INTEGER,
                missing_skills TEXT,
                status TEXT DEFAULT 'To apply',
                jd_text TEXT,
                cover_note TEXT,
                tweaks_json TEXT,
                applied_date TEXT,
                follow_up_date TEXT,
                created_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS connections (
                id INTEGER PRIMARY KEY,
                first_name TEXT,
                last_name TEXT,
                profile_url TEXT UNIQUE,
                company TEXT,
                position TEXT,
                connected_on TEXT,
                tags TEXT DEFAULT '',
                created_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS outreach (
                id INTEGER PRIMARY KEY,
                person_name TEXT,
                company TEXT,
                role TEXT,
                message_type TEXT,
                message_text TEXT,
                sent_date TEXT,
                reply_status TEXT DEFAULT 'Not sent',
                follow_up_date TEXT,
                notes TEXT DEFAULT ''
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS goals (
                week_start TEXT PRIMARY KEY,
                connection_requests_target INTEGER DEFAULT 5,
                referral_messages_target INTEGER DEFAULT 2,
                posts_target INTEGER DEFAULT 1,
                posts_done INTEGER DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                company TEXT DEFAULT '',
                job_title TEXT DEFAULT '',
                skills TEXT DEFAULT '',
                profile_url TEXT DEFAULT '',
                profile_url_norm TEXT UNIQUE,
                email TEXT DEFAULT '',
                email_origin TEXT DEFAULT '',
                consent_note TEXT DEFAULT '',
                location TEXT DEFAULT '',
                connection_status TEXT DEFAULT 'Not contacted',
                source TEXT DEFAULT 'Manual',
                source_id TEXT DEFAULT '',
                where_met TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS contact_field_sources (
                contact_id INTEGER,
                field TEXT,
                source TEXT,
                imported_at TEXT,
                PRIMARY KEY (contact_id, field)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS job_listings (
                id INTEGER PRIMARY KEY,
                source TEXT,
                external_id TEXT,
                title TEXT,
                company TEXT,
                location TEXT,
                url TEXT,
                posted_at TEXT,
                description TEXT,
                fresher_hint INTEGER DEFAULT 0,
                matched_keyword TEXT DEFAULT '',
                analyzed_job_id INTEGER,
                fetched_at TEXT,
                UNIQUE(source, external_id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS rounds (
                id INTEGER PRIMARY KEY,
                user_id INTEGER DEFAULT 1,
                job_id INTEGER,
                round_name TEXT,
                round_date TEXT,
                status TEXT DEFAULT 'Pending',
                notes TEXT DEFAULT ''
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                profile_json TEXT DEFAULT '',
                created_at TEXT
            )
            """
        )
        for tbl in ("jobs", "contacts", "outreach", "goals", "rounds"):
            cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()}
            if "user_id" not in cols:
                conn.execute(f"ALTER TABLE {tbl} ADD COLUMN user_id INTEGER DEFAULT 1")


def save_job(jd, match, tweaks, cover_note: str, jd_text: str, user_id: int = 1) -> int:
    """Save a job analysis to SQLite and return its row id."""
    init_db()
    now = datetime.now(timezone.utc)
    created_at = now.strftime("%Y-%m-%d %H:%M:%S")
    follow_up_date = (now + timedelta(days=7)).strftime("%Y-%m-%d")
    missing = json.dumps(match.missing_required + match.missing_nice)
    tweaks_json = tweaks.model_dump_json()

    with _connect() as conn:
        existing = conn.execute(
            "SELECT id FROM jobs WHERE user_id = ? AND company IS ? AND role = ? AND jd_text = ? LIMIT 1",
            (user_id, jd.company, jd.role, jd_text),
        ).fetchone()
        if existing:
            return existing["id"]
        cur = conn.execute(
            """
            INSERT INTO jobs (
                user_id, company, role, location, match_score, missing_skills,
                status, jd_text, cover_note, tweaks_json, follow_up_date, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, 'To apply', ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                jd.company,
                jd.role,
                jd.location,
                match.score,
                missing,
                jd_text,
                cover_note,
                tweaks_json,
                follow_up_date,
                created_at,
            ),
        )
        return cur.lastrowid


def list_jobs(user_id: int = 1) -> list[dict]:
    """Return all saved jobs for user_id ordered newest first."""
    init_db()
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM jobs WHERE user_id = ? ORDER BY id DESC", (user_id,)).fetchall()
        return [dict(r) for r in rows]


def list_due_follow_ups(days_ahead: int = 7, user_id: int = 1) -> list[dict]:
    """Return active jobs whose follow_up_date is due within days_ahead."""
    init_db()
    cutoff = (datetime.now(timezone.utc) + timedelta(days=days_ahead)).strftime("%Y-%m-%d")
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM jobs
            WHERE user_id = ? AND status IN ('To apply', 'Applied')
              AND follow_up_date IS NOT NULL
              AND follow_up_date <= ?
            ORDER BY follow_up_date ASC
            """,
            (user_id, cutoff),
        ).fetchall()
        return [dict(r) for r in rows]


def update_status(job_id: int, status: str) -> None:
    """Update the status (and applied_date when Applied) for a job."""
    if status not in VALID_STATUSES:
        raise ValueError(f"Invalid status: {status}")
    init_db()
    applied_date = datetime.now(timezone.utc).strftime("%Y-%m-%d") if status == "Applied" else None
    with _connect() as conn:
        if applied_date:
            conn.execute(
                "UPDATE jobs SET status = ?, applied_date = ? WHERE id = ?",
                (status, applied_date, job_id),
            )
        else:
            conn.execute("UPDATE jobs SET status = ? WHERE id = ?", (status, job_id))


def upsert_connections(rows: list[dict]) -> int:
    """Insert or update connections by profile_url. Returns count processed."""
    init_db()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with _connect() as conn:
        for r in rows:
            conn.execute(
                """
                INSERT INTO connections (first_name, last_name, profile_url, company, position, connected_on, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(profile_url) DO UPDATE SET
                    first_name = excluded.first_name,
                    last_name = excluded.last_name,
                    company = excluded.company,
                    position = excluded.position,
                    connected_on = excluded.connected_on
                """,
                (r["first_name"], r["last_name"], r["profile_url"], r["company"], r["position"], r["connected_on"], now),
            )
    return len(rows)


def list_connections(query: str = "") -> list[dict]:
    """Return connections optionally filtered by name, company, or position."""
    init_db()
    with _connect() as conn:
        if not query.strip():
            rows = conn.execute("SELECT * FROM connections ORDER BY connected_on DESC, id DESC").fetchall()
        else:
            q = f"%{query.strip()}%"
            rows = conn.execute(
                """
                SELECT * FROM connections
                WHERE first_name LIKE ? OR last_name LIKE ? OR company LIKE ? OR position LIKE ?
                ORDER BY connected_on DESC, id DESC
                """,
                (q, q, q, q),
            ).fetchall()
        return [dict(r) for r in rows]


def save_outreach(person_name: str, company: str, role: str, message_type: str, message_text: str) -> int:
    """Save an outreach draft with status 'Not sent'."""
    init_db()
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO outreach (person_name, company, role, message_type, message_text, reply_status)
            VALUES (?, ?, ?, ?, ?, 'Not sent')
            """,
            (person_name, company, role, message_type, message_text),
        )
        return cur.lastrowid


def list_outreach() -> list[dict]:
    """Return all outreach entries newest first."""
    init_db()
    with _connect() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM outreach ORDER BY id DESC").fetchall()]


def update_outreach_status(outreach_id: int, status: str) -> None:
    """Update outreach status; sets sent_date and follow_up_date (+5 days) when Sent."""
    init_db()
    now = datetime.now(timezone.utc)
    with _connect() as conn:
        if status == "Sent":
            conn.execute(
                "UPDATE outreach SET reply_status = ?, sent_date = ?, follow_up_date = ? WHERE id = ?",
                (status, now.strftime("%Y-%m-%d"), (now + timedelta(days=5)).strftime("%Y-%m-%d"), outreach_id),
            )
        else:
            conn.execute("UPDATE outreach SET reply_status = ? WHERE id = ?", (status, outreach_id))


def list_due_outreach_follow_ups(days_ahead: int = 5, user_id: int = 1) -> list[dict]:
    """Return Sent outreach items whose follow_up_date is due within days_ahead."""
    init_db()
    cutoff = (datetime.now(timezone.utc) + timedelta(days=days_ahead)).strftime("%Y-%m-%d")
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM outreach
            WHERE user_id = ? AND reply_status = 'Sent' AND follow_up_date IS NOT NULL AND follow_up_date <= ?
            ORDER BY follow_up_date ASC
            """,
            (user_id, cutoff),
        ).fetchall()
        return [dict(r) for r in rows]


def _current_week_start() -> str:
    now = datetime.now(timezone.utc).date()
    return (now - timedelta(days=now.weekday())).strftime("%Y-%m-%d")


def get_or_init_goal(week_start: str | None = None) -> dict:
    """Get or create weekly goal row with defaults (5, 2, 1)."""
    init_db()
    ws = week_start or _current_week_start()
    with _connect() as conn:
        conn.execute("INSERT OR IGNORE INTO goals (week_start) VALUES (?)", (ws,))
        row = conn.execute("SELECT * FROM goals WHERE week_start = ?", (ws,)).fetchone()
        return dict(row)


def update_goal(conn_target: int, ref_target: int, posts_target: int, posts_done: int, week_start: str | None = None) -> None:
    """Update weekly goal targets and posts_done."""
    init_db()
    ws = week_start or _current_week_start()
    get_or_init_goal(ws)
    with _connect() as conn:
        conn.execute(
            """
            UPDATE goals
            SET connection_requests_target = ?, referral_messages_target = ?, posts_target = ?, posts_done = ?
            WHERE week_start = ?
            """,
            (conn_target, ref_target, posts_target, posts_done, ws),
        )


VALID_EMAIL_ORIGINS = ("public_business", "shared_by_contact", "provider_export", "manual")
VALID_CONNECTION_STATUSES = (
    "Not contacted",
    "Request sent",
    "Connected",
    "Replied",
    "Referral asked",
    "Not interested",
)
_EMAIL_RE_STR = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


def normalize_profile_url(url: str) -> str:
    """Normalize profile URL: lowercase, strip query string, trailing slash, and www."""
    u = (url or "").strip().lower()
    if not u:
        return ""
    u = u.split("?", 1)[0].rstrip("/")
    u = u.replace("://www.", "://")
    return u


def _clean_field(val: str, max_len: int = 300) -> str:
    return (val or "").strip()[:max_len]


def validate_contact_data(data: dict) -> dict:
    """Validate and sanitize contact fields; raise ValueError on invalid input."""
    import re

    name = _clean_field(data.get("name", ""), 120)
    if not name:
        raise ValueError("Contact name is required.")
    profile_url = _clean_field(data.get("profile_url", ""), 300)
    if profile_url and not (profile_url.startswith("http://") or profile_url.startswith("https://")):
        raise ValueError("Profile URL must start with http:// or https://.")
    email = _clean_field(data.get("email", ""), 200).lower()
    email_origin = _clean_field(data.get("email_origin", ""), 40)
    if email:
        if not re.match(_EMAIL_RE_STR, email):
            raise ValueError("Invalid email format.")
        if email_origin not in VALID_EMAIL_ORIGINS:
            raise ValueError(f"Email requires a valid email_origin: {', '.join(VALID_EMAIL_ORIGINS)}.")
    else:
        email_origin = ""

    status = _clean_field(data.get("connection_status", "Not contacted"), 40) or "Not contacted"
    if status not in VALID_CONNECTION_STATUSES:
        status = "Not contacted"

    return {
        "name": name,
        "company": _clean_field(data.get("company", ""), 120),
        "job_title": _clean_field(data.get("job_title", ""), 120),
        "skills": _clean_field(data.get("skills", ""), 300),
        "profile_url": profile_url,
        "profile_url_norm": normalize_profile_url(profile_url) or None,
        "email": email,
        "email_origin": email_origin,
        "consent_note": _clean_field(data.get("consent_note", ""), 300),
        "location": _clean_field(data.get("location", ""), 120),
        "connection_status": status,
        "source": _clean_field(data.get("source", "Manual"), 80) or "Manual",
        "source_id": _clean_field(data.get("source_id", ""), 120),
        "where_met": _clean_field(data.get("where_met", ""), 200),
        "notes": _clean_field(data.get("notes", ""), 500),
    }


def _find_duplicate_contact(conn: sqlite3.Connection, clean: dict) -> sqlite3.Row | None:
    if clean["profile_url_norm"]:
        row = conn.execute(
            "SELECT * FROM contacts WHERE profile_url_norm = ? LIMIT 1", (clean["profile_url_norm"],)
        ).fetchone()
        if row:
            return row
    if clean["email"]:
        row = conn.execute("SELECT * FROM contacts WHERE LOWER(email) = ? LIMIT 1", (clean["email"],)).fetchone()
        if row:
            return row
    if clean["source"] and clean["source_id"]:
        row = conn.execute(
            "SELECT * FROM contacts WHERE source = ? AND source_id = ? LIMIT 1",
            (clean["source"], clean["source_id"]),
        ).fetchone()
        if row:
            return row
    return None


def add_contact(data: dict) -> tuple[int, str]:
    """Add a contact or fill empty fields on duplicate. Returns (contact_id, 'created'|'updated'|'skipped')."""
    init_db()
    clean = validate_contact_data(data)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    tracked_fields = ("company", "job_title", "skills", "profile_url", "email", "location")

    with _connect() as conn:
        dup = _find_duplicate_contact(conn, clean)
        if dup:
            updates = {}
            for f in tracked_fields:
                if not (dup[f] or "").strip() and clean[f]:
                    updates[f] = clean[f]
            if "email" in updates:
                updates["email_origin"] = clean["email_origin"]
            if not updates:
                return dup["id"], "skipped"
            set_clause = ", ".join(f"{k} = ?" for k in updates) + ", updated_at = ?"
            conn.execute(
                f"UPDATE contacts SET {set_clause} WHERE id = ?",
                (*updates.values(), now, dup["id"]),
            )
            for f in updates:
                if f in tracked_fields:
                    conn.execute(
                        "INSERT OR REPLACE INTO contact_field_sources (contact_id, field, source, imported_at) VALUES (?, ?, ?, ?)",
                        (dup["id"], f, clean["source"], now),
                    )
            return dup["id"], "updated"

        cur = conn.execute(
            """
            INSERT INTO contacts (
                name, company, job_title, skills, profile_url, profile_url_norm,
                email, email_origin, consent_note, location, connection_status,
                source, source_id, where_met, notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                clean["name"], clean["company"], clean["job_title"], clean["skills"],
                clean["profile_url"], clean["profile_url_norm"], clean["email"],
                clean["email_origin"], clean["consent_note"], clean["location"],
                clean["connection_status"], clean["source"], clean["source_id"],
                clean["where_met"], clean["notes"], now, now,
            ),
        )
        cid = cur.lastrowid
        for f in tracked_fields:
            if clean[f]:
                conn.execute(
                    "INSERT OR REPLACE INTO contact_field_sources (contact_id, field, source, imported_at) VALUES (?, ?, ?, ?)",
                    (cid, f, clean["source"], now),
                )
        return cid, "created"


def update_contact(contact_id: int, data: dict) -> None:
    """Update an existing contact's editable fields."""
    init_db()
    clean = validate_contact_data(data)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with _connect() as conn:
        conn.execute(
            """
            UPDATE contacts SET
                name = ?, company = ?, job_title = ?, skills = ?, profile_url = ?,
                profile_url_norm = ?, email = ?, email_origin = ?, consent_note = ?,
                location = ?, connection_status = ?, where_met = ?, notes = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                clean["name"], clean["company"], clean["job_title"], clean["skills"],
                clean["profile_url"], clean["profile_url_norm"], clean["email"],
                clean["email_origin"], clean["consent_note"], clean["location"],
                clean["connection_status"], clean["where_met"], clean["notes"], now, contact_id,
            ),
        )


def delete_contact(contact_id: int) -> None:
    """Delete a contact and its field source records."""
    init_db()
    with _connect() as conn:
        conn.execute("DELETE FROM contact_field_sources WHERE contact_id = ?", (contact_id,))
        conn.execute("DELETE FROM contacts WHERE id = ?", (contact_id,))


def delete_contacts_by_source(source: str) -> int:
    """Delete all contacts from a given source. Returns count deleted."""
    init_db()
    with _connect() as conn:
        ids = [r["id"] for r in conn.execute("SELECT id FROM contacts WHERE source = ?", (source,)).fetchall()]
        for cid in ids:
            conn.execute("DELETE FROM contact_field_sources WHERE contact_id = ?", (cid,))
        cur = conn.execute("DELETE FROM contacts WHERE source = ?", (source,))
        return cur.rowcount


def get_contact(contact_id: int) -> dict | None:
    """Return a single contact dict or None."""
    init_db()
    with _connect() as conn:
        row = conn.execute("SELECT * FROM contacts WHERE id = ?", (contact_id,)).fetchone()
        return dict(row) if row else None


def get_contact_field_sources(contact_id: int) -> dict[str, str]:
    """Return {field: source} for a contact."""
    init_db()
    with _connect() as conn:
        rows = conn.execute(
            "SELECT field, source FROM contact_field_sources WHERE contact_id = ?", (contact_id,)
        ).fetchall()
        return {r["field"]: r["source"] for r in rows}


def search_contacts(query: str = "", filters: dict | None = None) -> list[dict]:
    """Search contacts across name, company, job_title, skills with optional filters."""
    init_db()
    filters = filters or {}
    clauses = []
    params: list = []
    if query.strip():
        q = f"%{query.strip()}%"
        clauses.append("(name LIKE ? OR company LIKE ? OR job_title LIKE ? OR skills LIKE ?)")
        params.extend([q, q, q, q])
    for col in ("location", "connection_status", "source", "company"):
        val = (filters.get(col) or "").strip()
        if val and val != "All":
            clauses.append(f"{col} = ?")
            params.append(val)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    with _connect() as conn:
        rows = conn.execute(f"SELECT * FROM contacts {where} ORDER BY id DESC", params).fetchall()
        return [dict(r) for r in rows]


def save_listings(listings: list) -> int:
    """Upsert fetched job listings into SQLite. Returns count processed."""
    init_db()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with _connect() as conn:
        for item in listings:
            conn.execute(
                """
                INSERT INTO job_listings (
                    source, external_id, title, company, location, url,
                    posted_at, description, fresher_hint, matched_keyword, fetched_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(source, external_id) DO UPDATE SET
                    title = excluded.title,
                    company = excluded.company,
                    location = excluded.location,
                    url = excluded.url,
                    posted_at = excluded.posted_at,
                    description = excluded.description,
                    fresher_hint = excluded.fresher_hint,
                    matched_keyword = excluded.matched_keyword,
                    fetched_at = excluded.fetched_at
                """,
                (
                    item.source,
                    item.external_id,
                    item.title,
                    item.company,
                    item.location,
                    item.url,
                    item.posted_at,
                    item.description,
                    int(item.fresher_hint),
                    item.matched_keyword,
                    now,
                ),
            )
    return len(listings)


def list_listings(source: str = "", fresher_only: bool = False) -> list[dict]:
    """Return cached job listings ordered newest first."""
    init_db()
    clauses = []
    params: list = []
    if source and source != "All":
        clauses.append("source = ?")
        params.append(source)
    if fresher_only:
        clauses.append("fresher_hint = 1")
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    with _connect() as conn:
        rows = conn.execute(f"SELECT * FROM job_listings {where} ORDER BY id DESC", params).fetchall()
        return [dict(r) for r in rows]


def mark_listing_analyzed(listing_id: int, job_id: int) -> None:
    """Link a job listing to its analyzed tracker job_id."""
    init_db()
    with _connect() as conn:
        conn.execute("UPDATE job_listings SET analyzed_job_id = ? WHERE id = ?", (job_id, listing_id))


def add_round(job_id: int, round_name: str, round_date: str = "", notes: str = "") -> int:
    """Add an interview/OA round for a tracked job."""
    init_db()
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO rounds (job_id, round_name, round_date, status, notes) VALUES (?, ?, ?, 'Pending', ?)",
            (job_id, round_name.strip(), round_date.strip(), notes.strip()),
        )
        return cur.lastrowid


def list_rounds(job_id: int | None = None) -> list[dict]:
    """Return rounds optionally filtered by job_id."""
    init_db()
    with _connect() as conn:
        if job_id is not None:
            rows = conn.execute("SELECT * FROM rounds WHERE job_id = ? ORDER BY id ASC", (job_id,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM rounds ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


def update_round_status(round_id: int, status: str) -> None:
    """Update round status (Pending / Cleared / Rejected)."""
    init_db()
    with _connect() as conn:
        conn.execute("UPDATE rounds SET status = ? WHERE id = ?", (status, round_id))


def _hash_password(password: str, salt: str | None = None) -> str:
    s = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), s.encode("utf-8"), 100_000).hex()
    return f"{s}${dk}"


def create_user(username: str, password: str) -> int:
    """Register a new user with a salted PBKDF2 password hash."""
    uname = (username or "").strip().lower()
    if len(uname) < 3 or len(password or "") < 6:
        raise ValueError("Username must be >= 3 chars and password >= 6 chars.")
    init_db()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with _connect() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                (uname, _hash_password(password), now),
            )
            return cur.lastrowid
        except sqlite3.IntegrityError:
            raise ValueError("Username already exists.") from None


def authenticate_user(username: str, password: str) -> dict | None:
    """Verify username and password; return user dict or None."""
    uname = (username or "").strip().lower()
    init_db()
    with _connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (uname,)).fetchone()
    if not row:
        return None
    stored = row["password_hash"]
    if "$" not in stored:
        return None
    salt, _ = stored.split("$", 1)
    if hmac.compare_digest(_hash_password(password, salt), stored):
        return {"id": row["id"], "username": row["username"]}
    return None


def get_weekly_progress(week_start: str | None = None) -> dict:
    """Compute current week's outreach counts vs targets."""
    ws = week_start or _current_week_start()
    goal = get_or_init_goal(ws)
    with _connect() as conn:
        rows = conn.execute(
            "SELECT message_type FROM outreach WHERE sent_date IS NOT NULL AND sent_date >= ?",
            (ws,),
        ).fetchall()
    conn_done = sum(1 for r in rows if r["message_type"] == "connection note")
    ref_done = sum(1 for r in rows if r["message_type"] == "referral request")
    return {
        "week_start": ws,
        "conn_done": conn_done,
        "conn_target": goal["connection_requests_target"],
        "ref_done": ref_done,
        "ref_target": goal["referral_messages_target"],
        "posts_done": goal["posts_done"],
        "posts_target": goal["posts_target"],
    }


if __name__ == "__main__":
    from app.modules.jd_parser import ParsedJD
    from app.modules.jd_tweaks import Tweaks
    from app.modules.match_score import MatchResult

    init_db()
    jd = ParsedJD(company="TestCo", role="Software Engineer", location="Chennai")
    match = MatchResult(score=90, required=[], nice_to_have=[])
    tweaks = Tweaks(
        headline_suggestion="Software Engineer",
        about_additions=["Python"],
        projects_to_feature=["TestGen AI"],
        skills_to_highlight=["Python"],
        learn_next=[],
    )
    job_id = save_job(jd, match, tweaks, "Sample cover note", "Sample JD")
    update_status(job_id, "Applied")
    print("Saved job id:", job_id)
    print("Total jobs:", len(list_jobs()))


def get_user_profile(user_id: int) -> dict | None:
    """Return parsed profile_json for user_id, or None if not set."""
    init_db()
    with _connect() as conn:
        row = conn.execute("SELECT profile_json FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row or not (row["profile_json"] or "").strip():
        return None
    return json.loads(row["profile_json"])


def save_user_profile(user_id: int, profile: dict) -> None:
    """Save a user's profile JSON into the users table."""
    init_db()
    with _connect() as conn:
        conn.execute("UPDATE users SET profile_json = ? WHERE id = ?", (json.dumps(profile), user_id))
