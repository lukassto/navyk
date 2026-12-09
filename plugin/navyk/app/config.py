# SPDX-License-Identifier: MIT
"""Loading the defaults, the user's config.toml and the message catalog."""

import tomllib
from dataclasses import dataclass

from navyk.app import fsresult
from navyk.app.rulesets import pattern_failure
from navyk.core.codes import ErrorCode
from navyk.core.messages import Catalog
from navyk.core.paths import StatePaths, join, state_paths
from navyk.core.pyversion import Version, parse_floor
from navyk.core.result import Ok, Result, err
from navyk.core.settings import Settings, merge_settings
from navyk.ports.env import Environment
from navyk.ports.filesystem import FileSystem

DEFAULTS = "navyk/config/defaults.toml"
MESSAGES = "navyk/messages/en.toml"
# Shared with the guard of the entry scripts, which reads the same file on old interpreters.
PYTHON_FLOOR = "python-floor.txt"


@dataclass(frozen=True)
class Loaded:
    settings: Settings
    paths: StatePaths


def resolve_home(env: Environment, defaults: Settings) -> str:
    """NAVYK_HOME relocates everything. Otherwise the home is below the user's home folder."""
    override = env.get(defaults.string("env.home"))
    return override or join(env.home(), defaults.string("paths.home_default"))


def resolve_projects(env: Environment, defaults: Settings, home: str) -> str:
    explicit = env.get(defaults.string("env.projects"))
    if explicit:
        return explicit
    if env.get(defaults.string("env.home")):
        return join(home, defaults.string("paths.projects_name"))
    return join(env.home(), defaults.string("paths.projects_default"))


def load_catalog(fs: FileSystem, plugin_root: str) -> Result[Catalog]:
    text = fsresult.read(fs, join(plugin_root, MESSAGES))
    if not isinstance(text, Ok):
        return text
    try:
        return Ok(Catalog(tomllib.loads(text.value)))
    except tomllib.TOMLDecodeError as error:
        return err(ErrorCode.CONFIG_INVALID, detail=f"messages: {error}")


def load_floor(fs: FileSystem, plugin_root: str) -> Result[Version]:
    text = fsresult.read(fs, join(plugin_root, PYTHON_FLOOR))
    return text if not isinstance(text, Ok) else parse_floor(text.value)


def load_config(fs: FileSystem, env: Environment, plugin_root: str) -> Result[Loaded]:
    """The defaults overridden by `config.toml` in the navyk home, and the derived paths."""
    defaults_text = fsresult.read(fs, join(plugin_root, DEFAULTS))
    if not isinstance(defaults_text, Ok):
        return defaults_text
    base = merge_settings(defaults_text.value, None)
    if not isinstance(base, Ok):
        return base
    home = resolve_home(env, base.value)
    config_path = join(home, base.value.string("files.config"))
    user = fsresult.read(fs, config_path) if fs.is_file(config_path) else Ok(None)
    if not isinstance(user, Ok):
        return user
    merged = merge_settings(defaults_text.value, user.value)
    if not isinstance(merged, Ok):
        return merged
    invalid = pattern_failure(merged.value)
    if invalid:
        return invalid
    projects = resolve_projects(env, merged.value, home)
    return Ok(Loaded(merged.value, state_paths(home, projects, merged.value)))
