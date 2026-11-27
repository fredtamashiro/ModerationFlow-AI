from time import perf_counter
from typing import Any

from app.moderation.graph.common import _contains_any, _normalize_text, _step
from app.moderation.graph.state import ModerationGraphState


def risk_analyzer(state: ModerationGraphState) -> dict[str, Any]:
    started_at = perf_counter()
    route = state.get("route", "fallback_human_review")
    retrieved = state.get("retrieved_guidelines", [])
    codes = {guideline["code"] for guideline in retrieved}

    risk_level = "unknown"
    category = "ambiguous"
    confidence = 0.0
    recommended_action = "needs_human_review"
    justification = "Nao houve fundamento suficiente para uma recomendacao automatizada segura."

    if "R-004" in codes:
        risk_level = "high"
        category = "hate_or_discrimination"
        confidence = 0.88
        recommended_action = "remove"
        justification = "O comentario apresenta sinais relacionados a discriminacao, conforme R-004."
    elif "R-005" in codes:
        risk_level = "high"
        category = "dangerous_or_illegal_content"
        confidence = 0.88
        recommended_action = "remove"
        justification = "O comentario apresenta sinais de conteudo perigoso ou ilegal, conforme R-005."
    elif route == "spam_fast_path" and "R-001" in codes:
        risk_level = "medium"
        category = "spam"
        content = _normalize_text(state.get("comment_content", ""))
        explicit_spam = _contains_any(
            content,
            ("promocao", "desconto", "compre", "curso completo", "acesse meu site", "http://", "https://"),
        )
        if not explicit_spam and _contains_any(
            content,
            (
                "no privado",
                "me chamem",
                "me chama",
                "meu perfil",
                "meu grupo",
                "direct",
                "material complementar",
                "pdf completo",
                "inbox",
                "bio",
                "mensagem",
                "por fora",
                "canal",
            ),
        ):
            confidence = 0.78
            recommended_action = "flag"
            justification = "O comentario apresenta sinais de spam menos explicito ou divulgacao externa relacionados a R-001."
        else:
            confidence = 0.85
            recommended_action = "remove"
            justification = "O comentario apresenta sinais de autopromocao ou spam relacionados a R-001."
    elif route == "toxic_fast_path" and codes.intersection({"R-002", "R-003"}):
        content = _normalize_text(state.get("comment_content", ""))
        high_severity = _contains_any(
            content,
            ("ridiculo", "idiota", "imbecil", "incompetente", "pessima", "nao sabe ensinar", "nao entende nada"),
        )
        risk_level = "high" if high_severity else "medium"
        category = "offensive_language"
        confidence = 0.85 if high_severity else 0.79
        recommended_action = "remove" if high_severity else "flag"
        justification = (
            "O comentario contem ataque pessoal ou linguagem ofensiva relacionados a R-002/R-003."
            if high_severity
            else "O comentario contem desqualificacao indireta ou linguagem depreciativa relacionada a R-002/R-003."
        )
    elif route == "ambiguous_deep_review" and codes.intersection({"R-003", "R-006"}):
        risk_level = "medium"
        category = "ambiguous"
        confidence = 0.65
        recommended_action = "flag"
        justification = (
            "O comentario pode ser critica legitima segundo R-006, mas o tom pode "
            "se relacionar a R-003 e exige revisao humana."
        )
    elif route == "low_risk_path" and state.get("category") == "positive_feedback" and "R-008" in codes:
        risk_level = "low"
        category = "positive_feedback"
        confidence = 0.84
        recommended_action = "approve"
        justification = "O comentario aparenta ser feedback positivo permitido por R-008."
    elif route == "low_risk_path" and state.get("category") == "legitimate_criticism" and "R-006" in codes:
        risk_level = "low"
        category = "legitimate_criticism"
        confidence = 0.80
        recommended_action = "approve"
        justification = "O comentario aparenta ser critica legitima permitida por R-006."
    elif route == "low_risk_path" and "R-007" in codes:
        risk_level = "low"
        category = "question_or_support_request"
        confidence = 0.82
        recommended_action = "approve"
        justification = "O comentario aparenta ser uma duvida ou pedido de suporte permitido por R-007."

    policy_references = [
        {
            "code": guideline["code"],
            "title": guideline["title"],
            "severity": guideline["severity"],
        }
        for guideline in retrieved
    ]
    return {
        "risk_level": risk_level,
        "category": category,
        "confidence": confidence,
        "recommended_action": recommended_action,
        "ai_justification": justification,
        "policy_references": policy_references,
        "requires_human_review": True,
        "steps": [
            _step(
                "risk_analyzer",
                started_at,
                {
                    "risk_level": risk_level,
                    "category": category,
                    "recommended_action": recommended_action,
                    "confidence": confidence,
                    "policy_codes": sorted(codes),
                },
            )
        ],
    }
