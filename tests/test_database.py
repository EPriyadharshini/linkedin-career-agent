"""Unit tests for SQLite database follow-up queries."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app.db import database
from app.modules.jd_parser import ParsedJD
from app.modules.jd_tweaks import Tweaks
from app.modules.match_score import MatchResult


class TestDatabaseFollowUps(unittest.TestCase):
    def test_list_due_follow_ups_returns_active_jobs(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            tmp_db = Path(tmp) / "test.db"
            with patch.object(database, "DB_PATH", tmp_db):
                jd = ParsedJD(company="Capgemini", role="Software Engineer")
                match = MatchResult(score=93, required=[], nice_to_have=[])
                tweaks = Tweaks(
                    headline_suggestion="B.Tech",
                    about_additions=[],
                    projects_to_feature=[],
                    skills_to_highlight=[],
                    learn_next=[],
                )
                job_id = database.save_job(jd, match, tweaks, "Note", "JD")
                due = database.list_due_follow_ups(days_ahead=7)
                self.assertEqual(len(due), 1)
                self.assertEqual(due[0]["id"], job_id)

                database.update_status(job_id, "Rejected")
                self.assertEqual(database.list_due_follow_ups(days_ahead=7), [])


if __name__ == "__main__":
    unittest.main()
