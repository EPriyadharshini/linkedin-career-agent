"""Unit tests for multi-source Contacts v2 (validation, consent, dedup, field sources, CSV import)."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app.db import database
from app.modules.contact_import import (
    commit_import,
    decode_csv_bytes,
    detect_linkedin_connections,
    preview_generic_csv,
    preview_linkedin_connections,
)

LINKEDIN_CSV = b"""\xef\xbb\xbfNotes:
Line 2
Line 3
First Name,Last Name,URL,Email Address,Company,Position,Connected On
Ananya,R,https://www.linkedin.com/in/ananya/?trk=1,a@example.com,Capgemini,Software Engineer,18 Dec 2025
"""


class TestContactsV2(unittest.TestCase):
    def test_validation_and_consent_rules(self):
        with self.assertRaises(ValueError):
            database.validate_contact_data({"name": ""})
        with self.assertRaises(ValueError):
            database.validate_contact_data({"name": "A", "profile_url": "ftp://bad"})
        with self.assertRaises(ValueError):
            database.validate_contact_data({"name": "A", "email": "not-an-email", "email_origin": "manual"})
        with self.assertRaises(ValueError):
            database.validate_contact_data({"name": "A", "email": "a@b.com", "email_origin": ""})

    def test_duplicate_detection_and_same_name_not_merged(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            with patch.object(database, "DB_PATH", Path(tmp) / "c.db"):
                id1, s1 = database.add_contact({
                    "name": "Ananya R",
                    "profile_url": "https://www.linkedin.com/in/ananya/?trk=abc",
                    "company": "Capgemini",
                    "source": "LinkedIn export",
                })
                self.assertEqual(s1, "created")

                # Duplicate by normalized URL fills empty email
                id2, s2 = database.add_contact({
                    "name": "Ananya R",
                    "profile_url": "https://linkedin.com/in/ananya",
                    "email": "ananya@example.com",
                    "email_origin": "shared_by_contact",
                    "source": "Manual",
                })
                self.assertEqual(id1, id2)
                self.assertEqual(s2, "updated")
                sources = database.get_contact_field_sources(id1)
                self.assertEqual(sources["company"], "LinkedIn export")
                self.assertEqual(sources["email"], "Manual")

                # Same name with different URL is NOT merged
                id3, s3 = database.add_contact({
                    "name": "Ananya R",
                    "profile_url": "https://linkedin.com/in/ananya-other",
                    "source": "Manual",
                })
                self.assertNotEqual(id1, id3)
                self.assertEqual(s3, "created")

    def test_csv_import_linkedin_generic_and_delete_by_source(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            with patch.object(database, "DB_PATH", Path(tmp) / "imp.db"):
                rows = decode_csv_bytes(LINKEDIN_CSV)
                idx = detect_linkedin_connections(rows)
                self.assertIsNotNone(idx)
                prev = preview_linkedin_connections(rows, idx)
                self.assertEqual(prev["valid_count"], 1)
                res1 = commit_import(prev["valid_rows"])
                self.assertEqual(res1["created"], 1)
                res2 = commit_import(prev["valid_rows"])
                self.assertEqual(res2["skipped"], 1)

                # Generic CSV
                g_prev = preview_generic_csv(
                    ["Full Name", "Org", "Mail"],
                    [["Ravi K", "TCS", "ravi@tcs.com"], ["", "TCS", "bad"]],
                    {"name": "Full Name", "company": "Org", "email": "Mail"},
                    source="Apollo",
                    email_origin="provider_export",
                )
                self.assertEqual(g_prev["valid_count"], 1)
                self.assertEqual(g_prev["invalid_count"], 1)
                commit_import(g_prev["valid_rows"])
                self.assertEqual(len(database.search_contacts("Ravi", {"source": "Apollo"})), 1)
                self.assertEqual(database.delete_contacts_by_source("Apollo"), 1)


if __name__ == "__main__":
    unittest.main()
