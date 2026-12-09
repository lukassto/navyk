# SPDX-License-Identifier: MIT
"""What counts as outside content: the tool calls that pull in text an attacker may have written."""

import posixpath
import re
from dataclasses import dataclass
from typing import Any

from navyk.core.paths import within

_DELEGATING_TOOLS = ("Agent", "Task")
_ANY_TYPE = "*"
_PATH_KEYS = ("file_path", "notebook_path", "path")
_SHELL_SPLIT = re.compile(r"[\s;&|<>()=`$]+")
# Quotes and backslashes are dropped before matching, so `c\url` and `"curl"` are still curl.
_SHELL_QUOTES = re.compile(r"[\\'\"]")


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
    home: str = ""
    path_tools: tuple[str, ...] = ("Read",)
    bash_readers: re.Pattern[str] | None = None
    bash_safe_paths: tuple[str, ...] = ()


def _absolute(path: str, rules: TaintRules) -> str:
    """The path with `~` expanded and `..` resolved. A relative path is relative to the project."""
    if path.startswith("~"):
        path = rules.home + path[1:]
    if not path.startswith("/"):
        path = posixpath.join(rules.project, path)
    return posixpath.normpath(path)


def _outside(path: str, rules: TaintRules) -> bool:
    absolute = _absolute(path, rules)
    inside = (rules.project, *rules.project_aliases, *rules.trusted_roots)
    return not any(within(root, absolute) for root in inside if root)


def _path_inputs(name: str, given: dict[str, Any]) -> list[str]:
    keys = [str(given[k]) for k in _PATH_KEYS if given.get(k)]
    return [*keys, str(given["pattern"])] if name == "Glob" and given.get("pattern") else keys


def _subagent(name: str, given: dict[str, Any], rules: TaintRules) -> str | None:
    kind = str(given.get("subagent_type") or "")
    if name in _DELEGATING_TOOLS and (_ANY_TYPE in rules.agent_types or kind in rules.agent_types):
        return f"{name}:{kind or 'default'}"
    return None


def _bash_source(command: str, rules: TaintRules) -> str | None:
    plain = _SHELL_QUOTES.sub("", command)
    if any(p.search(plain) for p in rules.fetch_commands):
        return "Bash:fetch"
    if rules.read_outside_project and rules.bash_readers and rules.bash_readers.search(plain):
        tokens = [t for t in _SHELL_SPLIT.split(plain) if t.startswith(("/", "~/", "../"))]
        safe = rules.bash_safe_paths
        if any(not t.startswith(safe) and _outside(t, rules) for t in tokens):
            return "Bash:read-outside"
    return None


def untrusted_source(block: dict[str, Any], rules: TaintRules) -> str | None:
    """Names the outside source a tool call pulled in, if any."""
    name = str(block.get("name") or "")
    given = block.get("input") or {}
    if name in rules.tools or name.startswith(rules.prefixes):
        return name
    delegated = _subagent(name, given, rules)
    if delegated:
        return delegated
    if name == "Bash":
        return _bash_source(str(given.get("command") or ""), rules)
    outside = rules.read_outside_project and any(
        _outside(p, rules) for p in _path_inputs(name, given)
    )
    return f"{name}:outside-project" if name in rules.path_tools and outside else None
