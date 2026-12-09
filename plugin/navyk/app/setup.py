# SPDX-License-Identifier: MIT
"""First-time setup: a commented config.toml, never overwriting one that exists."""

from dataclasses import dataclass

from navyk.app import fsresult, queueing, skills_folder
from navyk.app.config import DEFAULTS
from navyk.app.deps import Deps
from navyk.core.paths import join
from navyk.core.result import Ok, Result
from navyk.core.setupfile import commented_defaults


@dataclass(frozen=True)
class SetupOutcome:
    path: str
    created: bool
    skills_folder: str = ""  # set when this run made the skills folder


def run_setup(deps: Deps) -> Result[SetupOutcome]:
    path = deps.paths.config
    folder = skills_folder.ensure(deps, queueing.project_of(deps, {}))
    if deps.fs.exists(path):
        return Ok(SetupOutcome(path, created=False, skills_folder=folder))
    defaults = fsresult.read(deps.fs, join(deps.plugin_root, DEFAULTS))
    if not isinstance(defaults, Ok):
        return defaults
    text = commented_defaults(defaults.value, deps.catalog.msg("setup.header"))
    written = fsresult.write(deps.fs, path, text)
    return (
        Ok(SetupOutcome(path, created=True, skills_folder=folder))
        if isinstance(written, Ok)
        else written
    )
