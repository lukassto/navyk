# SPDX-License-Identifier: MIT
"""Loading the defaults, the user's config.toml and the message catalog."""

import tomllib
from dataclasses import dataclass

from navyk.app import fsresult
from navyk.app.rulesets import pattern_failure
from navyk.core.codes import ErrorCode
from navyk.core.messages import Catalog
from navyk.core.paths import StatePaths, has_component, join, state_paths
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


def _state_drafts(env: Environment, s: Settings) -> str:
    """`$XDG_STATE_HOME/navyk/drafts`, else `~/.local/state/navyk/drafts`."""
    xdg = env.get(s.string("env.xdg_state"))
    if xdg and xdg.startswith("/"):
        return join(xdg, s.string("paths.drafts_xdg"))
    return join(env.home(), s.string("paths.drafts_default"))


def resolve_drafts(fs: FileSystem, env: Environment, settings: Settings, home: str) -> Result[str]:
    """The drafts folder as the reviewer must see it: absolute, symbolic links followed.

    Claude Code denies every write below a `.claude` folder in dontAsk mode, so no drafts folder
    may have one. A configured root wins, and one below `.claude` is refused. Then an explicit
    NAVYK_HOME (tests, relocated installs) keeps the drafts below it unless that is below
    `.claude`. Otherwise XDG_STATE_HOME, then `~/.local/state`.
    """
    s = settings
    user = env.home()
    claude = s.string("paths.claude_folder")
    explicit = s.string("paths.drafts_root")
    if explicit:
        expanded = user + explicit[1:] if explicit.startswith("~") else explicit
        base = fs.resolve(expanded if expanded.startswith("/") else join(user, expanded))
        if has_component(base, claude):
            return err(
                ErrorCode.CONFIG_INVALID,
                detail=f"paths.drafts_root is below a {claude} folder, writes there are denied",
            )
        return Ok(base)
    if env.get(s.string("env.home")):
        # The allow rule and the prompt carry this string, so it must be what the tool sees.
        below = fs.resolve(join(home, s.string("files.drafts")))
        if not has_component(below, claude):
            return Ok(below)
    return Ok(fs.resolve(_state_drafts(env, s)))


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


def _paths(fs: FileSystem, env: Environment, settings: Settings, home: str) -> Result[Loaded]:
    drafts = resolve_drafts(fs, env, settings, home)
    if not isinstance(drafts, Ok):
        return drafts
    projects = resolve_projects(env, settings, home)
    return Ok(Loaded(settings, state_paths(home, projects, settings, drafts.value)))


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
    return _paths(fs, env, merged.value, home)
