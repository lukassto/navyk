# SPDX-License-Identifier: MIT
from navyk.app import evals
from navyk.app.commit import CommitMeta, commit
from navyk.app.skill_plan import prepare_skill
from navyk.core.models import EvalCase
from navyk.core.result import Ok
from tests.fakes.scenes import SKILLS, clean, proposal, skill_text
from tests.fakes.world import PROJECT, World, make_world


def _created(w: World) -> None:
    text = skill_text("fresh", origin="").replace("created: 2026-01-01\n", "")
    planned = prepare_skill(
        w.deps,
        PROJECT,
        proposal(kind="create", skill="fresh", text=text, eval_cases=(EvalCase("c", "p", "k"),)),
        clean(),
    )
    assert isinstance(planned, Ok)
    assert isinstance(commit(w.deps, planned.value, CommitMeta(PROJECT, clean())), Ok)


def test_a_skill_with_a_proven_gain_is_kept() -> None:
    w = make_world()
    _created(w)
    assert evals.run_pending(w.deps) == ["fresh: keep"]
    assert w.fs.is_file(f"{SKILLS}/fresh/SKILL.md")
    assert w.evaluator.requests[0].skill_dir == f"{SKILLS}/fresh"
    assert [e["action"] for e in w.ledger.rows] == ["create", "eval"]
    assert evals.run_pending(w.deps) == []  # each skill is evaluated once


def test_lenient_keeps_a_skill_that_shows_no_gain_and_records_the_verdict() -> None:
    w = make_world()
    _created(w)
    w.evaluator.verdict = "no-gain"
    assert evals.run_pending(w.deps) == ["fresh: no-gain"]
    assert w.fs.is_file(f"{SKILLS}/fresh/SKILL.md")
    assert [e["action"] for e in w.ledger.rows] == ["create", "eval"]
    assert evals.verdicts(w.deps, PROJECT) == {"fresh": "no-gain"}


def test_strict_archives_a_skill_that_shows_no_gain() -> None:
    w = make_world("[policy]\nevals = 'strict'\n")
    _created(w)
    w.evaluator.verdict = "no-gain"
    evals.run_pending(w.deps)
    assert not w.fs.exists(f"{SKILLS}/fresh")


def test_lenient_archives_a_skill_that_makes_the_answer_worse_but_never_deletes() -> None:
    w = make_world()
    _created(w)
    w.evaluator.verdict = "negative"
    assert evals.run_pending(w.deps) == ["fresh: negative"]
    assert not w.fs.exists(f"{SKILLS}/fresh")
    assert w.fs.is_file(f"{PROJECT}/.claude/skills-archive/2026-12-08/fresh/SKILL.md")
    assert w.ledger.rows[-1]["action"] == "archive"


def test_lenient_keeps_an_unknown_result_and_strict_archives_it() -> None:
    lenient = make_world()
    _created(lenient)
    lenient.evaluator.verdict = "unknown"
    evals.run_pending(lenient.deps)
    assert lenient.fs.is_file(f"{SKILLS}/fresh/SKILL.md")
    strict = make_world("[policy]\nevals = 'strict'\n")
    _created(strict)
    strict.evaluator.verdict = "unknown"
    evals.run_pending(strict.deps)
    assert not strict.fs.exists(f"{SKILLS}/fresh")


def test_evals_off_runs_nothing_and_a_missing_skill_is_skipped() -> None:
    off = make_world("[policy]\nevals = 'off'\n")
    _created(off)
    assert evals.run_pending(off.deps) == []
    gone = make_world()
    _created(gone)
    gone.fs.files = {k: v for k, v in gone.fs.files.items() if "/skills/fresh/" not in k}
    assert evals.run_pending(gone.deps) == []
    assert gone.evaluator.requests == []
