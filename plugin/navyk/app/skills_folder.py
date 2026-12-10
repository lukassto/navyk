# SPDX-License-Identifier: MIT
"""The first run: a project without a skills folder gets one, and the owner is told once."""

from navyk.app import queueing
from navyk.app.deps import Deps
from navyk.core.modes import SHARED_DIR
from navyk.core.paths import project_paths
from navyk.ports.errors import PortError


def ensure(deps: Deps, project: str) -> str:
    """Creates the skills folder when it is missing and returns its path, or an empty string.

    The note is shown once because the folder exists afterwards.
    """
    folder = project_paths(project, deps.settings, deps.env.home()).skills
    if deps.fs.is_dir(folder):
        return ""
    try:
        deps.fs.make_dir(folder, SHARED_DIR)
    except PortError:
        return ""
    return folder


def note_for_here(deps: Deps) -> str:
    """The message for the folder of the current project, or an empty string."""
    created = ensure(deps, queueing.project_of(deps, {}))
    return deps.catalog.msg("skills_folder.created", path=created) if created else ""
