import json

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database.database import SessionLocal
from app.moderation.persistence._rows import _serialize_rows


def list_decisions_by_comment_id(comment_id: str) -> list[dict]:
    with SessionLocal() as db:
        rows = db.execute(
            text(
                """
                SELECT
                    id,
                    comment_id,
                    run_id,
                    ai_recommendation,
                    human_decision,
                    human_category,
                    human_risk_level,
                    moderator_note,
                    final_content,
                    was_ai_correct,
                    metadata,
                    decided_at,
                    created_at
                FROM moderation.moderation_decisions
                WHERE comment_id = CAST(:comment_id AS UUID)
                ORDER BY decided_at DESC, created_at DESC, id DESC
                """
            ),
            {"comment_id": comment_id},
        ).fetchall()

    return _serialize_rows(rows)


def create_human_decision(
    db: Session,
    comment_id: str,
    payload: dict,
    run_id: str | None,
    ai_recommendation: str | None,
    was_ai_correct: bool | None,
) -> dict:
    row = db.execute(
        text(
            """
            INSERT INTO moderation.moderation_decisions (
                id,
                comment_id,
                run_id,
                ai_recommendation,
                human_decision,
                human_category,
                human_risk_level,
                moderator_note,
                final_content,
                was_ai_correct,
                metadata
            )
            VALUES (
                gen_random_uuid(),
                CAST(:comment_id AS UUID),
                CAST(:run_id AS UUID),
                :ai_recommendation,
                :human_decision,
                :human_category,
                :human_risk_level,
                :moderator_note,
                :final_content,
                :was_ai_correct,
                CAST(:metadata AS JSONB)
            )
            RETURNING
                id,
                comment_id,
                run_id,
                ai_recommendation,
                human_decision,
                human_category,
                human_risk_level,
                moderator_note,
                final_content,
                was_ai_correct,
                metadata,
                decided_at,
                created_at
            """
        ),
        {
            "comment_id": comment_id,
            "run_id": run_id,
            "ai_recommendation": ai_recommendation,
            "was_ai_correct": was_ai_correct,
            "human_decision": payload["human_decision"],
            "human_category": payload.get("human_category"),
            "human_risk_level": payload.get("human_risk_level"),
            "moderator_note": payload.get("moderator_note"),
            "final_content": payload.get("final_content"),
            "metadata": json.dumps(payload.get("metadata", {})),
        },
    ).fetchone()

    return dict(row._mapping)


def create_feedback_example(db: Session, feedback: dict) -> None:
    db.execute(
        text(
            """
            INSERT INTO moderation.feedback_examples (
                id,
                comment_text,
                ai_decision,
                human_decision,
                ai_category,
                human_category,
                ai_confidence,
                moderator_note,
                was_ai_correct,
                metadata
            )
            VALUES (
                gen_random_uuid(),
                :comment_text,
                :ai_decision,
                :human_decision,
                :ai_category,
                :human_category,
                :ai_confidence,
                :moderator_note,
                :was_ai_correct,
                CAST(:metadata AS JSONB)
            )
            """
        ),
        {**feedback, "metadata": json.dumps(feedback["metadata"])},
    )
