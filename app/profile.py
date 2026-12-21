"""Profile loading. Later this can read from SQLite instead of a JSON file."""
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_profile(user_id: str = "me") -> dict:
    # user_id is unused for now; it keeps the door open for multi-user later
    with open(DATA_DIR / "profile.json", encoding="utf-8") as f:
        return json.load(f)


def profile_evidence(profile: dict) -> str:
    """Flatten the profile into plain text the LLM can check skills against."""
    lines = []
    for group, items in profile["skills"].items():
        lines.append(f"Skills ({group}): " + ", ".join(items))
    for p in profile["projects"]:
        lines.append(f"Project {p['name']}: tech = " + ", ".join(p["tech"]))
        lines.extend(f"  - {h}" for h in p["highlights"])
    lines.append("Certifications: " + "; ".join(profile["certifications"]))
    lines.append("Education: " + profile["education"]["degree"] + ", " + profile["education"]["college"])
    return "\n".join(lines)
