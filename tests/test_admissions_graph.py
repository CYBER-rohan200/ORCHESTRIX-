import unittest

from app.graph import graph


class AdmissionsGraphTransitionsTest(unittest.TestCase):
    def test_existing_reactive_flow_remains_unchanged(self):
        result = graph.invoke({"user_id": 2, "message": "attendance"})
        self.assertIn("response", result)
        self.assertIn("Attendance is", result["response"])
        self.assertEqual(result.get("flow"), "reactive_query")

    def test_admissions_flow_success_path(self):
        payload = {
            "user_id": 2,
            "message": "start admissions kiosk workflow",
            "flow": "admissions_kiosk",
            "base_url": "http://127.0.0.1:8000",
            "admissions_test_mode": True,
            "admissions_input": {
                "parent_phone": "+911234567890",
                "answers": [
                    {"question_id": "Q1", "answer": "I like logic and numbers"},
                    {"question_id": "Q2", "answer": "I enjoy teamwork"},
                    {"question_id": "Q3", "answer": "I can plan my study"},
                    {"question_id": "Q4", "answer": "I love building projects"},
                    {"question_id": "Q5", "answer": "I want to improve daily"},
                ],
            },
        }
        result = graph.invoke(payload)

        self.assertEqual(result.get("flow"), "admissions_kiosk")
        self.assertEqual(result.get("admissions_status"), "completed")
        self.assertIn("admissions_profile", result)
        self.assertIn("learning_archetype", result["admissions_profile"])
        self.assertIn("confidence_score", result["admissions_profile"])
        self.assertIn("admissions_pdf_path", result)
        self.assertIn("admissions_delivery", result)
        self.assertTrue(result["admissions_delivery"].get("success"))

    def test_admissions_flow_retries_then_fallback(self):
        payload = {
            "user_id": 2,
            "message": "admissions kiosk",
            "flow": "admissions_kiosk",
            "admissions_test_mode": True,
            "admissions_input": {
                "parent_phone": "+911234567890",
                "answers": [{"question_id": "Q1", "answer": "only one"}],
            },
        }
        result = graph.invoke(payload)

        self.assertEqual(result.get("admissions_status"), "failed")
        self.assertIn("Admissions workflow failed", result.get("response", ""))
        retries = result.get("admissions_retry_counts", {})
        self.assertEqual(retries.get("discovery"), 2)


if __name__ == "__main__":
    unittest.main()
