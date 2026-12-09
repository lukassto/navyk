# SPDX-License-Identifier: MIT
"""`navyk skills --score` as plain lines or JSON: the parts with a reason each, then the number."""

import json

from navyk.core.messages import Catalog
from navyk.core.skill_score import (
    CONCRETENESS,
    EFFECT,
    FINDABILITY,
    FORM,
    GENERALITY,
    REDUNDANCY,
    STABILITY,
    USAGE,
    Part,
    SkillScore,
)

_LABELS = {
    FORM: "score.part_form",
    GENERALITY: "score.part_generality",
    CONCRETENESS: "score.part_concreteness",
    FINDABILITY: "score.part_findability",
    USAGE: "score.part_usage",
    STABILITY: "score.part_stability",
    REDUNDANCY: "score.part_redundancy",
    EFFECT: "score.part_effect",
}
_REASON_MARK = "reason_"


def reason_text(catalog: Catalog, part: Part) -> str:
    return catalog.msg(part.reason, detail=part.detail)


def score_text(catalog: Catalog, scores: list[SkillScore]) -> str:
    """Weakest skill first, so a reader looks at the likeliest problems before the good ones."""
    lines = [catalog.msg("score.notice")]
    if not scores:
        return "\n".join([*lines, catalog.msg("score.none")]) + "\n"
    for score in scores:
        lines.append(catalog.msg("score.skill", name=score.name, total=score.total))
        for part in score.parts:
            shown = catalog.msg("score.unknown") if part.value is None else str(part.value)
            lines.append(
                catalog.msg(
                    "score.part",
                    label=catalog.msg(_LABELS[part.name]),
                    value=shown,
                    reason=reason_text(catalog, part),
                )
            )
    return "\n".join(lines) + "\n"


def score_json(catalog: Catalog, scores: list[SkillScore], project: str) -> str:
    """Stable keys. A part without a basis has `value` null and the reason `effect_unknown`."""
    document = {
        "project": project,
        "notice": catalog.msg("score.notice"),
        "skills": [
            {
                "name": score.name,
                "score": score.total,
                "parts": [
                    {
                        "part": part.name,
                        "value": part.value,
                        "reason": part.reason.split(_REASON_MARK, 1)[1],
                        "detail": part.detail,
                        "text": reason_text(catalog, part),
                    }
                    for part in score.parts
                ],
            }
            for score in scores
        ],
    }
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"
