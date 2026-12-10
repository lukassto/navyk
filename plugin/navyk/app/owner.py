# SPDX-License-Identifier: MIT
"""The owner proof: a code shown to the person at session start and never given to the model.

Only a hash is stored. An agent that can read or write the state folder can still get around it,
see docs/explanation/what-we-do-not-stop.md, so Claude Code permissions for that folder are part of
the answer.
"""

import hashlib
import json
from datetime import datetime, timedelta

from navyk.app import fsresult
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.modes import PRIVATE_FILE
from navyk.core.result import Ok, Result, err

_CODE_BYTES = 8


def _hash(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def _load(deps: Deps) -> list[tuple[str, datetime]]:
    """The codes that are still valid. A missing or damaged file holds none."""
    path = deps.paths.owner_codes
    text = fsresult.read(deps.fs, path) if deps.fs.is_file(path) else None
    if not isinstance(text, Ok):
        return []
    try:
        rows = json.loads(text.value)
        found = [(str(r["hash"]), datetime.fromisoformat(str(r["until"]))) for r in rows]
        now = deps.clock.now()
        return [(h, until) for h, until in found if until > now]
    except (ValueError, KeyError, TypeError):
        return []


def _save(deps: Deps, rows: list[tuple[str, datetime]]) -> Result[None]:
    body = [{"hash": h, "until": until.isoformat()} for h, until in rows]
    return fsresult.write(deps.fs, deps.paths.owner_codes, json.dumps(body) + "\n", PRIVATE_FILE)


def issue(deps: Deps) -> Result[str | None]:
    """A new code, or None when the owner proof is switched off."""
    s = deps.settings
    if not s.flag("approval.require_owner"):
        return Ok(None)
    code = deps.env.token_hex(_CODE_BYTES)
    until = deps.clock.now() + timedelta(minutes=s.number("approval.code_minutes"))
    rows = [*_load(deps), (_hash(code), until)][-s.number("approval.codes_max") :]
    saved = _save(deps, rows)
    return Ok(code) if isinstance(saved, Ok) else saved


def require(deps: Deps, code: str | None) -> Result[None]:
    """Ok when the proof is off or the code is a valid one. No reason is given for a refusal."""
    if not deps.settings.flag("approval.require_owner"):
        return Ok(None)
    if code and _hash(code) in {h for h, _ in _load(deps)}:
        return Ok(None)
    return err(ErrorCode.OWNER_REQUIRED)


def deny_path(deps: Deps) -> str:
    """The owner code file as a Claude Code permission path: `~/` below the home, else `//`.

    Only the file, never the folder: the background reviewer reads its digest from the same
    folder, and a rule on the whole folder makes that read fail.
    """
    file, user = deps.paths.owner_codes, deps.env.home().rstrip("/")
    if file.startswith(user + "/"):
        return "~" + file[len(user) :]
    return "/" + file


def valid_count(deps: Deps) -> int:
    return len(_load(deps))
