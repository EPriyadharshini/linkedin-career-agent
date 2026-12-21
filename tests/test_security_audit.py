"""Security and reliability audit unit tests."""
import unittest
from unittest.mock import patch

import requests

from app.bot.telegram_bot import _tg_call, is_authorized
from app.db import database
from app.modules.jd_parser import ParsedJD
from app.modules.jd_tweaks import Tweaks
from app.modules.match_score import MatchResult
from app.workflow import run_jd_workflow


class TestSecurityAudit(unittest.TestCase):
    def test_telegram_authorization_denies_unlisted_and_empty(self):
        self.assertFalse(is_authorized("99999", allowed_ids=""))
        self.assertFalse(is_authorized("99999", allowed_ids="12345,67890"))
        self.assertTrue(is_authorized("12345", allowed_ids="12345,67890"))

    @patch("app.bot.telegram_bot.requests.post")
    def test_telegram_call_redacts_token_on_error(self, mock_post):
        mock_post.side_effect = requests.RequestException("https://api.telegram.org/botSECRET_TOKEN/getUpdates failed")
        with self.assertRaises(RuntimeError) as ctx:
            _tg_call("SECRET_TOKEN", "getUpdates", {})
        self.assertNotIn("SECRET_TOKEN", str(ctx.exception))

    def test_workflow_rejects_malformed_short_or_oversized_jd(self):
        with self.assertRaises(ValueError):
            run_jd_workflow("too short", save=False)
        with self.assertRaises(ValueError):
            run_jd_workflow("x" * 15001, save=False)

    def test_save_job_prevents_duplicate_entries(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            with patch.object(database, "DB_PATH", Path(tmp) / "dup.db"):
                jd = ParsedJD(company="Capgemini", role="Software Engineer")
                match = MatchResult(score=93, required=[], nice_to_have=[])
                tweaks = Tweaks(
                    headline_suggestion="B.Tech",
                    about_additions=[],
                    projects_to_feature=[],
                    skills_to_highlight=[],
                    learn_next=[],
                )
                id1 = database.save_job(jd, match, tweaks, "Note", "Same JD text")
                id2 = database.save_job(jd, match, tweaks, "Note", "Same JD text")
                self.assertEqual(id1, id2)
                self.assertEqual(len(database.list_jobs()), 1)


if __name__ == "__main__":
    unittest.main()
