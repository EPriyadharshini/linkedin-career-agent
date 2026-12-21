"""Unit tests for RAG knowledge chunking and SQLite vector store (mocked embeddings)."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app.rag import store
from app.rag.knowledge import build_chunks

TEST_PROFILE = {
    "name": "Priyadharshini E",
    "education": {"degree": "B.Tech AI & Data Science", "college": "Saveetha Engineering College", "batch": "2027"},
    "skills": {"languages": ["Python", "Java"]},
    "projects": [
        {"name": "Articraft", "tech": ["React", "Express", "MongoDB"], "highlights": ["Built a handmade-products marketplace"]},
        {"name": "TestGen", "tech": ["Python", "Gemini API"], "highlights": ["Built an automated test case generator"]},
    ],
    "certifications": ["AWS Cloud Practitioner Essentials"],
}


class TestRag(unittest.TestCase):
    def test_build_chunks_creates_project_skill_cert_edu_chunks(self):
        with tempfile.TemporaryDirectory() as tmp:
            chunks = build_chunks(profile=TEST_PROFILE, knowledge_dir=Path(tmp))
            types = {c["type"] for c in chunks}
            self.assertEqual(types, {"project", "skill", "cert", "education"})

    @patch("app.rag.store.embed")
    def test_index_knowledge_caches_unchanged_and_searches(self, mock_embed):
        mock_embed.side_effect = lambda texts: [[1.0, 0.0] if "Articraft" in t else [0.0, 1.0] for t in texts]
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            with patch.object(store, "DB_PATH", Path(tmp) / "kb.db"):
                n1 = store.index_knowledge(profile=TEST_PROFILE, knowledge_dir=Path(tmp))
                self.assertEqual(n1, 5)
                n2 = store.index_knowledge(profile=TEST_PROFILE, knowledge_dir=Path(tmp))
                self.assertEqual(n2, 0)  # cached!

                mock_embed.side_effect = None
                mock_embed.return_value = [[1.0, 0.0]]
                results = store.search("React marketplace", k=2, type="project")
                self.assertEqual(results[0]["title"], "Articraft")


if __name__ == "__main__":
    unittest.main()
