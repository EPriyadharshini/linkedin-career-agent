"""SQLite + numpy vector store for knowledge base chunks."""
import argparse
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import sqlite3

import numpy as np

from app.llm import embed
from app.rag.knowledge import build_chunks

DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "tracker.db"


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_kb() -> None:
    """Create kb_chunks table if it does not exist."""
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS kb_chunks (
                id INTEGER PRIMARY KEY,
                source TEXT,
                title TEXT,
                type TEXT,
                text TEXT,
                embedding BLOB,
                text_hash TEXT,
                created_at TEXT
            )
            """
        )


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def index_knowledge(profile: dict | None = None, knowledge_dir: Path | None = None) -> int:
    """Index chunks into SQLite, only embedding new or changed chunks."""
    init_kb()
    chunks = build_chunks(profile=profile, knowledge_dir=knowledge_dir)
    with _connect() as conn:
        existing = {
            (r["source"], r["title"], r["type"]): r["text_hash"]
            for r in conn.execute("SELECT source, title, type, text_hash FROM kb_chunks").fetchall()
        }

    to_embed = []
    for c in chunks:
        h = _hash_text(c["text"])
        key = (c["source"], c["title"], c["type"])
        if existing.get(key) != h:
            to_embed.append((c, h))

    if not to_embed:
        return 0

    vectors = embed([c["text"] for c, _ in to_embed])
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with _connect() as conn:
        for (c, h), vec in zip(to_embed, vectors):
            blob = np.asarray(vec, dtype=np.float32).tobytes()
            conn.execute(
                "DELETE FROM kb_chunks WHERE source = ? AND title = ? AND type = ?",
                (c["source"], c["title"], c["type"]),
            )
            conn.execute(
                """
                INSERT INTO kb_chunks (source, title, type, text, embedding, text_hash, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (c["source"], c["title"], c["type"], c["text"], blob, h, now),
            )
    return len(to_embed)


def search(query: str, k: int = 4, type: str | None = None) -> list[dict]:
    """Return top-k chunks by cosine similarity."""
    init_kb()
    with _connect() as conn:
        if type:
            rows = conn.execute("SELECT * FROM kb_chunks WHERE type = ?", (type,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM kb_chunks").fetchall()
    if not rows:
        return []

    q_vec = np.asarray(embed([query])[0], dtype=np.float32)
    q_norm = np.linalg.norm(q_vec) or 1.0

    scored = []
    for r in rows:
        v = np.frombuffer(r["embedding"], dtype=np.float32)
        v_norm = np.linalg.norm(v) or 1.0
        sim = float(np.dot(q_vec, v) / (q_norm * v_norm))
        scored.append(
            {
                "source": r["source"],
                "title": r["title"],
                "type": r["type"],
                "text": r["text"],
                "score": round(sim, 4),
            }
        )
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:k]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reindex", action="store_true")
    parser.add_argument("--query", type=str, default="")
    args = parser.parse_args()
    if args.reindex:
        n = index_knowledge()
        print(f"Indexed {n} new/changed chunks.")
    if args.query:
        for item in search(args.query):
            print(f"[{item['score']}] ({item['type']}) {item['title']} — {item['source']}")
