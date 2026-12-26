import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app


class DiscoveryDeliveryApiTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_complete_and_deliver_workflow(self):
        with patch(
            "app.services.discovery_test_service.discovery_test_service._persist_attempt",
            return_value=None,
        ), patch(
            "app.services.learning_dna_certificate_service.learning_dna_certificate_service._persist_certificate_metadata",
            return_value=None,
        ):
            start = self.client.post("/discovery-test/start", json={"user_id": 2, "parent_phone": "+911234567890"})
            self.assertEqual(start.status_code, 200)
            state = start.json()
            for _ in range(5):
                q = state["current_question"]
                ans = self.client.post(
                    "/discovery-test/answer",
                    json={
                        "session_id": state["session_id"],
                        "question_id": q["question_id"],
                        "selected_option_id": q["options"][0]["id"],
                    },
                )
                self.assertEqual(ans.status_code, 200)
                state = ans.json()

            with patch(
                "main.send_certificate_delivery",
                return_value={"success": True, "sid": "SM-AUTO-1"},
            ):
                response = self.client.post(
                    "/discovery-test/complete-and-deliver",
                    json={
                        "session_id": state["session_id"],
                        "student_name": "Auto Student",
                        "access_level": "private",
                    },
                )
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertIn("learning_profile", payload)
            self.assertIn("certificate", payload)
            self.assertTrue(payload["whatsapp_delivery"]["success"])

    def test_whatsapp_status_callback_endpoint(self):
        response = self.client.post(
            "/whatsapp-status-callback",
            data={"MessageSid": "SM-CB-1", "MessageStatus": "delivered"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True})


if __name__ == "__main__":
    unittest.main()
