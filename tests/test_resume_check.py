"""Unit tests for resume_check (mocking ask_json)."""
import unittest
from unittest.mock import patch

from app.modules.jd_parser import ParsedJD
from app.modules.resume_check import check_resume, redact_pii

TEST_PROFILE = {
    "name": "Priyadharshini E",
    "education": {"degree": "B.Tech AI & Data Science", "college": "Saveetha Engineering College"},
    "skills": {"languages": ["Python", "Java"]},
    "projects": [{"name": "Articraft", "tech": ["React", "MongoDB"], "highlights": ["Built marketplace"]}],
    "certifications": [],
}


class TestResumeCheck(unittest.TestCase):
    @patch("app.modules.resume_check.ask_json")
    def test_check_resume_finds_matched_missing_and_bullets(self, mock_ask):
        mock_ask.return_value = {"tailored_bullets": {"Articraft": ["Built marketplace using React and MongoDB"]}}
        jd = ParsedJD(role="Software Engineer", required_skills=["Python", "SQL"], nice_to_have_skills=["AWS"])
        res = check_resume("Priya priya@example.com github.com/priya Python developer", jd, TEST_PROFILE)
        self.assertEqual(res.matched_keywords, ["Python"])
        self.assertEqual(res.missing_keywords, ["SQL", "AWS"])
        self.assertIn("Articraft", res.tailored_bullets)

    def test_short_resume_raises(self):
        jd = ParsedJD(role="Software Engineer", required_skills=["Python"])
        with self.assertRaises(ValueError):
            check_resume("too short", jd, TEST_PROFILE)

    def test_redact_pii_masks_email_and_phone(self):
        cleaned = redact_pii("Contact priya@example.com or +91 98765 43210")
        self.assertNotIn("priya@example.com", cleaned)
        self.assertNotIn("98765", cleaned)
        self.assertIn("[EMAIL]", cleaned)
        self.assertIn("[PHONE]", cleaned)


if __name__ == "__main__":
    unittest.main()
