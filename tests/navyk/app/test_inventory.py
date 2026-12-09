# SPDX-License-Identifier: MIT
from navyk.app.inventory import list_skills, overview, with_usage
from tests.fakes.scenes import SKILLS, add_skill
from tests.fakes.transcripts import Transcript
from tests.fakes.world import PROJECT, make_world


def test_skills_flat_files_and_dot_folders() -> None:
    w = make_world()
    add_skill(w, "agent-made")
    add_skill(w, "mine", origin="", extra="pinned: true\nlocked: true\nprovenance: tainted\n")
    w.fs.write_text(f"{SKILLS}/flat.md", "# not a skill")
    w.fs.write_text(f"{SKILLS}/.hidden/SKILL.md", "x")
    w.fs.write_text(f"{SKILLS}/empty-folder/notes.md", "x")
    found = {s.name: s for s in list_skills(w.deps, PROJECT)}
    assert set(found) == {"agent-made", "mine", "flat"}
    assert found["agent-made"].origin == "navyk"
    assert found["mine"].pinned
    assert found["mine"].locked
    assert found["mine"].provenance == "tainted"
    assert found["flat"].flat


def test_overview_lists_provenance_and_skips_flat_files() -> None:
    w = make_world()
    add_skill(w, "agent-made")
    add_skill(w, "mine", origin="")
    w.fs.write_text(f"{SKILLS}/flat.md", "x")
    lines = overview(list_skills(w.deps, PROJECT))
    assert lines == [
        "- agent-made (agent-made): Deploys the app. Use when releasing.",
        "- mine (hand-written): Deploys the app. Use when releasing.",
    ]


def test_usage_comes_from_transcripts_of_the_project_and_below() -> None:
    w = make_world()
    add_skill(w, "deploy")
    base = "/state/projects/-work-project"
    main = Transcript().user("go", "2026-11-01T00:00:00Z").tool("Skill", {"skill": "deploy"})
    main.rows[-2]["timestamp"] = "2026-11-02T00:00:00Z"
    w.fs.write_text(f"{base}/a.jsonl", main.text())
    w.fs.write_text(
        f"{base}/a/subagents/x.jsonl", Transcript().tool("Skill", {"skill": "deploy"}).text()
    )
    w.fs.write_text(f"{base}-sub/b.jsonl", Transcript().user("go", "2026-11-03T00:00:00Z").text())
    w.fs.write_text(
        "/state/projects/-other/c.jsonl", Transcript().tool("Skill", {"skill": "deploy"}).text()
    )
    w.fs.write_text(f"{base}/notes.txt", "x")
    skills, starts = with_usage(w.deps, PROJECT, list_skills(w.deps, PROJECT))
    assert (skills[0].uses, skills[0].last_used) == (2, "2026-11-02")
    assert starts == ["2026-11-01", "2026-11-03"]


def test_unreadable_transcripts_are_skipped() -> None:
    w = make_world()
    w.fs.write_text("/state/projects/-work-project/a.jsonl", "x")
    w.fs.broken.add("a.jsonl")
    assert with_usage(w.deps, PROJECT, [])[1] == []
