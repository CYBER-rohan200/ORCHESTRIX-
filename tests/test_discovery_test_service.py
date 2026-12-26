import unittest
from unittest.mock import patch

from app.services.discovery_test_service import discovery_test_service


class DiscoveryTestServiceTest(unittest.TestCase):
    def test_start_test_returns_first_question(self):
        payload = discovery_test_service.start_test(user_id=2)
        self.assertIn("session_id", payload)
        self.assertIn("current_question", payload)
        self.assertEqual(payload["questions_answered"], 0)
        self.assertEqual(payload["total_questions"], 5)

    def test_full_submission_returns_structured_result(self):
        with patch.object(discovery_test_service, "_persist_attempt", return_value=None):
            session = discovery_test_service.start_test(user_id=2, parent_phone="+911234567890")
            for _ in range(5):
                q = session["current_question"]
                session = discovery_test_service.submit_answer(
                    session_id=session["session_id"],
                    question_id=q["question_id"],
                    selected_option_id=q["options"][0]["id"],
                )

            self.assertIn("learning_style", session)
            self.assertIn("scores", session)
            self.assertIn("strengths", session)
            self.assertIn("recommendations", session)
            self.assertEqual(len(session["scores"]), 5)

    def test_invalid_option_validation(self):
        session = discovery_test_service.start_test(user_id=2)
        q = session["current_question"]
        with self.assertRaises(ValueError):
            discovery_test_service.submit_answer(
                session_id=session["session_id"],
                question_id=q["question_id"],
                selected_option_id="Z",
            )


if __name__ == "__main__":
    unittest.main()
