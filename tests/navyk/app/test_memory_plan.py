# SPDX-License-Identifier: MIT
from navyk.app.memory_plan import memory_dir, prepare_memory
from navyk.core.codes import ErrorCode
from navyk.core.models import CLEAN, Proposal, Provenance
from navyk.core.result import Err, Ok
from navyk.ports.process import RunResult
from tests.fakes.world import PROJECT, make_world

FOLDER = "/state/projects/-work-project/memory"


def fact(**kw: object) -> Proposal:
    base: dict[str, object] = {
        "kind": "memory",
        "skill": "tabs",
        "memory_type": "user",
        "description": "Owner prefers tabs for indentation",
        "text": "Body.",
    }
    return Proposal(**{**base, **kw})  # type: ignore[arg-type]  # keyword table of the test


def test_a_new_fact_is_a_topic_file_and_an_index_line() -> None:
    w = make_world()
    done = prepare_memory(w.deps, PROJECT, fact(), Provenance(CLEAN, "s1"))
    assert isinstance(done, Ok)
    texts = {x.path: x.text for x in done.value.writes}
    assert (
        "metadata:\n  type: user\n  origin: navyk\n  provenance: clean\n  source_session: s1"
        in texts[f"{FOLDER}/tabs.md"]
    )
    assert "[tabs](tabs.md)" in texts[f"{FOLDER}/MEMORY.md"]
    assert set(done.value.created) == {f"{FOLDER}/tabs.md", f"{FOLDER}/MEMORY.md"}
    assert done.value.archive_root == "/state/projects/-work-project/memory-archive"


def test_the_memory_folder_follows_the_git_root() -> None:
    w = make_world()
    w.runner.results["git"] = RunResult(0, "/work\n")
    assert memory_dir(w.deps, PROJECT) == "/state/projects/-work/memory"
    w.runner.results["git"] = RunResult(128, "")
    assert memory_dir(w.deps, PROJECT) == FOLDER


def test_a_near_duplicate_updates_the_existing_fact() -> None:
    w = make_world()
    w.fs.write_text(
        f"{FOLDER}/indent.md",
        "---\nname: indent\ndescription: The owner prefers tabs for indentation\n"
        "metadata:\n  type: user\n  origin: navyk\n---\nold\n",
    )
    w.fs.write_text(f"{FOLDER}/MEMORY.md", "- [indent](indent.md) · old\n")
    done = prepare_memory(w.deps, PROJECT, fact(), Provenance(CLEAN, ""))
    assert isinstance(done, Ok)
    assert done.value.label == "indent"
    assert done.value.created == ()
    assert done.value.snapshot_rels == ("indent.md", "MEMORY.md")
    assert "source_session" not in done.value.writes[0].text


def test_a_full_index_is_refused() -> None:
    w = make_world("[memory]\nindex_max_lines = 1\n")
    w.fs.write_text(f"{FOLDER}/MEMORY.md", "- [a](a.md) · d\n")
    done = prepare_memory(w.deps, PROJECT, fact(), Provenance(CLEAN, ""))
    assert isinstance(done, Err)
    assert done.failure.code is ErrorCode.MEMORY_FULL


def test_unreadable_files_are_read_errors() -> None:
    w = make_world()
    w.fs.write_text(f"{FOLDER}/MEMORY.md", "x")
    w.fs.broken.add("MEMORY.md")
    assert isinstance(prepare_memory(w.deps, PROJECT, fact(), Provenance(CLEAN, "")), Err)
