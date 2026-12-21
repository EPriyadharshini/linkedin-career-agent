"""Unit tests for post_planner (mocking ask_json)."""
import unittest
from unittest.mock import patch

from app.modules.post_planner import PostDraft, generate_post

TEST_PROFILE = {
    "name": "Priyadharshini E",
    "education": {"degree": "B.Tech AI & Data Science", "college": "Saveetha Engineering College"},
    "skills": {"languages": ["Python"]},
    "projects": [{"name": "TestGen", "tech": ["Python"], "highlights": ["Built test generator"]}],
    "certifications": [],
}


class TestPostPlanner(unittest.TestCase):
    @patch("app.modules.post_planner.ask_json")
    def test_generate_post_returns_valid_draft(self, mock_ask):
        mock_ask.return_value = {
            "topic": "Building TestGen",
            "hook": "How I automated test case generation with Python.",
            "body": "I built TestGen using Python to structure test outputs.",
            "hashtags": ["#Python", "#AI", "#Projects"],
        }
        draft = generate_post("Building TestGen", TEST_PROFILE)
        self.assertIsInstance(draft, PostDraft)
        self.assertEqual(draft.topic, "Building TestGen")

    def test_empty_topic_raises_value_error(self):
        with self.assertRaises(ValueError):
            generate_post("   ", TEST_PROFILE)


if __name__ == "__main__":
    unittest.main()
