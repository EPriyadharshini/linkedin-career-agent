"""Build knowledge base chunks from data/profile.json and data/knowledge/*.md."""
from pathlib import Path
import re

from app.profile import load_profile

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "knowledge"


def _chunk_markdown(path: Path) -> list[dict]:
    """Split a markdown file by headings into ~150-300 word chunks."""
    text = path.read_text(encoding="utf-8")
    sections = re.split(r"(?m)^(#{1,3}\s+.+)$", text)
    chunks = []
    current_title = path.stem
    buf = []
    for part in sections:
        part = part.strip()
        if not part:
            continue
        if part.startswith("#"):
            if buf:
                chunks.append({"source": path.name, "title": current_title, "type": "note", "text": "\n".join(buf)})
                buf = []
            current_title = part.lstrip("#").strip()
        else:
            words = part.split()
            for i in range(0, len(words), 250):
                chunk_text = " ".join(words[i : i + 250])
                chunks.append({"source": path.name, "title": current_title, "type": "note", "text": chunk_text})
    if buf:
        chunks.append({"source": path.name, "title": current_title, "type": "note", "text": "\n".join(buf)})
    return chunks


def build_chunks(profile: dict | None = None, knowledge_dir: Path | None = None) -> list[dict]:
    """Build structured chunks from profile.json and optional markdown files."""
    profile = profile or load_profile()
    kdir = knowledge_dir or KNOWLEDGE_DIR
    chunks: list[dict] = []

    for p in profile.get("projects", []):
        text = (
            f"Project: {p['name']}\n"
            f"Tech: {', '.join(p.get('tech', []))}\n"
            f"Highlights:\n" + "\n".join(f"- {h}" for h in p.get("highlights", []))
        )
        chunks.append({"source": "profile.json", "title": p["name"], "type": "project", "text": text})

    skills_lines = [f"{g}: {', '.join(items)}" for g, items in profile.get("skills", {}).items()]
    if skills_lines:
        chunks.append({"source": "profile.json", "title": "Skills", "type": "skill", "text": "\n".join(skills_lines)})

    certs = profile.get("certifications", [])
    if certs:
        chunks.append({"source": "profile.json", "title": "Certifications", "type": "cert", "text": "; ".join(certs)})

    edu = profile.get("education", {})
    if edu:
        edu_text = f"{edu.get('degree', '')} at {edu.get('college', '')} (Batch {edu.get('batch', '')})"
        chunks.append({"source": "profile.json", "title": "Education", "type": "education", "text": edu_text})

    if kdir.exists():
        for md in sorted(kdir.glob("*.md")):
            if md.name.lower() == "readme.md":
                continue
            chunks.extend(_chunk_markdown(md))

    return chunks
