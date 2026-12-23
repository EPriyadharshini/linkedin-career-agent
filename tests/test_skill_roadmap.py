"""Unit tests for skill_roadmap (mocking ask_json)."""
import unittest
from unittest.mock import patch

from app.modules.skill_roadmap import SkillRoadmap, generate_roadmap


class TestSkillRoadmap(unittest.TestCase):
    @patch("app.modules.skill_roadmap.ask_json")
    def test_generate_roadmap_returns_valid_model(self, mock_ask):
        mock_ask.return_value = {
            "role": "Software Engineer",
            "missing_skills": ["Azure"],
            "weeks": [
                {
                    "week": "Week 1",
                    "focus_skills": ["Azure"],
                    "free_resources": ["Microsoft Learn AZ-900"],
                    "mini_project": "Deploy a static web app on Azure",
                }
            ],
        }
        rm = generate_roadmap(["Azure"], role="Software Engineer")
        self.assertIsInstance(rm, SkillRoadmap)
        self.assertEqual(len(rm.weeks), 1)

    def test_empty_missing_skills_raises(self):
        with self.assertRaises(ValueError):
            generate_roadmap([])


if __name__ == "__main__":
    unittest.main()
