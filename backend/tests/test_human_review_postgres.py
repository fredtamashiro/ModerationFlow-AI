"""Human-review audit invariants against a disposable PostgreSQL database."""

import os
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.admin_auth import require_admin_user
from app.database.database import SessionLocal, engine, get_sqlalchemy_database_url
from app.main import app
from app.moderation import analysis, review
from app.moderation.errors import ReviewedRunUnavailable
from app.moderation.persistence import decisions, run_lifecycle


@unittest.skipUnless(os.getenv("TEST_DATABASE_URL"), "isolated PostgreSQL required")
class HumanReviewPostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.environ["TEST_DATABASE_URL"] != get_sqlalchemy_database_url().replace(
            "postgresql+psycopg://", "postgresql://", 1
        ):
            raise RuntimeError("TEST_DATABASE_URL must match DATABASE_URL")
        with SessionLocal() as db:
            db.execute(text("SELECT 1 FROM moderation.comments LIMIT 1"))

    @classmethod
    def tearDownClass(cls):
        engine.dispose()

    def setUp(self):
        self.comment_ids = []
        self.marker = str(uuid4())
        app.dependency_overrides[require_admin_user] = lambda: {
            "id": "admin-test", "role": "admin", "is_active": True,
        }
        self.client = TestClient(app, raise_server_exceptions=False)

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()
        with SessionLocal.begin() as db:
            db.execute(
                text("DELETE FROM moderation.feedback_examples WHERE metadata ->> 'test_case' = :marker"),
                {"marker": self.marker},
            )
            for comment_id in self.comment_ids:
                db.execute(
                    text("DELETE FROM moderation.comments WHERE id = CAST(:id AS UUID)"),
                    {"id": comment_id},
                )

    def comment(self, content="Synthetic comment"):
        comment_id = str(uuid4())
        self.comment_ids.append(comment_id)
        with SessionLocal.begin() as db:
            db.execute(
                text("""
                    INSERT INTO moderation.comments (id, author_name, content)
                    VALUES (CAST(:id AS UUID), 'Synthetic student', :content)
                """),
                {"id": comment_id, "content": content},
            )
        return comment_id

    def make_run(self, comment_id, status="waiting_human_review", action="approve"):
        run_id = str(uuid4())
        with SessionLocal.begin() as db:
            db.execute(
                text("""
                    INSERT INTO moderation.moderation_runs
                        (id, comment_id, status, recommended_action, category,
                         confidence, finished_at)
                    VALUES (CAST(:id AS UUID), CAST(:comment_id AS UUID), :status,
                            :action, 'legitimate_criticism', 0.8750,
                            :finished_at)
                """),
                {"id": run_id, "comment_id": comment_id, "status": status,
                 "action": action,
                 "finished_at": None if status == "started" else datetime.now(timezone.utc)},
            )
        return run_id

    def decide(self, comment_id, action="approve", run_id=None, metadata=None):
        return review.create_human_decision(comment_id, {
            "human_decision": action,
            "reviewed_run_id": run_id,
            "human_category": "legitimate_criticism",
            "human_risk_level": "low",
            "moderator_note": "Synthetic moderator note",
            "final_content": None,
            "metadata": {"test_case": self.marker, **(metadata or {})},
        })

    def records(self, comment_id):
        with SessionLocal() as db:
            status = db.execute(
                text("SELECT status FROM moderation.comments WHERE id = CAST(:id AS UUID)"),
                {"id": comment_id},
            ).scalar_one()
            decisions = db.execute(
                text("""
                    SELECT id, run_id, ai_recommendation, human_decision, was_ai_correct
                    FROM moderation.moderation_decisions
                    WHERE comment_id = CAST(:id AS UUID) ORDER BY decided_at, created_at
                """),
                {"id": comment_id},
            ).mappings().all()
            feedback = db.execute(
                text("""
                    SELECT ai_decision, ai_category, ai_confidence, human_decision,
                           moderator_note, was_ai_correct, metadata
                    FROM moderation.feedback_examples
                    WHERE metadata ->> 'test_case' = :marker
                      AND metadata -> 'provenance' ->> 'decision_id' IN (
                          SELECT id::text FROM moderation.moderation_decisions
                          WHERE comment_id = CAST(:id AS UUID)
                      )
                    ORDER BY created_at
                """),
                {"marker": self.marker, "id": comment_id},
            ).mappings().all()
        return status, decisions, feedback

    def test_exact_selected_run_agreement_even_with_newer_run(self):
        comment_id = self.comment()
        selected = self.make_run(comment_id, action="approve")
        self.make_run(comment_id, action="remove")
        decision = self.decide(comment_id, run_id=selected, metadata={
            "provenance": {"decision_id": "client-forgery"},
        })
        status, decisions, feedback = self.records(comment_id)
        self.assertEqual(status, "approved")
        self.assertEqual(str(decisions[0]["run_id"]), selected)
        self.assertEqual(decisions[0]["ai_recommendation"], "approve")
        self.assertIs(decisions[0]["was_ai_correct"], True)
        self.assertEqual(str(decision["run_id"]), selected)
        self.assertEqual(feedback[0]["ai_decision"], "approve")
        self.assertEqual(feedback[0]["ai_category"], "legitimate_criticism")
        self.assertEqual(float(feedback[0]["ai_confidence"]), 0.875)
        self.assertEqual(feedback[0]["moderator_note"], "Synthetic moderator note")
        self.assertIs(feedback[0]["was_ai_correct"], True)
        self.assertEqual(feedback[0]["metadata"]["provenance"], {
            "decision_id": str(decisions[0]["id"]), "run_id": selected,
        })

    def test_override_and_noncomparable_recommendation(self):
        comment_id = self.comment()
        selected = self.make_run(comment_id, action="remove")
        self.decide(comment_id, run_id=selected)
        _, decisions, feedback = self.records(comment_id)
        self.assertIs(decisions[0]["was_ai_correct"], False)
        self.assertIs(feedback[0]["was_ai_correct"], False)

        other_comment = self.comment()
        undecided_run = self.make_run(other_comment, action="needs_human_review")
        self.decide(other_comment, run_id=undecided_run)
        _, decisions, feedback = self.records(other_comment)
        self.assertEqual(decisions[0]["ai_recommendation"], "needs_human_review")
        self.assertIsNone(decisions[0]["was_ai_correct"])
        self.assertIsNone(feedback[0]["was_ai_correct"])

    def test_human_only_leaves_ai_fields_null(self):
        comment_id = self.comment()
        self.make_run(comment_id, action="remove")
        self.decide(comment_id)
        status, decisions, feedback = self.records(comment_id)
        self.assertEqual(status, "approved")
        for field in ("run_id", "ai_recommendation", "was_ai_correct"):
            self.assertIsNone(decisions[0][field])
        for field in ("ai_decision", "ai_category", "ai_confidence", "was_ai_correct"):
            self.assertIsNone(feedback[0][field])
        self.assertEqual(feedback[0]["metadata"]["provenance"]["run_id"], None)

    def test_invalid_foreign_failed_and_started_runs_do_not_write(self):
        comment_id = self.comment()
        foreign = self.make_run(self.comment())
        invalid_ids = [str(uuid4()), foreign,
                       self.make_run(comment_id, status="failed"),
                       self.make_run(comment_id, status="started")]
        for run_id in invalid_ids:
            with self.subTest(run_id=run_id), self.assertRaises(ReviewedRunUnavailable):
                self.decide(comment_id, run_id=run_id)
            self.assertEqual(self.records(comment_id), ("pending", [], []))

        response = self.client.post(
            f"/admin/moderation/comments/{comment_id}/decisions",
            json={"human_decision": "approve", "reviewed_run_id": foreign},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"],
                         "Execucao revisada invalida para este comentario.")
        self.assertEqual(self.records(comment_id), ("pending", [], []))

    def test_feedback_failure_rolls_back_decision_and_status(self):
        comment_id = self.comment()
        selected = self.make_run(comment_id)
        with patch.object(decisions, "create_feedback_example", side_effect=RuntimeError("injected")):
            with self.assertRaisesRegex(RuntimeError, "injected"):
                self.decide(comment_id, run_id=selected)
        self.assertEqual(self.records(comment_id), ("pending", [], []))

    def test_flag_remains_in_review_and_next_decision_appends(self):
        comment_id = self.comment()
        selected = self.make_run(comment_id)
        self.decide(comment_id, action="flag", run_id=selected)
        status, decisions, feedback = self.records(comment_id)
        self.assertEqual((status, len(decisions), len(feedback)),
                         ("waiting_human_review", 1, 1))
        self.decide(comment_id, action="approve", run_id=selected)
        status, decisions, feedback = self.records(comment_id)
        self.assertEqual((status, len(decisions), len(feedback)), ("approved", 2, 2))
        self.assertEqual({row["human_decision"] for row in decisions}, {"flag", "approve"})

    def test_analysis_api_then_human_decision_preserves_review_boundary(self):
        comment_id = self.comment("Excelente aula, obrigado!")
        comment_response = self.client.get(f"/admin/moderation/comments/{comment_id}")
        self.assertEqual(comment_response.status_code, 200)
        self.assertEqual(comment_response.json()["id"], comment_id)
        comments_response = self.client.get(
            "/admin/moderation/comments?status=pending&limit=1&offset=0"
        )
        self.assertEqual(comments_response.status_code, 200)
        self.assertEqual(comments_response.json()["limit"], 1)
        self.assertGreaterEqual(comments_response.json()["total"], 1)
        guidelines_response = self.client.get(
            "/admin/moderation/guidelines?limit=2&offset=0"
        )
        self.assertEqual(guidelines_response.status_code, 200)
        self.assertEqual([item["code"] for item in guidelines_response.json()["items"]],
                         ["R-001", "R-002"])
        guideline_response = self.client.get("/admin/moderation/guidelines/code/R-008")
        self.assertEqual(guideline_response.status_code, 200)
        guideline_id = guideline_response.json()["id"]
        self.assertEqual(
            self.client.get(f"/admin/moderation/guidelines/{guideline_id}").status_code,
            200,
        )

        analysis_response = self.client.post(
            f"/admin/moderation/comments/{comment_id}/analyze"
        )
        self.assertEqual(analysis_response.status_code, 200)
        run = analysis_response.json()
        self.assertEqual(run["status"], "waiting_human_review")
        self.assertTrue(run["requires_human_review"])
        self.assertEqual(run["recommended_action"], "approve")
        status, decisions, feedback = self.records(comment_id)
        self.assertEqual((status, decisions, feedback),
                         ("waiting_human_review", [], []))
        run_history = self.client.get(f"/admin/moderation/comments/{comment_id}/runs")
        self.assertEqual(run_history.status_code, 200)
        self.assertEqual(run_history.json()[0]["id"], run["id"])
        steps_response = self.client.get(f"/admin/moderation/runs/{run['id']}/steps")
        self.assertEqual(steps_response.status_code, 200)
        self.assertTrue(steps_response.json())
        with SessionLocal() as db:
            steps = db.execute(
                text("""
                    SELECT node_name FROM moderation.moderation_steps
                    WHERE run_id = CAST(:id AS UUID) ORDER BY created_at, id
                """),
                {"id": run["id"]},
            ).scalars().all()
        self.assertIn("decision_builder", steps)

        decision_response = self.client.post(
            f"/admin/moderation/comments/{comment_id}/decisions",
            json={"human_decision": "approve", "reviewed_run_id": run["id"],
                  "metadata": {"test_case": self.marker}},
        )
        self.assertEqual(decision_response.status_code, 200)
        self.assertEqual(decision_response.json()["run_id"], run["id"])
        status, decisions, feedback = self.records(comment_id)
        self.assertEqual((status, len(decisions), len(feedback)), ("approved", 1, 1))
        self.assertIs(decisions[0]["was_ai_correct"], True)
        decision_history = self.client.get(
            f"/admin/moderation/comments/{comment_id}/decisions"
        )
        self.assertEqual(decision_history.status_code, 200)
        self.assertEqual(decision_history.json()[0]["id"], decision_response.json()["id"])

    def test_analysis_failure_persists_safe_review_state(self):
        comment_id = self.comment("Private synthetic comment")
        with patch.object(analysis.moderation_graph, "invoke",
                          side_effect=ValueError("private synthetic comment")):
            response = self.client.post(
                f"/admin/moderation/comments/{comment_id}/analyze"
            )
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["detail"],
                         "Falha inesperada durante a analise de moderacao.")
        self.assertNotIn("private", response.text.lower())
        self.assertEqual(self.records(comment_id), ("waiting_human_review", [], []))
        with SessionLocal() as db:
            run = db.execute(
                text("""
                    SELECT status, requires_human_review, error_message
                    FROM moderation.moderation_runs
                    WHERE comment_id = CAST(:id AS UUID)
                """),
                {"id": comment_id},
            ).mappings().one()
            step = db.execute(
                text("""
                    SELECT status, error_message FROM moderation.moderation_steps
                    WHERE run_id IN (
                        SELECT id FROM moderation.moderation_runs
                        WHERE comment_id = CAST(:id AS UUID)
                    )
                """),
                {"id": comment_id},
            ).mappings().one()
        self.assertEqual(run["status"], "failed")
        self.assertTrue(run["requires_human_review"])
        self.assertEqual(step["status"], "failed")
        self.assertEqual(step["error_message"], response.json()["detail"])
        self.assertEqual(run["error_message"], response.json()["detail"])

    def test_step_write_failure_rolls_back_run_completion(self):
        comment_id = self.comment("Excelente aula, obrigado!")
        insert_step = run_lifecycle._insert_moderation_step
        calls = 0

        def fail_second_step(db, run_id, step):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise RuntimeError("private persistence detail")
            insert_step(db, run_id, step)

        with patch.object(run_lifecycle, "_insert_moderation_step",
                          side_effect=fail_second_step):
            response = self.client.post(
                f"/admin/moderation/comments/{comment_id}/analyze"
            )
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("private", response.text.lower())
        self.assertEqual(self.records(comment_id), ("waiting_human_review", [], []))
        with SessionLocal() as db:
            run = db.execute(
                text("""
                    SELECT id, status FROM moderation.moderation_runs
                    WHERE comment_id = CAST(:id AS UUID)
                """),
                {"id": comment_id},
            ).mappings().one()
            steps = db.execute(
                text("""
                    SELECT node_name FROM moderation.moderation_steps
                    WHERE run_id = CAST(:id AS UUID)
                """),
                {"id": run["id"]},
            ).scalars().all()
        self.assertEqual(run["status"], "failed")
        self.assertEqual(steps, ["graph_execution"])


if __name__ == "__main__":
    unittest.main()

