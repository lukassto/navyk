# SPDX-License-Identifier: MIT
"""Prepares a memory fact as a plan: a topic file plus one index line, near-duplicates merged."""

from navyk.app import fsresult
from navyk.app.deps import Deps
from navyk.core import memory
from navyk.core.codes import ErrorCode
from navyk.core.models import Proposal, Provenance
from navyk.core.paths import join, parent, slug
from navyk.core.plan import FileWrite, Plan
from navyk.core.result import Ok, Result, err

INDEX = "MEMORY.md"


def memory_dir(deps: Deps, project: str) -> str:
    """Claude Code keys memory by the git repository root, else by the project folder."""
    git = deps.settings.string("memory.git_command")
    top = deps.runner.run(
        [git, "-C", project, "rev-parse", "--show-toplevel"], project, deps.env.all(), 10
    )
    root = top.stdout.strip() if top.returncode == 0 and top.stdout.strip() else project
    return join(deps.paths.projects, slug(root), deps.settings.string("paths.memory_subdir"))


def _existing(deps: Deps, folder: str) -> dict[str, str]:
    facts: dict[str, str] = {}
    for name in deps.fs.list_dir(folder):
        if name.endswith(".md") and name != INDEX:
            text = fsresult.read(deps.fs, join(folder, name))
            if isinstance(text, Ok):
                facts[name] = text.value
    return facts


def prepare_memory(deps: Deps, project: str, p: Proposal, prov: Provenance) -> Result[Plan]:
    folder = memory_dir(deps, project)
    description = memory.clean_description(p.description)
    twin = memory.find_twin(
        _existing(deps, folder),
        p.memory_type,
        description,
        deps.settings.ratio("memory.similarity"),
    )
    name = twin or p.skill
    extra = {"origin": "navyk", "provenance": prov.taint}
    if prov.session:
        extra["source_session"] = prov.session
    text = memory.render_fact(name, description, p.memory_type, p.text, extra)
    fact_path, index_path = join(folder, f"{name}.md"), join(folder, INDEX)
    index_before = fsresult.read(deps.fs, index_path) if deps.fs.is_file(index_path) else Ok(None)
    if not isinstance(index_before, Ok):
        return index_before
    index = memory.update_index(
        index_before.value or "",
        name,
        description,
        deps.settings.number("memory.index_max_lines"),
        deps.settings.number("memory.index_max_bytes"),
    )
    if not isinstance(index, Ok):
        return index
    fact_before = fsresult.read(deps.fs, fact_path) if deps.fs.is_file(fact_path) else Ok(None)
    if not isinstance(fact_before, Ok):
        return fact_before
    if fact_before.value is not None and not memory.is_navyk_fact(fact_before.value):
        return err(ErrorCode.MEMORY_HAND_WRITTEN, name=name)
    writes = (
        FileWrite(fact_path, text, fact_before.value),
        FileWrite(index_path, index.value, index_before.value),
    )
    rels = tuple(
        n
        for n, before in ((f"{name}.md", fact_before.value), (INDEX, index_before.value))
        if before is not None
    )
    created = tuple(w.path for w in writes if w.before is None)
    archive = join(parent(folder), deps.settings.string("paths.memory_archive_dir"))
    return Ok(
        Plan(
            "memory", name, fact_path, folder, archive, writes, snapshot_rels=rels, created=created
        )
    )
