import os
import tempfile
import unittest
from unittest.mock import patch

from app.services.learning_dna_certificate_service import (
    CertificateGenerationError,
    LearningDNACertificateService,
)


class LearningDNACertificateServiceTest(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.service = LearningDNACertificateService(output_dir=self.tmp_dir.name)
        self.profile = {
            "learning_archetype": "Strategic Thinker",
            "strengths": ["Planning", "Analytical decomposition"],
            "growth_areas": ["Creative risk-taking", "Presentation confidence"],
            "subject_recommendations": ["Economics", "Operations Basics"],
            "aptitude_narrative_summary": "Strong planning and systems awareness.",
            "confidence_score": 0.84,
        }
        self.scores = {
            "logical_reasoning": 82,
            "creativity": 66,
            "analytical_thinking": 88,
            "communication": 70,
            "problem_solving": 91,
        }
        self.ai_summary = "Learner demonstrates structured reasoning and strong execution focus."

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_generate_public_certificate(self):
        with patch.object(self.service, "_persist_certificate_metadata", return_value=None):
            result = self.service.generate_certificate(
                student_id=2,
                student_name="Test Student",
                learning_profile=self.profile,
                scores=self.scores,
                ai_summary=self.ai_summary,
                base_url="http://127.0.0.1:8000",
                access_level="public",
            )
        self.assertEqual(result["access_level"], "public")
        self.assertTrue(os.path.exists(result["file_path"]))
        self.assertTrue(result["download_url"].startswith("http://127.0.0.1:8000/"))

    def test_generate_private_certificate_and_token_resolution(self):
        with patch.object(self.service, "_persist_certificate_metadata", return_value=None):
            result = self.service.generate_certificate(
                student_id=3,
                student_name="Private Student",
                learning_profile=self.profile,
                scores=self.scores,
                ai_summary=self.ai_summary,
                base_url="http://127.0.0.1:8000",
                access_level="private",
            )
        self.assertEqual(result["access_level"], "private")
        token = result["private_download_token"]
        resolved = self.service.resolve_private_download(token)
        self.assertTrue(os.path.exists(resolved))

    def test_invalid_score_validation(self):
        bad_scores = dict(self.scores)
        bad_scores["communication"] = 120
        with self.assertRaises(CertificateGenerationError):
            self.service.generate_certificate(
                student_id=4,
                student_name="Bad Score Student",
                learning_profile=self.profile,
                scores=bad_scores,
                ai_summary=self.ai_summary,
                base_url="http://127.0.0.1:8000",
                access_level="public",
            )


if __name__ == "__main__":
    unittest.main()
