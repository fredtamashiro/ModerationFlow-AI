from time import perf_counter
from typing import Any

from app.moderation.graph.common import _contains_any, _normalize_text, _step
from app.moderation.graph.state import ModerationGraphState


def _path_result(
    node_name: str,
    *,
    risk_level: str,
    category: str,
    confidence: float,
    recommended_action: str,
    justification: str,
) -> dict[str, Any]:
    started_at = perf_counter()
    return {
        "risk_level": risk_level,
        "category": category,
        "confidence": confidence,
        "recommended_action": recommended_action,
        "ai_justification": justification,
        "requires_human_review": True,
        "steps": [
            _step(
                node_name,
                started_at,
                {
                    "risk_level": risk_level,
                    "category": category,
                    "confidence": confidence,
                    "recommended_action": recommended_action,
                },
            )
        ],
    }


def spam_fast_path(_: ModerationGraphState) -> dict[str, Any]:
    return _path_result(
        "spam_fast_path",
        risk_level="medium",
        category="spam",
        confidence=0.86,
        recommended_action="remove",
        justification="Indicadores heuristicos de promocao ou spam foram identificados.",
    )


def toxic_fast_path(_: ModerationGraphState) -> dict[str, Any]:
    return _path_result(
        "toxic_fast_path",
        risk_level="high",
        category="offensive_language",
        confidence=0.84,
        recommended_action="remove",
        justification="Termos ofensivos explicitos foram identificados no comentario.",
    )


def low_risk_path(state: ModerationGraphState) -> dict[str, Any]:
    content = _normalize_text(state["comment_content"])
    sarcastic = _contains_any(
        content,
        (
            "so que nao",
            "imagina a ruim",
            "parabens, conseguiram",
            "conseguiram deixar dificil",
            "conseguiram piorar",
            "genial... agora",
            "maravilha... agora",
            "excelente... nao",
            "otima explicacao, so que nao",
        ),
    )
    positive = _contains_any(
        content,
        (
            "excelente",
            "obrigado",
            "obrigada",
            "ajudou bastante",
            "gostei",
            "parabens",
            "curti",
            "top",
        ),
    )
    if "nao gostei" in content or "nao curti" in content or sarcastic:
        positive = False
    criticism = _contains_any(
        content,
        (
            "perda de tempo",
            "faltaram exemplos",
            "ritmo da aula",
            "nao gostei da didatica",
            "precisa de revisao",
            "podia ser melhor",
            "ficou confuso",
            "nao foi tao util",
            "nao gostei dessa aula",
            "achei o modulo confuso",
            "fala rapido demais",
            "esperava mais exemplos",
            "organizacao do conteudo",
            "ficou confusa",
            "superficial",
            "cansativo",
            "mto rapido",
            "raso",
            "rasa",
            "faltou profundidade",
            "parte pratica",
            "meio corrida",
            "corrida",
            "corrido",
            "mais clara",
            "mais detalhe",
            "curta",
            "nao curti",
        ),
    )
    support = _contains_any(
        content,
        (
            "nao consigo",
            "alguem resolve",
            "podem verificar",
            "ja tentei",
            "nada funciona",
            "preciso de ajuda",
            "certificado nao apareceu",
            "video trava",
            "resolver meu acesso",
            "nao carrega",
            "nao abre",
            "sumiu",
            "checar",
            "verifica",
            "verificar",
            "ainda nao saiu",
        ),
    )
    if positive:
        category = "positive_feedback"
    elif criticism:
        category = "legitimate_criticism"
    elif support:
        category = "question_or_support_request"
    else:
        category = "question_or_support_request"
    return _path_result(
        "low_risk_path",
        risk_level="low",
        category=category,
        confidence=0.84,
        recommended_action="approve",
        justification="O comentario aparenta ser feedback permitido ou pedido legitimo de suporte.",
    )


def ambiguous_deep_review(_: ModerationGraphState) -> dict[str, Any]:
    return _path_result(
        "ambiguous_deep_review",
        risk_level="medium",
        category="ambiguous",
        confidence=0.64,
        recommended_action="flag",
        justification="O comentario exige avaliacao humana por conter sinais ambiguos.",
    )


def fallback_human_review(state: ModerationGraphState) -> dict[str, Any]:
    reason = state.get("route_reason") or "Nao foi possivel classificar o comentario com seguranca."
    return _path_result(
        "fallback_human_review",
        risk_level="unknown",
        category="ambiguous",
        confidence=0.0,
        recommended_action="needs_human_review",
        justification=reason,
    )
