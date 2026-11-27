"""Read use cases and filter validation for moderator views."""

from app.moderation.errors import InvalidModerationInput, ModerationNotFound
from app.moderation.persistence import comments, decisions, guidelines, runs


ALLOWED_COMMENT_STATUSES = {
    "pending", "analyzing", "waiting_human_review", "approved",
    "removed", "edit_requested", "failed",
}
ALLOWED_GUIDELINE_SEVERITIES = {"low", "medium", "high", "critical"}


def _validate_pagination(limit: int, offset: int) -> None:
    if limit < 1 or limit > 100:
        raise InvalidModerationInput("limit")
    if offset < 0:
        raise InvalidModerationInput("offset")


def list_comments(limit: int, offset: int, status: str | None) -> dict:
    _validate_pagination(limit, offset)
    if status and status not in ALLOWED_COMMENT_STATUSES:
        raise InvalidModerationInput("status")

    return {
        "items": comments.list_comments(limit=limit, offset=offset, status=status),
        "total": comments.count_comments(status=status),
        "limit": limit,
        "offset": offset,
    }


def get_comment(comment_id: str) -> dict:
    comment = comments.get_comment_by_id(comment_id)
    if not comment:
        raise ModerationNotFound("comment")
    return comment


def list_guidelines(limit: int, offset: int, severity: str | None) -> dict:
    _validate_pagination(limit, offset)
    if severity and severity not in ALLOWED_GUIDELINE_SEVERITIES:
        raise InvalidModerationInput("severity")

    return {
        "items": guidelines.list_guidelines(
            limit=limit, offset=offset, severity=severity,
        ),
        "total": guidelines.count_guidelines(severity=severity),
        "limit": limit,
        "offset": offset,
    }


def get_guideline(guideline_id: str) -> dict:
    guideline = guidelines.get_guideline_by_id(guideline_id)
    if not guideline:
        raise ModerationNotFound("guideline")
    return guideline


def get_guideline_by_code(code: str) -> dict:
    guideline = guidelines.get_guideline_by_code(code)
    if not guideline:
        raise ModerationNotFound("guideline")
    return guideline


def list_runs_for_comment(comment_id: str) -> list[dict]:
    get_comment(comment_id)
    return runs.list_runs_by_comment_id(comment_id)


def list_steps_for_run(run_id: str) -> list[dict]:
    if not runs.get_run_by_id(run_id):
        raise ModerationNotFound("run")
    return runs.list_steps_by_run_id(run_id)


def list_decisions_for_comment(comment_id: str) -> list[dict]:
    get_comment(comment_id)
    return decisions.list_decisions_by_comment_id(comment_id)
