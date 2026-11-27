import re
from time import perf_counter
from typing import Any

from app.moderation.graph.common import _normalize_text, _step
from app.moderation.graph.state import ModerationGraphState


MIN_COMMENT_LENGTH = 3
MAX_COMMENT_LENGTH = 5000


def input_guard(state: ModerationGraphState) -> dict[str, Any]:
    started_at = perf_counter()
    content = state.get("comment_content", "").strip()
    input_valid = True
    reason = "Comentario valido para roteamento inicial."

    if not content:
        input_valid = False
        reason = "Comentario vazio."
    elif len(content) < MIN_COMMENT_LENGTH:
        input_valid = False
        reason = "Comentario curto demais para analise."
    elif len(content) > MAX_COMMENT_LENGTH:
        input_valid = False
        reason = "Comentario excede o limite inicial de tamanho."
    elif not re.search(r"[A-Za-z0-9]", _normalize_text(content)):
        input_valid = False
        reason = "Comentario sem conteudo alfanumerico analisavel."

    update: dict[str, Any] = {
        "input_valid": input_valid,
        "input_guard_reason": reason,
    }
    if not input_valid:
        update.update(
            {
                "route": "fallback_human_review",
                "route_reason": reason,
                "route_confidence": 1.0,
            }
        )

    update["steps"] = [
        _step(
            "input_guard",
            started_at,
            {"input_valid": input_valid, "reason": reason},
        )
    ]
    return update
