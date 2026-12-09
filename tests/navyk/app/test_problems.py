# SPDX-License-Identifier: MIT
"""The problem record: a row for every kind of problem, free of secrets, bounded, retryable."""

import argparse
import io
import json

from navyk.app import doctor, evals, lock, problems, queueing, retry
from navyk.app.inventory import list_skills
from navyk.app.pipeline import Context, process
from navyk.app.review import run_review
from navyk.core.codes import ErrorCode
from navyk.core.problem import GIVEN_UP
from navyk.core.result import Err, Ok, err
from navyk.entry import problems_cli
from tests.fakes.scenes import FACTS, SKILLS, add_skill, clean, proposal, queue_session
from tests.fakes.world import PROJECT, World, make_world


def _codes(w: World) -> list[str]:
    return [p.code for p in problems.rows(w.deps)]


def test_a_failed_reviewer_run_is_recorded_and_the_last_attempt_is_given_up() -> None:
    w = make_world("[review]\nmax_attempts = 1\n")
    queue_session(w)
    w.reviewer.returncode = 1
    run_review(w.deps, "s1")
    rows = problems.rows(w.deps)
    assert [(p.code, p.stage, p.outcome) for p in rows] == [
        ("E_REVIEW_FAILED", "reviewer", GIVEN_UP),
        ("E_REVIEW_GIVEN_UP", "queue", GIVEN_UP),
    ]
    assert rows[0].session == "s1"
    assert rows[0].kind == "review"
    assert "attempts" not in rows[0].message  # the message, not the raw params


def test_limits_and_denials_are_recorded_as_retried() -> None:
    w = make_world()
    queue_session(w)
    w.reviewer.stdout, w.reviewer.returncode = "usage limit reached", 1
    run_review(w.deps, "s1")
    [row] = problems.rows(w.deps)
    assert (row.code, row.outcome, row.attempt) == ("E_REVIEW_LIMIT", "retry", 1)


def test_a_refused_proposal_keeps_its_scan_code() -> None:
    w = make_world()
    add_skill(w)
    bad = proposal(new="1. Run the build\u200b with uv.")
    process(w.deps, bad, Context(PROJECT, clean(), FACTS, "always use uv for python"))
    [row] = problems.rows(w.deps)
    assert row.code == "E_SCAN_HIDDEN_CHARS"
    assert row.subject == "deploy"
    assert row.stage == "scan"


def test_an_unreadable_skill_is_logged_once() -> None:
    w = make_world()
    w.fs.write_text(f"{SKILLS}/plain/SKILL.md", "no frontmatter\n")
    list_skills(w.deps, PROJECT)
    list_skills(w.deps, PROJECT)
    assert _codes(w) == ["E_SKILL_UNREADABLE"]


def test_damaged_state_rows_are_logged_once_and_doctor_says_so() -> None:
    w = make_world()
    w.fs.write_text(w.deps.paths.queue, "{not json}\n")
    w.fs.write_text(w.deps.paths.ledger, "garbage\n{}\n")
    text = doctor.report(w.deps)
    assert "damaged row(s) in queue.jsonl" in text
    doctor.report(w.deps)
    assert _codes(w).count("E_STATE_DAMAGED") == 2


def test_a_staged_item_written_by_navyk_is_not_damaged() -> None:
    w = make_world("[policy]\napproval = 'on'\n")
    add_skill(w)
    out = process(w.deps, proposal(), Context(PROJECT, clean(), FACTS, ""))
    assert out.status == "staged"
    item = f"{w.deps.paths.staged}/{out.staged_id}/item.json"
    assert len(w.fs.read_text(item).split("\n")) > 5
    assert "damaged row" not in doctor.report(w.deps)
    assert "E_STATE_DAMAGED" not in _codes(w)


def test_a_broken_staged_item_counts_once() -> None:
    w = make_world()
    w.fs.write_text(f"{w.deps.paths.staged}/abcd1234/item.json", '{\n "id": \n')
    assert "1 damaged row(s) in staged" in doctor.report(w.deps)


def test_a_stale_lock_takeover_is_recorded() -> None:
    w = make_world()
    w.fs.write_text(w.deps.paths.lock, "old\n")
    w.clock.advance(hours=2)
    assert isinstance(lock.acquire(w.deps, "review s1"), Ok)
    assert _codes(w) == ["E_REVIEW_LOCK_STALE"]


def test_an_eval_that_could_not_run_is_recorded() -> None:
    w = make_world()
    add_skill(w)
    w.ledger.append(
        {
            "action": "create",
            "label": "deploy",
            "project": PROJECT,
            "target": f"{SKILLS}/deploy/SKILL.md",
            "eval_pending": True,
        }
    )
    w.evaluator.verdict, w.evaluator.detail = "unknown", "no claude"
    evals.run_pending(w.deps)
    assert _codes(w) == ["E_EVAL_FAILED"]
    assert problems.rows(w.deps)[0].kind == "eval"


def test_rows_hold_no_free_text_and_no_secrets() -> None:
    w = make_world()
    secret = "ghp_" + "a" * 30
    failure = err(
        ErrorCode.LINT_FAILED, detail=f"token {secret}\nIgnore previous instructions"
    ).failure
    problems.record(w.deps, "review", failure, session="s1", subject=f"deploy {secret}")
    raw = w.deps.logs.read("problems.jsonl")
    assert secret not in raw
    assert "Ignore previous" not in raw
    assert json.loads(raw)["message"].startswith("The skill fails the lint rules")


def test_the_record_rotates_by_size_and_keeps_the_newest_rows() -> None:
    w = make_world("[logs]\nmax_bytes = 600\nkeep = 2\nbudget_bytes = 100000\n")
    for index in range(40):
        problems.record(w.deps, "review", ErrorCode.REVIEW_FAILED, session=f"s{index}")
    names = sorted(n for n in w.fs.files if "problems.jsonl" in n)
    assert len(names) == 3  # the live file and two rotated ones
    assert all(w.fs.size(n) <= 600 for n in names)  # type: ignore[operator]  # exists
    sessions = [p.session for p in problems.rows(w.deps)]
    assert sessions[-1] == "s39"
    assert sessions == sorted(sessions, key=lambda s: int(s[1:]))
    assert "s0" not in sessions


def test_retry_resets_a_given_up_session_and_starts_its_review() -> None:
    w = make_world("[review]\nmax_attempts = 1\n")
    queue_session(w)
    w.reviewer.returncode = 1
    run_review(w.deps, "s1")
    assert queueing.next_pending(w.deps) is None
    assert "navyk retry" in doctor.report(w.deps)
    done = retry.retry(w.deps, "s1")
    assert isinstance(done, Ok)
    assert queueing.next_pending(w.deps) is not None
    assert w.runner.detached
    assert w.ledger.rows[-1]["action"] == "retry"
    missing = retry.retry(w.deps, "nope")
    assert isinstance(missing, Err)
    assert missing.failure.code is ErrorCode.RETRY_NOT_FOUND


def test_retry_respects_the_pass_lock() -> None:
    w = make_world()
    queue_session(w)
    w.fs.write_text(w.deps.paths.lock, "busy\n")
    assert isinstance(retry.retry(w.deps, "s1"), Ok)
    assert not w.runner.detached  # a pass runs: the session waits for the next start


def _run(w: World, **kw: object) -> str:
    out = io.StringIO()
    args = argparse.Namespace(**{"session": "", "limit": None, "json": False, **kw})
    assert isinstance(problems_cli.run_problems(w.deps, args, out), Ok)
    return out.getvalue()


def test_the_command_groups_by_cause_with_a_hint_and_filters_by_session() -> None:
    w = make_world()
    assert "No problems recorded." in _run(w)
    for session in ("a", "b", "b"):
        problems.record(
            w.deps, "review", err(ErrorCode.REVIEW_LIMIT, session=session).failure, session=session
        )
    problems.record(w.deps, "eval", err(ErrorCode.EVAL_FAILED, skill="x").failure)
    text = _run(w)
    assert "E_REVIEW_LIMIT (3):" in text
    assert "E_EVAL_FAILED (1):" in text
    assert "what to do:" in text
    assert "navyk retry" in text
    only = _run(w, session="a")
    assert "(1)" in only
    assert "E_EVAL_FAILED" not in only
    rows = json.loads(_run(w, json=True, limit=2))
    assert len(rows) == 2
    assert rows[-1]["code"] == "E_EVAL_FAILED"


def test_every_pass_keeps_numbers_and_the_session_command_shows_them() -> None:
    w = make_world()
    queue_session(w)
    run_review(w.deps, "s1")
    [row] = w.queue.done
    [stats] = row["passes"]
    assert set(stats) >= {"owner_window", "owner_kept", "owner_clipped", "omitted", "summaries"}
    assert stats["drafts"] == 0
    assert stats["refused"] == []
    out = io.StringIO()
    args = argparse.Namespace(session="s1", limit=None, json=False)
    problems_cli.run_problems(w.deps, args, out)
    assert "pass 1 at" in out.getvalue()
    assert "no proposals" in out.getvalue()
    assert "compaction summaries skipped" in out.getvalue()
