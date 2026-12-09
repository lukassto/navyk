# SPDX-License-Identifier: MIT
"""The skills of a project, with their provenance and how they were used."""

from dataclasses import replace
from datetime import date

from navyk.app import fsresult, problems
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.frontmatter import parse
from navyk.core.models import CLEAN, SkillInfo
from navyk.core.paths import join, project_paths, slug
from navyk.core.problem import SKIPPED
from navyk.core.result import Ok, err
from navyk.core.usage import recent_count, reused_after, skill_hits, start_date

_SKILL = "SKILL.md"
_OVERVIEW_DESCRIPTION = 160


def list_skills(deps: Deps, project: str) -> list[SkillInfo]:
    """Folders with a SKILL.md, plus flat `.md` files, which Claude Code does not discover."""
    root = project_paths(project, deps.settings, deps.env.home()).skills
    found: list[SkillInfo] = []
    for name in deps.fs.list_dir(root):
        path = join(root, name)
        if name.startswith("."):
            continue
        if deps.fs.is_file(join(path, _SKILL)):
            text = fsresult.read(deps.fs, join(path, _SKILL))
            meta = parse(text.value)[0] if isinstance(text, Ok) else {}
            if not meta:
                problems.record(
                    deps,
                    "review",
                    err(ErrorCode.SKILL_UNREADABLE, name=name).failure,
                    subject=name,
                    outcome=SKIPPED,
                    once=True,
                )
            found.append(
                SkillInfo(
                    name=name,
                    path=join(path, _SKILL),
                    description=meta.get("description", ""),
                    origin=meta.get("origin", ""),
                    provenance=meta.get("provenance", CLEAN),
                    created=meta.get("created", ""),
                    pinned=meta.get("pinned") == "true",
                    locked=meta.get("locked") == "true",
                )
            )
        elif name.endswith(".md") and deps.fs.is_file(path):
            found.append(SkillInfo(name=name.removesuffix(".md"), path=path, flat=True))
    return found


def overview(skills: list[SkillInfo]) -> list[str]:
    """One line per skill for the reviewer, so it patches what exists before it creates."""
    return [
        f"- {s.name} ({'agent-made' if s.origin == 'navyk' else 'hand-written'}): "
        f"{s.description[:_OVERVIEW_DESCRIPTION]}"
        for s in skills
        if not s.flat
    ]


def _transcripts(deps: Deps, project: str) -> list[tuple[bool, str]]:
    """(is a main session, path) of every transcript of the project or of a folder below it.

    Subagent transcripts live in a subfolder of the session. They count as use, not as a session.
    """
    prefix = slug(project)
    found: list[tuple[bool, str]] = []
    for folder in deps.fs.list_dir(deps.paths.projects):
        if not folder.startswith(prefix):
            continue
        base = join(deps.paths.projects, folder)
        found.extend(
            ("/" not in rel, join(base, rel))
            for rel in deps.fs.walk_files(base)
            if rel.endswith(".jsonl")
        )
    return found


def _patch_times(deps: Deps, project: str) -> dict[str, list[str]]:
    """When each skill of the project was patched, from the ledger."""
    found: dict[str, list[str]] = {}
    for entry in deps.ledger.entries():
        if entry.get("action") == "patch" and entry.get("project") == project:
            found.setdefault(str(entry.get("label")), []).append(str(entry.get("at") or ""))
    return found


def with_usage(
    deps: Deps, project: str, skills: list[SkillInfo]
) -> tuple[list[SkillInfo], list[str]]:
    """Skills with use signals, and the start date of every main session.

    Uses come from the transcripts (Skill calls, slash commands, reads of the skill file),
    patches from the ledger. A skill counts as reused when a use is newer than its last patch.
    """
    stamps: dict[str, list[str]] = {}
    starts: list[str] = []
    for is_main, path in _transcripts(deps, project):
        text = fsresult.read(deps.fs, path)
        if not isinstance(text, Ok):
            continue
        lines = text.value.splitlines()
        if is_main:
            starts.append(start_date(lines))
        for name, stamp in skill_hits(lines):
            stamps.setdefault(name, []).append(stamp)
    patched = _patch_times(deps, project)
    today, window = deps.clock.now().date(), deps.settings.number("curator.usage_window_days")
    return [
        _signals(s, stamps.get(s.name, []), patched.get(s.name, []), today, window) for s in skills
    ], sorted(d for d in starts if d)


def _signals(
    skill: SkillInfo, uses: list[str], patches: list[str], today: date, window: int
) -> SkillInfo:
    last = max(uses, default="")
    newest = max(patches, default="")
    return replace(
        skill,
        uses=len(uses),
        last_used=last[:10],
        recent_uses=recent_count(uses, today, window),
        patches=len(patches),
        last_patched=newest,
        reused_after_patch=reused_after(uses, newest) if patches else None,
    )
