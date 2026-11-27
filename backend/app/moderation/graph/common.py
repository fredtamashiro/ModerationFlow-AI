import re
import unicodedata
from time import perf_counter
from typing import Any

from app.moderation.graph.state import GraphStep


def _normalize_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    without_accents = "".join(char for char in normalized if not unicodedata.combining(char))
    return without_accents.casefold()


def _contains_any(content: str, terms: tuple[str, ...]) -> bool:
    return any(term in content for term in terms)


def _contains_any_whole_term(content: str, terms: tuple[str, ...]) -> bool:
    return any(
        re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", content)
        for term in terms
    )


def _step(node_name: str, started_at: float, metadata: dict[str, Any]) -> GraphStep:
    return {
        "node_name": node_name,
        "status": "completed",
        "duration_ms": max(0, round((perf_counter() - started_at) * 1000)),
        "metadata": metadata,
        "error_message": None,
    }
