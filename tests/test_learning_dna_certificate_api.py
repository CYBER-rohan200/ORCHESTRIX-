import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app


class LearningDNACertificateApiTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.payload = {
            "student_id": 12,
            "student_name": "API Student",
            "learning_profile": {
                "learning_archetype": "Systems Solver",
                "strengths": ["System mapping", "Problem decomposition"],
                "growth_areas": ["Communication depth", "Creative iteration"],
                "subject_recommendations": ["Computer Science", "Applied Mathematics"],
                "aptitude_narrative_summary": "Learner excels in structured systems-level problem solving.",
                "confidence_score": 0.81,
            },
            "scores": {
                "logical_reasoning": 85,
                "creativity": 68,
                "analytical_thinking": 90,
                "communication": 62,
                "problem_solving": 92,
            },
            "ai_summary": "Consistent high analytical and systems performance.",
            "access_level": "private",
            "expires_in_seconds": 3600,
        }

    def test_generate_private_certificate_api(self):
        with patch(
            "app.services.learning_dna_certificate_service.learning_dna_certificate_service._persist_certificate_metadata",
            return_value=None,
        ):
            response = self.client.post("/learning-dna/certificate", json=self.payload)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["access_level"], "private")
        self.assertIn("private_download_token", body)

        dl = self.client.get(f"/learning-dna/certificate/download/{body['private_download_token']}")
        self.assertEqual(dl.status_code, 200)
        self.assertEqual(dl.headers["content-type"], "application/pdf")

    def test_generate_certificate_validation_error(self):
        bad = dict(self.payload)
        bad["scores"] = dict(self.payload["scores"])
        bad["scores"]["creativity"] = 1000
        response = self.client.post("/learning-dna/certificate", json=bad)
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
