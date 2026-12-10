# SPDX-License-Identifier: MIT
"""Passes that overlap, state files that are damaged, and rollbacks over later edits."""

import argparse
import io
import json

import pytest

from navyk.app import notice, review, staging
from navyk.app.commit import CommitMeta, commit
from navyk.app.pipeline import Context, process
from navyk.app.rollback import rollback
from navyk.app.skill_plan import prepare_skill
from navyk.core.codes import ErrorCode
from navyk.core.fingerprint import fingerprint
from navyk.core.models import EvalCase
from navyk.core.result import Err, Ok
from navyk.entry import background, cli
from navyk.ports.evaluator import EvalRequest, EvalResult
from navyk.ports.reviewer import ReviewRequest
from tests.fakes.scenes import (
    FACTS,
    SKILLS,
    add_skill,
    clean,
    long_session,
    proposal,
    queue_session,
    skill_text,
)
from tests.fakes.world import PROJECT, World, make_world

LOCK = "/state/navyk/review.lock"
SKILL = f"{SKILLS}/deploy/SKILL.md"
STAGED = "/state/navyk/staged"
START = {"source": "startup", "cwd": PROJECT}


def _code(result: object) -> ErrorCode:
    assert isinstance(result, Err)
    return result.failure.code


def _held(approval: str = "on") -> World:
    w = make_world(f"[policy]\napproval = '{approval}'\n")
    add_skill(w)
    return w


def _staged(w: World) -> str:
    out = process(w.deps, proposal(), Context(PROJECT, clean(), FACTS, ""))
    assert out.status == "staged"
    return out.staged_id


def _created(w: World) -> None:
    text = skill_text("fresh", origin="").replace("created: 2026-01-01\n", "")
    cases = (EvalCase("c", "p", "k"),)
    made = proposal(kind="create", skill="fresh", text=text, eval_cases=cases)
    planned = prepare_skill(w.deps, PROJECT, made, clean())
    assert isinstance(planned, Ok)
    assert isinstance(commit(w.deps, planned.value, CommitMeta(PROJECT, clean())), Ok)


# B8: two approvals of one item


def test_a_second_approval_that_lost_the_claim_applies_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    w = _held()
    item = _staged(w)
    real = staging._load

    def other_approver_wins(_deps: object, item_id: str) -> object:
        loaded = real(w.deps, item_id)
        folder = f"{STAGED}/{item_id}"
        w.fs.move(f"{folder}/item.json", f"{folder}/item.json.claimed")
        return loaded

    monkeypatch.setattr(staging, "_load", other_approver_wins)
    assert _code(staging.approve(w.deps, item)) is ErrorCode.STAGE_NOT_FOUND
    assert [e["action"] for e in w.ledger.rows] == ["stage"]


def test_a_failed_approval_gives_the_item_back() -> None:
    w = _held()
    item = _staged(w)
    w.fs.files[SKILL] = w.fs.files[SKILL].replace("1. Run the build.", "1. Something else.")
    assert _code(staging.approve(w.deps, item)) is ErrorCode.STAGE_STALE
    assert [i["id"] for i in staging.pending(w.deps)] == [item]


# B10: a closed item stays closed


def test_a_rejected_proposal_is_not_staged_again() -> None:
    w = _held()
    item = _staged(w)
    assert isinstance(staging.reject(w.deps, item), Ok)
    again = process(w.deps, proposal(), Context(PROJECT, clean(), FACTS, ""))
    assert again.status == "rejected"
    assert again.failure is not None
    assert again.failure.code is ErrorCode.STAGE_REJECTED
    assert staging.pending(w.deps) == []
    assert json.loads(w.fs.files[f"{STAGED}/{item}/item.json"])["status"] == "rejected"


def test_an_applied_proposal_is_not_reopened_by_staging_it_again() -> None:
    w = _held()
    item = _staged(w)
    made = proposal()
    planned = prepare_skill(w.deps, PROJECT, made, clean())
    assert isinstance(planned, Ok)
    assert isinstance(staging.approve(w.deps, item), Ok)
    again = staging.stage(w.deps, made, planned.value, PROJECT, clean(), ())
    assert _code(again) is ErrorCode.STAGE_CLOSED
    assert json.loads(w.fs.files[f"{STAGED}/{item}/item.json"])["status"] == "applied"


# B13, N2, N7: damaged state files


@pytest.mark.parametrize("damage", ["{bad", "[]", "{}", '{"status": "pending"}', ""])
def test_a_damaged_staged_file_is_skipped_and_never_crashes_a_command(damage: str) -> None:
    w = _held()
    good = _staged(w)
    w.fs.write_text(f"{STAGED}/deadbeef/item.json", damage)
    assert [i["id"] for i in staging.pending(w.deps)] == [good]
    assert _code(staging.approve(w.deps, "deadbeef")) is ErrorCode.STAGE_NOT_FOUND
    assert _code(staging.show(w.deps, "deadbeef")) is ErrorCode.STAGE_NOT_FOUND
    assert _code(staging.reject(w.deps, "deadbeef")) is ErrorCode.STAGE_NOT_FOUND


def test_the_session_start_keeps_the_rule_and_the_notice_with_a_damaged_staged_file() -> None:
    w = _held()
    _staged(w)
    w.fs.write_text(f"{STAGED}/deadbeef/item.json", "{bad")
    out = notice.session_start(w.deps, START)
    assert "navyk learns skills" in str(out["hookSpecificOutput"])
    assert "1 proposal(s) wait for your approval" in str(out["systemMessage"])


@pytest.mark.parametrize("item_id", ["١٢٣٤٥٦٧٨", "DEADBEEF", "dead", "../x"])
def test_only_eight_hex_digits_name_a_staged_item(item_id: str) -> None:
    w = _held()
    _staged(w)
    assert _code(staging.approve(w.deps, item_id)) is ErrorCode.STAGE_NOT_FOUND


@pytest.mark.parametrize("at", ["not a time", "2026-12-08T10:00:00", 7, None, ""])
def test_a_damaged_ledger_time_does_not_break_the_session_notice(at: object) -> None:
    w = _held("off")
    base = {"project": PROJECT, "source": "review"}
    for name in ("a", "ok"):
        w.fs.write_text(f"{PROJECT}/.claude/skills/{name}/SKILL.md", "x")
    w.ledger.append({**base, "action": "create", "label": "a", "at": at})
    w.ledger.append({**base, "action": "patch", "label": "ok", "at": "2026-12-09T10:00:00+00:00"})
    w.fs.write_text("/state/navyk/seen/-work-project", "2026-12-01T00:00:00+00:00\n")
    out = notice.session_start(w.deps, START)
    assert "ok" in str(out["systemMessage"])
    assert "created a" not in str(out["systemMessage"])


# W6, W7, B9: the pass lock


def test_a_lock_that_cannot_be_written_counts_an_attempt_so_the_chain_ends() -> None:
    w = make_world()
    queue_session(w)
    w.fs.broken.add("review.lock")
    passed = review.run_pass(w.deps, "s1")
    assert _code(passed.review) is ErrorCode.IO_WRITE
    assert w.queue.rows()[0].attempts == 1
    review.run_pass(w.deps, "s1")
    assert w.queue.rows()[0].attempts == 2  # the cap: the queue stops offering the row


def test_a_busy_lock_is_not_an_attempt() -> None:
    w = make_world()
    queue_session(w)
    w.fs.write_text(LOCK, "other")
    assert _code(review.run_pass(w.deps, "s1").review) is ErrorCode.REVIEW_BUSY
    assert w.queue.rows()[0].attempts == 0


def test_evals_run_while_the_pass_still_holds_the_lock() -> None:
    w = make_world()
    _created(w)
    queue_session(w)
    seen: list[bool] = []

    def evaluate(_request: EvalRequest) -> EvalResult:
        seen.append(w.fs.is_file(LOCK))
        return EvalResult("keep", 1.0)

    w.evaluator.evaluate = evaluate  # type: ignore[assignment]  # records the lock state
    passed = review.run_pass(w.deps, "s1")
    assert (seen, passed.evals) == ([True], ("fresh: keep",))
    assert not w.fs.exists(LOCK)


def test_evals_are_skipped_when_another_pass_holds_the_lock() -> None:
    w = make_world()
    _created(w)
    queue_session(w)
    w.fs.write_text(LOCK, "other")
    assert review.run_pass(w.deps, "s1").evals == ()
    assert w.evaluator.requests == []


def test_a_pass_whose_lock_was_taken_over_leaves_the_new_lock_alone() -> None:
    w = make_world()
    queue_session(w)

    def takeover(_request: ReviewRequest) -> None:
        w.fs.write_text(LOCK, "review s9 2026-12-08T11:00:00+00:00\n")

    w.reviewer.script = takeover
    review.run_pass(w.deps, "s1")
    assert w.fs.files[LOCK].startswith("review s9 ")


def test_the_lock_is_renewed_before_the_reviewer_and_each_eval() -> None:
    w = make_world()
    _created(w)
    queue_session(w)
    ages: list[float] = []

    def note() -> None:
        modified = w.fs.modified(LOCK)
        assert modified is not None
        ages.append((w.clock.now() - modified).total_seconds())

    def slow_review(_request: ReviewRequest) -> None:
        note()
        w.clock.advance(minutes=50)

    def evaluate(_request: EvalRequest) -> EvalResult:
        note()
        return EvalResult("keep", 1.0)

    w.reviewer.script = slow_review
    w.evaluator.evaluate = evaluate  # type: ignore[assignment]  # records the lock age
    review.run_pass(w.deps, "s1")
    assert ages == [0.0, 0.0]  # both steps started right after a renewal


def test_a_busy_curator_pass_skips_the_archive_and_says_so() -> None:
    w = make_world()
    w.fs.write_text(LOCK, "other")
    out = io.StringIO()
    background.curate_project(w.deps, PROJECT, out)
    assert "E_REVIEW_BUSY" in out.getvalue()
    assert w.fs.files[LOCK] == "other"


# W9: rollback over later edits


def _patched(w: World) -> int:
    planned = prepare_skill(w.deps, PROJECT, proposal(), clean())
    assert isinstance(planned, Ok)
    done = commit(w.deps, planned.value, CommitMeta(PROJECT, clean()))
    assert isinstance(done, Ok)
    return done.value


def test_the_ledger_records_what_a_change_wrote() -> None:
    w = _held("off")
    _patched(w)
    assert w.ledger.rows[0]["written"] == {SKILL: fingerprint(w.fs.files[SKILL])}


def test_a_rollback_refuses_when_the_owner_edited_the_file_since() -> None:
    w = _held("off")
    ledger_id = _patched(w)
    w.fs.files[SKILL] += "\nMy own note.\n"
    assert _code(rollback(w.deps, ledger_id)) is ErrorCode.ROLLBACK_CHANGED
    assert "My own note." in w.fs.files[SKILL]
    assert [e["action"] for e in w.ledger.rows] == ["patch"]


def test_a_rollback_refuses_when_a_later_change_touched_the_file() -> None:
    w = _held("off")
    first = _patched(w)
    later = proposal(old="1. Run the build with uv.", new="1. Run uv build.")
    planned = prepare_skill(w.deps, PROJECT, later, clean())
    assert isinstance(planned, Ok)
    assert isinstance(commit(w.deps, planned.value, CommitMeta(PROJECT, clean())), Ok)
    assert _code(rollback(w.deps, first)) is ErrorCode.ROLLBACK_CHANGED


def test_force_restores_the_snapshot_anyway_and_an_untouched_file_needs_no_force() -> None:
    w = _held("off")
    before = w.fs.files[SKILL]
    ledger_id = _patched(w)
    w.fs.files[SKILL] += "edit"
    assert isinstance(rollback(w.deps, ledger_id, force=True), Ok)
    assert w.fs.files[SKILL] == before
    other = _held("off")
    assert isinstance(rollback(other.deps, _patched(other)), Ok)


def test_a_line_ending_difference_is_not_a_change() -> None:
    assert fingerprint("a\r\nb") == fingerprint("a\nb")


def test_entries_from_before_the_record_can_still_be_rolled_back() -> None:
    w = _held("off")
    ledger_id = _patched(w)
    del w.ledger.rows[0]["written"]
    w.fs.files[SKILL] += "edit"
    assert isinstance(rollback(w.deps, ledger_id), Ok)


def test_the_command_line_takes_force_for_a_rollback() -> None:
    parser, table = cli._parser()
    assert parser.parse_args(["rollback", "3", "--force"]).force is True
    assert parser.parse_args(["rollback", "3"]).force is False
    assert "rollback" in table


# N6, N8


def test_a_digest_that_cannot_be_written_is_an_error_code_not_a_traceback() -> None:
    w = make_world()
    queue_session(w)
    w.fs.broken.add("digests")
    done = cli._digest(w.deps, argparse.Namespace(session="s1"), io.StringIO())
    assert _code(done) is ErrorCode.IO_WRITE


def test_the_reviewed_count_is_what_was_read_not_what_was_queued() -> None:
    w = make_world()
    row = queue_session(w, long_session(12), tool_calls=40)
    done = review.apply_session(w.deps, row)
    assert isinstance(done, Ok)
    assert w.queue.done[0]["tool_calls"] == 13
