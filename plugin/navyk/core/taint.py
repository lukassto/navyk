# SPDX-License-Identifier: MIT
"""What counts as outside content: the tool calls that pull in text an attacker may have written."""

import posixpath
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from navyk.core.paths import within

_DELEGATING_TOOLS = ("Agent", "Task")
_ANY_TYPE = "*"
_PATH_KEYS = ("file_path", "notebook_path", "path")
_SHELL_SPLIT = re.compile(r"[\s;&|<>()=`$]+")
# Quotes and backslashes are dropped before matching, so `c\url` and `"curl"` are still curl.
_SHELL_QUOTES = re.compile(r"[\\'\"]")


# An install that names a remote source (a URL or a git address) is not an install of the project's
# own dependencies: it fetches from wherever the command says, so it stays strict.
_REMOTE_ARG = re.compile(r"://|\bgit\+|\bgit@|\bgithub:")
FETCH_SOURCE = "Bash:fetch"

# A mild source: a read of a local file outside the project but inside the local scope. It is
# recorded and shown, and it does not taint the session.
LOCAL_PREFIX = "local:"
_INSIDE, _LOCAL, _STRICT = 0, 1, 2
INSTALL_SOURCE = f"{LOCAL_PREFIX}install"


@dataclass(frozen=True)
class Source:
    """One outside source a tool call pulled in. A local one does not taint the session."""

    name: str
    local: bool = False


@dataclass(frozen=True)
class TaintRules:
    tools: tuple[str, ...]
    prefixes: tuple[str, ...]
    agent_types: tuple[str, ...]
    fetch_commands: tuple[re.Pattern[str], ...]
    read_outside_project: bool
    trusted_roots: tuple[str, ...]
    project: str
    # Other spellings of the project folder (the raw working directory, symlinks resolved).
    project_aliases: tuple[str, ...] = ()
    # Installs of the project's own dependencies: recorded as `local:install`, no taint. A fetch
    # command in the same call, or a remote address in it, still makes the call strict.
    mild_commands: tuple[re.Pattern[str], ...] = ()
    home: str = ""
    path_tools: tuple[str, ...] = ("Read",)
    bash_readers: re.Pattern[str] | None = None
    bash_safe_paths: tuple[str, ...] = ()
    # Folders whose files count as local when read: the scope and the owner's extra roots. Empty
    # means every read outside the project is strict.
    local_roots: tuple[str, ...] = ()
    # Folders that are never local, even inside a local root, such as downloads and temp folders.
    never_local: tuple[str, ...] = ()
    # Resolves symlinks of a path, so a link inside the scope that points out of it is strict.
    resolve: Callable[[str], str] | None = None


def _absolute(path: str, rules: TaintRules) -> str:
    """The path with `~` expanded and `..` resolved. A relative path is relative to the project."""
    if path.startswith("~"):
        path = rules.home + path[1:]
    if not path.startswith("/"):
        path = posixpath.join(rules.project, path)
    return posixpath.normpath(path)


def _in(roots: tuple[str, ...], path: str) -> bool:
    return any(within(root, path) for root in roots if root)


def _tier(path: str, rules: TaintRules) -> int:
    """Whether a path is inside the project (or trusted), a local file, or outside content."""
    absolute = _absolute(path, rules)
    if _in((rules.project, *rules.project_aliases, *rules.trusted_roots), absolute):
        return _INSIDE
    if not _in(rules.local_roots, absolute) or _in(rules.never_local, absolute):
        return _STRICT
    if rules.resolve is None:
        return _LOCAL
    real = posixpath.normpath(rules.resolve(absolute))
    if _in((rules.project, *rules.project_aliases), real):
        return _INSIDE
    return _LOCAL if _in(rules.local_roots, real) and not _in(rules.never_local, real) else _STRICT


def _path_inputs(name: str, given: dict[str, Any]) -> list[str]:
    keys = [str(given[k]) for k in _PATH_KEYS if given.get(k)]
    return [*keys, str(given["pattern"])] if name == "Glob" and given.get("pattern") else keys


def _subagent(name: str, given: dict[str, Any], rules: TaintRules) -> str | None:
    kind = str(given.get("subagent_type") or "")
    if name in _DELEGATING_TOOLS and (_ANY_TYPE in rules.agent_types or kind in rules.agent_types):
        return f"{name}:{kind or 'default'}"
    return None


def _read_source(kind: str, tier: int) -> Source | None:
    if tier == _STRICT:
        return Source(f"{kind}:outside-project" if kind != "Bash" else "Bash:read-outside")
    return Source(f"{LOCAL_PREFIX}{kind}", local=True) if tier == _LOCAL else None


def _reads_source(plain: str, rules: TaintRules) -> Source | None:
    if not (rules.read_outside_project and rules.bash_readers and rules.bash_readers.search(plain)):
        return None
    tokens = [t for t in _SHELL_SPLIT.split(plain) if t.startswith(("/", "~/", "../"))]
    safe = rules.bash_safe_paths
    tier = max((_tier(t, rules) for t in tokens if not t.startswith(safe)), default=_INSIDE)
    return _read_source("Bash", tier)


def _install_source(plain: str, rules: TaintRules) -> Source | None:
    if not any(p.search(plain) for p in rules.mild_commands):
        return None
    return Source(FETCH_SOURCE) if _REMOTE_ARG.search(plain) else Source(INSTALL_SOURCE, local=True)


def _bash_source(command: str, rules: TaintRules) -> Source | None:
    plain = _SHELL_QUOTES.sub("", command)
    if any(p.search(plain) for p in rules.fetch_commands):
        return Source(FETCH_SOURCE)
    reads = _reads_source(plain, rules)
    if reads is not None and not reads.local:
        return reads
    return _install_source(plain, rules) or reads


def classify(block: dict[str, Any], rules: TaintRules) -> Source | None:
    """Names the outside source a tool call pulled in, if any. A strict one taints the session."""
    name = str(block.get("name") or "")
    given = block.get("input") or {}
    if name in rules.tools or name.startswith(rules.prefixes):
        return Source(name)
    delegated = _subagent(name, given, rules)
    if delegated:
        return Source(delegated)
    if name == "Bash":
        return _bash_source(str(given.get("command") or ""), rules)
    if not (rules.read_outside_project and name in rules.path_tools):
        return None
    tier = max((_tier(p, rules) for p in _path_inputs(name, given)), default=_INSIDE)
    return _read_source(name, tier)
