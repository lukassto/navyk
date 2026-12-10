# SPDX-License-Identifier: MIT
"""First-time setup: a commented config.toml, never overwriting one that exists."""

from dataclasses import dataclass

from navyk.app import fsresult, permissions, queueing, skills_folder
from navyk.app.config import DEFAULTS
from navyk.app.deps import Deps
from navyk.core.modes import PRIVATE_FILE
from navyk.core.paths import join
from navyk.core.result import Ok, Result
from navyk.core.setupfile import commented_defaults


@dataclass(frozen=True)
class SetupOutcome:
    path: str
    created: bool
    skills_folder: str = ""  # set when this run made the skills folder
    tightened: int = 0  # state files and folders that others could write to and no longer can


def run_setup(deps: Deps) -> Result[SetupOutcome]:
    path = deps.paths.config
    tightened = permissions.tighten(deps)
    folder = skills_folder.ensure(deps, queueing.project_of(deps, {}))
    if deps.fs.exists(path):
        return Ok(SetupOutcome(path, created=False, skills_folder=folder, tightened=tightened))
    defaults = fsresult.read(deps.fs, join(deps.plugin_root, DEFAULTS))
    if not isinstance(defaults, Ok):
        return defaults
    text = commented_defaults(defaults.value, deps.catalog.msg("setup.header"))
    written = fsresult.write(deps.fs, path, text, PRIVATE_FILE)
    return (
        Ok(SetupOutcome(path, created=True, skills_folder=folder, tightened=tightened))
        if isinstance(written, Ok)
        else written
    )
