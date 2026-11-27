"""Observable contracts of the current deterministic moderation graph."""

import unittest

from app.moderation.graph import moderation_graph


def _guidelines() -> list[dict]:
    return [
        {
            "id": str(number),
            "code": f"R-{number:03d}",
            "title": f"Synthetic rule {number}",
            "description": f"Synthetic description for rule {number}.",
            "severity": "medium",
        }
        for number in range(1, 9)
    ]


def _analyze(content: str, guidelines: list[dict] | None = None) -> dict:
    return moderation_graph.invoke({
        "comment_content": content,
        "available_guidelines": _guidelines() if guidelines is None else guidelines,
        "steps": [],
        "errors": [],
        "metadata": {},
    })


def _executed_nodes(state: dict) -> list[str]:
    return [step["node_name"] for step in state["steps"]]


class ModerationGraphCharacterizationTests(unittest.TestCase):
    def test_representative_routes_and_recommendations(self):
        cases = (
            (
                "Compre meu curso completo com desconto.", "spam_fast_path",
                "spam", "medium", "remove", 0.85, "R-001", True,
            ),
            (
                "Professor, voce e um idiota.", "toxic_fast_path",
                "offensive_language", "high", "remove", 0.85, "R-002", True,
            ),
            (
                "Excelente aula, obrigado!", "low_risk_path",
                "positive_feedback", "low", "approve", 0.84, "R-008", False,
            ),
            (
                "Que piada, parabens mesmo...", "ambiguous_deep_review",
                "ambiguous", "medium", "flag", 0.65, "R-006", True,
            ),
            (
                "Texto neutro sem sinal claro", "fallback_human_review",
                "ambiguous", "unknown", "needs_human_review", 0.0, "R-006", True,
            ),
        )

        for content, route, category, risk, action, confidence, policy, uses_critic in cases:
            with self.subTest(route=route):
                state = _analyze(content)
                executed = _executed_nodes(state)
                self.assertEqual(state["route"], route)
                self.assertEqual(state["category"], category)
                self.assertEqual(state["risk_level"], risk)
                self.assertEqual(state["recommended_action"], action)
                self.assertEqual(state["confidence"], confidence)
                self.assertIn(policy, [item["code"] for item in state["policy_references"]])
                expected_nodes = [
                    "input_guard", "intent_router", route, "guideline_retriever",
                    "risk_analyzer", "confidence_gate",
                ]
                if uses_critic:
                    expected_nodes.append("critic_agent")
                expected_nodes.append("decision_builder")
                self.assertEqual(executed, expected_nodes)
                self.assertTrue(state["requires_human_review"])
                self.assertTrue(all(step["status"] == "completed" for step in state["steps"]))

    def test_high_confidence_low_risk_skips_critic(self):
        state = _analyze("Excelente aula, obrigado!")
        self.assertEqual(state["confidence_gate_decision"], "high_confidence")
        self.assertFalse(state["critic_required"])
        self.assertFalse(state["critic_applied"])
        self.assertNotIn("critic_agent", _executed_nodes(state))
        self.assertTrue(state["requires_human_review"])

    def test_high_impact_and_ambiguous_paths_use_critic(self):
        for content in ("Compre meu curso completo com desconto.",
                        "Que piada, parabens mesmo..."):
            with self.subTest(content=content):
                state = _analyze(content)
                self.assertEqual(state["confidence_gate_decision"], "needs_critic")
                self.assertTrue(state["critic_required"])
                self.assertTrue(state["critic_applied"])
                self.assertEqual(_executed_nodes(state)[-2:], ["critic_agent", "decision_builder"])
                self.assertTrue(state["requires_human_review"])

    def test_invalid_input_bypasses_router_and_never_approves(self):
        state = _analyze("")
        self.assertFalse(state["input_valid"])
        self.assertEqual(state["route"], "fallback_human_review")
        self.assertEqual(state["recommended_action"], "needs_human_review")
        self.assertEqual(_executed_nodes(state)[:2], ["input_guard", "fallback_human_review"])
        self.assertNotIn("intent_router", _executed_nodes(state))
        self.assertTrue(state["requires_human_review"])

    def test_missing_guidelines_escalates_even_positive_comment(self):
        state = _analyze("Excelente aula, obrigado!", guidelines=[])
        self.assertEqual(state["retrieved_guidelines"], [])
        self.assertEqual(state["policy_references"], [])
        self.assertEqual(state["recommended_action"], "needs_human_review")
        self.assertTrue(state["requires_human_review"])


if __name__ == "__main__":
    unittest.main()
