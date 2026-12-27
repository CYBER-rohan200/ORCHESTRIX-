import unittest
from unittest.mock import patch

from app.agents.learning_dna_agent import (
    LEARNING_DNA_ARCHETYPES,
    build_learning_dna_prompt,
    generate_learning_dna_profile,
)


class LearningDnaAgentTest(unittest.TestCase):
    def setUp(self):
        self.discovery_payload = {
            "answers": [
                {"question_id": "Q1", "answer": "I like logic and patterns"},
                {"question_id": "Q2", "answer": "I enjoy creative design tasks"},
                {"question_id": "Q3", "answer": "I present ideas clearly"},
                {"question_id": "Q4", "answer": "I solve project challenges with a plan"},
                {"question_id": "Q5", "answer": "I love building systems"},
            ]
        }

    def test_prompt_contains_schema_and_archetypes(self):
        prompt = build_learning_dna_prompt(self.discovery_payload)
        self.assertIn("learning_archetype", prompt)
        self.assertIn("confidence_score", prompt)
        for archetype in LEARNING_DNA_ARCHETYPES:
            self.assertIn(archetype, prompt)

    def test_fallback_profile_is_deterministic_schema(self):
        profile = generate_learning_dna_profile(self.discovery_payload, force_fallback=True)
        self.assertIn(profile["learning_archetype"], LEARNING_DNA_ARCHETYPES)
        self.assertGreaterEqual(len(profile["strengths"]), 2)
        self.assertGreaterEqual(len(profile["growth_areas"]), 2)
        self.assertGreaterEqual(len(profile["subject_recommendations"]), 2)
        self.assertTrue(0.0 <= profile["confidence_score"] <= 1.0)
        self.assertTrue(profile["aptitude_narrative_summary"])

    @patch("app.agents.learning_dna_agent.generate_ai_response")
    def test_uses_llm_json_when_valid(self, mock_generate):
        mock_generate.return_value = """
        {
          "learning_archetype": "Strategic Thinker",
          "strengths": ["Structured planning", "Scenario analysis"],
          "growth_areas": ["Creative risk taking", "Verbal fluency"],
          "subject_recommendations": ["Economics", "Operations Basics"],
          "aptitude_narrative_summary": "Learner shows strong strategic sequencing and practical decision-making.",
          "confidence_score": 0.82
        }
        """
        profile = generate_learning_dna_profile(self.discovery_payload)
        self.assertEqual(profile["learning_archetype"], "Strategic Thinker")
        self.assertEqual(profile["confidence_score"], 0.82)

    @patch("app.agents.learning_dna_agent.generate_ai_response")
    def test_invalid_llm_output_falls_back(self, mock_generate):
        mock_generate.return_value = "not-json-response"
        profile = generate_learning_dna_profile(self.discovery_payload)
        self.assertIn(profile["learning_archetype"], LEARNING_DNA_ARCHETYPES)
        self.assertGreaterEqual(profile["confidence_score"], 0.5)


if __name__ == "__main__":
    unittest.main()
