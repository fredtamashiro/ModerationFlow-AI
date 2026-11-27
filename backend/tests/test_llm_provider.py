"""Structured provider failures and optional tracing at the experiment boundary."""

from contextlib import nullcontext
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from pydantic import ValidationError

from app.moderation.llm import provider
from app.observability import langfuse as telemetry
from app.observability import langsmith


class LLMProviderTests(unittest.TestCase):
    def setUp(self):
        self.settings = SimpleNamespace(
            openai_api_key="synthetic-key",
            openai_chat_model="synthetic-model",
            openai_chat_temperature=1,
        )
        self.raw = SimpleNamespace(
            content="private provider response",
            additional_kwargs={},
            response_metadata={"model_name": "synthetic-model"},
            usage_metadata={"input_tokens": 11, "output_tokens": 5, "total_tokens": 16},
        )
        self.llm = MagicMock()
        self.llm.with_structured_output.return_value.invoke.return_value = {
            "raw": self.raw,
            "parsed": {
                "category": "positive_feedback", "risk_level": "low",
                "recommended_action": "approve", "confidence": 0.9,
                "policy_references": ["R-008"], "justification": "private reason",
            },
            "parsing_error": None,
        }

    def _invoke(self):
        return provider.invoke_structured_analysis(
            comment="private comment", available_guidelines=[], prompt="private prompt",
            trace_metadata={"dataset": "synthetic"}, strategy="baseline_llm",
            few_shot_examples_count=0,
        )

    def test_valid_output_is_validated_and_usage_is_reported_without_content(self):
        with patch.object(provider, "get_settings", return_value=self.settings), patch.object(
            provider, "ChatOpenAI", return_value=self.llm
        ), patch.object(provider, "start_langsmith_run"), patch.object(
            provider, "finalize_langsmith_run"
        ), patch.object(provider, "observe", return_value=nullcontext(None)), patch.object(
            provider, "finish_langfuse"
        ) as finish:
            result = self._invoke()
        self.assertEqual(result["recommended_action"], "approve")
        self.assertEqual(result["policy_references"], ["R-008"])
        self.assertEqual(finish.call_args.kwargs["usage"], {"input": 11, "output": 5, "total": 16})
        self.assertNotIn("private", str(finish.call_args))

    def test_invalid_structured_output_raises_and_marks_trace_failure(self):
        self.llm.with_structured_output.return_value.invoke.return_value["parsed"]["recommended_action"] = "invalid"
        with patch.object(provider, "get_settings", return_value=self.settings), patch.object(
            provider, "ChatOpenAI", return_value=self.llm
        ), patch.object(provider, "start_langsmith_run"), patch.object(
            provider, "finalize_langsmith_run"
        ), patch.object(provider, "observe", return_value=nullcontext(None)), patch.object(
            provider, "finish_langfuse"
        ) as finish:
            with self.assertRaises(ValidationError):
                self._invoke()
        self.assertEqual(finish.call_args.args[2], "failure")
        self.assertEqual(finish.call_args.kwargs["metadata"]["error_category"], "ValidationError")
        self.assertNotIn("private", str(finish.call_args))

    def test_provider_error_propagates_with_safe_trace_metadata(self):
        self.llm.with_structured_output.return_value.invoke.side_effect = RuntimeError("private provider error")
        with patch.object(provider, "get_settings", return_value=self.settings), patch.object(
            provider, "ChatOpenAI", return_value=self.llm
        ), patch.object(provider, "start_langsmith_run"), patch.object(
            provider, "finalize_langsmith_run"
        ), patch.object(provider, "observe", return_value=nullcontext(None)), patch.object(
            provider, "finish_langfuse"
        ) as finish:
            with self.assertRaisesRegex(RuntimeError, "private provider error"):
                self._invoke()
        self.assertEqual(finish.call_args.kwargs["metadata"]["error_category"], "RuntimeError")
        self.assertNotIn("private", str(finish.call_args))

    def test_missing_credentials_prevents_provider_call(self):
        self.settings.openai_api_key = ""
        with patch.object(provider, "get_settings", return_value=self.settings), patch.object(
            provider, "ChatOpenAI"
        ) as chat:
            with self.assertRaisesRegex(RuntimeError, "OPENAI_API_KEY"):
                self._invoke()
        chat.assert_not_called()

    def test_langfuse_sdk_failure_does_not_change_provider_result(self):
        tracing_settings = SimpleNamespace(
            langfuse_tracing_enabled=True, langfuse_public_key="test-public",
            langfuse_secret_key="test-secret", langfuse_base_url="https://invalid.local",
            langfuse_sample_rate=1.0,
        )
        failing_client = MagicMock()
        failing_client.start_as_current_observation.side_effect = RuntimeError("private tracing failure")
        with patch.object(provider, "get_settings", return_value=self.settings), patch.object(
            provider, "ChatOpenAI", return_value=self.llm
        ), patch.object(provider, "start_langsmith_run"), patch.object(
            provider, "finalize_langsmith_run"
        ), patch.object(telemetry, "get_settings", return_value=tracing_settings), patch.object(
            telemetry, "_client", return_value=failing_client
        ):
            result = self._invoke()
        self.assertEqual(result["recommended_action"], "approve")
        self.assertEqual(self.llm.with_structured_output.return_value.invoke.call_count, 1)

    def test_langsmith_client_failure_does_not_change_provider_result(self):
        with patch.object(provider, "get_settings", return_value=self.settings), patch.object(
            provider, "ChatOpenAI", return_value=self.llm
        ), patch.object(
            langsmith, "_get_langsmith_client", side_effect=RuntimeError("private tracing failure")
        ), patch.object(provider, "observe", return_value=nullcontext(None)), patch.object(
            provider, "finish_langfuse"
        ):
            result = self._invoke()
        self.assertEqual(result["recommended_action"], "approve")
        self.assertEqual(self.llm.with_structured_output.return_value.invoke.call_count, 1)


if __name__ == "__main__":
    unittest.main()
