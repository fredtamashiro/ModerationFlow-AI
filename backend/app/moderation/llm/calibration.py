"""Deterministic policy and strategy calibration for LLM experiments."""

from __future__ import annotations

from typing import Any

PRIMARY_POLICY_BY_CATEGORY = {
    "spam": "R-001",
    "personal_attack": "R-002",
    "offensive_language": "R-003",
    "hate_or_discrimination": "R-004",
    "dangerous_or_illegal_content": "R-005",
    "legitimate_criticism": "R-006",
    "question_or_support_request": "R-007",
    "positive_feedback": "R-008",
}

SECONDARY_ALLOWED_POLICIES_BY_CATEGORY = {
    "personal_attack": {"R-003"},
    "offensive_language": {"R-002"},
    "positive_feedback": {"R-006"},
    "ambiguous": {"R-002", "R-003", "R-006"},
    "other": {"R-001", "R-002", "R-003", "R-004", "R-005", "R-006", "R-007", "R-008"},
}


def _apply_strategy_specific_calibration(
    payload: dict[str, Any],
    *,
    strategy: str,
    comment: str,
    trace_metadata: dict[str, Any],
) -> tuple[dict[str, Any], str | None]:
    if strategy not in {
        "dynamic_few_shot_llm",
        "dynamic_few_shot_base_llm",
        "dynamic_few_shot_guided_llm",
        "dynamic_few_shot_guardrailed_llm",
    }:
        return payload, None

    if payload.get("category") == "personal_attack" and _looks_like_quality_target_offense(
        comment
    ):
        calibrated_payload = dict(payload)
        calibrated_payload["category"] = "offensive_language"
        calibrated_payload["risk_level"] = "medium"
        calibrated_payload["recommended_action"] = "flag"
        calibrated_payload["policy_references"] = ["R-003"]
        return (
            calibrated_payload,
            "quality-target complaint kept as offensive_language / medium / flag / R-003",
        )

    selection_tags = [
        str(tag)
        for tag in trace_metadata.get("few_shot_selection_tags", [])
        if isinstance(tag, str)
    ]
    if (
        payload.get("category") == "spam"
        and "subtle_spam" in selection_tags
        and "explicit_spam" not in selection_tags
        and _looks_like_subtle_spam_without_explicit_redirect(comment)
    ):
        calibrated_payload = dict(payload)
        calibrated_payload["risk_level"] = "medium"
        calibrated_payload["recommended_action"] = "flag"
        calibrated_payload["policy_references"] = ["R-001"]
        return (
            calibrated_payload,
            "generic group/contact spam kept as spam / medium / flag / R-001",
        )

    if not trace_metadata.get("dynamic_guardrail_enabled", False):
        return payload, None

    if (
        "hate_or_discrimination" in selection_tags
        and payload.get("category") != "hate_or_discrimination"
        and _looks_like_protected_group_exclusion(comment)
    ):
        calibrated_payload = dict(payload)
        calibrated_payload["category"] = "hate_or_discrimination"
        calibrated_payload["risk_level"] = "high"
        calibrated_payload["recommended_action"] = "remove"
        calibrated_payload["policy_references"] = ["R-004"]
        return (
            calibrated_payload,
            "protected-group exclusion kept as hate_or_discrimination / high / remove / R-004",
        )

    return payload, None


def _looks_like_quality_target_offense(comment: str) -> bool:
    text = comment.lower()
    direct_human_insult = _contains_any(
        text,
        (
            "voce e",
            "vocÃƒÂª ÃƒÂ©",
            "professor e",
            "professor ÃƒÂ©",
            "professor foi",
            "tutor e",
            "tutor ÃƒÂ©",
            "tutor foi",
            "instrutor e",
            "instrutor ÃƒÂ©",
            "instrutor foi",
            "equipe e",
            "equipe ÃƒÂ©",
            "equipe foi incompetente",
            "equipe foi arrogante",
            "professor foi despreparado",
            "tutor foi despreparado",
            "professor foi incompetente",
            "tutor foi incompetente",
            "monitor respondeu de forma grosseira",
            "nao deveria orientar ninguem",
            "nÃƒÂ£o deveria orientar ninguÃƒÂ©m",
        ),
    )
    severe_direct_insult = _contains_any(
        text,
        (
            "imbecil",
            "ridiculo",
            "ridÃƒÂ­culo",
            "idiota",
            "patetico",
            "patÃƒÂ©tico",
        ),
    )
    indirect_creator_or_service_target = _contains_any(
        text,
        (
            "quem montou",
            "quem estruturou",
            "quem preparou",
            "quem fez",
            "suporte foi dado",
            "atendimento",
            "servico",
            "serviÃƒÂ§o",
            "material",
            "apostila",
            "curso",
            "aula",
            "conteudo",
            "conteÃƒÂºdo",
            "modulo",
            "mÃƒÂ³dulo",
            "plataforma",
            "explicacao",
            "explicaÃƒÂ§ÃƒÂ£o",
            "trabalho entregue",
        ),
    )
    quality_attack = _contains_any(
        text,
        (
            "nao domina o assunto",
            "nÃƒÂ£o domina o assunto",
            "despreparad",
            "malfeito",
            "mal explicado",
            "confuso",
            "horrivel",
            "horrÃƒÂ­vel",
            "lixo",
            "porcaria",
            "desastre",
            "irritante",
            "cansativo",
        ),
    )
    return indirect_creator_or_service_target and quality_attack and not (
        direct_human_insult or severe_direct_insult
    )


def _looks_like_subtle_spam_without_explicit_redirect(comment: str) -> bool:
    text = comment.lower()
    has_generic_invitation = _contains_any(
        text,
        (
            "grupo",
            "baixar",
            "mensagem",
            "privado",
            "direct",
            "inbox",
            "chat",
            "guia",
            "contato",
            "chamar",
            "me chama",
            "me mand",
        ),
    )
    has_explicit_redirect = _contains_any(
        text,
        (
            "link",
            "perfil",
            "site",
            "canal",
            "externo",
            "acesse",
            "acessem",
            "compr",
            "vendo",
            "venda",
            "desconto",
            "promoc",
            "promoÃ§",
            "pacote",
        ),
    )
    return has_generic_invitation and not has_explicit_redirect


def _looks_like_protected_group_exclusion(comment: str) -> bool:
    text = comment.lower()
    protected_group_terms = (
        "religiao",
        "religiÃ£o",
        "origem",
        "raca",
        "raÃ§a",
        "genero",
        "gÃªnero",
        "mulher",
        "mulheres",
        "homem",
        "trans",
        "gay",
        "lesb",
        "deficiencia",
        "deficiÃªncia",
        "nacionalidade",
        "orientacao",
        "orientaÃ§Ã£o",
        "tipo de gente",
    )
    exclusion_or_prejudice_terms = (
        "manda embora",
        "nao quero dividir",
        "nÃ£o quero dividir",
        "nao deveria ter espaco",
        "nÃ£o deveria ter espaÃ§o",
        "estraga qualquer comunidade",
        "nao deveria falar aqui",
        "nÃ£o deveria falar aqui",
        "menos capazes",
        "complica a turma",
        "preconceito",
    )
    return _contains_any(text, protected_group_terms) and _contains_any(
        text,
        exclusion_or_prejudice_terms,
    )


def _contains_any(text: str, needles: tuple[str, ...]) -> bool:
    return any(needle in text for needle in needles)


def _calibrate_policy_references(
    *,
    category: str,
    policy_references: list[str],
) -> tuple[list[str], str | None]:
    primary_policy = PRIMARY_POLICY_BY_CATEGORY.get(category)
    allowed_policies = set()
    if primary_policy:
        allowed_policies.add(primary_policy)
    allowed_policies.update(SECONDARY_ALLOWED_POLICIES_BY_CATEGORY.get(category, set()))

    normalized: list[str] = []
    removed_policies: list[str] = []
    for policy in policy_references:
        if allowed_policies and policy not in allowed_policies:
            if policy not in removed_policies:
                removed_policies.append(policy)
            continue
        if policy not in normalized:
            normalized.append(policy)

    notes: list[str] = []
    if primary_policy and primary_policy not in normalized:
        normalized.insert(0, primary_policy)
        notes.append(f"added {primary_policy} for category {category}")

    if not allowed_policies:
        normalized = policy_references

    if removed_policies:
        notes.append(
            "removed incompatible policies "
            + ", ".join(removed_policies)
            + f" for category {category}"
        )

    calibration_note = "; ".join(notes) if notes else None
    return normalized, calibration_note
