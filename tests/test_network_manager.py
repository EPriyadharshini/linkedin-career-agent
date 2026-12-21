"""Unit tests for network_manager (mocking ask_json)."""
import unittest
from unittest.mock import patch

from app.modules.network_manager import OutreachDraft, generate_outreach

TEST_PROFILE = {
    "name": "Priyadharshini E",
    "education": {"degree": "B.Tech AI & Data Science", "college": "Saveetha Engineering College"},
    "skills": {"languages": ["Python"]},
    "projects": [{"name": "TestGen", "tech": ["Python"], "highlights": ["Built test generator"]}],
    "certifications": [],
}


class TestNetworkManager(unittest.TestCase):
    @patch("app.modules.network_manager.ask_json")
    def test_generate_outreach_truncates_connection_note_to_300(self, mock_ask):
        mock_ask.return_value = {
            "connection_note": "A" * 350,
            "follow_up_dm": "Hello, I am interested in the Software Engineer role.",
        }
        draft = generate_outreach("Capgemini", "Software Engineer", "Recruiter", TEST_PROFILE)
        self.assertIsInstance(draft, OutreachDraft)
        self.assertEqual(len(draft.connection_note), 300)

    def test_missing_company_or_role_raises(self):
        with self.assertRaises(ValueError):
            generate_outreach("", "Software Engineer", "Recruiter", TEST_PROFILE)


if __name__ == "__main__":
    unittest.main()
