from sqlalchemy import text

from app.database.database import SessionLocal
from app.moderation.persistence._rows import _serialize_rows


def list_guidelines(
    limit: int,
    offset: int,
    severity: str | None = None,
) -> list[dict]:
    query = """
        SELECT
            id,
            code,
            title,
            description,
            severity,
            examples,
            metadata,
            created_at,
            updated_at
        FROM moderation.guidelines
    """
    params: dict[str, object] = {
        "limit": limit,
        "offset": offset,
    }

    if severity:
        query += " WHERE severity = :severity"
        params["severity"] = severity

    query += " ORDER BY code ASC LIMIT :limit OFFSET :offset"

    with SessionLocal() as db:
        rows = db.execute(text(query), params).fetchall()

    return _serialize_rows(rows)


def count_guidelines(severity: str | None = None) -> int:
    query = "SELECT COUNT(*) AS total FROM moderation.guidelines"
    params: dict[str, object] = {}

    if severity:
        query += " WHERE severity = :severity"
        params["severity"] = severity

    with SessionLocal() as db:
        total = db.execute(text(query), params).scalar_one()

    return int(total)


def get_guideline_by_id(guideline_id: str) -> dict | None:
    with SessionLocal() as db:
        row = db.execute(
            text(
                """
                SELECT
                    id,
                    code,
                    title,
                    description,
                    severity,
                    examples,
                    metadata,
                    created_at,
                    updated_at
                FROM moderation.guidelines
                WHERE id = CAST(:guideline_id AS UUID)
                """
            ),
            {"guideline_id": guideline_id},
        ).fetchone()

    return dict(row._mapping) if row else None


def get_guideline_by_code(code: str) -> dict | None:
    with SessionLocal() as db:
        row = db.execute(
            text(
                """
                SELECT
                    id,
                    code,
                    title,
                    description,
                    severity,
                    examples,
                    metadata,
                    created_at,
                    updated_at
                FROM moderation.guidelines
                WHERE code = :code
                """
            ),
            {"code": code},
        ).fetchone()

    return dict(row._mapping) if row else None


def list_guidelines_for_analysis() -> list[dict]:
    with SessionLocal() as db:
        rows = db.execute(
            text(
                """
                SELECT
                    id,
                    code,
                    title,
                    description,
                    severity
                FROM moderation.guidelines
                ORDER BY code ASC
                """
            )
        ).fetchall()

    return _serialize_rows(rows)
