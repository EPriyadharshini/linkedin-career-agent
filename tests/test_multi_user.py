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


if __name__ == "__main__":
    unittest.main()
