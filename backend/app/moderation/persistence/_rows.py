from collections.abc import Sequence


def _serialize_rows(rows: Sequence) -> list[dict]:
    return [dict(row._mapping) for row in rows]
