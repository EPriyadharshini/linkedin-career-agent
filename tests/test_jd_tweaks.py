"""Unit tests for jd_tweaks grounding checks (mocking ask_json)."""
import unittest
from unittest.mock import patch

from app.modules.jd_parser import ParsedJD
from app.modules.jd_tweaks import generate_cover_note, generate_tweaks, highlight_jd_keywords
from app.modules.match_score import MatchResult

TEST_PROFILE = {
    "name": "Priyadharshini E",
    "education": {
        "degree": "B.Tech AI & Data Science",
        "college": "Saveetha Engineering College",
        "batch": "2027",
    },
    "linkedin": {"headline": "Student", "about": "About"},
    "skills": {"languages": ["Python", "Java"]},
    "projects": [
        {"name": "Articraft", "tech": ["React", "Express", "MongoDB"], "highlights": ["Built a handmade-products marketplace"]},
        {"name": "TestGen", "tech": ["Python"], "highlights": ["Built test generator"]},
    ],
    "certifications": [],
}


class TestJdTweaksGrounding(unittest.TestCase):
    @patch("app.modules.jd_tweaks.ask_json")
    def test_tweaks_retries_on_unlisted_project_then_raises(self, mock_ask):
        mock_ask.return_value = {
            "headline_suggestion": "B.Tech AI & Data Science",
            "about_additions": ["Python"],
            "projects_to_feature": ["Fake Project"],
            "skills_to_highlight": ["Python"],
            "learn_next": [],
        }
        jd = ParsedJD(company="Capgemini", role="Software Engineer")
        match = MatchResult(score=90, required=[], nice_to_have=[])
        with self.assertRaises(RuntimeError):
            generate_tweaks(jd, match, TEST_PROFILE)
        self.assertEqual(mock_ask.call_count, 2)

    @patch("app.modules.jd_tweaks.ask_json")
    def test_cover_note_retries_when_college_missing_and_succeeds(self, mock_ask):
        mock_ask.side_effect = [
            {"cover_note": "I studied at Anna University and built Articraft."},
            {
                "cover_note": (
                    "I am a B.Tech AI & Data Science student at Saveetha Engineering College "
                    "and built Articraft and TestGen."
                )
            },
        ]
        jd = ParsedJD(company="Capgemini", role="Software Engineer")
        note = generate_cover_note(jd, TEST_PROFILE)
        self.assertIn("Saveetha Engineering College", note)
        self.assertEqual(mock_ask.call_count, 2)

    @patch("app.modules.jd_tweaks.ask_json")
    def test_cover_note_rejects_unsupported_project_description(self, mock_ask):
        mock_ask.return_value = {
            "cover_note": (
                "I am a B.Tech AI & Data Science student at Saveetha Engineering College "
                "and built Articraft, an AI-powered content and artifact workflow application."
            )
        }
        jd = ParsedJD(company="Capgemini", role="Software Engineer")
        with self.assertRaises(RuntimeError):
            generate_cover_note(jd, TEST_PROFILE)
        self.assertEqual(mock_ask.call_count, 2)

    def test_highlight_jd_keywords_marks_matched_and_missing(self):
        html_out = highlight_jd_keywords("Need Python and Docker.", ["Python"], ["Docker"])
        self.assertIn("#d4edda", html_out)
        self.assertIn("#f8d7da", html_out)


if __name__ == "__main__":
    unittest.main()
