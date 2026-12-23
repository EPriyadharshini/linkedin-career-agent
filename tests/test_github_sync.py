"""Unit tests for GitHub API sync (mocking requests.get)."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from app.modules.github_sync import fetch_public_repos, sync_repos_to_knowledge


class TestGitHubSync(unittest.TestCase):
    @patch("app.modules.github_sync.requests.get")
    def test_fetch_and_sync_public_repos(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.json.return_value = [
            {
                "name": "Articraft",
                "description": "Handmade-products marketplace",
                "language": "JavaScript",
                "topics": ["mern", "react"],
                "html_url": "https://github.com/EPriyadharshini/Articraft",
                "stargazers_count": 2,
                "fork": False,
            },
            {"name": "forked-repo", "fork": True},
        ]
        mock_get.return_value = mock_resp

        repos = fetch_public_repos("EPriyadharshini")
        self.assertEqual(len(repos), 1)
        self.assertEqual(repos[0].name, "Articraft")

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "github_projects.md"
            count = sync_repos_to_knowledge("EPriyadharshini", output_path=out)
            self.assertEqual(count, 1)
            self.assertIn("Handmade-products marketplace", out.read_text(encoding="utf-8"))

    def test_empty_username_raises(self):
        with self.assertRaises(ValueError):
            fetch_public_repos("   ")


if __name__ == "__main__":
    unittest.main()
