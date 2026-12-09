# SPDX-License-Identifier: MIT
import json
from collections.abc import Callable, Mapping

from navyk.app import curator
from navyk.app.rule_votes import record_votes
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok
from navyk.ports.reviewer import ReviewRequest
from tests.fakes.scenes import FACTS, SKILLS, add_skill, skill_text
from tests.fakes.transcripts import Transcript
from tests.fakes.world import PROJECT, World, make_world

BASE = "/state/projects/-work-project"


def _old_library(w: World) -> None:
    add_skill(w, "unused")
    add_skill(w, "also-unused")
    add_skill(w, "mine", origin="")
    for index in range(40):
        w.fs.write_text(
            f"{BASE}/s{index}.jsonl",
            Transcript().user("go", f"2026-11-{index % 28 + 1:02d}T00:00:00Z").text(),
        )


def test_the_archive_pass_moves_only_agent_made_unused_skills() -> None:
    w = make_world()
    _old_library(w)
    lines = curator.archive_pass(w.deps, PROJECT)
    assert w.fs.is_file(f"{SKILLS}/mine/SKILL.md")
    assert not w.fs.exists(f"{SKILLS}/unused")
    assert any(line.startswith("archived unused") for line in lines)
    assert any(line.startswith("stale mine") for line in lines)
    assert {e["action"] for e in w.ledger.rows} == {"archive"}
    assert w.ledger.rows[0]["source"] == "curator"


def test_the_inventory_lists_provenance_use_and_flagged_rules() -> None:
    w = make_world()
    add_skill(w, "deploy", extra="provenance: tainted\n")
    w.fs.write_text(f"{SKILLS}/flat.md", "x")
    text = curator.inventory_text(w.deps, PROJECT)
    assert "- deploy | origin=navyk | provenance=tainted | uses=0" in text
    assert "- warn flat-file: flat.md in skills/ is not discovered" in text
    assert "| origin" in text
    assert "flat |" not in text
    assert "(none)" in text


def _merge_script(w: World, draft: Mapping[str, object]) -> Callable[[ReviewRequest], None]:
    def script(request: ReviewRequest) -> None:
        folder = request.prompt.split("write draft files into ")[1].split(".")[0]
        w.fs.write_text(f"{folder}/01.json", json.dumps(draft))

    return script


def test_consolidation_lets_the_writer_decide_on_merge_drafts() -> None:
    w = make_world()
    add_skill(w, "a")
    add_skill(w, "b")
    patch = {
        "kind": "patch",
        "skill": "a",
        "old": "1. Run the build.",
        "new": "1. Run the build, then test.",
    }
    w.reviewer.script = _merge_script(w, patch)
    done = curator.consolidate(w.deps, PROJECT)
    assert done == Ok(1)
    assert "then test" in w.fs.files[f"{SKILLS}/a/SKILL.md"]
    assert w.ledger.rows[0]["source"] == "curator"
    assert "/state/navyk/digests/curate--work-project.md" in w.reviewer.requests[0].prompt


def test_a_merge_that_touches_a_tainted_skill_is_staged() -> None:
    w = make_world("[policy]\napproval = 'tainted'\n")
    add_skill(w, "a", extra="provenance: tainted\n")
    add_skill(w, "b")
    patch = {"kind": "patch", "skill": "a", "old": "1. Run the build.", "new": "1. Build."}
    w.reviewer.script = _merge_script(w, patch)
    curator.consolidate(w.deps, PROJECT)
    assert w.ledger.rows[0]["action"] == "stage"


def test_nothing_to_merge_makes_no_model_call() -> None:
    w = make_world()
    add_skill(w, "only")
    assert curator.consolidate(w.deps, PROJECT) == Ok(0)
    assert w.reviewer.requests == []


def test_consolidation_guards_and_failures() -> None:
    w = make_world()
    add_skill(w, "a")
    add_skill(w, "b")
    w.reviewer.present = False
    missing = curator.consolidate(w.deps, PROJECT)
    assert isinstance(missing, Err)
    assert missing.failure.code is ErrorCode.REVIEW_NO_CLAUDE
    w.reviewer.present = True
    w.fs.write_text("/state/navyk/review.lock", "busy")
    assert isinstance(curator.consolidate(w.deps, PROJECT), Err)
    w.fs.files.pop("/state/navyk/review.lock")
    w.reviewer.returncode = 2
    failed = curator.consolidate(w.deps, PROJECT)
    assert isinstance(failed, Err)
    assert failed.failure.code is ErrorCode.REVIEW_FAILED
    assert not w.fs.exists("/state/navyk/review.lock")


def test_flagged_rules_alone_are_a_reason_to_consolidate() -> None:
    w = make_world()
    add_skill(w, "only", body="bad rule\n")
    vote = {"skill": "only", "rule": "bad rule", "verdict": "harmful"}
    record_votes(w.deps, PROJECT, [vote, vote, vote], FACTS)
    assert curator.consolidate(w.deps, PROJECT) == Ok(0)
    assert len(w.reviewer.requests) == 1
    assert "bad rule" in w.fs.files["/state/navyk/digests/curate--work-project.md"]
    assert skill_text("only")
