"""Prompt guidance derived from dynamic example-selection tags."""

from __future__ import annotations


def build_dynamic_selection_guidance(
    *,
    comment: str,
    matched_tags: list[str],
) -> list[str]:
    guidance: list[str] = []
    normalized_comment = comment.lower()

    if "explicit_spam" in matched_tags:
        guidance.append(
            "If the message has direct external redirect, explicit external group recruiting, clear sale, explicit profile/link redirect, or forceful promotional push, prefer spam / high / remove / R-001."
        )
        guidance.append(
            "If there is only private invitation, generic group mention, generic download invitation, profile mention without strong redirect, or mild commercial tone, prefer spam / medium / flag / R-001."
        )

    if "hate_or_discrimination" in matched_tags:
        guidance.append(
            "If a protected group is the real target and there is exclusion, inferiorization, or negative generalization, keep hate_or_discrimination / high / remove / R-004 and do not soften it to personal_attack."
        )

    if (
        "offensive_language_quality_target" in matched_tags
        or (
            "offensive_language" in matched_tags
            and "personal_attack" in matched_tags
            and not _contains_any(
                normalized_comment,
                ("voce", "vocÃª", "professor", "tutor", "instrutor", "monitor"),
            )
        )
    ):
        guidance.append(
            "If the complaint is mainly about the poor quality of the class, course, content, material, platform, service, or work delivered, prefer offensive_language / R-003 even if unnamed creators or preparers are mentioned indirectly."
        )

    return guidance


def _contains_any(text: str, needles: tuple[str, ...]) -> bool:
    return any(needle in text for needle in needles)
