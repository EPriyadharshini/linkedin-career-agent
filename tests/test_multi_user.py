"""Unit tests for multi-user registration, password hashing, and authentication."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app.db import database
from app.modules.jd_parser import ParsedJD
from app.modules.jd_tweaks import Tweaks
from app.modules.match_score import MatchResult


class TestMultiUser(unittest.TestCase):
    def test_create_and_authenticate_user(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            with patch.object(database, "DB_PATH", Path(tmp) / "users.db"):
                uid = database.create_user("priya_test", "secret123")
                self.assertGreater(uid, 0)
                user = database.authenticate_user("priya_test", "secret123")
                self.assertIsNotNone(user)
                self.assertEqual(user["id"], uid)
                self.assertIsNone(database.authenticate_user("priya_test", "wrong"))

                with self.assertRaises(ValueError):
                    database.create_user("priya_test", "secret123")


    def test_save_and_get_user_profile(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            with patch.object(database, "DB_PATH", Path(tmp) / "prof.db"):
                uid = database.create_user("alice", "pass1234")
                self.assertIsNone(database.get_user_profile(uid))
                database.save_user_profile(uid, {"name": "Alice", "skills": {"core": ["Python"]}})
                loaded = database.get_user_profile(uid)
                self.assertEqual(loaded["name"], "Alice")


if __name__ == "__main__":
    unittest.main()
