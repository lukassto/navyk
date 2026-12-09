# SPDX-License-Identifier: MIT
"""Adopting a hand-written skill: mark it as navyk-managed through the writer, or release it.

Only a snapshot, a plan and a ledger entry are involved, so `navyk rollback` undoes either step.
"""

from navyk.app import fsresult
from navyk.app.audit import audit_dir, is_link
from navyk.app.commit import CommitMeta, commit
from navyk.app.deps import Deps
from navyk.app.skill_plan import SKILL_FILE, valid_name
from navyk.core import adopt as rules
from navyk.core import frontmatter
from navyk.core.codes import ErrorCode
from navyk.core.curate import ORIGIN
from navyk.core.models import CLEAN, Provenance
from navyk.core.paths import ProjectPaths, join, project_paths, within
from navyk.core.plan import FileWrite, Plan
from navyk.core.result import Err, Ok, Result, err

_SOURCE = "adopt"


def _target(deps: Deps, paths: ProjectPaths, name: str) -> Result[tuple[str, str, dict[str, str]]]:
    """The skill folder, its SKILL.md text and its frontmatter, after the common refusals."""
    if not valid_name(deps, name):
        return err(ErrorCode.SKILL_NAME, name=name)
    skill_dir = paths.skill(name)
    md = join(skill_dir, SKILL_FILE)
    if not deps.fs.is_file(md):
        return err(ErrorCode.SKILL_MISSING, name=name)
    # The folder and the file must be real: a link could point the write anywhere.
    linked = is_link(deps, paths.skills, name) or not within(
        deps.fs.resolve(skill_dir), deps.fs.resolve(md)
    )
    if linked:
        return err(ErrorCode.SKILL_SYMLINK, name=name)
    text = fsresult.read(deps.fs, md)
    if not isinstance(text, Ok):
        return text
    meta = frontmatter.parse(text.value)[0]
    if meta.get("pinned") == "true" or meta.get("locked") == "true":
        return err(ErrorCode.SKILL_PROTECTED, name=name)
    return Ok((skill_dir, text.value, meta))


def _plan(
    paths: ProjectPaths, name: str, skill_dir: str, before: str, after: str, action: str
) -> Plan:
    md = join(skill_dir, SKILL_FILE)
    rel = skill_dir.removeprefix(paths.root.rstrip("/") + "/")
    return Plan(
        action,
        name,
        md,
        paths.root,
        paths.archive,
        (FileWrite(md, after, before),),
        snapshot_rels=(rel,),
    )


def _blocked(deps: Deps, project: str, name: str) -> Err | None:
    """Hidden characters, secrets and lint errors in the skill stop the adoption.

    Injection phrasing does not: the owner wrote the text, and later patches are scanned alone.
    """
    paths = project_paths(project, deps.settings, deps.env.home())
    audited = audit_dir(deps, paths.skills, name)
    if not isinstance(audited, Ok):
        return audited
    found = audited.value
    if found.hidden:
        return err(ErrorCode.SCAN_HIDDEN_CHARS, chars=", ".join(found.hidden))
    if found.secrets:
        return err(ErrorCode.SCAN_SECRET, count=found.secrets)
    if found.lint_errors:
        return err(ErrorCode.LINT_FAILED, detail="; ".join(found.lint_errors))
    return None


def adopt(deps: Deps, project: str, name: str) -> Result[int]:
    paths = project_paths(project, deps.settings, deps.env.home())
    target = _target(deps, paths, name)
    if not isinstance(target, Ok):
        return target
    skill_dir, text, meta = target.value
    if "origin" in meta:
        return err(ErrorCode.SKILL_MANAGED, name=name)
    blocked = _blocked(deps, project, name)
    if blocked:
        return blocked
    stamped = rules.adopted_text(text, deps.today())
    if not isinstance(stamped, Ok):
        return stamped
    plan = _plan(paths, name, skill_dir, text, stamped.value, "adopt")
    return commit(
        deps, plan, CommitMeta(project, Provenance(CLEAN, "", _SOURCE), approved_by="owner")
    )


def unadopt(deps: Deps, project: str, name: str) -> Result[int]:
    paths = project_paths(project, deps.settings, deps.env.home())
    target = _target(deps, paths, name)
    if not isinstance(target, Ok):
        return target
    skill_dir, text, meta = target.value
    if meta.get("origin") != ORIGIN or "adopted" not in meta:
        return err(ErrorCode.SKILL_NOT_ADOPTED, name=name)
    plan = _plan(paths, name, skill_dir, text, rules.released_text(text), "unadopt")
    return commit(
        deps, plan, CommitMeta(project, Provenance(CLEAN, "", _SOURCE), approved_by="owner")
    )
