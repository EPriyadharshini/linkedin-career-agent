"""Unit tests for Telegram bot formatting and follow-up reminders."""
import unittest
from unittest.mock import patch

from app.bot.telegram_bot import format_jd_reply, send_follow_up_reminders
from app.modules.jd_parser import ParsedJD
from app.modules.jd_tweaks import Tweaks
from app.modules.match_score import MatchResult


class TestTelegramBot(unittest.TestCase):
    def test_format_jd_reply_contains_score_and_cover_note(self):
        res = {
            "jd": ParsedJD(company="Capgemini", role="Software Engineer"),
            "match": MatchResult(score=93, required=[], nice_to_have=[]),
            "tweaks": Tweaks(
                headline_suggestion="B.Tech AI & Data Science",
                about_additions=[],
                projects_to_feature=[],
                skills_to_highlight=[],
                learn_next=[],
            ),
            "cover_note": "Dear Capgemini Hiring Team...",
        }
        msg = format_jd_reply(res)
        self.assertIn("93/100", msg)
        self.assertIn("Dear Capgemini Hiring Team", msg)

    @patch("app.bot.telegram_bot._tg_call")
    @patch("app.bot.telegram_bot.list_due_follow_ups")
    def test_send_follow_up_reminders_sends_when_due(self, mock_due, mock_tg):
        mock_due.return_value = [
            {"id": 1, "company": "Capgemini", "role": "Software Engineer", "follow_up_date": "2026-12-27"}
        ]
        count = send_follow_up_reminders("fake-token", "12345")
        self.assertEqual(count, 1)
        mock_tg.assert_called_once()


if __name__ == "__main__":
    unittest.main()
