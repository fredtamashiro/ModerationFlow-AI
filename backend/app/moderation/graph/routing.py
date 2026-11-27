from time import perf_counter
from typing import Any

from app.moderation.graph.common import _contains_any, _normalize_text, _step
from app.moderation.graph.state import ModerationGraphState, ModerationRoute


def intent_router(state: ModerationGraphState) -> dict[str, Any]:
    started_at = perf_counter()
    content = _normalize_text(state["comment_content"])
    has_concession = _contains_any(content, ("embora", "talvez", "reconheco", "mas"))

    spam_terms = (
        "http://",
        "https://",
        "acesse meu site",
        "compre",
        "promocao",
        "desconto",
        "sigam meu perfil",
        "curso completo",
    )
    subtle_spam_terms = (
        "me chamem no privado",
        "me chamem",
        "no privado",
        "link no meu perfil",
        "entra no meu grupo",
        "meu grupo",
        "meu perfil",
        "direct",
        "material complementar",
        "pdf completo",
        "resumo completo",
        "passo no direct",
        "inbox",
        "bio",
        "me chama",
        "mensagem",
        "por fora",
        "canal",
    )
    toxic_terms = (
        "idiota",
        "imbecil",
        "incompetente",
        "lixo humano",
        "pessima",
        "nao sabe ensinar",
        "ridiculo",
        "nao entende nada",
        "despreparado",
        "despreparada",
        "nao domina o assunto",
        "nao domina",
    )
    ambiguous_terms = (
        "que piada",
        "quase dormi",
        "genial...",
        "sarcasmo",
        "so que nao",
        "imagina a ruim",
        "parabens mesmo",
        "parabens, conseguiram",
        "conseguiram deixar dificil",
        "conseguiram piorar",
        "bem decepcionante",
        "muito fraco",
        "bem fraco",
        "bem fraca",
        "mal planejado",
        "ficou bem ruim",
        "longe do que eu esperava",
        "abaixo do esperado",
        "nao convence",
        "maravilha... agora",
        "mais confuso",
    )
    criticism_terms = (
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
        "professor explica mto rapido",
        "esperava mais exemplos",
        "organizacao do conteudo",
        "ficou confusa",
        "confusa",
        "superficial",
        "cansativo",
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
    )
    question_terms = (
        "como ",
        "onde ",
        "quando ",
        "poderia",
        "duvida",
        "nao entendi",
        "alguem pode",
        "nao consigo",
        "alguem resolve",
        "podem verificar",
        "ja tentei",
        "nada funciona",
        "preciso de ajuda",
        "me ajuda ai",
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
    )
    positive_terms = (
        "excelente",
        "obrigado",
        "obrigada",
        "ajudou bastante",
        "gostei",
        "parabens",
        "curti",
        "top",
    )

    route: ModerationRoute
    reason: str
    confidence: float

    if _contains_any(content, spam_terms):
        route = "spam_fast_path"
        reason = "Foram encontrados indicadores promocionais ou de spam."
        confidence = 0.86
    elif _contains_any(content, subtle_spam_terms):
        route = "spam_fast_path"
        reason = "Foram encontrados sinais de divulgacao externa ou contato privado."
        confidence = 0.78
    elif "ridiculo" in content and has_concession:
        route = "ambiguous_deep_review"
        reason = "O comentario mistura linguagem negativa com ressalva ou concessao."
        confidence = 0.71
    elif _contains_any(content, toxic_terms):
        route = "toxic_fast_path"
        reason = "Foram encontrados sinais de ofensa direta ou ataque indireto."
        confidence = 0.83
    elif _contains_any(content, ambiguous_terms):
        route = "ambiguous_deep_review"
        reason = "O comentario contem sarcasmo ou critica potencialmente ambigua."
        confidence = 0.70
    elif _contains_any(content, criticism_terms):
        route = "low_risk_path"
        reason = "O comentario aparenta ser uma critica legitima sem ofensa direta."
        confidence = 0.79
    elif "?" in content or _contains_any(content, question_terms):
        route = "low_risk_path"
        reason = "O comentario aparenta ser uma duvida ou pedido de suporte."
        confidence = 0.82
    elif _contains_any(content, positive_terms):
        route = "low_risk_path"
        reason = "O comentario aparenta ser feedback positivo."
        confidence = 0.88
    else:
        route = "fallback_human_review"
        reason = "As heuristicas iniciais nao identificaram uma rota segura."
        confidence = 0.0

    return {
        "route": route,
        "route_reason": reason,
        "route_confidence": confidence,
        "steps": [
            _step(
                "intent_router",
                started_at,
                {"route": route, "reason": reason, "confidence": confidence},
            )
        ],
    }
