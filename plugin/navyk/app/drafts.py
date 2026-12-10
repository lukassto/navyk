# SPDX-License-Identifier: MIT
"""Reading what the reviewer wrote: JSON drafts, one proposal per file, and a votes file."""

import json
from dataclasses import dataclass
from typing import Any

from navyk.app import fsresult
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.models import Proposal
from navyk.core.modes import PRIVATE_DIR
from navyk.core.paths import join
from navyk.core.proposals import parse_proposal
from navyk.core.result import Ok, Result, err
from navyk.ports.errors import PortError

VOTES_FILE = "votes.json"


@dataclass(frozen=True)
class Drafts:
    proposals: list[Result[Proposal]]
    votes: list[dict[str, Any]]


def folder_for(deps: Deps, name: str) -> str:
    return join(deps.paths.drafts, name)


def _documents(deps: Deps, folder: str) -> list[tuple[str, object]]:
    documents: list[tuple[str, object]] = []
    for name in deps.fs.list_dir(folder):
        if not name.endswith(".json"):
            continue
        text = fsresult.read(deps.fs, join(folder, name))
        try:
            documents.append((name, json.loads(text.value) if isinstance(text, Ok) else None))
        except json.JSONDecodeError:
            documents.append((name, None))
    return documents


def read_drafts(deps: Deps, folder: str) -> Drafts:
    """Parses every draft. A file that is not valid JSON becomes a refused proposal."""
    s = deps.settings
    proposals: list[Result[Proposal]] = []
    votes: list[dict[str, Any]] = []
    for name, document in _documents(deps, folder):
        if name == VOTES_FILE:
            votes = (
                [v for v in document if isinstance(v, dict)] if isinstance(document, list) else []
            )
            continue
        items = document if isinstance(document, list) else [document]
        limit, cases = s.number("proposal.max_chars"), s.number("proposal.max_eval_cases")
        proposals.extend(
            parse_proposal(item, limit, cases)
            if item is not None
            else err(ErrorCode.PROPOSAL_INVALID, detail=name)
            for item in items
        )
    return Drafts(proposals, votes)


def clear(deps: Deps, folder: str) -> None:
    """Drafts are scratch files. The ledger keeps the decisions."""
    for name in deps.fs.list_dir(folder):
        deps.fs.remove(join(folder, name))


def prepare(deps: Deps, folder: str) -> Result[None]:
    """An empty drafts folder that only the owner can use, for the reviewer to write into."""
    clear(deps, folder)
    try:
        deps.fs.make_dir(folder, PRIVATE_DIR)
    except PortError as error:
        return err(ErrorCode.IO_WRITE, path=folder, detail=error)
    return Ok(None)
