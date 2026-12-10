# SPDX-License-Identifier: MIT
from navyk.app import notice
from navyk.app.pipeline import Context, process
from navyk.app.rule_votes import record_votes
from tests.fakes.scenes import FACTS, SKILLS, add_skill, clean, proposal, queue_session
from tests.fakes.world import PROJECT, World, make_world

# These tests are about the notice text, so the owner code line is left out of the message.
NO_OWNER = "[approval]\nrequire_owner = false\n"
START = {"source": "startup", "cwd": PROJECT}


def _run(w: World, payload: dict[str, str] = START) -> dict[str, object]:
    return notice.session_start(w.deps, payload)


def _context(out: dict[str, object]) -> str:
    return str(out["hookSpecificOutput"]["additionalContext"])  # type: ignore[index]  # JSON shape


def test_the_rule_is_injected_on_every_start_the_notice_only_on_startup() -> None:
    w = make_world()
    resumed = _run(w, {"source": "compact", "cwd": PROJECT})
    assert "navyk learns skills" in _context(resumed)
    assert "python3 -I /plugin/bin/navyk_cli.py" in _context(resumed)
    assert "systemMessage" not in resumed
    queue_session(w)
    assert "1 session(s) wait" in str(_run(w)["systemMessage"])
    assert w.runner.detached  # the queue is drained at session start


def test_changes_of_background_reviews_are_reported_once() -> None:
    w = make_world(NO_OWNER)
    add_skill(w)
    out = process(w.deps, proposal(), Context(PROJECT, clean(), FACTS, ""))
    assert out.status == "applied"
    w.ledger.rows[0]["source"] = "review"
    first = str(_run(w)["systemMessage"])
    assert "navyk updated deploy" in first
    assert "systemMessage" not in _run(w)


def test_created_archived_and_remembered_items_are_named() -> None:
    w = make_world()
    base = {"project": PROJECT, "source": "review", "at": "2026-12-08T10:00:00+00:00"}
    for name in ("a", "b"):  # a notice names only skills that still exist
        w.fs.write_text(f"{SKILLS}/{name}/SKILL.md", "x")
    for action, label in (("create", "a"), ("write_file", "b"), ("archive", "c"), ("memory", "d")):
        w.ledger.append({**base, "action": action, "label": label})
    w.ledger.append({**base, "action": "patch", "label": "x", "source": "owner"})
    message = str(_run(w)["systemMessage"])
    for part in ("created a", "updated b", "archived (unused) c", "remembered d"):
        assert part in message
    assert "x" not in message.split("updated")[1]


def test_pending_staged_items_are_mentioned() -> None:
    w = make_world("[policy]\napproval = 'on'\n")
    add_skill(w)
    process(w.deps, proposal(), Context(PROJECT, clean(), FACTS, ""))
    assert "1 proposal(s) wait for your approval" in str(_run(w)["systemMessage"])


def test_a_full_queue_is_said() -> None:
    w = make_world("[review]\nqueue_max = 1\n")
    queue_session(w)
    assert "queue full" in str(_run(w)["systemMessage"])


def test_the_weekly_check_starts_its_clock_then_reminds_and_runs_the_curator() -> None:
    w = make_world(NO_OWNER)
    add_skill(w)
    assert "systemMessage" not in _run(w)
    w.clock.advance(days=8)
    message = str(_run(w)["systemMessage"])
    assert "weekly check is due: /navyk:skill-curate and /doctor prompt-audit" in message
    assert any(command[4] == "curate" for command, _, _ in w.runner.detached)


def test_the_audit_reminder_can_be_dropped_and_projects_without_skills_are_left_alone() -> None:
    w = make_world("[curator]\nprompt_audit = 'off'\n" + NO_OWNER)
    add_skill(w)
    _run(w)
    w.clock.advance(days=8)
    assert str(_run(w)["systemMessage"]).endswith("/navyk:skill-curate")
    bare = make_world(NO_OWNER)
    _run(bare)
    bare.clock.advance(days=8)
    assert "systemMessage" not in _run(bare)


def test_flagged_rules_are_reported() -> None:
    w = make_world()
    add_skill(w, body="bad\n")
    vote = {"skill": "deploy", "rule": "bad", "verdict": "harmful"}
    record_votes(w.deps, PROJECT, [vote, vote, vote], FACTS)
    assert "1 skill rule(s) misled sessions repeatedly" in str(_run(w)["systemMessage"])


def test_a_garbled_stamp_counts_as_no_stamp() -> None:
    w = make_world()
    add_skill(w)
    w.fs.write_text("/state/navyk/curated/manual--work-project", "garbage")
    w.fs.write_text("/state/navyk/curated/auto--work-project", "garbage")
    _run(w)
    assert w.runner.detached == []
