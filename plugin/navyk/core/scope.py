# SPDX-License-Identifier: MIT
"""The local scope: folders whose files count as local when a session reads them."""

import posixpath
from collections.abc import Sequence

from navyk.core.paths import parent

PARENT = "parent"
NONE = "none"


def scope_roots(
    mode: str, project: str, homes: Sequence[str], extra: Sequence[str]
) -> tuple[str, ...]:
    """The local roots for a mode. `project` and `homes` are resolved, `extra` is expanded.

    A parent that is the filesystem root or a home folder is too wide, so the scope falls back to
    the project. `none` has no local roots at all, not even the extra ones.
    """
    if mode == NONE:
        return ()
    roots = list(extra)
    if mode == PARENT:
        up = parent(project)
        wide = {"", posixpath.sep, *map(posixpath.normpath, homes)}
        if up not in wide and posixpath.normpath(project) not in wide:
            roots.insert(0, up)
    return tuple(dict.fromkeys(roots))
