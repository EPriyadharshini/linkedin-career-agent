"""Unit tests for match_score calculation (mocking ask_json)."""
import unittest
from unittest.mock import patch

from app.modules.jd_parser import ParsedJD
from app.modules.match_score import match_profile

DUMMY_PROFILE = {
    "name": "Test User",
    "education": {"degree": "B.E. CS", "college": "Test College"},
    "skills": {"languages": ["Python", "SQL"]},
    "projects": [],
    "certifications": [],
}


class TestMatchScore(unittest.TestCase):
    @patch("app.modules.match_score.ask_json")
    def test_all_matched_returns_100(self, mock_ask):
        mock_ask.side_effect = [
            {"checks": [{"skill": "Python", "matched": True, "evidence": "Python"}]},
            {"checks": [{"skill": "AWS", "matched": True, "evidence": "AWS"}]},
        ]
        jd = ParsedJD(role="Engineer", required_skills=["Python"], nice_to_have_skills=["AWS"])
        res = match_profile(jd, DUMMY_PROFILE)
        self.assertEqual(res.score, 100)

    @patch("app.modules.match_score.ask_json")
    def test_half_required_no_nice_returns_40(self, mock_ask):
        mock_ask.side_effect = [
            {
                "checks": [
                    {"skill": "Python", "matched": True, "evidence": "Python"},
                    {"skill": "Java", "matched": False, "evidence": ""},
                ]
            },
            {"checks": [{"skill": "AWS", "matched": False, "evidence": ""}]},
        ]
        jd = ParsedJD(role="Engineer", required_skills=["Python", "Java"], nice_to_have_skills=["AWS"])
        res = match_profile(jd, DUMMY_PROFILE)
        self.assertEqual(res.score, 40)

    @patch("app.modules.match_score.ask_json")
    def test_empty_nice_to_have_gives_full_20(self, mock_ask):
        mock_ask.return_value = {
            "checks": [{"skill": "Python", "matched": True, "evidence": "Python"}]
        }
        jd = ParsedJD(role="Engineer", required_skills=["Python"], nice_to_have_skills=[])
        res = match_profile(jd, DUMMY_PROFILE)
        self.assertEqual(res.score, 100)


if __name__ == "__main__":
    unittest.main()
