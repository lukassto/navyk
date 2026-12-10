# SPDX-License-Identifier: MIT
"""Permissions of the state folders: find what others can write to, and tighten it."""

import posixpath

from navyk.app.deps import Deps
from navyk.core.modes import PRIVATE_DIR, PRIVATE_FILE, too_open
from navyk.core.paths import within
from navyk.ports.errors import PortError


def _roots(deps: Deps) -> list[str]:
    """The state home and, when it lies elsewhere, the drafts folder."""
    home, drafts = deps.paths.home, deps.paths.drafts
    return [home] if within(home, drafts) else [home, drafts]


def _entries(deps: Deps, root: str) -> list[tuple[str, bool]]:
    """Every file and folder below `root` as (path, is_folder), the root included."""
    if not deps.fs.is_dir(root):
        return []
    folders = {root}
    found: list[tuple[str, bool]] = []
    for rel in deps.fs.walk_files(root):
        path = posixpath.join(root, rel)
        found.append((path, False))
        parent = posixpath.dirname(path)
        while parent not in folders and within(root, parent):
            folders.add(parent)
            parent = posixpath.dirname(parent)
    return [*((f, True) for f in sorted(folders)), *found]


def open_paths(deps: Deps) -> list[tuple[str, int, bool]]:
    """Files and folders that the group or the world may write to: (path, mode, is_folder)."""
    found: list[tuple[str, int, bool]] = []
    for root in _roots(deps):
        for path, is_folder in _entries(deps, root):
            mode = deps.fs.mode_of(path)
            if mode is not None and too_open(mode):
                found.append((path, mode, is_folder))
    return found


def tighten(deps: Deps) -> int:
    """Makes every open file private to the owner. Returns how many were changed."""
    changed = 0
    for path, _mode, is_folder in open_paths(deps):
        try:
            deps.fs.set_mode(path, PRIVATE_DIR if is_folder else PRIVATE_FILE)
        except PortError:
            continue
        changed += 1
    return changed


def lines(deps: Deps) -> list[str]:
    """Doctor lines: a warning per open path (the first few), then one line to fix them."""
    found = open_paths(deps)
    if not found:
        return []
    msg = deps.catalog.msg
    shown = int(deps.settings.number("state.open_listed"))
    out = [msg("doctor.open_mode", path=p, mode=f"{m:04o}") for p, m, _ in found[:shown]]
    if len(found) > shown:
        out.append(msg("doctor.open_more", count=len(found) - shown))
    out.append(msg("doctor.open_fix", folder=" ".join(_roots(deps))))
    return out
