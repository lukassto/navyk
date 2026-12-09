# SPDX-License-Identifier: MIT
"""Restore: bring an archived skill back through the writer, never over an existing skill."""

from dataclasses import dataclass

from navyk.app import fsresult
from navyk.app.commit import CommitMeta, commit
from navyk.app.deps import Deps
from navyk.app.rulesets import judge_rules
from navyk.app.skill_plan import SKILL_FILE, valid_name
from navyk.core import frontmatter
from navyk.core.codes import ErrorCode
from navyk.core.models import CLEAN, Provenance
from navyk.core.paths import ProjectPaths, join, project_paths
from navyk.core.plan import FileWrite, Plan
from navyk.core.result import Err, Ok, Result, err
from navyk.core.scan import scan_text


@dataclass(frozen=True)
class Restored:
    ledger_id: int
    date: str  # the archive folder the skill came from
    copies: tuple[str, ...]  # every archive date that holds the name, newest first


def archive_dates(deps: Deps, paths: ProjectPaths, name: str) -> tuple[str, ...]:
    """The archive folders that hold a skill of this name, newest first."""
    dates = [
        d
        for d in deps.fs.list_dir(paths.archive)
        if deps.fs.is_file(join(paths.archive, d, name, SKILL_FILE))
    ]
    return tuple(sorted(dates, reverse=True))


def _texts(deps: Deps, source: str) -> Result[list[tuple[str, str]]]:
    """(relative path, text) of every file of the archived skill."""
    found: list[tuple[str, str]] = []
    for rel in deps.fs.walk_files(source):
        text = fsresult.read(deps.fs, join(source, rel))
        if not isinstance(text, Ok):
            return text
        found.append((rel, text.value))
    return Ok(found)


def _scan_failure(deps: Deps, name: str, files: list[tuple[str, str]]) -> Err | None:
    """Archived text is data like any other: hidden characters or injection phrasing refuse it."""
    rules = judge_rules(deps.settings)
    if not isinstance(rules, Ok):
        return rules
    report = scan_text([text for _, text in files], rules.value.patterns)
    if report.clean:
        return None
    found = [*(f"hidden characters {c}" for c in report.hidden), *report.injections]
    return err(ErrorCode.RESTORE_UNSAFE, name=name, detail="; ".join(found))


def prepare_restore(deps: Deps, paths: ProjectPaths, name: str, date: str) -> Result[Plan]:
    skill_dir = paths.skill(name)
    files = _texts(deps, join(paths.archive, date, name))
    if not isinstance(files, Ok):
        return files
    refused = _scan_failure(deps, name, files.value)
    if refused:
        return refused
    writes = tuple(FileWrite(join(skill_dir, rel), text, None) for rel, text in files.value)
    return Ok(
        Plan(
            "restore",
            name,
            join(skill_dir, SKILL_FILE),
            paths.root,
            paths.archive,
            writes,
            created=(skill_dir,),
        )
    )


def restore(deps: Deps, project: str, name: str) -> Result[Restored]:
    """Copies the newest archived version of a skill back. The archive copy stays."""
    paths = project_paths(project, deps.settings, deps.env.home())
    if not valid_name(deps, name):
        return err(ErrorCode.SKILL_NAME, name=name)
    if deps.fs.exists(paths.skill(name)):
        return err(ErrorCode.RESTORE_EXISTS, name=name)
    dates = archive_dates(deps, paths, name)
    if not dates:
        return err(ErrorCode.RESTORE_MISSING, name=name, archive=paths.archive)
    planned = prepare_restore(deps, paths, name, dates[0])
    if not isinstance(planned, Ok):
        return planned
    taint = _taint(planned.value)
    done = commit(deps, planned.value, CommitMeta(project, Provenance(taint, "", "owner")))
    return Ok(Restored(done.value, dates[0], dates)) if isinstance(done, Ok) else done


def _taint(plan: Plan) -> str:
    """The skill keeps the provenance it was archived with, so a tainted skill stays marked."""
    text = next(w.text for w in plan.writes if w.path == plan.target)
    return frontmatter.parse(text)[0].get("provenance", CLEAN)
