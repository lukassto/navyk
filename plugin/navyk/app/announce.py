# SPDX-License-Identifier: MIT
"""Telling a running session about a skill that navyk wrote after the session started.

The UserPromptSubmit hook can add context to the next prompt. A marker per project holds the
last ledger id the session has been told about, so every skill is named once.
"""

from typing import Any

from navyk.app import fsresult, queueing
from navyk.app.deps import Deps
from navyk.app.skill_plan import valid_name
from navyk.core.modes import PRIVATE_FILE
from navyk.core.paths import join, slug
from navyk.core.result import Ok

_NAMED_SOURCES = ("review",)


def _marker(deps: Deps, project: str) -> str:
    return join(deps.paths.seen, f"announced-{slug(project)}")


def _last_id(deps: Deps) -> int:
    return max((int(e.get("id", 0)) for e in deps.ledger.entries()), default=0)


def mark_now(deps: Deps, project: str) -> None:
    """At a session start the rule already lists every skill, so older ones are not announced."""
    fsresult.write(deps.fs, _marker(deps, project), f"{_last_id(deps)}\n", PRIVATE_FILE)


def _seen(deps: Deps, project: str) -> int | None:
    path = _marker(deps, project)
    text = fsresult.read(deps.fs, path) if deps.fs.is_file(path) else None
    try:
        return int(text.value.strip()) if isinstance(text, Ok) else None
    except ValueError:
        return None


def _new_names(deps: Deps, project: str, after: int) -> list[str]:
    names = [
        str(e.get("label"))
        for e in deps.ledger.entries()
        if int(e.get("id", 0)) > after
        and e.get("action") == "create"
        and e.get("project") == project
        and e.get("source") in _NAMED_SOURCES
    ]
    return list(dict.fromkeys(n for n in names if valid_name(deps, n)))


def on_prompt(deps: Deps, payload: dict[str, Any]) -> dict[str, Any] | None:
    """Context for the next prompt when a skill was created since the last one, else None."""
    project = queueing.project_of(deps, payload)
    seen = _seen(deps, project)
    if seen is None:
        mark_now(deps, project)
        return None
    names = _new_names(deps, project, seen)
    mark_now(deps, project)
    if not names:
        return None
    text = deps.catalog.msg("announce.created", names=", ".join(names))
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}}
