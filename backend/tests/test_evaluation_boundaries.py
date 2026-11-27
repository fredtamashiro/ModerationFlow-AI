"""Deterministic report parity, validation, and failure boundaries for spec 054."""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app.evaluation import comparison, dataset, execution, feedback_examples, metrics, prediction, reporting
from app.evaluation.models import EvaluationExample, EvaluationResult, PredictionOutput


BASELINE = Path(__file__).resolve().parent / "fixtures" / "evaluation_054_baseline.json"
MODE_SCORES = {
    "heuristic": (50.0, 50.0, 50.0, 50.0),
    "llm": (75.0, 60.0, 70.0, 65.0),
    "few-shot": (80.0, 70.0, 75.0, 75.0),
    "dynamic-few-shot": (85.0, 80.0, 80.0, 85.0),
    "dynamic-few-shot-base": (65.0, 55.0, 60.0, 60.0),
    "dynamic-few-shot-guided": (70.0, 65.0, 70.0, 70.0),
    "dynamic-few-shot-guardrailed": (90.0, 85.0, 85.0, 90.0),
}


def _synthetic_results() -> list[EvaluationResult]:
    correct = EvaluationExample(
        "synthetic-1", "Synthetic comment", "spam", "high", "remove", ["R-001"]
    )
    wrong = EvaluationExample(
        "synthetic-2", "Other synthetic comment", "positive_feedback", "low",
        "approve", ["R-008"],
    )
    failed = EvaluationExample(
        "synthetic-3", "Failure synthetic comment", "spam", "high", "remove",
        ["R-001"],
    )
    return [
        EvaluationResult(correct, True, 7, "remove", "high", "spam", ["R-001"],
                         ["explicit_spam"], ["feedback-1"], False, 1),
        EvaluationResult(wrong, True, 11, "flag", "medium", "ambiguous", ["R-006"],
                         ["subtle_spam"], ["feedback-2"], True, 1),
        EvaluationResult(failed, False, 13, None, None, None, [],
                         error_message="synthetic provider failure"),
    ]


def _snapshot() -> dict:
    summary = metrics.summarize_results(_synthetic_results())
    multi = metrics.summarize_multi_run_results([summary, summary])

    def fake_run(_path, mode="heuristic", runs=1):
        values = MODE_SCORES[mode]
        metric_names = (
            "accuracy_action", "accuracy_risk_level", "accuracy_category",
            "policy_match_rate",
        )
        return {**summary, **dict(zip(metric_names, values))}

    with patch.object(comparison, "run_evaluation", side_effect=fake_run), patch.object(
        comparison, "_ensure_llm_evaluation_available"
    ):
        comparisons = {
            "compare": comparison.run_compare_evaluation(Path("synthetic.json")),
            "compare-few-shot": comparison.run_compare_few_shot_evaluation(Path("synthetic.json")),
            "compare-all": comparison.run_compare_all_evaluation(Path("synthetic.json")),
            "compare-ablation": comparison.run_compare_ablation_evaluation(Path("synthetic.json")),
        }
    reports = {
        "single": reporting.format_report(summary),
        "multi": reporting.format_multi_run_report(multi),
        "compare": reporting.format_compare_report(comparisons["compare"]),
        "compare-few-shot": reporting.format_compare_few_shot_report(comparisons["compare-few-shot"]),
        "compare-all": reporting.format_compare_all_report(comparisons["compare-all"]),
        "compare-ablation": reporting.format_compare_ablation_report(comparisons["compare-ablation"]),
    }
    frozen = {
        "summary": summary,
        "multi": {
            "keys": sorted(multi),
            "aggregate": multi["aggregate"],
            "error_analysis_last_run_index": multi["error_analysis_last_run_index"],
        },
        "comparisons": {
            mode: {"keys": sorted(value), "deltas": value["comparison"]}
            for mode, value in comparisons.items()
        },
        "report_sha256": {
            name: hashlib.sha256(report.encode("utf-8")).hexdigest()
            for name, report in reports.items()
        },
    }
    return json.loads(json.dumps(frozen, default=lambda value: asdict(value)))


class EvaluationBoundariesTests(unittest.TestCase):
    def test_reports_metrics_confusions_and_comparison_deltas_match_baseline(self):
        expected = json.loads(BASELINE.read_text(encoding="utf-8"))
        self.assertEqual(_snapshot(), expected)

    def test_dataset_rejects_invalid_and_overlapping_examples(self):
        valid = {
            "id": "one", "comment": "One synthetic comment", "expected_category": "spam",
            "expected_risk_level": "high", "expected_action": "remove",
            "expected_policy_rules": ["R-001"],
        }
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "evaluation.json"
            cases = (
                ([], "ao menos um exemplo"),
                ([{**valid, "id": " "}], "id vazio"),
                ([{**valid, "expected_policy_rules": "R-001"}], "expected_policy_rules como lista"),
                ([{**valid, "expected_category": "unknown"}], "expected_category invalido"),
                ([valid, {**valid, "id": "two", "comment": " one SYNTHETIC comment "}],
                 "Comment duplicado"),
                ([valid, {**valid, "comment": "Another comment"}], "ID duplicado"),
            )
            for rows, error_text in cases:
                with self.subTest(error=error_text):
                    path.write_text(json.dumps(rows), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, error_text):
                        dataset.load_dataset(path)

    def test_provider_exception_is_failure_and_excluded_from_confusions(self):
        examples = [
            EvaluationExample("one", "A synthetic comment", "spam", "high", "remove", ["R-001"]),
            EvaluationExample("two", "B synthetic comment", "spam", "high", "remove", ["R-001"]),
        ]

        def fake_predictor(example, _guidelines, _context):
            if example.id == "two":
                raise RuntimeError("synthetic provider failure")
            return PredictionOutput("remove", "high", "spam", ["R-001"])

        summary = execution._run_prediction_pass(
            examples, [], fake_predictor, mode="llm", dataset_name="synthetic"
        )
        self.assertEqual((summary["successful_runs"], summary["failed_runs"]), (1, 1))
        self.assertEqual(summary["accuracy_action"], 100.0)
        self.assertEqual(summary["error_analysis"]["action_confusions"], [])
        self.assertEqual(summary["failures"][0].error_message, "synthetic provider failure")
        self.assertIn("Failures:", reporting.format_report(summary))

    def test_feedback_examples_cannot_reuse_evaluation_comment(self):
        feedback = feedback_examples.FeedbackExample(
            "feedback-1", "Shared synthetic comment", "spam", "high", "remove",
            ["R-001"], "Synthetic moderator note", "curated_example",
        )
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "blind.json"
            path.write_text(json.dumps([{
                "id": "blind-1", "comment": feedback.comment,
            }]), encoding="utf-8")
            with patch.object(feedback_examples, "_evaluation_dataset_paths", return_value={"blind": path}):
                with self.assertRaisesRegex(ValueError, "reutiliza literalmente comment"):
                    feedback_examples._validate_no_overlap_with_evaluation_datasets([feedback])

    def test_known_modes_and_llm_gate_remain_explicit(self):
        self.assertEqual(set(prediction.PREDICTORS), set(MODE_SCORES))
        with self.assertRaisesRegex(ValueError, "Unsupported evaluation mode"):
            prediction._resolve_predictor("unknown")
        with self.assertRaisesRegex(ValueError, "runs > 1"):
            comparison.run_compare_evaluation(Path("unused.json"), runs=2)
        with patch.object(execution, "_ensure_llm_evaluation_available", side_effect=RuntimeError("missing key")):
            with self.assertRaisesRegex(RuntimeError, "missing key"):
                execution.run_evaluation(Path("unused.json"), mode="llm")


if __name__ == "__main__":
    unittest.main()
