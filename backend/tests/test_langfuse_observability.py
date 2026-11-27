"""Langfuse privacy and fail-open behavior without external services."""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from pydantic import ValidationError

from app.config import Settings
from app.moderation import analysis
from app.moderation.errors import AnalysisFailed
from app.moderation.graph import moderation_graph
from app.moderation.graph.workflow import _observed_node
from app.moderation.llm import analyzer
from app.moderation.llm import provider
from app.moderation.llm.schemas import LLMRiskAnalyzerResponse
from app.observability import langfuse as telemetry


class LangfuseObservabilityTests(unittest.TestCase):
    def setUp(self):
        self.settings = SimpleNamespace(
            langfuse_tracing_enabled=True,
            langfuse_public_key="test-public",
            langfuse_secret_key="test-secret",
            langfuse_base_url="https://invalid.local",
            langfuse_sample_rate=1.0,
        )
        self.client = MagicMock()
        self.span = self.client.start_as_current_observation.return_value.__enter__.return_value

    def test_disabled_does_not_create_client(self):
        self.settings.langfuse_tracing_enabled = False
        with patch.object(telemetry, "get_settings", return_value=self.settings), patch.object(
            telemetry, "_client"
        ) as get_client:
            with telemetry.observe("moderation.analyze") as span:
                self.assertIsNone(span)
            get_client.assert_not_called()

    def test_missing_key_does_not_create_client(self):
        self.settings.langfuse_secret_key = ""
        with patch.object(telemetry, "get_settings", return_value=self.settings), patch.object(
            telemetry, "_client"
        ) as get_client:
            with telemetry.observe("moderation.analyze") as span:
                self.assertIsNone(span)
            get_client.assert_not_called()

    def test_node_emits_only_allowlisted_result_fields(self):
        node = _observed_node("risk_analyzer", lambda state: {
            "risk_level": "medium",
            "recommended_action": "flag",
            "ai_justification": "private justification",
            "steps": [{"metadata": {"comment": state["comment_content"]}}],
        })
        with patch.object(telemetry, "get_settings", return_value=self.settings), patch.object(
            telemetry, "_client", return_value=self.client
        ):
            result = node({"comment_content": "private comment"})
        self.assertEqual(result["recommended_action"], "flag")
        call_text = str(self.client.start_as_current_observation.call_args_list) + str(self.span.update.call_args_list)
        self.assertIn("risk_analyzer", call_text)
        self.assertIn("medium", call_text)
        self.assertNotIn("private comment", call_text)
        self.assertNotIn("private justification", call_text)

    def test_business_exception_does_not_reach_sdk(self):
        with patch.object(telemetry, "get_settings", return_value=self.settings), patch.object(
            telemetry, "_client", return_value=self.client
        ):
            with self.assertRaisesRegex(ValueError, "private comment"):
                with telemetry.observe("moderation.analyze") as span:
                    telemetry.finish(span, 0, "failure", metadata={"error_category": "ValueError"})
                    raise ValueError("private comment")
        self.client.start_as_current_observation.return_value.__exit__.assert_called_once_with(None, None, None)
        self.assertNotIn("private comment", str(self.span.update.call_args_list))

    def test_sdk_failures_preserve_business_result(self):
        with patch.object(telemetry, "get_settings", return_value=self.settings), patch.object(
            telemetry, "_client", return_value=self.client
        ):
            self.client.start_as_current_observation.side_effect = RuntimeError("private key")
            with telemetry.observe("moderation.analyze") as span:
                self.assertIsNone(span)
            self.client.start_as_current_observation.side_effect = None
            self.span.update.side_effect = RuntimeError("private key")
            with telemetry.observe("moderation.analyze") as span:
                telemetry.finish(span, 0, "success")
            self.client.start_as_current_observation.return_value.__exit__.side_effect = RuntimeError("private key")
            with telemetry.observe("moderation.analyze") as span:
                self.assertIsNotNone(span)

    def test_provider_usage_ignores_subset_and_invalid_counts(self):
        response = SimpleNamespace(usage_metadata={
            "input_tokens": 10, "output_tokens": 4, "total_tokens": 14,
            "reasoning_tokens": 2, "cached_tokens": 3,
        })
        self.assertEqual(telemetry.provider_usage(response), {
            "input": 10, "output": 4, "total": 14,
        })
        self.assertEqual(telemetry.provider_usage(SimpleNamespace(usage_metadata={
            "input_tokens": True, "output_tokens": -1,
        })), {})

    def test_sample_rate_range_is_validated(self):
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, langfuse_sample_rate=1.1)

    def test_real_sdk_graph_spans_follow_route_without_comment_text(self):
        from langfuse import Langfuse
        from langfuse.span_filter import is_langfuse_span
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

        exporter = InMemorySpanExporter()
        with patch.dict(os.environ, {"LANGFUSE_TRACING_ENABLED": "true"}):
            client = Langfuse(
                public_key="pk-lf-moderation-local-test",
                secret_key="sk-lf-moderation-local-test",
                base_url="https://invalid.local",
                tracer_provider=TracerProvider(),
                span_exporter=exporter,
                should_export_span=is_langfuse_span,
            )
            with patch.object(telemetry, "get_settings", return_value=self.settings), patch.object(
                telemetry, "_client", return_value=client
            ):
                with telemetry.observe("moderation.analyze"):
                    state = moderation_graph.invoke({
                        "comment_content": "private aula excelente, obrigado!",
                        "available_guidelines": [], "steps": [], "errors": [], "metadata": {},
                    })
            client.flush()
        spans = exporter.get_finished_spans()
        names = [span.name for span in spans]
        self.assertEqual(names[-1], "moderation.analyze")
        self.assertIn("moderation.graph.low_risk_path", names)
        self.assertNotIn("moderation.graph.spam_fast_path", names)
        for span in spans[:-1]:
            self.assertEqual(span.parent.span_id, spans[-1].context.span_id)
        self.assertTrue(state["requires_human_review"])
        self.assertNotIn("private aula", str([(span.name, span.attributes) for span in spans]))
        client.shutdown()

    def test_llm_generation_exports_usage_without_prompt_or_response(self):
        llm_settings = SimpleNamespace(
            openai_api_key="test-openai", openai_chat_model="test-model",
            openai_chat_temperature=1,
        )
        raw = SimpleNamespace(
            content="private response",
            additional_kwargs={},
            response_metadata={"model_name": "test-model"},
            usage_metadata={"input_tokens": 11, "output_tokens": 5, "total_tokens": 16},
        )
        parsed = LLMRiskAnalyzerResponse(
            category="positive_feedback", risk_level="low", recommended_action="approve",
            confidence=0.9, policy_references=["R-008"], justification="private reason",
        )
        llm = MagicMock()
        llm.with_structured_output.return_value.invoke.return_value = {
            "raw": raw, "parsed": parsed, "parsing_error": None,
        }
        with patch.object(provider, "get_settings", return_value=llm_settings), patch.object(
            provider, "ChatOpenAI", return_value=llm
        ), patch.object(provider, "start_langsmith_run"), patch.object(
            provider, "finalize_langsmith_run"
        ), patch.object(telemetry, "get_settings", return_value=self.settings), patch.object(
            telemetry, "_client", return_value=self.client
        ):
            result = analyzer.analyze_comment_with_llm("private comment", [])
        self.assertEqual(result["recommended_action"], "approve")
        update = self.span.update.call_args.kwargs
        self.assertEqual(update["usage_details"], {"input": 11, "output": 5, "total": 16})
        self.assertTrue(update["metadata"]["schema_valid"])
        exported = str(self.client.start_as_current_observation.call_args_list) + str(update)
        self.assertNotIn("private comment", exported)
        self.assertNotIn("private response", exported)
        self.assertNotIn("private reason", exported)

    def test_service_error_keeps_human_review_fallback_and_sanitizes_trace(self):
        comment = {
            "content": "private comment", "author_name": "private author",
            "course_name": None, "lesson_name": None,
        }
        with patch.object(analysis, "get_comment", return_value=comment), patch.object(
            analysis, "get_settings", return_value=SimpleNamespace(app_env="test")
        ), patch.object(analysis.run_lifecycle, "create_moderation_run", return_value={"id": "run-1"}), patch.object(
            analysis.guidelines, "list_guidelines_for_analysis", return_value=[]
        ), patch.object(analysis.moderation_graph, "invoke", side_effect=ValueError("private comment")), patch.object(
            analysis.run_lifecycle, "fail_moderation_run"
        ) as fail_run, patch.object(telemetry, "get_settings", return_value=self.settings), patch.object(
            telemetry, "_client", return_value=self.client
        ):
            with self.assertLogs(analysis.logger, level="ERROR") as logged:
                with self.assertRaises(AnalysisFailed):
                    analysis.analyze_comment("comment-1")
        self.assertEqual(fail_run.call_args.kwargs["error_message"],
                         "Falha inesperada durante a analise de moderacao.")
        self.assertEqual(self.span.update.call_args.kwargs["metadata"]["status"], "failure")
        exported = str(self.client.start_as_current_observation.call_args_list) + str(self.span.update.call_args_list)
        self.assertNotIn("private comment", exported)
        self.assertNotIn("private author", exported)
        self.assertNotIn("private comment", " ".join(logged.output))


if __name__ == "__main__":
    unittest.main()
