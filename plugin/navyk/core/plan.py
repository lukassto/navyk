# SPDX-License-Identifier: MIT
"""A prepared change: everything the writer will do, known before anything is touched."""

from dataclasses import dataclass

from navyk.core.patching import unified_diff


@dataclass(frozen=True)
class FileWrite:
    path: str
    text: str
    before: str | None  # None when the file is new


@dataclass(frozen=True)
class Plan:
    action: str  # create, patch, write_file, memory or archive
    label: str  # the skill or memory name
    target: str
    root: str  # snapshot paths are relative to this folder
    archive_root: str  # where paths created by this plan go on rollback
    writes: tuple[FileWrite, ...] = ()
    moves: tuple[tuple[str, str], ...] = ()
    snapshot_rels: tuple[str, ...] = ()
    created: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    eval_pending: bool = False


def render_diff(plan: Plan) -> str:
    """The change as one unified diff, so the owner sees exactly what would be written."""
    parts = [unified_diff(w.path, w.before, w.text) for w in plan.writes]
    parts += [f"move {source} -> {target}\n" for source, target in plan.moves]
    return "".join(parts)
