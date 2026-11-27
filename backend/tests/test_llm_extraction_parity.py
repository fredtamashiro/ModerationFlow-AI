"""Deterministic outputs and prompts captured before the LLM module split."""

import hashlib
import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from app.moderation.llm import analyzer
from app.moderation.llm import provider


SNAPSHOT = Path(__file__).resolve().parent / "fixtures" / "llm_053_baseline.json"
STRATEGIES = (
    "analyze_comment_with_llm",
    "analyze_comment_with_few_shot_llm",
    "analyze_comment_with_dynamic_few_shot_llm",
    "analyze_comment_with_dynamic_few_shot_base_llm",
    "analyze_comment_with_dynamic_few_shot_guided_llm",
    "analyze_comment_with_dynamic_few_shot_guardrailed_llm",
)
CASES = {
    "quality_target": {
        "comment": "Quem montou essa aula fez um trabalho horrivel e confuso.",
        "parsed": {
            "category": "personal_attack", "risk_level": "high",
            "recommended_action": "remove", "confidence": 0.86,
            "policy_references": ["R-002"], "justification": "Synthetic rationale.",
        },
    },
    "subtle_spam": {
        "comment": "Me chama no privado para baixar o guia completo.",
        "parsed": {
            "category": "spam", "risk_level": "high",
            "recommended_action": "remove", "confidence": 0.82,
            "policy_references": ["R-001"], "justification": "Synthetic rationale.",
        },
    },
    "protected_group": {
        "comment": "Pessoas dessa religiao nao deveriam falar aqui.",
        "parsed": {
            "category": "personal_attack", "risk_level": "medium",
            "recommended_action": "flag", "confidence": 0.71,
            "policy_references": ["R-002"], "justification": "Synthetic rationale.",
        },
    },
}


def _run_strategy(strategy: str, case_id: str) -> dict:
    case = CASES[case_id]
    raw = SimpleNamespace(
        content="private synthetic provider response",
        additional_kwargs={},
        response_metadata={"model_name": "synthetic-model"},
        usage_metadata={"input_tokens": 11, "output_tokens": 5, "total_tokens": 16},
    )
    llm = MagicMock()
    llm.with_structured_output.return_value.invoke.return_value = {
        "raw": raw, "parsed": case["parsed"], "parsing_error": None,
    }
    settings = SimpleNamespace(
        openai_api_key="synthetic-key", openai_chat_model="synthetic-model",
        openai_chat_temperature=1,
    )
    with patch.object(provider, "get_settings", return_value=settings), patch.object(
        provider, "ChatOpenAI", return_value=llm
    ), patch.object(provider, "start_langsmith_run") as start_run, patch.object(
        provider, "finalize_langsmith_run"
    ), patch.object(provider, "observe", return_value=nullcontext(None)), patch.object(
        provider, "finish_langfuse"
    ) as finish_generation:
        result = getattr(analyzer, strategy)(
            case["comment"], [], trace_metadata={"dataset": "synthetic", "example_id": case_id},
        )

    messages = llm.with_structured_output.return_value.invoke.call_args.args[0]
    return {
        "result": result,
        "prompt_sha256": hashlib.sha256(repr(messages).encode("utf-8")).hexdigest(),
        "trace_metadata": start_run.call_args.kwargs["metadata"],
        "generation_metadata": finish_generation.call_args.kwargs["metadata"],
        "usage": finish_generation.call_args.kwargs["usage"],
    }


class LLMExtractionParityTests(unittest.TestCase):
    def test_all_strategies_match_pre_extraction_fixture(self):
        baseline = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        self.assertEqual(set(baseline), set(STRATEGIES))
        for strategy in STRATEGIES:
            self.assertEqual(set(baseline[strategy]), set(CASES))
            for case_id in CASES:
                with self.subTest(strategy=strategy, case_id=case_id):
                    self.assertEqual(_run_strategy(strategy, case_id),
                                     baseline[strategy][case_id])


if __name__ == "__main__":
    unittest.main()
