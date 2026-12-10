# SPDX-License-Identifier: MIT
import re

from navyk.core.lint_shape import NEGATIVE_CLAIM, SESSION_ID, SESSION_REFERENCE, ShapeRules
from navyk.core.skill_score import (
    CONCRETENESS,
    EFFECT,
    FINDABILITY,
    FORM,
    GENERALITY,
    REDUNDANCY,
    STABILITY,
    USAGE,
    ScoreInput,
    ScoreRules,
    SkillScore,
    score_skill,
)

WEIGHTS = {
    FORM: 15,
    GENERALITY: 15,
    CONCRETENESS: 15,
    FINDABILITY: 10,
    USAGE: 15,
    STABILITY: 10,
    REDUNDANCY: 10,
    EFFECT: 10,
}
SHAPE = ShapeRules(
    1,
    {
        SESSION_REFERENCE: (re.compile(r"\btoday\b", re.IGNORECASE),),
        SESSION_ID: (),
        NEGATIVE_CLAIM: (re.compile(r"\bdoes not work\b", re.IGNORECASE),),
    },
    {SESSION_REFERENCE: "ref {count}", SESSION_ID: "id {count}", NEGATIVE_CLAIM: "neg {count}"},
)
RULES = ScoreRules(WEIGHTS, SHAPE, (re.compile(r"\bwhen\b", re.IGNORECASE),), 0.5, 3, 40, 300)
GOOD_DESCRIPTION = "Deploys the service to staging. Use when releasing a new build."
GOOD = (
    f"---\nname: deploy\ndescription: {GOOD_DESCRIPTION}\n---\n"
    "# Deploy\n1. Run `uv run poe build`.\n2. Copy dist/app.tar to the server.\n"
)


def _part(score: SkillScore, name: str) -> tuple[int | None, str, str]:
    part = next(p for p in score.parts if p.name == name)
    return part.value, part.reason, part.detail


def _score(text: str = GOOD, **kw: object) -> SkillScore:
    return score_skill(ScoreInput(name="deploy", text=text, **kw), RULES)  # type: ignore[arg-type]  # keyword table of tests


def test_form_is_lint_errors_then_warnings_then_clean() -> None:
    assert _part(_score(), FORM) == (100, "score.reason_form_clean", "")
    warn = _score(findings=[("warn", "missing-trigger"), ("warn", "oversized-body")])
    assert _part(warn, FORM) == (
        60,
        "score.reason_form_warnings",
        "missing-trigger, oversized-body",
    )
    error = _score(findings=[("error", "name-format"), ("warn", "x")])
    assert _part(error, FORM) == (0, "score.reason_form_errors", "name-format")


def test_form_does_not_count_what_generality_already_judges() -> None:
    covered = _score(findings=[("warn", "session-reference"), ("warn", "dated-content")])
    assert _part(covered, FORM)[0] == 100


def test_generality_drops_for_session_log_shape_and_dates() -> None:
    log = GOOD + "Today the build does not work, so since 2026-12-01 we copy by hand.\n"
    value, reason, detail = _part(_score(log), GENERALITY)
    assert reason == "score.reason_generality_log"
    assert value is not None
    assert value < 50
    assert "session-reference" in detail
    assert "negative-claim" in detail
    assert _part(_score(), GENERALITY) == (100, "score.reason_generality_clean", "")


def test_generality_ignores_what_sits_inside_code_blocks() -> None:
    coded = GOOD + "```\necho today\n```\n"
    assert _part(_score(coded), GENERALITY)[0] == 100


def test_concreteness_needs_commands_paths_and_ordered_steps() -> None:
    assert _part(_score(), CONCRETENESS) == (100, "score.reason_concreteness_full", "")
    vague = "---\nname: x\ndescription: d\n---\nBe careful and think before you act.\n"
    assert _part(_score(vague), CONCRETENESS) == (
        0,
        "score.reason_concreteness_none",
        "commands, paths, steps",
    )
    some = "---\nname: x\ndescription: d\n---\nRun `make test` in src/app.py.\n"
    value, reason, detail = _part(_score(some), CONCRETENESS)
    assert (value, reason, detail) == (67, "score.reason_concreteness_some", "steps")


def test_findability_checks_trigger_and_length() -> None:
    assert _part(_score(), FINDABILITY) == (100, "score.reason_findability_good", "")
    none = "---\nname: x\n---\nbody\n"
    assert _part(_score(none), FINDABILITY) == (0, "score.reason_findability_none", "")
    quiet = f"---\nname: x\ndescription: {'Deploys the service to staging.' * 2}\n---\nbody\n"
    assert _part(_score(quiet), FINDABILITY) == (40, "score.reason_findability_no_trigger", "")
    short = "---\nname: x\ndescription: Use when deploying\n---\nbody\n"
    assert _part(_score(short), FINDABILITY) == (60, "score.reason_findability_short", "18")
    long = f"---\nname: x\ndescription: Use when {'x' * 300}\n---\nbody\n"
    assert _part(_score(long), FINDABILITY)[1] == "score.reason_findability_long"
    heading = (
        "---\nname: x\ndescription: Deploys the service to staging environments.\n---\n"
        "## When to use\nx\n"
    )
    assert _part(_score(heading), FINDABILITY)[0] == 100


def test_usage_follows_recent_uses_and_reuse_after_a_patch() -> None:
    assert _part(_score(), USAGE) == (0, "score.reason_usage_none", "")
    assert _part(_score(recent_uses=1), USAGE) == (33, "score.reason_usage_used", "1")
    assert _part(_score(recent_uses=9), USAGE)[0] == 100
    stale = _score(recent_uses=9, patches=2, reused_after_patch=False)
    assert _part(stale, USAGE) == (50, "score.reason_usage_not_reused", "9")


def test_stability_compares_patches_with_uses() -> None:
    assert _part(_score(), STABILITY) == (100, "score.reason_stability_unpatched", "")
    churn = _part(_score(patches=3, uses=0), STABILITY)
    assert churn == (25, "score.reason_stability_churn", "3 patches, 0 uses")
    settled = _part(_score(patches=1, uses=9), STABILITY)
    assert settled[1] == "score.reason_stability_settled"
    assert settled[0] == 91


def test_redundancy_is_token_overlap_with_other_skills() -> None:
    assert _part(_score(), REDUNDANCY) == (100, "score.reason_redundancy_unique", "")
    twin = _score(others={"release": GOOD, "other": "---\nname: o\ndescription: zzz\n---\nqqq\n"})
    value, reason, detail = _part(twin, REDUNDANCY)
    assert (value, reason, detail) == (0, "score.reason_redundancy_overlap", "release")
    different = _score(
        others={"cook": "---\nname: c\ndescription: soup\n---\nBoil water slowly.\n"}
    )
    assert _part(different, REDUNDANCY)[0] == 100


def test_effect_is_unknown_without_a_result_and_never_counts_as_good() -> None:
    assert _part(_score(), EFFECT) == (None, "score.reason_effect_unknown", "")
    assert _part(_score(eval_verdict="inconclusive"), EFFECT)[0] is None
    assert _part(_score(eval_verdict="keep"), EFFECT) == (100, "score.reason_effect_good", "")
    assert _part(_score(eval_verdict="no-gain"), EFFECT)[1] == "score.reason_effect_poor"
    assert _part(_score(eval_verdict="negative"), EFFECT)[0] == 0
    votes = _score(helpful_votes=1, harmful_votes=3)
    assert _part(votes, EFFECT) == (25, "score.reason_effect_poor", "3")
    mixed = _score(eval_verdict="keep", helpful_votes=0, harmful_votes=1)
    assert _part(mixed, EFFECT)[0] == 50


def test_the_total_is_the_weighted_mean_of_known_parts_only() -> None:
    plain = _score()
    known = [p for p in plain.parts if p.value is not None]
    assert len(known) == 7  # effect is unknown
    expected = sum(WEIGHTS[p.name] * (p.value or 0) for p in known) / sum(
        WEIGHTS[p.name] for p in known
    )
    assert plain.total == round(expected)
    better = _score(eval_verdict="keep")
    assert better.total >= plain.total  # a known good effect can only help here


def test_weights_can_drop_a_part_and_all_zero_weights_give_zero() -> None:
    no_usage = ScoreRules({**WEIGHTS, USAGE: 0}, SHAPE, RULES.triggers)
    with_zero = score_skill(ScoreInput("deploy", GOOD), no_usage)
    assert with_zero.total > _score().total  # the unused skill is no longer pulled down
    none = score_skill(ScoreInput("deploy", GOOD), ScoreRules({}))
    assert none.total == 0


def test_the_checks_work_without_shape_rules_and_with_extreme_thresholds() -> None:
    bare = ScoreRules(WEIGHTS, redundancy_threshold=5.0)
    result = score_skill(ScoreInput("deploy", GOOD + "Today.\n", others={"x": GOOD}), bare)
    assert _part(result, GENERALITY)[0] == 100
    assert _part(result, REDUNDANCY)[0] is not None
