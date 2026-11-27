from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database.database import SessionLocal
from app.moderation.persistence._rows import _serialize_rows


def list_comments(limit: int, offset: int, status: str | None = None) -> list[dict]:
    query = """
        SELECT
            id,
            author_name,
            course_name,
            lesson_name,
            content,
            status,
            metadata,
            created_at,
            updated_at
        FROM moderation.comments
    """
    params: dict[str, object] = {
        "limit": limit,
        "offset": offset,
    }

    if status:
        query += " WHERE status = :status"
        params["status"] = status

    query += " ORDER BY created_at DESC LIMIT :limit OFFSET :offset"

    with SessionLocal() as db:
        rows = db.execute(text(query), params).fetchall()

    return _serialize_rows(rows)


def count_comments(status: str | None = None) -> int:
    query = "SELECT COUNT(*) AS total FROM moderation.comments"
    params: dict[str, object] = {}

    if status:
        query += " WHERE status = :status"
        params["status"] = status

    with SessionLocal() as db:
        total = db.execute(text(query), params).scalar_one()

    return int(total)


def get_comment_by_id(comment_id: str) -> dict | None:
    with SessionLocal() as db:
        row = db.execute(
            text(
                """
                SELECT
                    id,
                    author_name,
                    course_name,
                    lesson_name,
                    content,
                    status,
                    metadata,
                    created_at,
                    updated_at
                FROM moderation.comments
                WHERE id = CAST(:comment_id AS UUID)
                """
            ),
            {"comment_id": comment_id},
        ).fetchone()

    return dict(row._mapping) if row else None


def get_comment_by_id_for_update(db: Session, comment_id: str) -> dict | None:
    row = db.execute(
        text(
            """
            SELECT
                id,
                author_name,
                course_name,
                lesson_name,
                content,
                status,
                metadata,
                created_at,
                updated_at
            FROM moderation.comments
            WHERE id = CAST(:comment_id AS UUID)
            FOR UPDATE
            """
        ),
        {"comment_id": comment_id},
    ).fetchone()

    return dict(row._mapping) if row else None


def update_comment_status(db: Session, comment_id: str, status: str) -> None:
    db.execute(
        text(
            """
            UPDATE moderation.comments
            SET
                status = :status,
                updated_at = NOW()
            WHERE id = CAST(:comment_id AS UUID)
            """
        ),
        {
            "comment_id": comment_id,
            "status": status,
        },
    )
