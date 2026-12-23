"""End-to-end & Career Intelligence Engine tests."""
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from app.db import database
from app.modules.career_intelligence import analyze_career_history
from app.modules.jd_parser import ParsedJD
from app.modules.jd_tweaks import Tweaks
from app.modules.match_score import MatchResult


class TestCareerIntelligenceAndE2E(unittest.TestCase):
    def test_career_intelligence_identifies_top_gap_and_db_latency(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            with patch.object(database, "DB_PATH", Path(tmp) / "intel.db"):
                t0 = time.perf_counter()
                for i in range(10):
                    jd = ParsedJD(company=f"Co{i}", role="Software Engineer")
                    match = MatchResult(
                        score=80,
                        required=[],
                        nice_to_have=[{"skill": "Docker", "matched": False, "evidence": ""}],
                    )
                    tweaks = Tweaks(
                        headline_suggestion="B.Tech",
                        about_additions=[],
                        projects_to_feature=[],
                        skills_to_highlight=[],
                        learn_next=[],
                    )
                    database.save_job(jd, match, tweaks, "Note", f"JD text {i}")
                db_ms = (time.perf_counter() - t0) * 1000
                self.assertLess(db_ms, 2000)

                intel = analyze_career_history(database.list_jobs())
                self.assertEqual(intel["total_jobs"], 10)
                self.assertEqual(intel["avg_score"], 80.0)
                self.assertEqual(intel["top_missing_skills"][0], ("Docker", 10))
                self.assertTrue(any("Docker" in r for r in intel["recommendations"]))


if __name__ == "__main__":
    unittest.main()
