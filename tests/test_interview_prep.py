"""Unit tests for interview_prep (mocking ask_json)."""
import unittest
from unittest.mock import patch

from app.modules.interview_prep import PrepPack, generate_prep_pack

TEST_PROFILE = {
    "name": "Priyadharshini E",
    "education": {"degree": "B.Tech AI & Data Science", "college": "Saveetha Engineering College"},
    "skills": {"languages": ["Python", "Java"]},
    "projects": [{"name": "Articraft", "tech": ["MERN stack"], "highlights": ["Built a handmade-products marketplace"]}],
    "certifications": [],
}


class TestInterviewPrep(unittest.TestCase):
    @patch("app.modules.interview_prep.ask_json")
    def test_generate_prep_pack_returns_valid_model(self, mock_ask):
        mock_ask.return_value = {
            "intro_pitch": "I am Priyadharshini E from Saveetha Engineering College.",
            "core_topics": ["OOP", "DBMS", "SQL"],
            "questions": [{"question": "Tell me about Articraft.", "answer_outline": "MERN marketplace."}],
        }
        pack = generate_prep_pack("Capgemini", "Software Engineer", "Java, SQL", TEST_PROFILE)
        self.assertIsInstance(pack, PrepPack)
        self.assertEqual(len(pack.questions), 1)

    def test_missing_role_raises(self):
        with self.assertRaises(ValueError):
            generate_prep_pack("Capgemini", "", "", TEST_PROFILE)


if __name__ == "__main__":
    unittest.main()
