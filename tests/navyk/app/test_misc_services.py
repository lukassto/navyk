# SPDX-License-Identifier: MIT
"""Doctor, setup, checkpoint and prompts."""

import json

from navyk.app import doctor
from navyk.app.checkpoint import checkpoint
from navyk.app.prompts import allowed_tools, curate_prompt, review_prompt, settings_line
from navyk.app.setup import run_setup
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Failure, Ok
from navyk.core.settings import merge_settings
from tests.fakes.scenes import long_session, queue_session
from tests.fakes.transcripts import Transcript
from tests.fakes.world import PLUGIN, PROJECT, World, catalog, make_world


def _world_with_plugin_files() -> World:
    w = make_world()
    w.fs.write_text(
        "/plugin/navyk/config/defaults.toml",
        (PLUGIN / "navyk/config/defaults.toml").read_text(encoding="utf-8"),
    )
    return w


def test_doctor_reports_plain_text() -> None:
    w = make_world()
    queue_session(w)
    w.queue.done = [{"reviewed_at": "2026-12-01T10:00:00+00:00"}]
    w.fs.write_text("/state/navyk/config.toml", "")
    text = doctor.report(w.deps)
    for line in (
        "navyk 9.9.9",
        "state folder: /state/navyk",
        "config: valid, /state/navyk/config.toml (present)",
        "background review: on, approval off, claude found",
        "queue: 1 session(s) waiting",
        "last review: 2026-12-01T10:00:00+00:00",
        "staged: 0 proposal(s)",
        "ledger: 0 entries",
        "next in queue: /work/project",
    ):
        assert line in text


def test_doctor_with_nothing_and_with_a_broken_config() -> None:
    w = make_world("[review]\nenabled = false\n")
    w.reviewer.present = False
    text = doctor.report(w.deps)
    assert "last review: never" in text
    assert "background review: off, approval off, claude missing" in text
    assert "absent, defaults apply" in text
    assert "next in queue: -" in text
    broken = doctor.failure_report(catalog(), Failure(ErrorCode.CONFIG_INVALID, {"detail": "x"}))
    assert broken.startswith("config: not valid\nE_CONFIG_INVALID")


def test_setup_creates_a_commented_config_and_never_overwrites() -> None:
    w = _world_with_plugin_files()
    first = run_setup(w.deps)
    assert isinstance(first, Ok)
    assert first.value.created
    text = w.fs.files["/state/navyk/config.toml"]
    assert "# [review]" in text
    assert "# min_tool_calls = 10" in text
    assert all(line.startswith("#") or not line for line in text.splitlines())
    defaults = (PLUGIN / "navyk/config/defaults.toml").read_text(encoding="utf-8")
    assert isinstance(merge_settings(defaults, text), Ok)
    w.fs.write_text("/state/navyk/config.toml", "[review]\nmin_tool_calls = 3\n")
    second = run_setup(w.deps)
    assert isinstance(second, Ok)
    assert not second.value.created
    assert w.fs.files["/state/navyk/config.toml"] == "[review]\nmin_tool_calls = 3\n"


def test_setup_errors() -> None:
    assert isinstance(run_setup(make_world().deps), Err)
    w = _world_with_plugin_files()
    w.fs.broken.add("config.toml")
    assert isinstance(run_setup(w.deps), Err)


def _payload(w: World, calls: int) -> dict[str, str]:
    path = "/t/s1.jsonl"
    w.fs.write_text(path, long_session(calls=calls).text())
    return {"session_id": "s1", "transcript_path": path, "cwd": PROJECT}


def test_checkpoint_can_be_switched_off() -> None:
    w = make_world("[review]\nmid_session = false\n")
    result = checkpoint(w.deps, _payload(w, 12), "Stop")
    assert isinstance(result, Err)
    assert result.failure.code is ErrorCode.REVIEW_OFF


def test_checkpoint_reviews_after_enough_new_tool_calls_and_always_at_compaction() -> None:
    w = make_world("[review]\nmid_session = true\n")
    assert isinstance(checkpoint(w.deps, _payload(w, 12), "Stop"), Ok)
    assert w.runner.detached
    short = checkpoint(w.deps, _payload(w, 15), "Stop")
    assert isinstance(short, Err)
    assert short.failure.code is ErrorCode.QUEUE_SHORT
    assert isinstance(checkpoint(w.deps, _payload(w, 15), "PreCompact"), Ok)
    assert w.queue.rows()[0].tool_calls == 16


def test_checkpoint_guards() -> None:
    w = make_world("[review]\nmid_session = true\n")
    missing = checkpoint(w.deps, {"transcript_path": "/none"}, "Stop")
    assert isinstance(missing, Err)
    assert missing.failure.code is ErrorCode.QUEUE_NO_TRANSCRIPT
    w.fs.write_text("/t/x.jsonl", Transcript().text())
    w.fs.broken.add("x.jsonl")
    assert isinstance(checkpoint(w.deps, {"transcript_path": "/t/x.jsonl"}, "Stop"), Err)


def test_prompts_name_the_files_the_drafts_folder_and_the_settings() -> None:
    w = make_world()
    row = queue_session(w)
    review = review_prompt(w.deps, row, "/d/s1.md", "/drafts/s1")
    for part in (
        "navyk:review-session",
        "/plugin/skills/skill-review/SKILL.md",
        "/plugin/agents/skill-reviewer.md",
        "/d/s1.md",
        "write draft files into /drafts/s1.",
    ):
        assert part in review
    curate = curate_prompt(w.deps, PROJECT, "/d/inv.md", "/drafts/c")
    assert "/plugin/agents/skill-curator.md" in curate
    settings = json.loads(settings_line(w.deps))
    assert settings["policy.approval"] == "off"
    assert allowed_tools(w.deps, "/drafts/s1")[-1] == "Edit(//drafts/s1/**)"


def test_doctor_shows_the_python_version_and_warns_below_the_floor() -> None:
    w = make_world()
    text = doctor.report(w.deps)
    assert "python: 3.13 (needs 3.12 or newer)" in text
    assert "navyk needs Python" not in text
    w.env.python = (3, 11)
    old = doctor.report(w.deps)
    assert "python: 3.11 (needs 3.12 or newer)" in old
    assert "navyk needs Python 3.12 or newer (found 3.11). Install it" in old
