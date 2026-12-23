"""Telegram bot for JD analysis and follow-up reminders (uses requests + Bot API)."""
import os
import time

from dotenv import load_dotenv
import requests

from app.db.database import list_due_follow_ups, list_due_outreach_follow_ups, list_jobs
from app.workflow import run_jd_workflow

load_dotenv()

API_BASE = "https://api.telegram.org/bot{token}/{method}"


def _tg_call(token: str, method: str, payload: dict) -> dict:
    try:
        resp = requests.post(API_BASE.format(token=token, method=method), json=payload, timeout=30)
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as exc:
        raise RuntimeError(f"Telegram API error on {method} (details redacted)") from None


def is_authorized(chat_id: str, allowed_ids: str | None = None) -> bool:
    """Return True only if chat_id is in TELEGRAM_ALLOWED_USER_IDS or TELEGRAM_CHAT_ID."""
    if allowed_ids is not None:
        raw = allowed_ids
    else:
        raw = os.getenv("TELEGRAM_ALLOWED_USER_IDS") or os.getenv("TELEGRAM_CHAT_ID", "")
    allowed = {cid.strip() for cid in raw.split(",") if cid.strip()}
    return bool(allowed) and str(chat_id) in allowed


def format_jd_reply(res: dict) -> str:
    """Format workflow output into a readable Telegram message."""
    jd = res["jd"]
    match = res["match"]
    tweaks = res["tweaks"]
    missing = match.missing_required + match.missing_nice
    return (
        f"*{jd.company or 'Company'} — {jd.role}*\n"
        f"Match Score: *{match.score}/100*\n"
        f"Missing: {', '.join(missing) if missing else 'None'}\n\n"
        f"*Headline:*\n{tweaks.headline_suggestion}\n\n"
        f"*Cover Note:*\n{res['cover_note']}"
    )


def send_follow_up_reminders(token: str, chat_id: str, days_ahead: int = 7) -> int:
    """Send Telegram reminders for due/upcoming job and outreach follow-ups. Returns count sent."""
    due_jobs = list_due_follow_ups(days_ahead=days_ahead)
    due_outreach = list_due_outreach_follow_ups(days_ahead=days_ahead)
    if not due_jobs and not due_outreach:
        return 0
    lines = ["*Follow-up Reminders:*"]
    for j in due_jobs:
        lines.append(f"- Job #{j['id']} {j['company'] or 'Company'} ({j['role']}) — {j['follow_up_date']}")
    for o in due_outreach:
        lines.append(f"- Outreach #{o['id']} {o['person_name']} @ {o['company']} — {o['follow_up_date']}")
    _tg_call(token, "sendMessage", {"chat_id": chat_id, "text": "\n".join(lines), "parse_mode": "Markdown"})
    return len(due_jobs) + len(due_outreach)


def build_weekly_report() -> str:
    """Build a concise weekly placement summary from SQLite."""
    jobs = list_jobs()
    due_j = list_due_follow_ups(days_ahead=7)
    due_o = list_due_outreach_follow_ups(days_ahead=7)
    applied = sum(1 for j in jobs if j["status"] == "Applied")
    interviews = sum(1 for j in jobs if j["status"] == "Interview")
    return (
        f"*Weekly Placement Report*\n"
        f"- Total tracked jobs: {len(jobs)}\n"
        f"- Applied: {applied} | Interviews: {interviews}\n"
        f"- Due follow-ups: {len(due_j)} jobs, {len(due_o)} outreach"
    )


def run_bot() -> None:
    """Long-polling loop for the Telegram bot."""
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set in .env")

    offset = 0
    print("Telegram bot started. Send a JD or /reminders.")
    while True:
        try:
            data = _tg_call(token, "getUpdates", {"offset": offset, "timeout": 20})
            for update in data.get("result", []):
                offset = update["update_id"] + 1
                msg = update.get("message") or {}
                chat_id = str(msg.get("chat", {}).get("id", ""))
                text = (msg.get("text") or "").strip()
                if not chat_id or not text:
                    continue
                if not is_authorized(chat_id):
                    _tg_call(token, "sendMessage", {"chat_id": chat_id, "text": "Unauthorized."})
                    continue
                if text == "/start":
                    _tg_call(token, "sendMessage", {"chat_id": chat_id, "text": "Paste a JD to analyze, or send /reminders."})
                elif text == "/reminders":
                    count = send_follow_up_reminders(token, chat_id)
                    if count == 0:
                        _tg_call(token, "sendMessage", {"chat_id": chat_id, "text": "No upcoming follow-ups."})
                elif text == "/report":
                    _tg_call(token, "sendMessage", {"chat_id": chat_id, "text": build_weekly_report(), "parse_mode": "Markdown"})
                else:
                    try:
                        res = run_jd_workflow(text, save=True)
                        _tg_call(token, "sendMessage", {"chat_id": chat_id, "text": format_jd_reply(res), "parse_mode": "Markdown"})
                    except Exception as exc:
                        _tg_call(token, "sendMessage", {"chat_id": chat_id, "text": f"Error: {exc}"})
        except Exception as exc:
            print("Polling error:", exc)
            time.sleep(5)


if __name__ == "__main__":
    run_bot()
