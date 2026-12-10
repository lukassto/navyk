# SPDX-License-Identifier: MIT
"""What a review pass was shown of the skills, and the check that a change matches it."""

import json
from collections.abc import Mapping
from dataclasses import dataclass

from navyk.app import fsresult
from navyk.app.deps import Deps
from navyk.app.inventory import list_skills
from navyk.core import seen
from navyk.core.codes import ErrorCode
from navyk.core.curate import ORIGIN
from navyk.core.models import Proposal
from navyk.core.modes import PRIVATE_FILE
from navyk.core.paths import join, project_paths
from navyk.core.result import Err, Ok, err

_SKILL = "SKILL.md"


@dataclass(frozen=True)
class Shown:
    """The digest lines with the skill texts, and the fingerprint of each text that went in."""

    lines: tuple[str, ...] = ()
    seals: Mapping[str, str] | None = None


def shown_skills(deps: Deps, project: str) -> Shown:
    """The current text of every agent-made skill that fits the budget, with its fingerprint."""
    budget = deps.settings.number("digest.skills_max_chars")
    lines: list[str] = []
    seals: dict[str, str] = {}
    for skill in list_skills(deps, project):
        if skill.flat or skill.origin != ORIGIN:
            continue
        text = fsresult.read(deps.fs, skill.path)
        if not isinstance(text, Ok) or len(text.value) > budget:
            continue
        budget -= len(text.value)
        seals[skill.name] = seen.fingerprint(text.value)
        lines.extend(seen.block(skill.name, text.value))
    return Shown(tuple(lines), seals)


def _current(deps: Deps, project: str, name: str) -> str | None:
    path = join(project_paths(project, deps.settings).skill(name), _SKILL)
    if not deps.fs.is_file(path):
        return None
    text = fsresult.read(deps.fs, path)
    return seen.fingerprint(text.value) if isinstance(text, Ok) else None


def check(deps: Deps, project: str, p: Proposal, seals: Mapping[str, str] | None) -> Err | None:
    """Refuses a change to a skill whose text the pass was not shown as it is now on disk."""
    if seals is None or p.kind not in seen.GUARDED:
        return None
    if seen.was_read(p, seals, _current(deps, project, p.skill)):
        return None
    return err(ErrorCode.SKILL_NOT_READ, name=p.skill)


def _file(deps: Deps, session: str) -> str:
    return join(deps.paths.digests, f"{session}.seen.json")


def save(deps: Deps, session: str, seals: Mapping[str, str]) -> None:
    """A manual review builds the digest in one command and applies in another."""
    fsresult.write(deps.fs, _file(deps, session), json.dumps(dict(seals)), PRIVATE_FILE)


def saved(deps: Deps, session: str) -> Mapping[str, str]:
    """The fingerprints stored with a digest. Without them the pass was shown nothing."""
    path = _file(deps, session)
    text = fsresult.read(deps.fs, path) if deps.fs.is_file(path) else None
    try:
        data = json.loads(text.value) if isinstance(text, Ok) else {}
    except json.JSONDecodeError:
        data = {}
    ok = isinstance(data, dict) and all(isinstance(v, str) for v in data.values())
    return {str(k): v for k, v in data.items()} if ok else {}


def forget(deps: Deps, session: str) -> None:
    deps.fs.remove(_file(deps, session))
