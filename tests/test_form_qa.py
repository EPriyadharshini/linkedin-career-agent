"""Unit tests for form_qa (mocking ask_json)."""
import unittest
from unittest.mock import patch

from app.modules.form_qa import draft_application_answer

TEST_PROFILE = {
    "name": "Priyadharshini E",
    "education": {"degree": "B.Tech AI & Data Science", "college": "Saveetha Engineering College", "batch": "2027"},
    "skills": {"languages": ["Python", "Java"]},
    "projects": [{"name": "Articraft", "tech": ["MERN stack"], "highlights": ["Built a handmade-products marketplace"]}],
    "certifications": [],
}


class TestFormQA(unittest.TestCase):
    @patch("app.modules.form_qa.ask_json")
    def test_draft_application_answer_returns_text(self, mock_ask):
        mock_ask.return_value = {"answer": "I built Articraft, a handmade-products marketplace."}
        ans = draft_application_answer("Describe your key project.", "Capgemini", "SWE", TEST_PROFILE)
        self.assertIn("Articraft", ans)

    def test_short_question_raises(self):
        with self.assertRaises(ValueError):
            draft_application_answer("Hi", profile=TEST_PROFILE)


if __name__ == "__main__":
    unittest.main()
