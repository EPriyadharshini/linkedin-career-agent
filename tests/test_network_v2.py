"""Unit tests for Network Manager v2 (CSV import, insights, outreach, goals)."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app.db import database
from app.modules.network_import import (
    compute_network_insights,
    find_unfollow_candidates,
    parse_connections_csv,
    parse_following_csv,
    search_ideas,
)

SAMPLE_CONNECTIONS_CSV = b"""\xef\xbb\xbfNotes:
Line 2
Line 3
First Name,Last Name,URL,Email Address,Company,Position,Connected On
Ananya,R,https://linkedin.com/in/ananya,a@example.com,Capgemini,Software Engineer,18 Dec 2025
Ravi,K,https://linkedin.com/in/ravi,,Infosys,Technical Recruiter,10 Nov 2025
"""


class TestNetworkV2(unittest.TestCase):
    def test_parse_connections_csv_skips_notes_and_email(self):
        rows = parse_connections_csv(SAMPLE_CONNECTIONS_CSV)
        self.assertEqual(len(rows), 2)
        self.assertNotIn("email", rows[0])
        self.assertEqual(rows[0]["company"], "Capgemini")
        self.assertEqual(rows[0]["connected_on"], "2025-12-18")

    def test_insights_and_search_ideas(self):
        rows = parse_connections_csv(SAMPLE_CONNECTIONS_CSV)
        insights = compute_network_insights(rows)
        self.assertEqual(insights["total"], 2)
        self.assertEqual(insights["roles"]["Recruiter/HR"], 1)
        self.assertEqual(insights["roles"]["Engineer"], 1)
        ideas = search_ideas("Capgemini", "Backend")
        self.assertTrue(any("Capgemini talent acquisition" in i for i in ideas))

    def test_following_audit_rules(self):
        csv_bytes = b"Organization\nPython Weekly\nRandom Memes\n"
        rows = parse_following_csv(csv_bytes)
        audited = find_unfollow_candidates(rows, ["Python", "AI"])
        self.assertFalse(audited[0]["unfollow_candidate"])
        self.assertTrue(audited[1]["unfollow_candidate"])

    def test_db_connections_upsert_outreach_and_goals(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            with patch.object(database, "DB_PATH", Path(tmp) / "net.db"):
                rows = parse_connections_csv(SAMPLE_CONNECTIONS_CSV)
                database.upsert_connections(rows)
                database.upsert_connections(rows)
                self.assertEqual(len(database.list_connections()), 2)

                oid = database.save_outreach("Ananya", "Capgemini", "SWE", "connection note", "Hi Ananya")
                database.update_outreach_status(oid, "Sent")
                self.assertEqual(len(database.list_due_outreach_follow_ups(days_ahead=5)), 1)

                prog = database.get_weekly_progress()
                self.assertEqual(prog["conn_done"], 1)
                self.assertEqual(prog["conn_target"], 5)


if __name__ == "__main__":
    unittest.main()
