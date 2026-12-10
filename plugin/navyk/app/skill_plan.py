# SPDX-License-Identifier: MIT
"""Prepares skill changes as plans. Every confinement, ownership and lint check lives here."""

import re

from navyk.app import fsresult
from navyk.app.deps import Deps
from navyk.app.rulesets import lint_limits
from navyk.core import frontmatter
from navyk.core.codes import ErrorCode
from navyk.core.curate import ORIGIN
from navyk.core.lint import NAME, lint_skill
from navyk.core.models import EvalCase, Proposal, Provenance
from navyk.core.patching import apply_patch
from navyk.core.paths import ProjectPaths, is_normalised, join, project_paths, safe_relative, within
from navyk.core.plan import FileWrite, Plan
from navyk.core.result import Err, Ok, Result, err

SUPPORT_DIRS = ("references", "templates", "scripts", "evals", "assets")
SKILL_FILE = "SKILL.md"
_CASE_SLUG = re.compile(r"[^a-z0-9-]")


def valid_name(deps: Deps, name: str) -> bool:
    return bool(NAME.match(name)) and len(name) <= deps.settings.number("lint.name_max")


def _rel(project: str, path: str) -> str:
    return path.removeprefix(project.rstrip("/") + "/")


def _confined(deps: Deps, paths: ProjectPaths, skill_dir: str) -> bool:
    """A skill folder that is a symbolic link out of the skills folder is refused."""
    return within(deps.fs.resolve(paths.skills), deps.fs.resolve(skill_dir))


def _case_files(skill_dir: str, cases: tuple[EvalCase, ...]) -> list[FileWrite]:
    writes: list[FileWrite] = []
    for index, case in enumerate(cases):
        slug = _CASE_SLUG.sub("-", case.name.lower()).strip("-")[:40] or f"case-{index}"
        base = join(skill_dir, "evals", slug)
        # Only the Skill tool: with file access the model reads the project's own rule and the
        # arms tie, so a convention the skill carries could never show a gain.
        prompt = f"---\nmax_turns: 6\nallowed_tools: [Skill]\n---\n\n{case.prompt}\n"
        grader = f"---\ntype: llm\nweight: 1\n---\n\n{case.criteria}\n"
        writes.append(FileWrite(join(base, "prompt.md"), prompt, None))
        writes.append(FileWrite(join(base, "graders", "criteria.md"), grader, None))
    return writes


def _lint(deps: Deps, name: str, skill_md: str, files: list[str]) -> Err | None:
    errors = [
        str(f)
        for f in lint_skill(name, skill_md, files, lint_limits(deps.settings, deps.catalog))
        if f.level == "error"
    ]
    return err(ErrorCode.LINT_FAILED, detail="; ".join(errors)) if errors else None


def _warnings(deps: Deps, name: str, skill_md: str, files: list[str]) -> tuple[str, ...]:
    found = lint_skill(name, skill_md, files, lint_limits(deps.settings, deps.catalog))
    return tuple(str(f) for f in found if f.level == "warn")


def _stamped(deps: Deps, text: str, prov: Provenance) -> Result[str]:
    """The new skill text with provenance keys set by navyk. Keys from the model are overwritten."""
    items = {"origin": ORIGIN, "created": deps.today(), "provenance": prov.taint}
    if prov.session:
        items["source_session"] = prov.session
    for key, value in items.items():
        done = frontmatter.set_key(text, key, value)
        if not isinstance(done, Ok):
            return done
        text = done.value
    return Ok(text)


def _prepare_create(deps: Deps, paths: ProjectPaths, p: Proposal, prov: Provenance) -> Result[Plan]:
    skill_dir = paths.skill(p.skill)
    if deps.fs.exists(skill_dir):
        return err(ErrorCode.SKILL_EXISTS, name=p.skill)
    stamped = _stamped(deps, p.text, prov)
    if not isinstance(stamped, Ok):
        return stamped
    writes = [
        FileWrite(join(skill_dir, SKILL_FILE), stamped.value, None),
        *_case_files(skill_dir, p.eval_cases),
    ]
    names = [_rel(skill_dir, w.path) for w in writes]
    failure = _lint(deps, p.skill, stamped.value, names)
    if failure:
        return failure
    pending = bool(p.eval_cases) and deps.settings.string("policy.evals") != "off"
    return Ok(
        Plan(
            "create",
            p.skill,
            writes[0].path,
            paths.root,
            paths.archive,
            tuple(writes),
            created=(skill_dir,),
            warnings=_warnings(deps, p.skill, stamped.value, names),
            eval_pending=pending,
        )
    )


def _owned(deps: Deps, skill_dir: str, name: str) -> Result[str]:
    """The SKILL.md text of a skill navyk may change, or why it may not."""
    if not deps.fs.is_file(join(skill_dir, SKILL_FILE)):
        return err(ErrorCode.SKILL_MISSING, name=name)
    text = fsresult.read(deps.fs, join(skill_dir, SKILL_FILE))
    if not isinstance(text, Ok):
        return text
    meta, _ = frontmatter.parse(text.value)
    if meta.get("origin") != ORIGIN:
        return err(ErrorCode.SKILL_HAND_WRITTEN, name=name)
    if meta.get("pinned") == "true" or meta.get("locked") == "true":
        return err(ErrorCode.SKILL_PROTECTED, name=name)
    return text


def _target_file(deps: Deps, skill_dir: str, rel: str) -> str | None:
    """The file a patch or support write may touch, or None for a path outside the allowed ones.

    The lexical rules come first. Then the target is resolved, so a support folder or a file that
    is a symbolic link out of the skill folder is refused too.
    """
    if not is_normalised(rel):  # `references/../SKILL.md` must not pass for a support file
        return None
    if rel != SKILL_FILE and not (
        safe_relative(rel)
        and rel.split("/", maxsplit=1)[0] in SUPPORT_DIRS
        and within(skill_dir, join(skill_dir, rel))
    ):
        return None
    target = join(skill_dir, rel)
    return target if within(deps.fs.resolve(skill_dir), deps.fs.resolve(target)) else None


def _patch_text(p: Proposal, before: str) -> Result[str]:
    """The patched text. A patch may not rewrite keys that navyk alone sets, like `provenance`."""
    patched = apply_patch(before, p.old, p.new)
    if not isinstance(patched, Ok) or p.file != SKILL_FILE:
        return patched
    changed = frontmatter.changed_protected(before, patched.value)
    return err(ErrorCode.SKILL_PROTECTED_KEY, key=changed) if changed else patched


def _patched(
    deps: Deps, skill_dir: str, p: Proposal, skill_md: str, prov: Provenance
) -> Result[tuple[list[FileWrite], str]]:
    """The writes of a patch and the resulting SKILL.md. Taint is sticky on the skill."""
    target = _target_file(deps, skill_dir, p.file)
    if target is None or not deps.fs.is_file(target):
        return err(ErrorCode.SKILL_PATH, path=p.file)
    before = fsresult.read(deps.fs, target)
    if not isinstance(before, Ok):
        return before
    patched = _patch_text(p, before.value)
    if not isinstance(patched, Ok):
        return patched
    writes = [FileWrite(target, patched.value, before.value)]
    new_md = patched.value if p.file == SKILL_FILE else skill_md
    if not prov.tainted or frontmatter.parse(new_md)[0].get("provenance") == prov.taint:
        return Ok((writes, new_md))
    marked = frontmatter.set_key(new_md, "provenance", prov.taint)
    if not isinstance(marked, Ok):
        return marked
    stamped = FileWrite(join(skill_dir, SKILL_FILE), marked.value, skill_md)
    support = writes if p.file != SKILL_FILE else []
    return Ok(([stamped, *support], marked.value))


def _prepare_patch(deps: Deps, paths: ProjectPaths, p: Proposal, prov: Provenance) -> Result[Plan]:
    skill_dir = paths.skill(p.skill)
    skill_md = _owned(deps, skill_dir, p.skill)
    if not isinstance(skill_md, Ok):
        return skill_md
    patched = _patched(deps, skill_dir, p, skill_md.value, prov)
    if not isinstance(patched, Ok):
        return patched
    writes, new_md = patched.value
    files = deps.fs.walk_files(skill_dir)
    failure = _lint(deps, p.skill, new_md, files)
    if failure:
        return failure
    return Ok(
        Plan(
            "patch",
            p.skill,
            writes[-1].path,
            paths.root,
            paths.archive,
            tuple(writes),
            snapshot_rels=(_rel(paths.root, skill_dir),),
            warnings=_warnings(deps, p.skill, new_md, files),
        )
    )


def _prepare_write_file(deps: Deps, paths: ProjectPaths, p: Proposal) -> Result[Plan]:
    skill_dir = paths.skill(p.skill)
    owned = _owned(deps, skill_dir, p.skill)
    if not isinstance(owned, Ok):
        return owned
    target = _target_file(deps, skill_dir, p.file)
    if target is None or p.file == SKILL_FILE:
        return err(ErrorCode.SKILL_PATH, path=p.file)
    old = fsresult.read(deps.fs, target) if deps.fs.is_file(target) else Ok(None)
    if not isinstance(old, Ok):
        return old
    created = () if old.value is not None else (target,)
    return Ok(
        Plan(
            "write_file",
            p.skill,
            target,
            paths.root,
            paths.archive,
            (FileWrite(target, p.text, old.value),),
            snapshot_rels=(_rel(paths.root, skill_dir),),
            created=created,
        )
    )


def prepare_archive(deps: Deps, project: str, name: str) -> Result[Plan]:
    paths = project_paths(project, deps.settings, deps.env.home())
    skill_dir = paths.skill(name)
    owned = _owned(deps, skill_dir, name)
    if not isinstance(owned, Ok):
        if owned.failure.code is ErrorCode.SKILL_MISSING:
            return owned
        return err(ErrorCode.ARCHIVE_FORBIDDEN, name=name)
    target = join(paths.archive, deps.today(), name)
    suffix = 1
    while deps.fs.exists(target):
        suffix += 1
        target = join(paths.archive, deps.today(), f"{name}-{suffix}")
    return Ok(
        Plan(
            "archive",
            name,
            skill_dir,
            paths.root,
            paths.archive,
            moves=((skill_dir, target),),
            snapshot_rels=(_rel(paths.root, skill_dir),),
        )
    )


def _guard(deps: Deps, paths: ProjectPaths, p: Proposal) -> Err | None:
    if not valid_name(deps, p.skill):
        return err(ErrorCode.SKILL_NAME, name=p.skill)
    skill_dir = paths.skill(p.skill)
    if deps.fs.exists(skill_dir) and not _confined(deps, paths, skill_dir):
        return err(ErrorCode.SKILL_PATH, path=skill_dir)
    return None


def prepare_skill(deps: Deps, project: str, p: Proposal, prov: Provenance) -> Result[Plan]:
    """The plan for a skill proposal of any kind, or the reason it cannot be done."""
    paths = project_paths(project, deps.settings, deps.env.home())
    refused = _guard(deps, paths, p)
    if refused:
        return refused
    if p.kind == "create":
        return _prepare_create(deps, paths, p, prov)
    if p.kind == "patch":
        return _prepare_patch(deps, paths, p, prov)
    if p.kind == "write_file":
        return _prepare_write_file(deps, paths, p)
    return prepare_archive(deps, project, p.skill)
