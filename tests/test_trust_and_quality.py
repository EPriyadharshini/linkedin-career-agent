"""Unit tests for Trust & Verification Engine, Job Quality/Freshness, and Career Intelligence 2.0."""
from datetime import datetime, timedelta, timezone
import unittest

from app.modules.career_intelligence import analyze_career_history
from app.modules.job_quality import assess_freshness, normalize_job_key
from app.modules.trust_engine import compare_resume_bullets, verify_claim

TEST_PROFILE = {
    "name": "Priyadharshini E",
    "education": {"degree": "B.Tech AI & Data Science", "college": "Saveetha Engineering College"},
    "skills": {"languages": ["Python", "Java", "SQL"]},
    "projects": [
        {"name": "Articraft", "tech": ["MERN stack", "React"], "highlights": ["Built a handmade-products marketplace"]}
    ],
    "certifications": ["AWS Cloud Practitioner Essentials"],
}


class TestTrustAndQuality(unittest.TestCase):
    def test_verify_claim_verified_and_unsupported(self):
        v_ok = verify_claim("Built Articraft using React at Saveetha Engineering College.", TEST_PROFILE)
        self.assertEqual(v_ok.status, "VERIFIED")
        self.assertIn("profile.", v_ok.source)

        v_bad = verify_claim("Led Kubernetes cluster migration at Google.", TEST_PROFILE)
        self.assertEqual(v_bad.status, "UNSUPPORTED")

    def test_compare_resume_bullets(self):
        comp = compare_resume_bullets("Made app", "Built a handmade-products marketplace in Articraft", TEST_PROFILE)
        self.assertEqual(comp.status, "VERIFIED")

    def test_job_quality_dedup_and_freshness(self):
        k1 = normalize_job_key("Capgemini!", "Software Engineer", "Adzuna")
        k2 = normalize_job_key("capgemini", "software  engineer", "adzuna")
        self.assertEqual(k1, k2)

        self.assertIn("Unverified", assess_freshness("")["status"])
        recent = (datetime.now(timezone.utc).date() - timedelta(days=2)).strftime("%Y-%m-%d")
        self.assertIn("Fresh", assess_freshness(recent)["status"])

    def test_career_intelligence_outcomes(self):
        jobs = [
            {"role": "SWE", "match_score": 90, "status": "Interview", "missing_skills": '["Docker"]'},
            {"role": "SWE", "match_score": 80, "status": "Applied", "missing_skills": '["Docker", "SQL"]'},
        ]
        res = analyze_career_history(jobs)
        self.assertEqual(res["outcomes"]["interviews"], 1)
        self.assertEqual(res["outcomes"]["applied"], 1)
        self.assertEqual(res["top_missing_skills"][0], ("Docker", 2))


if __name__ == "__main__":
    unittest.main()
