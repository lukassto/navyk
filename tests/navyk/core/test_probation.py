# SPDX-License-Identifier: MIT
from datetime import date

from navyk.core.friction import FrictionRules, friction_of, phrase_pattern
from navyk.core.models import CLEAN, TAINTED, SkillInfo
from navyk.core.probation import (
    ARCHIVE,
    KEEP,
    NONE,
    PROBATION,
    PROVE,
    PROVEN,
    REGULAR,
    ProbationRules,
    Signals,
    decide,
    reasons_text,
    standing,
)
from navyk.core.transcript import entries
from tests.fakes.transcripts import Transcript
from tests.fakes.world import catalog

TODAY = date(2026, 12, 8)
RULES = ProbationRules()


def _skill(
    created: str = "2026-12-05", uses: int = 0, taint: str = CLEAN, **kw: object
) -> SkillInfo:
    base: dict[str, object] = {
        "name": "deploy",
        "path": "/p/deploy/SKILL.md",
        "origin": "navyk",
        "provenance": taint,
        "created": created,
        "uses": uses,
    }
    return SkillInfo(**{**base, **kw})  # type: ignore[arg-type]  # keyword table of tests


def test_probation_lasts_until_the_days_and_the_uses_are_both_reached() -> None:
    new = standing(_skill(), RULES, TODAY, proven=False)
    assert (new.state, new.until, new.uses_left) == (PROBATION, "2026-12-12", 3)
    days_only = standing(_skill(created="2026-11-01", uses=1), RULES, TODAY, proven=False)
    assert (days_only.state, days_only.uses_left) == (PROBATION, 2)
    uses_only = standing(_skill(uses=5), RULES, TODAY, proven=False)
    assert uses_only.state == PROBATION
    assert uses_only.uses_left == 0
    over = standing(_skill(created="2026-11-01", uses=3), RULES, TODAY, proven=False)
    assert over.state == REGULAR


def test_a_tainted_skill_is_watched_longer() -> None:
    tainted = standing(
        _skill(created="2026-11-01", uses=3, taint=TAINTED), RULES, TODAY, proven=False
    )
    assert tainted.state == PROBATION  # 21 days and 6 uses
    assert tainted.until == "2026-11-22"
    assert tainted.uses_left == 3


def test_a_damaged_creation_date_counts_from_today() -> None:
    assert standing(_skill(created="soon"), RULES, TODAY, proven=False).until == "2026-12-15"
    assert standing(_skill(created=""), RULES, TODAY, proven=False).state == PROBATION


def test_hand_written_pinned_and_locked_skills_are_never_judged() -> None:
    for kw in ({"origin": ""}, {"pinned": True}, {"locked": True}, {"flat": True}):
        skill = _skill(**kw)
        now = standing(skill, RULES, TODAY, proven=False)
        assert now.state == NONE
        assert decide(skill, RULES, now, Signals(scan=("scan-injection",))).action == KEEP


def test_an_error_level_scan_archives_at_once_whatever_the_state() -> None:
    skill = _skill()
    for proven in (False, True):
        now = standing(skill, RULES, TODAY, proven=proven)
        verdict = decide(skill, RULES, now, Signals(scan=("scan-hidden",)))
        assert (verdict.action, verdict.reasons) == (ARCHIVE, ("scan-hidden",))


def test_during_probation_two_signals_archive_and_one_does_not() -> None:
    skill = _skill()
    now = standing(skill, RULES, TODAY, proven=False)
    one = decide(skill, RULES, now, Signals(vote_sessions=2))
    assert (one.action, one.reasons) == (KEEP, ("votes",))
    two = decide(skill, RULES, now, Signals(vote_sessions=2, eval_negative=True))
    assert (two.action, two.reasons) == (ARCHIVE, ("votes", "eval"))


def test_weak_signals_need_several_distinct_sessions() -> None:
    skill = _skill()
    now = standing(skill, RULES, TODAY, proven=False)
    few = Signals(correction_sessions=2, error_sessions=2)
    assert decide(skill, RULES, now, few).reasons == ()
    enough = Signals(correction_sessions=3, error_sessions=3)
    assert decide(skill, RULES, now, enough).action == ARCHIVE


def test_a_tainted_skill_needs_one_signal_and_one_session_fewer() -> None:
    skill = _skill(taint=TAINTED)
    now = standing(skill, RULES, TODAY, proven=False)
    verdict = decide(skill, RULES, now, Signals(vote_sessions=1))
    assert (verdict.action, verdict.reasons) == (ARCHIVE, ("votes",))
    assert decide(skill, RULES, now, Signals(correction_sessions=2)).action == ARCHIVE
    assert decide(skill, RULES, now, Signals(correction_sessions=1)).action == KEEP


def test_after_probation_the_thresholds_are_the_settled_ones() -> None:
    skill = _skill(created="2026-11-01", uses=3)
    now = standing(skill, RULES, TODAY, proven=False)
    assert now.state == REGULAR
    two = Signals(vote_sessions=3, eval_negative=True)
    assert decide(skill, RULES, now, two).action == KEEP  # three signals are needed now
    three = Signals(vote_sessions=3, eval_negative=True, correction_sessions=5)
    assert decide(skill, RULES, now, three).action == ARCHIVE


def test_a_clean_skill_is_proven_after_probation_and_a_proven_one_ignores_weak_signals() -> None:
    skill = _skill(created="2026-11-01", uses=3)
    now = standing(skill, RULES, TODAY, proven=False)
    assert decide(skill, RULES, now, Signals()).action == PROVE
    assert decide(skill, RULES, now, Signals(eval_negative=True)).action == KEEP  # not clean
    proven = standing(skill, RULES, TODAY, proven=True)
    assert proven.state == PROVEN
    loud = Signals(vote_sessions=9, eval_negative=True, correction_sessions=9, error_sessions=9)
    assert decide(skill, RULES, proven, loud).action == KEEP


def test_a_skill_still_on_probation_is_not_proven() -> None:
    skill = _skill()
    assert (
        decide(skill, RULES, standing(skill, RULES, TODAY, proven=False), Signals()).action == KEEP
    )


def test_probation_can_be_switched_off() -> None:
    off = ProbationRules(enabled=False)
    skill = _skill()
    now = standing(skill, off, TODAY, proven=False)
    assert decide(skill, off, now, Signals(scan=("scan-hidden",))).action == KEEP


def test_reasons_read_as_catalog_text_and_unknown_codes_are_left_out() -> None:
    text = reasons_text(catalog(), ("scan-hidden", "votes", "other"))
    assert text == "hidden characters, harmful votes from several sessions"


# friction

FR = FrictionRules(phrase_pattern(["that's wrong", "das stimmt nicht"]), 40, 3, 2)


def _friction(t: Transcript) -> dict[str, tuple[int, bool, bool]]:
    found = friction_of(entries(t.lines()), {"deploy"}, FR)
    return {k: (v.uses, v.corrected, v.errors) for k, v in found.items()}


def _used() -> Transcript:
    return Transcript().user("deploy it").tool("Skill", {"skill": "deploy"})


def test_a_correction_right_after_the_use_counts() -> None:
    t = _used().assistant("done").user("No, that's wrong, use staging")
    assert _friction(t) == {"deploy": (1, True, False)}
    german = _used().assistant("fertig").user("Das stimmt nicht")
    assert _friction(german)["deploy"][1] is True


def test_only_the_next_owner_turn_counts_and_only_its_start() -> None:
    later = _used().assistant("ok").user("thanks").user("that's wrong")
    assert _friction(later)["deploy"][1] is False
    far = _used().user("please continue with the next step of the plan, that's wrong")
    assert _friction(far)["deploy"][1] is False  # past the 40 characters that are checked
    word = _used().user("that's wrongdoing")
    assert _friction(word)["deploy"][1] is False  # whole phrases only


def test_injected_turns_are_not_the_owner() -> None:
    t = _used().meta_user("that's wrong").user("fine")
    assert _friction(t)["deploy"][1] is False
    command = _used().user("<command-name>/x</command-name>").user("that's wrong")
    assert _friction(command)["deploy"][1] is True


def test_tool_errors_right_after_the_read_count_when_enough_fail() -> None:
    bad = _used().bash("a", error=True).bash("b", error=True).bash("c")
    assert _friction(bad)["deploy"][2] is True
    once = _used().bash("a", error=True).bash("b").bash("c")
    assert _friction(once)["deploy"][2] is False
    late = _used().bash("a").bash("b").bash("c").bash("d", error=True).bash("e", error=True)
    assert _friction(late)["deploy"][2] is False
    short = _used().bash("a", error=True)  # the transcript ends inside the window
    assert _friction(short)["deploy"][2] is False


def test_other_skills_and_a_session_without_use_have_no_friction() -> None:
    other = Transcript().user("x").tool("Skill", {"skill": "other"}).user("that's wrong")
    assert _friction(other) == {}
    assert _friction(Transcript().user("that's wrong")) == {}


def test_reading_the_skill_file_is_a_use_and_uses_add_up() -> None:
    t = Transcript().user("x").tool("Read", {"file_path": "/p/.claude/skills/deploy/SKILL.md"})
    t.tool("Skill", {"skill": "deploy"})
    assert _friction(t)["deploy"][0] == 2


def test_no_phrases_turns_the_correction_signal_off() -> None:
    off = FrictionRules(phrase_pattern([]), 40, 3, 2)
    t = _used().user("that's wrong")
    assert friction_of(entries(t.lines()), {"deploy"}, off)["deploy"].corrected is False
