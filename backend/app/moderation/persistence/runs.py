from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database.database import SessionLocal
from app.moderation.persistence._rows import _serialize_rows


def list_runs_by_comment_id(comment_id: str) -> list[dict]:
    with SessionLocal() as db:
        rows = db.execute(
            text(
                """
                SELECT
                    id,
                    comment_id,
                    status,
                    route,
                    risk_level,
                    category,
                    confidence,
                    recommended_action,
                    critic_applied,
                    requires_human_review,
                    created_at,
                    updated_at
                FROM moderation.moderation_runs
                WHERE comment_id = CAST(:comment_id AS UUID)
                ORDER BY created_at DESC
                """
            ),
            {"comment_id": comment_id},
        ).fetchall()

    return _serialize_rows(rows)


def get_run_by_id(run_id: str) -> dict | None:
    with SessionLocal() as db:
        row = db.execute(
            text(
                """
                SELECT
                    id
                FROM moderation.moderation_runs
                WHERE id = CAST(:run_id AS UUID)
                """
            ),
            {"run_id": run_id},
        ).fetchone()

    return dict(row._mapping) if row else None


def list_steps_by_run_id(run_id: str) -> list[dict]:
    with SessionLocal() as db:
        rows = db.execute(
            text(
                """
                SELECT
                    id,
                    run_id,
                    node_name,
                    status,
                    duration_ms,
                    model,
                    input_tokens,
                    output_tokens,
                    metadata,
                    error_message,
                    created_at
                FROM moderation.moderation_steps
                WHERE run_id = CAST(:run_id AS UUID)
                ORDER BY created_at ASC
                """
            ),
            {"run_id": run_id},
        ).fetchall()

    return _serialize_rows(rows)


def get_run_for_review(db: Session, run_id: str, comment_id: str) -> dict | None:
    row = db.execute(
        text(
            """
            SELECT id, status, finished_at, recommended_action, category, confidence
            FROM moderation.moderation_runs
            WHERE id = CAST(:run_id AS UUID)
              AND comment_id = CAST(:comment_id AS UUID)
            """
        ),
        {"run_id": run_id, "comment_id": comment_id},
    ).fetchone()
    return dict(row._mapping) if row else None


def get_moderation_run_by_id(run_id: str) -> dict | None:
    with SessionLocal() as db:
        row = db.execute(
            text(
                """
                SELECT
                    id,
                    comment_id,
                    status,
                    route,
                    risk_level,
                    category,
                    confidence,
                    recommended_action,
                    ai_justification,
                    critic_applied,
                    requires_human_review,
                    policy_references,
                    metadata,
                    error_message,
                    started_at,
                    finished_at,
                    created_at,
                    updated_at
                FROM moderation.moderation_runs
                WHERE id = CAST(:run_id AS UUID)
                """
            ),
            {"run_id": run_id},
        ).fetchone()

    return dict(row._mapping) if row else None
