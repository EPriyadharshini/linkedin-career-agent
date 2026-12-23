"""Unit tests for official job APIs, fresher filter, secret redaction, and DB caching."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import requests

from app.db import database
from app.jobs_api import adzuna, greenhouse, lever, remotive
from app.jobs_api.base import get_json, strip_html
from app.jobs_api.filters import check_fresher


class TestJobsApi(unittest.TestCase):
    def test_fresher_filter_positive_and_negative(self):
        ok, kw = check_fresher("Software Engineer (Fresher)", "2027 batch")
        self.assertTrue(ok)
        self.assertEqual(kw, "fresher")

        bad, _ = check_fresher("Senior Software Engineer", "5+ years")
        self.assertFalse(bad)

    def test_strip_html_truncates_to_15000(self):
        raw = "<p>" + ("a" * 20000) + "</p>"
        self.assertEqual(len(strip_html(raw)), 15000)

    def test_adzuna_missing_keys_raises(self):
        with patch.dict(os.environ, {"ADZUNA_APP_ID": "", "ADZUNA_APP_KEY": ""}, clear=False):
            with self.assertRaises(ValueError):
                adzuna.search("python")

    @patch("app.jobs_api.base.requests.get")
    def test_timeout_and_secret_redaction(self, mock_get):
        mock_get.side_effect = requests.RequestException("https://api.adzuna.com?app_key=MY_SECRET failed")
        with self.assertRaises(RuntimeError) as ctx:
            get_json("https://api.adzuna.com", secrets=["MY_SECRET"])
        self.assertNotIn("MY_SECRET", str(ctx.exception))

        mock_get.side_effect = requests.Timeout("timed out")
        with self.assertRaises(RuntimeError):
            get_json("https://example.com")

    @patch("app.jobs_api.base.requests.get")
    def test_429_retries_then_succeeds(self, mock_get):
        r429 = MagicMock(status_code=429, headers={"Retry-After": "0"})
        r200 = MagicMock(status_code=200)
        r200.json.return_value = {"jobs": []}
        mock_get.side_effect = [r429, r200]
        res = get_json("https://remotive.com/api/remote-jobs")
        self.assertEqual(res, {"jobs": []})

    @patch("app.jobs_api.remotive.get_json")
    @patch("app.jobs_api.lever.get_json")
    @patch("app.jobs_api.greenhouse.get_json")
    def test_providers_and_db_dedup(self, mock_gh, mock_lv, mock_rm):
        mock_gh.return_value = {
            "jobs": [
                {"id": 1, "title": "Graduate Engineer", "location": {"name": "Chennai"}, "content": "<p>Python</p>", "absolute_url": "https://gh/1"}
            ]
        }
        mock_lv.return_value = [
            {"id": "a1", "text": "Associate SWE", "categories": {"location": "Remote"}, "descriptionPlain": "Java", "hostedUrl": "https://lv/1"}
        ]
        mock_rm.return_value = {
            "jobs": [
                {"id": 99, "title": "Junior Python Dev", "company_name": "RemCo", "candidate_required_location": "Anywhere", "description": "<p>Python</p>", "url": "https://rm/99", "publication_date": "2026-12-20"}
            ]
        }

        gh_jobs = greenhouse.search("Graduate", board_token="acme")
        lv_jobs = lever.search("Associate", company_slug="acme")
        rm_jobs = remotive.search("Python")
        self.assertEqual(len(gh_jobs), 1)
        self.assertEqual(len(lv_jobs), 1)
        self.assertEqual(len(rm_jobs), 1)

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            with patch.object(database, "DB_PATH", Path(tmp) / "jobs.db"):
                database.save_listings(gh_jobs + lv_jobs + rm_jobs)
                database.save_listings(gh_jobs)  # duplicate re-fetch
                self.assertEqual(len(database.list_listings()), 3)


if __name__ == "__main__":
    unittest.main()
