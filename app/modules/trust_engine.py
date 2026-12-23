"""Trust & Verification Engine: validate AI-generated career content against real profile facts."""
from typing import List

from pydantic import BaseModel

from app.profile import load_profile


class ClaimVerification(BaseModel):
    claim: str
    status: str  # VERIFIED | PARTIALLY_SUPPORTED | UNSUPPORTED | NEEDS_USER_CONFIRMATION
    evidence: str = ""
    source: str = ""


class BulletComparison(BaseModel):
    original: str
    suggested: str
    evidence: str
    status: str


def _profile_corpus(profile: dict) -> tuple[str, dict[str, str]]:
    """Build searchable lowercase text and source map from profile.json."""
    sources: dict[str, str] = {}
    edu = profile.get("education", {})
    if edu.get("college"):
        sources[edu["college"].lower()] = "profile.education.college"
    if edu.get("degree"):
        sources[edu["degree"].lower()] = "profile.education.degree"
    for group, items in profile.get("skills", {}).items():
        for s in items:
            sources[s.lower()] = f"profile.skills.{group}"
    for p in profile.get("projects", []):
        sources[p["name"].lower()] = f"profile.projects.{p['name']}"
        for t in p.get("tech", []):
            sources[t.lower()] = f"profile.projects.{p['name']}.tech"
        for h in p.get("highlights", []):
            sources[h.lower()] = f"profile.projects.{p['name']}.highlights"
    for c in profile.get("certifications", []):
        sources[c.lower()] = "profile.certifications"
    corpus = " | ".join(sources.keys())
    return corpus, sources


def verify_claim(claim: str, profile: dict | None = None, rag_chunks: List[dict] | None = None) -> ClaimVerification:
    """Verify a generated claim against profile.json and optional RAG chunks."""
    text = (claim or "").strip()
    if not text:
        return ClaimVerification(claim="", status="UNSUPPORTED", evidence="", source="")

    profile = profile or load_profile()
    corpus, sources = _profile_corpus(profile)
    lower = text.lower()

    # Direct match against known profile facts
    matched_evidence = []
    matched_sources = []
    for fact, src in sources.items():
        if fact and fact in lower:
            matched_evidence.append(fact)
            matched_sources.append(src)

    if rag_chunks:
        for ch in rag_chunks:
            ch_title = (ch.get("title") or "").lower()
            if ch_title and ch_title in lower:
                matched_evidence.append(ch.get("title", ""))
                matched_sources.append(f"rag.{ch.get('source', 'kb')}")

    if matched_evidence:
        return ClaimVerification(
            claim=text,
            status="VERIFIED",
            evidence="; ".join(dict.fromkeys(matched_evidence))[:200],
            source=", ".join(dict.fromkeys(matched_sources)),
        )

    # Check token overlap for partial support
    tokens = [w.strip(".,():;") for w in lower.split() if len(w) > 4]
    overlap = [t for t in tokens if t in corpus]
    if overlap:
        return ClaimVerification(
            claim=text,
            status="PARTIALLY_SUPPORTED",
            evidence=f"Related terms in profile: {', '.join(dict.fromkeys(overlap[:5]))}",
            source="profile.json",
        )

    return ClaimVerification(
        claim=text,
        status="UNSUPPORTED",
        evidence="No supporting evidence found in profile.json or RAG knowledge base.",
        source="",
    )


def compare_resume_bullets(original: str, suggested: str, profile: dict | None = None) -> BulletComparison:
    """Compare original vs suggested resume bullet and verify against profile."""
    ver = verify_claim(suggested, profile=profile)
    return BulletComparison(
        original=original,
        suggested=suggested,
        evidence=ver.evidence,
        status=ver.status,
    )
