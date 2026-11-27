"""Pre-extraction graph outputs for representative dataset inputs.

The snapshot records behavior, not dataset labels or unstable step durations.
"""

import json
from pathlib import Path
import unittest

from app.moderation.graph import moderation_graph


DATASETS = Path(__file__).resolve().parents[1] / "app" / "evaluation" / "datasets"
SNAPSHOT = Path(__file__).resolve().parent / "fixtures" / "graph_051_baseline.json"
SELECTED_CASES = {
    "moderation_eval.json": ("eval-001", "eval-006"),
    "moderation_blind_eval.json": ("blind-001", "blind-010"),
    "moderation_safety_regression_eval.json": ("safety-001", "safety-004"),
    "moderation_post_tuning_adversarial_eval.json": (
        "adversarial-001", "adversarial-004"
    ),
}
RESULT_FIELDS = (
    "input_valid", "input_guard_reason", "route", "route_reason",
    "route_confidence", "risk_level", "category", "confidence",
    "recommended_action", "ai_justification", "critic_applied",
    "critic_required", "critic_reason", "confidence_gate_decision",
    "critic_summary", "critic_agrees", "critic_adjusted_action",
    "critic_adjusted_risk_level", "critic_adjusted_confidence",
    "requires_human_review", "retrieved_guidelines", "policy_references",
)


def selected_comments():
    for filename, case_ids in SELECTED_CASES.items():
        rows = json.loads((DATASETS / filename).read_text(encoding="utf-8"))
        by_id = {row["id"]: row["comment"] for row in rows}
        for case_id in case_ids:
            yield case_id, by_id[case_id]


def _guidelines():
    return [
        {
            "id": str(number), "code": f"R-{number:03d}",
            "title": f"Synthetic rule {number}",
            "description": f"Synthetic description for rule {number}.",
            "severity": "medium",
        }
        for number in range(1, 9)
    ]


def _project(state):
    input_fields = {"comment_content", "available_guidelines", "steps", "errors", "metadata"}
    unexpected_fields = set(state) - input_fields - set(RESULT_FIELDS)
    if unexpected_fields:
        raise AssertionError(f"Graph result fields missing from parity snapshot: {unexpected_fields}")
    return {
        **{field: state.get(field) for field in RESULT_FIELDS},
        "steps": [
            {field: step[field] for field in
             ("node_name", "status", "metadata", "error_message")}
            for step in state["steps"]
        ],
    }


def _analyze(comment):
    return _project(moderation_graph.invoke({
        "comment_content": comment,
        "available_guidelines": _guidelines(),
        "steps": [], "errors": [], "metadata": {},
    }))


class GraphExtractionParityTests(unittest.TestCase):
    def test_dataset_inputs_match_pre_extraction_outputs(self):
        baseline = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        cases = list(selected_comments())
        self.assertEqual(set(baseline), {case_id for case_id, _ in cases})
        for case_id, comment in cases:
            with self.subTest(case_id=case_id):
                self.assertEqual(comment, baseline[case_id]["comment"])
                self.assertEqual(_analyze(comment), baseline[case_id]["result"])


if __name__ == "__main__":
    unittest.main()
