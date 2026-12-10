# SPDX-License-Identifier: MIT
"""A heuristic quality assessment of one agent-made skill, as parts plus one ordering number.

Pure rules, no I/O. Every part is 0 to 100 and carries a reason as a message catalog key, so the
output can say why. The score is a proxy that can be wrong. It orders skills for a look and is one
input to probation, never a sole reason to archive an old proven skill. A part with no basis is
unknown (`None`) and left out of the mean, it never counts as good.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from navyk.core.frontmatter import parse
from navyk.core.lint_shape import (
    NEGATIVE_CLAIM,
    SESSION_ID,
    SESSION_REFERENCE,
    ShapeRules,
    shape_findings,
)

FORM = "form"
GENERALITY = "generality"
CONCRETENESS = "concreteness"
FINDABILITY = "findability"
USAGE = "usage"
STABILITY = "stability"
REDUNDANCY = "redundancy"
EFFECT = "effect"

_FULL = 100
_HALF = 50
# Lint warnings that the generality part already judges, so form does not count them twice.
_COVERED = frozenset(
    {SESSION_REFERENCE, SESSION_ID, NEGATIVE_CLAIM, "dated-content", "incident-log-shape"}
)
_WARNING_COST = 20
_SHAPE_COST = 35
_DATE_COST = 15
_STEPS_MIN = 2
_CODE = re.compile(r"```.*?```", re.DOTALL)
_DATE = re.compile(r"\b20\d\d-\d\d-\d\d\b")
_INLINE = re.compile(r"`[^`\n]{2,}`")
_STEP = re.compile(r"^\s*\d+[.)]\s+\S", re.MULTILINE)
_HEADING = re.compile(r"^#+\s*when to use", re.IGNORECASE | re.MULTILINE)
# A path with a leading `/`, `~/` or `./`, a `dir/file.ext` path, or a bare file with a known type.
_PATH = re.compile(
    r"(?<![\w)\].])(?:(?:~|\.{1,2})?/[\w.-]+(?:/[\w.-]+)*|[\w-]+(?:/[\w-]+)*/[\w-]+\.\w{1,5}\b"
    r"|\b[\w-]+\.(?:py|md|toml|json|sh|ts|js|yaml|yml|txt)\b)"
)
_WORD = re.compile(r"[^\W\d_]{3,}")


@dataclass(frozen=True)
class ScoreRules:
    weights: Mapping[str, int]
    shape: ShapeRules = field(default_factory=ShapeRules)
    triggers: Sequence[re.Pattern[str]] = ()
    redundancy_threshold: float = 0.5
    usage_full_uses: int = 3
    description_min: int = 40
    description_soft: int = 300


@dataclass(frozen=True)
class ScoreInput:
    name: str
    text: str  # the whole SKILL.md
    findings: Sequence[tuple[str, str]] = ()  # (level, rule) of the lint of the skill
    recent_uses: int = 0
    patches: int = 0
    uses: int = 0
    reused_after_patch: bool | None = None
    eval_verdict: str = ""  # "keep", "no-gain", "negative" or anything else for no usable result
    helpful_votes: int = 0
    harmful_votes: int = 0
    others: Mapping[str, str] = field(default_factory=dict)  # name to text of the other skills


@dataclass(frozen=True)
class Part:
    name: str
    value: int | None  # None is unknown
    reason: str  # message catalog key
    detail: str = ""


@dataclass(frozen=True)
class SkillScore:
    name: str
    parts: tuple[Part, ...]
    total: int


def _clamp(value: float) -> int:
    return max(0, min(_FULL, round(value)))


def _form(item: ScoreInput) -> Part:
    errors = sorted({rule for level, rule in item.findings if level == "error"})
    if errors:
        return Part(FORM, 0, "score.reason_form_errors", ", ".join(errors))
    warns = sorted({rule for level, rule in item.findings if level == "warn"} - _COVERED)
    if warns:
        return Part(
            FORM,
            _clamp(_FULL - _WARNING_COST * len(warns)),
            "score.reason_form_warnings",
            ", ".join(warns),
        )
    return Part(FORM, _FULL, "score.reason_form_clean")


def _generality(item: ScoreInput, rules: ScoreRules) -> Part:
    prose = _CODE.sub("", parse(item.text)[1])
    shaped = [rule for rule, _ in shape_findings(prose, rules.shape)]
    dates = len(_DATE.findall(prose))
    if not shaped and not dates:
        return Part(GENERALITY, _FULL, "score.reason_generality_clean")
    value = _FULL - _SHAPE_COST * len(shaped) - _DATE_COST * dates
    found = [*shaped, *([f"{dates} dates"] if dates else [])]
    return Part(GENERALITY, _clamp(value), "score.reason_generality_log", ", ".join(found))


def _concreteness(item: ScoreInput) -> Part:
    body = parse(item.text)[1]
    present = {
        "commands": bool(_INLINE.search(body) or "```" in body),
        "paths": bool(_PATH.search(body)),
        "steps": len(_STEP.findall(body)) >= _STEPS_MIN,
    }
    missing = [name for name, there in present.items() if not there]
    value = _clamp(_FULL * (len(present) - len(missing)) / len(present))
    if not missing:
        return Part(CONCRETENESS, _FULL, "score.reason_concreteness_full")
    reason = (
        "score.reason_concreteness_none"
        if len(missing) == len(present)
        else "score.reason_concreteness_some"
    )
    return Part(CONCRETENESS, value, reason, ", ".join(missing))


def _findability(item: ScoreInput, rules: ScoreRules) -> Part:
    meta, body = parse(item.text)
    description = meta.get("description", "")
    if not description:
        return Part(FINDABILITY, 0, "score.reason_findability_none")
    said = f"{description} {meta.get('when_to_use', '')}"
    trigger = any(p.search(said) for p in rules.triggers) or bool(_HEADING.search(body))
    size = len(description)
    sized = rules.description_min <= size <= rules.description_soft
    value = (_FULL - 40 if trigger else 0) + (40 if sized else 0)
    if not trigger:
        return Part(FINDABILITY, value, "score.reason_findability_no_trigger")
    if size < rules.description_min:
        return Part(FINDABILITY, value, "score.reason_findability_short", str(size))
    if size > rules.description_soft:
        return Part(FINDABILITY, value, "score.reason_findability_long", str(size))
    return Part(FINDABILITY, value, "score.reason_findability_good")


def _usage(item: ScoreInput, rules: ScoreRules) -> Part:
    if item.recent_uses <= 0:
        return Part(USAGE, 0, "score.reason_usage_none")
    value = _clamp(_FULL * item.recent_uses / max(rules.usage_full_uses, 1))
    if item.patches and item.reused_after_patch is False:
        return Part(
            USAGE, min(value, _HALF), "score.reason_usage_not_reused", str(item.recent_uses)
        )
    return Part(USAGE, value, "score.reason_usage_used", str(item.recent_uses))


def _stability(item: ScoreInput) -> Part:
    if not item.patches:
        return Part(STABILITY, _FULL, "score.reason_stability_unpatched")
    value = _clamp(_FULL - _FULL * item.patches / (item.uses + item.patches + 1))
    detail = f"{item.patches} patches, {item.uses} uses"
    reason = (
        "score.reason_stability_churn"
        if item.patches > item.uses
        else "score.reason_stability_settled"
    )
    return Part(STABILITY, value, reason, detail)


def tokens(text: str) -> frozenset[str]:
    """The words of a skill's description and body, lower case, three letters or longer."""
    meta, body = parse(text)
    return frozenset(
        w.lower() for w in _WORD.findall(f"{meta.get('description', '')} {_CODE.sub('', body)}")
    )


def jaccard(first: frozenset[str], second: frozenset[str]) -> float:
    union = first | second
    return len(first & second) / len(union) if union else 0.0


def _redundancy(item: ScoreInput, rules: ScoreRules) -> Part:
    mine = tokens(item.text)
    best, twin = 0.0, ""
    for name in sorted(item.others):
        similarity = jaccard(mine, tokens(item.others[name]))
        if similarity > best:
            best, twin = similarity, name
    limit = min(max(rules.redundancy_threshold, 0.01), 0.99)
    if best >= limit:
        value = _HALF * (1 - best) / (1 - limit)
        return Part(REDUNDANCY, _clamp(value), "score.reason_redundancy_overlap", twin)
    return Part(REDUNDANCY, _clamp(_FULL - _HALF * best / limit), "score.reason_redundancy_unique")


def _effect(item: ScoreInput) -> Part:
    shares: list[float] = []
    if item.eval_verdict == "keep":
        shares.append(_FULL)
    elif item.eval_verdict == "no-gain":
        shares.append(_FULL / 4)
    elif item.eval_verdict == "negative":
        shares.append(0)
    votes = item.helpful_votes + item.harmful_votes
    if votes:
        shares.append(_FULL * item.helpful_votes / votes)
    if not shares:
        return Part(EFFECT, None, "score.reason_effect_unknown")
    value = _clamp(sum(shares) / len(shares))
    if value >= _HALF:
        return Part(EFFECT, value, "score.reason_effect_good")
    return Part(EFFECT, value, "score.reason_effect_poor", str(item.harmful_votes))


def score_skill(item: ScoreInput, rules: ScoreRules) -> SkillScore:
    parts = (
        _form(item),
        _generality(item, rules),
        _concreteness(item),
        _findability(item, rules),
        _usage(item, rules),
        _stability(item),
        _redundancy(item, rules),
        _effect(item),
    )
    known = [(rules.weights.get(p.name, 0), p.value) for p in parts if p.value is not None]
    weight = sum(w for w, _ in known)
    total = _clamp(sum(w * v for w, v in known) / weight) if weight else 0
    return SkillScore(item.name, parts, total)
