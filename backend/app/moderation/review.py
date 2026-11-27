"""Human decision and feedback use case; owns their shared transaction."""

from app.database.database import SessionLocal
from app.moderation.errors import (
    InvalidModerationInput,
    ModerationNotFound,
    ReviewedRunUnavailable,
)
from app.moderation.persistence import comments, decisions, runs


DECISION_TO_STATUS = {
    "approve": "approved",
    "flag": "waiting_human_review",
    "remove": "removed",
    "request_edit": "edit_requested",
}
ALLOWED_HUMAN_RISK_LEVELS = {"low", "medium", "high", "unknown"}


def create_human_decision(comment_id: str, payload: dict) -> dict:
    human_decision = payload["human_decision"]
    if human_decision not in DECISION_TO_STATUS:
        raise InvalidModerationInput("human_decision")
    risk_level = payload.get("human_risk_level")
    if risk_level and risk_level not in ALLOWED_HUMAN_RISK_LEVELS:
        raise InvalidModerationInput("human_risk_level")

    with SessionLocal.begin() as db:
        comment = comments.get_comment_by_id_for_update(db, comment_id)
        if not comment:
            raise ModerationNotFound("comment")

        reviewed_run = None
        reviewed_run_id = payload.get("reviewed_run_id")
        if reviewed_run_id is not None:
            reviewed_run = runs.get_run_for_review(db, str(reviewed_run_id), comment_id)
            valid_status = reviewed_run and reviewed_run["status"] in {
                "completed", "waiting_human_review"
            }
            if not valid_status or reviewed_run["finished_at"] is None:
                raise ReviewedRunUnavailable()

        run_id = str(reviewed_run["id"]) if reviewed_run else None
        ai_recommendation = reviewed_run["recommended_action"] if reviewed_run else None
        was_ai_correct = (
            ai_recommendation == human_decision
            if ai_recommendation in DECISION_TO_STATUS
            else None
        )

        created_decision = decisions.create_human_decision(
            db=db,
            comment_id=comment_id,
            payload=payload,
            run_id=run_id,
            ai_recommendation=ai_recommendation,
            was_ai_correct=was_ai_correct,
        )
        comments.update_comment_status(
            db=db, comment_id=comment_id, status=DECISION_TO_STATUS[human_decision],
        )
        decisions.create_feedback_example(db, {
            "comment_text": comment["content"],
            "ai_decision": ai_recommendation,
            "human_decision": human_decision,
            "ai_category": reviewed_run["category"] if reviewed_run else None,
            "human_category": payload.get("human_category"),
            "ai_confidence": reviewed_run["confidence"] if reviewed_run else None,
            "moderator_note": payload.get("moderator_note"),
            "was_ai_correct": was_ai_correct,
            "metadata": {
                **payload.get("metadata", {}),
                "provenance": {
                    "decision_id": str(created_decision["id"]),
                    "run_id": run_id,
                },
            },
        })

    return created_decision
