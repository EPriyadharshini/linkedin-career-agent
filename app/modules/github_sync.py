"""GitHub public API integration: fetch user's public repos for RAG knowledge base."""
import os
from pathlib import Path

from pydantic import BaseModel
import requests

KNOWLEDGE_FILE = Path(__file__).resolve().parent.parent.parent / "data" / "knowledge" / "github_projects.md"


class GitHubRepo(BaseModel):
    name: str
    description: str = ""
    language: str = ""
    topics: list[str] = []
    url: str = ""
    stars: int = 0


def fetch_public_repos(username: str, limit: int = 10) -> list[GitHubRepo]:
    """Fetch public repositories for a GitHub username using the official REST API."""
    user = (username or "").strip()
    if not user:
        raise ValueError("GitHub username is required.")
    headers = {"Accept": "application/vnd.github+json"}
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        resp = requests.get(
            f"https://api.github.com/users/{user}/repos",
            params={"sort": "updated", "per_page": min(limit, 30)},
            headers=headers,
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        raise RuntimeError(f"GitHub API error: {exc}") from None

    repos = []
    for r in data if isinstance(data, list) else []:
        if r.get("fork"):
            continue
        repos.append(
            GitHubRepo(
                name=r.get("name", ""),
                description=r.get("description") or "",
                language=r.get("language") or "",
                topics=r.get("topics") or [],
                url=r.get("html_url", ""),
                stars=int(r.get("stargazers_count") or 0),
            )
        )
    return repos


def sync_repos_to_knowledge(username: str, output_path: Path | None = None) -> int:
    """Save fetched public repos to data/knowledge/github_projects.md for RAG."""
    repos = fetch_public_repos(username)
    target = output_path or KNOWLEDGE_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# GitHub Projects ({username.strip()})\n"]
    for r in repos:
        lines.append(f"## {r.name}")
        if r.language or r.topics:
            lines.append(f"Tech: {', '.join([r.language] + r.topics if r.language else r.topics)}")
        if r.description:
            lines.append(r.description)
        lines.append(f"URL: {r.url}\n")
    target.write_text("\n".join(lines), encoding="utf-8")
    return len(repos)
