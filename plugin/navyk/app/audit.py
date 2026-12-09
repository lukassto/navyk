# SPDX-License-Identifier: MIT
"""`navyk audit`: a read-only, advisory scan of skills folders. It never writes anything."""

import posixpath
from dataclasses import dataclass, replace

from navyk.app import fsresult
from navyk.app.deps import Deps
from navyk.app.rulesets import lint_limits
from navyk.core.audit import (
    BINARY,
    SKILL_FILE,
    SYMLINK,
    TOO_LARGE,
    TOO_MANY,
    SkillAudit,
    audit_skill,
    safe_name,
)
from navyk.core.codes import ErrorCode
from navyk.core.lint import flat_file
from navyk.core.paths import join, project_paths
from navyk.core.result import Ok, Result, err
from navyk.core.scan import compile_patterns


@dataclass(frozen=True)
class FolderAudit:
    path: str  # safe to print
    found: bool
    skills: tuple[SkillAudit, ...] = ()


@dataclass(frozen=True)
class Report:
    folders: tuple[FolderAudit, ...]

    @property
    def skills(self) -> tuple[SkillAudit, ...]:
        return tuple(s for f in self.folders for s in f.skills)


def is_link(deps: Deps, folder: str, name: str) -> bool:
    """A skill folder whose real place differs from where the skills folder says it is."""
    return deps.fs.resolve(join(folder, name)) != join(deps.fs.resolve(folder), name)


def audit_dir(deps: Deps, folder: str, name: str) -> Result[SkillAudit]:
    """Scans one skill folder. A link is reported and never read."""
    s = deps.settings
    shown = safe_name(name, s.number("audit.name_chars"))
    if is_link(deps, folder, name):
        return Ok(SkillAudit(shown, skipped=(SYMLINK,)))
    injection = compile_patterns(s.words("scan.injection_patterns"))
    secrets = compile_patterns(s.words("recall.redact_patterns"))
    if not isinstance(injection, Ok):
        return injection
    if not isinstance(secrets, Ok):
        return secrets
    root = join(folder, name)
    names = deps.fs.walk_files(root)
    texts: dict[str, str] = {}
    skipped: list[str] = []
    if len(names) > s.number("audit.max_files"):
        skipped.append(TOO_MANY)
    for rel in names[: s.number("audit.max_files")]:
        size = deps.fs.size(join(root, rel)) or 0
        if size > s.number("audit.max_file_bytes"):
            skipped.append(TOO_LARGE)
            continue
        text = fsresult.read(deps.fs, join(root, rel))
        if not isinstance(text, Ok) or "\x00" in text.value:
            skipped.append(BINARY)
            continue
        texts[rel] = text.value
    found = audit_skill(
        name, texts, skipped, injection.value, secrets.value, lint_limits(s, deps.catalog)
    )
    return Ok(replace(found, name=shown))


def _flat(deps: Deps, name: str) -> SkillAudit:
    """A loose `.md` file in the skills folder: Claude Code does not discover it."""
    shown = safe_name(name, deps.settings.number("audit.name_chars"))
    return SkillAudit(shown, files=1, lint_warnings=(flat_file(name).rule,))


def audit_folder(deps: Deps, folder: str, only: str = "") -> Result[FolderAudit]:
    """The skills of a folder, or just `only` when the owner named one skill folder."""
    shown = safe_name(folder, deps.settings.number("audit.name_chars") * 2)
    if not deps.fs.is_dir(folder):
        return Ok(FolderAudit(shown, found=False))
    skills: list[SkillAudit] = []
    for name in [only] if only else deps.fs.list_dir(folder):
        path = join(folder, name)
        if name.startswith("."):
            continue
        if deps.fs.is_dir(path) and deps.fs.is_file(join(path, SKILL_FILE)):
            done = audit_dir(deps, folder, name)
            if not isinstance(done, Ok):
                return done
            skills.append(done.value)
        elif name.endswith(".md") and deps.fs.is_file(path):
            skills.append(_flat(deps, name))
    return Ok(FolderAudit(shown, found=True, skills=tuple(skills)))


def _targets(deps: Deps, project: str, target: str | None) -> Result[list[tuple[str, str]]]:
    """(folder, one skill name or empty) pairs to audit."""
    if target is None:
        home = deps.env.home()
        user = deps.settings.string("audit.user_folder")
        user = home + user[1:] if user.startswith("~") else user
        mine = project_paths(project, deps.settings, home).skills
        unique = {deps.fs.resolve(f): f for f in (mine, user)}
        return Ok([(f, "") for f in unique.values()])
    path = posixpath.normpath(target if target.startswith("/") else join(deps.env.cwd(), target))
    if not deps.fs.is_dir(path):
        return err(ErrorCode.AUDIT_PATH, path=safe_name(target, 200))
    if deps.fs.is_file(join(path, SKILL_FILE)):
        return Ok([(posixpath.dirname(path), posixpath.basename(path))])
    return Ok([(path, "")])


def audit(deps: Deps, project: str, target: str | None) -> Result[Report]:
    targets = _targets(deps, project, target)
    if not isinstance(targets, Ok):
        return targets
    done: list[FolderAudit] = []
    for folder, only in targets.value:
        report = audit_folder(deps, folder, only)
        if not isinstance(report, Ok):
            return report
        done.append(report.value)
    return Ok(Report(tuple(done)))
