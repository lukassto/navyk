# SPDX-License-Identifier: MIT
"""Ready-made situations for service tests: a project with skills, a queued session."""

from navyk.core.models import CLEAN, Evidence, Proposal, Provenance, QueueRow, SessionFacts
from tests.fakes.transcripts import Transcript
from tests.fakes.world import PROJECT, World

SKILLS = f"{PROJECT}/.claude/skills"
QUOTE = Evidence("quote", "always use uv for python")
FACTS = SessionFacts(owner_text="always use uv for python in this project")
DEFAULT_BODY = "# Deploy\n1. Run the build.\n"


def skill_text(
    name: str = "deploy", *, origin: str = "navyk", extra: str = "", body: str = DEFAULT_BODY
) -> str:
    origin_line = f"origin: {origin}\n" if origin else ""
    description = "Deploys the app. Use when releasing."
    head = f"name: {name}\ndescription: {description}\n{origin_line}created: 2026-01-01\n{extra}"
    return f"---\n{head}---\n{body}"


def add_skill(w: World, name: str = "deploy", **kw: str) -> str:
    path = f"{SKILLS}/{name}/SKILL.md"
    w.fs.write_text(path, skill_text(name, **kw))
    return path


def clean(session: str = "s1", source: str = "review") -> Provenance:
    return Provenance(CLEAN, session, source)


def proposal(**kw: object) -> Proposal:
    base: dict[str, object] = {
        "kind": "patch",
        "skill": "deploy",
        "old": "1. Run the build.",
        "new": "1. Run the build with uv.",
        "reason": "always use uv for python builds",
        "evidence": (QUOTE,),
    }
    return Proposal(**{**base, **kw})  # type: ignore[arg-type]  # keyword table of tests


def long_session(calls: int = 12) -> Transcript:
    t = (
        Transcript()
        .title("Ship it")
        .user("always use uv for python in this project", "2026-12-01T09:00:00Z")
    )
    t.assistant("I will run the tests now").bash("uv run pytest -q").many_calls(calls)
    return t


def queue_session(
    w: World, t: Transcript | None = None, session: str = "s1", **kw: object
) -> QueueRow:
    t = t or long_session()
    path = f"/state/projects/-work-project/{session}.jsonl"
    w.fs.write_text(path, t.text())
    base: dict[str, object] = {
        "session_id": session,
        "project": PROJECT,
        "transcript_path": path,
        "tool_calls": 13,
        "ended_at": "2026-12-01T10:00:00+00:00",
        "title": "Ship it",
    }
    row = QueueRow(**{**base, **kw})  # type: ignore[arg-type]  # keyword table of tests
    w.queue.save([*w.queue.rows(), row])
    return row
