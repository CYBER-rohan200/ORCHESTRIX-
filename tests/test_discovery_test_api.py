import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app


class DiscoveryTestApiTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_seed_questions_endpoint(self):
        response = self.client.get("/discovery-test/questions")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("questions", body)
        self.assertEqual(len(body["questions"]), 5)

    def test_start_and_complete_discovery_flow(self):
        with patch("app.services.discovery_test_service.discovery_test_service._persist_attempt", return_value=None):
            start = self.client.post("/discovery-test/start", json={"user_id": 2})
            self.assertEqual(start.status_code, 200)
            session = start.json()

            for _ in range(5):
                question = session["current_question"]
                answer = self.client.post(
                    "/discovery-test/answer",
                    json={
                        "session_id": session["session_id"],
                        "question_id": question["question_id"],
                        "selected_option_id": question["options"][0]["id"],
                    },
                )
                self.assertEqual(answer.status_code, 200)
                session = answer.json()

            self.assertIn("learning_style", session)
            self.assertIn("scores", session)

    def test_validation_for_invalid_session(self):
        response = self.client.post(
            "/discovery-test/answer",
            json={
                "session_id": "invalid",
                "question_id": "Q1",
                "selected_option_id": "A",
            },
        )
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
