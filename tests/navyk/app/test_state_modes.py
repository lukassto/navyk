# SPDX-License-Identifier: MIT
"""The modes navyk asks the file system port for: state is private, project files are normal."""

import json

from navyk.app import notice, review, staging
from navyk.app.pipeline import Context, process
from navyk.core.result import Ok
from navyk.ports.reviewer import ReviewRequest
from tests.fakes.scenes import FACTS, SKILLS, add_skill, clean, proposal, queue_session
from tests.fakes.world import PROJECT, World, make_world

STATE = "/state/navyk"
PATCH = {
    "kind": "patch",
    "skill": "deploy",
    "old": "1. Run the build.",
    "new": "1. Run the build with uv.",
    "reason": "always use uv for python builds",
    "evidence": [{"kind": "quote", "text": "always use uv for python"}],
}


def _reviewer(w: World) -> None:
    def script(request: ReviewRequest) -> None:
        folder = request.prompt.split("write draft files into ")[1].split(".")[0]
        w.fs.write_text(f"{folder}/01.json", json.dumps(PATCH), 0o644)

    w.reviewer.script = script


def _state(w: World) -> tuple[dict[str, int], dict[str, int]]:
    files = {p: m for p, m in w.fs.file_modes.items() if p.startswith(STATE + "/")}
    dirs = {p: m for p, m in w.fs.dir_modes.items() if p.startswith(STATE)}
    return files, dirs


def test_a_review_start_notice_and_staging_create_only_private_state() -> None:
    w = make_world()
    add_skill(w)
    queue_session(w)
    _reviewer(w)
    assert isinstance(review.run_review(w.deps, "s1"), Ok)
    notice.session_start(w.deps, {"source": "startup", "cwd": PROJECT})
    files, dirs = _state(w)
    created = {p: m for p, m in files.items() if "/projects/" not in p}
    assert any(p.endswith("review.lock") or "/seen/" in p or "owner" in p for p in created)
    assert set(created.values()) == {0o600}
    assert {m for p, m in dirs.items() if "/projects" not in p} == {0o700}
    assert "/state/navyk/drafts/s1" in dirs


def test_a_staged_item_is_private_and_so_is_its_claim() -> None:
    w = make_world("[policy]\napproval = 'on'\n")
    add_skill(w)
    out = process(w.deps, proposal(), Context(PROJECT, clean(), FACTS, ""))
    assert isinstance(staging.approve(w.deps, out.staged_id), Ok)
    files, dirs = _state(w)
    staged = {p: m for p, m in files.items() if "/staged/" in p}
    assert staged
    assert set(staged.values()) == {0o600}
    assert {m for p, m in dirs.items() if "/staged" in p} == {0o700}


def test_a_skill_that_navyk_changes_is_never_writable_by_others() -> None:
    w = make_world()
    path = add_skill(w)
    w.fs.file_modes[path] = 0o666
    out = process(w.deps, proposal(), Context(PROJECT, clean(), FACTS, ""))
    assert out.status == "applied"
    assert w.fs.file_modes[path] == 0o644
    fresh = f"{SKILLS}/fresh/SKILL.md"
    w.fs.write_text(fresh, "x", 0o644)
    assert w.fs.file_modes[fresh] == 0o644
    assert w.fs.open_paths() == []
