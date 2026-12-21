"""Unit tests for Streamlit UI authentication helper."""
import os
import unittest
from unittest.mock import patch

from app.ui.auth import auth_enabled, check_credentials


class TestUiAuth(unittest.TestCase):
    def test_auth_disabled_when_env_unset(self):
        with patch.dict(os.environ, {"APP_USERNAME": "", "APP_PASSWORD": ""}, clear=False):
            self.assertFalse(auth_enabled())
            self.assertTrue(check_credentials("any", "any"))

    def test_auth_enabled_validates_credentials(self):
        with patch.dict(os.environ, {"APP_USERNAME": "priya", "APP_PASSWORD": "secret"}, clear=False):
            self.assertTrue(auth_enabled())
            self.assertTrue(check_credentials("priya", "secret"))
            self.assertFalse(check_credentials("priya", "wrong"))
            self.assertFalse(check_credentials("other", "secret"))


if __name__ == "__main__":
    unittest.main()
