"""Service and HTTP boundaries without a database or external providers."""

from contextlib import nullcontext
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api.admin_auth import require_admin_user
from app.main import app
from app.moderation import router as moderation_router
from app.moderation import analysis
from app.moderation import queries
from app.moderation.persistence import decisions


class ModerationServiceApiContractTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides.clear()
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_health_is_available_without_admin_session(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_admin_read_and_write_routes_reject_unauthenticated_requests(self):
        with patch.object(moderation_router, "list_comments") as list_comments, patch.object(
            moderation_router, "analyze_comment"
        ) as analyze, patch.object(
            moderation_router, "create_human_decision"
        ) as decide:
            responses = (
                self.client.get("/admin/moderation/comments"),
                self.client.post("/admin/moderation/comments/example/analyze"),
                self.client.post(
                    "/admin/moderation/comments/example/decisions",
                    json={"human_decision": "approve"},
                ),
            )
        self.assertEqual([response.status_code for response in responses], [401, 401, 401])
        list_comments.assert_not_called()
        analyze.assert_not_called()
        decide.assert_not_called()

    def test_admin_dependency_allows_the_existing_list_contract(self):
        app.dependency_overrides[require_admin_user] = lambda: {
            "id": "admin-test", "role": "admin", "is_active": True,
        }
        with patch.object(moderation_router, "list_comments", return_value={
            "items": [], "total": 0, "limit": 20, "offset": 0,
        }) as list_comments:
            response = self.client.get("/admin/moderation/comments")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"items": [], "total": 0, "limit": 20, "offset": 0})
        list_comments.assert_called_once_with(limit=20, offset=0, status=None)

    def test_decision_request_validates_reviewed_run_uuid(self):
        app.dependency_overrides[require_admin_user] = lambda: {
            "id": "admin-test", "role": "admin", "is_active": True,
        }
        with patch.object(moderation_router, "create_human_decision") as decide:
            response = self.client.post(
                "/admin/moderation/comments/example/decisions",
                json={"human_decision": "approve", "reviewed_run_id": "invalid"},
            )
        self.assertEqual(response.status_code, 422)
        decide.assert_not_called()

    def test_invalid_filters_and_decision_fields_keep_400_details(self):
        app.dependency_overrides[require_admin_user] = lambda: {
            "id": "admin-test", "role": "admin", "is_active": True,
        }
        cases = (
            ("/admin/moderation/comments?limit=0", None,
             "Parametro 'limit' deve estar entre 1 e 100."),
            ("/admin/moderation/comments?offset=-1", None,
             "Parametro 'offset' deve ser maior ou igual a 0."),
            ("/admin/moderation/comments?status=invalid", None,
             "Parametro 'status' invalido."),
            ("/admin/moderation/guidelines?severity=invalid", None,
             "Parametro 'severity' invalido."),
            ("/admin/moderation/comments/example/decisions",
             {"human_decision": "invalid"}, "Campo 'human_decision' invalido."),
            ("/admin/moderation/comments/example/decisions",
             {"human_decision": "approve", "human_risk_level": "invalid"},
             "Campo 'human_risk_level' invalido."),
        )
        with patch.object(queries.comments, "list_comments") as list_comments, patch.object(
            queries.guidelines, "list_guidelines"
        ) as list_guidelines:
            for path, payload, detail in cases:
                with self.subTest(path=path, payload=payload):
                    response = (
                        self.client.post(path, json=payload)
                        if payload is not None else self.client.get(path)
                    )
                    self.assertEqual(response.status_code, 400)
                    self.assertEqual(response.json()["detail"], detail)
        list_comments.assert_not_called()
        list_guidelines.assert_not_called()

    def test_missing_resources_keep_404_details(self):
        app.dependency_overrides[require_admin_user] = lambda: {
            "id": "admin-test", "role": "admin", "is_active": True,
        }
        with patch.object(queries.comments, "get_comment_by_id", return_value=None), patch.object(
            queries.guidelines, "get_guideline_by_id", return_value=None
        ), patch.object(queries.guidelines, "get_guideline_by_code", return_value=None), patch.object(
            queries.runs, "get_run_by_id", return_value=None
        ):
            cases = (
                ("/admin/moderation/comments/example", "Comentario nao encontrado."),
                ("/admin/moderation/comments/example/runs", "Comentario nao encontrado."),
                ("/admin/moderation/comments/example/decisions", "Comentario nao encontrado."),
                ("/admin/moderation/guidelines/example", "Diretriz nao encontrada."),
                ("/admin/moderation/guidelines/code/R-999", "Diretriz nao encontrada."),
                ("/admin/moderation/runs/example/steps", "Execucao de moderacao nao encontrada."),
            )
            for path, detail in cases:
                with self.subTest(path=path):
                    response = self.client.get(path)
                    self.assertEqual(response.status_code, 404)
                    self.assertEqual(response.json()["detail"], detail)

    def test_unexpected_persistence_error_does_not_expose_sql(self):
        app.dependency_overrides[require_admin_user] = lambda: {
            "id": "admin-test", "role": "admin", "is_active": True,
        }
        with TestClient(app, raise_server_exceptions=False) as client, patch.object(
            queries.comments, "get_comment_by_id", side_effect=RuntimeError("PRIVATE SQL")
        ):
            response = client.get("/admin/moderation/comments/example")
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("PRIVATE SQL", response.text)

    def test_analysis_persists_recommendation_without_creating_human_decision(self):
        comment = {
            "content": "Synthetic classroom feedback", "author_name": "Student",
            "course_name": "Course", "lesson_name": "Lesson", "metadata": {},
        }
        final_state = {
            "route": "low_risk_path", "risk_level": "low",
            "recommended_action": "approve", "critic_applied": False,
            "requires_human_review": True, "steps": [],
        }
        stored_run = {"id": "run-test", "status": "waiting_human_review",
                      "recommended_action": "approve", "requires_human_review": True}
        with patch.object(analysis, "get_comment", return_value=comment), patch.object(
            analysis, "get_settings", return_value=SimpleNamespace(app_env="test")
        ), patch.object(analysis, "observe", return_value=nullcontext(None)), patch.object(
            analysis.run_lifecycle, "create_moderation_run", return_value={"id": "run-test"}
        ), patch.object(analysis.guidelines, "list_guidelines_for_analysis", return_value=[]), patch.object(
            analysis.moderation_graph, "invoke", return_value=final_state
        ), patch.object(analysis.run_lifecycle, "complete_moderation_run") as complete, patch.object(
            analysis.runs, "get_moderation_run_by_id", return_value=stored_run
        ), patch.object(decisions, "create_human_decision") as decide:
            result = analysis.analyze_comment("comment-test")

        self.assertIs(result, stored_run)
        self.assertEqual(result["status"], "waiting_human_review")
        complete.assert_called_once_with(
            run_id="run-test", comment_id="comment-test", graph_state=final_state,
        )
        decide.assert_not_called()


if __name__ == "__main__":
    unittest.main()
