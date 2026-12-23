"""Unit tests for rounds tracker, weekly report, mail helper, and orchestrator."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app.bot.telegram_bot import build_weekly_report
from app.db import database
from app.modules.mail_helper import MailDraft, analyze_email
from app.orchestrator import route_request


class TestRemainingFeatures(unittest.TestCase):
    def test_rounds_and_weekly_report(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            with patch.object(database, "DB_PATH", Path(tmp) / "r.db"):
                rid = database.add_round(1, "Online Assessment", "2026-12-25", "HackerRank")
                self.assertEqual(len(database.list_rounds(1)), 1)
                database.update_round_status(rid, "Cleared")
                self.assertEqual(database.list_rounds(1)[0]["status"], "Cleared")
                report = build_weekly_report()
                self.assertIn("Weekly Placement Report", report)

    @patch("app.modules.mail_helper.ask_json")
    def test_mail_helper_drafts_reply(self, mock_ask):
        mock_ask.return_value = {
            "category": "recruiter",
            "summary": "Interview invite from Capgemini",
            "reply_draft": "Thank you for the opportunity.",
        }
        res = analyze_email("Interview Invite", "We would like to schedule an interview.")
        self.assertIsInstance(res, MailDraft)
        self.assertEqual(res.category, "recruiter")

    @patch("app.orchestrator.ask_json")
    def test_orchestrator_routes_weekly_report(self, mock_ask):
        mock_ask.return_value = {"action": "weekly_report", "argument": "", "company": "", "role": ""}
        out = route_request("Show my weekly placement report")
        self.assertEqual(out["action"], "weekly_report")
        self.assertIn("Weekly Placement Report", out["result"])

    @patch("app.orchestrator.generate_roadmap")
    @patch("app.orchestrator.ask_json")
    def test_orchestrator_handles_none_company_for_roadmap(self, mock_ask, mock_roadmap):
        mock_ask.return_value = {"action": "skill_roadmap", "argument": "AI engineering", "company": None, "role": None}
        mock_roadmap.return_value = {"role": "Software Engineer", "weeks": []}
        out = route_request("give AI engineering roadmap for 30 days")
        self.assertEqual(out["action"], "skill_roadmap")


if __name__ == "__main__":
    unittest.main()
