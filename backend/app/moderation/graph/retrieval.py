from time import perf_counter
from typing import Any

from app.moderation.graph.common import (
    _contains_any, _contains_any_whole_term, _normalize_text, _step,
)
from app.moderation.graph.state import ModerationGraphState


def guideline_retriever(state: ModerationGraphState) -> dict[str, Any]:
    started_at = perf_counter()
    route = state.get("route", "fallback_human_review")
    content = _normalize_text(state.get("comment_content", ""))
    route_codes = {
        "spam_fast_path": ("R-001",),
        "toxic_fast_path": ("R-002", "R-003"),
        "low_risk_path": ("R-006", "R-007", "R-008"),
        "ambiguous_deep_review": ("R-003", "R-006"),
        "fallback_human_review": ("R-006",),
    }
    keyword_rules = (
        (
            (
                "http://",
                "https://",
                "link",
                "promocao",
                "compre",
                "acesse",
                "no privado",
                "me chamem",
                "me chama",
                "meu perfil",
                "meu grupo",
                "direct",
                "pdf completo",
                "material complementar",
                "inbox",
                "bio",
                "mensagem",
                "por fora",
                "canal",
            ),
            ("R-001",),
        ),
        (
            (
                "burro",
                "idiota",
                "imbecil",
                "lixo",
                "ridiculo",
                "incompetente",
                "nao entende nada",
                "despreparado",
                "despreparada",
                "nao domina o assunto",
                "nao domina",
            ),
            ("R-002", "R-003"),
        ),
        (("menos capazes",), ("R-004",)),
        (("ilegal", "hack", "burlar", "golpe", "derrubar a conta", "compartilhar a senha"), ("R-005",)),
        (
            (
                "duvida",
                "como ",
                "onde ",
                "quando ",
                "poderia",
                "nao entendi",
                "nao consigo",
                "alguem resolve",
                "podem verificar",
                "ja tentei",
                "nada funciona",
                "preciso de ajuda",
                "certificado",
                "acesso",
                "video trava",
                "nao carrega",
                "nao abre",
                "sumiu",
                "checar",
                "verifica",
                "ainda nao saiu",
            ),
            ("R-007",),
        ),
        (
            ("bom", "otimo", "excelente", "gostei", "obrigado", "obrigada", "curti", "top"),
            ("R-008",),
        ),
        (
            (
                "perda de tempo",
                "faltaram exemplos",
                "ritmo da aula",
                "didatica",
                "precisa de revisao",
                "ficou confuso",
                "ficou confusa",
                "confusa",
                "nao foi tao util",
                "nao gostei",
                "esperava mais exemplos",
                "fala rapido demais",
                "mto rapido",
                "modulo confuso",
                "superficial",
                "decepcionante",
                "muito fraco",
                "bem fraco",
                "bem fraca",
                "mal planejado",
                "ficou bem ruim",
                "raso",
                "rasa",
                "faltou profundidade",
                "parte pratica",
                "corrida",
                "corrido",
                "mais clara",
                "mais detalhe",
                "curta",
                "nao curti",
            ),
            ("R-006",),
        ),
        (
            (
                "piada",
                "quase dormi",
                "genial...",
                "sarcasmo",
                "so que nao",
                "imagina a ruim",
                "parabens, conseguiram",
                "maravilha... agora",
                "mais confuso",
            ),
            ("R-003", "R-006"),
        ),
    )

    matched_codes = list(route_codes[route])
    if _contains_any_whole_term(
        content,
        ("raca", "religiao", "genero", "deficiencia", "preconceito", "discriminacao"),
    ):
        if "R-004" not in matched_codes:
            matched_codes.append("R-004")
    keyword_match = False
    for keywords, codes in keyword_rules:
        if _contains_any(content, keywords):
            keyword_match = True
            for code in codes:
                if code == "R-006" and route in {
                    "spam_fast_path",
                    "toxic_fast_path",
                }:
                    continue
                if code not in matched_codes:
                    matched_codes.append(code)

    guidelines_by_code = {
        guideline["code"]: guideline
        for guideline in state.get("available_guidelines", [])
    }
    retrieved = []
    for code in matched_codes:
        guideline = guidelines_by_code.get(code)
        if not guideline:
            continue
        description = guideline["description"].strip()
        excerpt = description[:240]
        if len(description) > 240:
            excerpt = f"{excerpt.rstrip()}..."
        retrieved.append({**guideline, "excerpt": excerpt})

    fallback_used = False
    if not retrieved and "R-006" in guidelines_by_code:
        fallback_used = True
        guideline = guidelines_by_code["R-006"]
        retrieved = [
            {
                **guideline,
                "excerpt": guideline["description"][:240],
            }
        ]

    actual_codes = [guideline["code"] for guideline in retrieved]
    return {
        "retrieved_guidelines": retrieved,
        "steps": [
            _step(
                "guideline_retriever",
                started_at,
                {
                    "matched_codes": actual_codes,
                    "match_strategy": (
                        "route_and_keywords" if keyword_match else "route"
                    ),
                    "fallback_used": fallback_used,
                },
            )
        ],
    }
