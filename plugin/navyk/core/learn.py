# SPDX-License-Identifier: MIT
"""Learning from a source the owner names: what counts as the request and what a draft must cite.

Pure rules. A learn draft goes through the same judge as a review draft. These rules only add
what is specific to a request from the owner: the request is a slash command whose arguments are
the owner's words, and a source outside the project is outside content.
"""

import posixpath
import re
from collections.abc import Collection, Iterable

from navyk.core.codes import ErrorCode
from navyk.core.models import Proposal
from navyk.core.paths import within
from navyk.core.result import Err, err
from navyk.core.transcript import Entry, blocks

_NAME = re.compile(r"<command-name>\s*/?([^<\s]+)\s*</command-name>")
_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.DOTALL)
_SESSION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}\Z")


def valid_session_id(text: str) -> bool:
    """A transcript file name stem. It holds no slash or dot, so it cannot leave its folder."""
    return bool(_SESSION_ID.match(text))


def owner_requests(parsed: Iterable[Entry], names: Collection[str]) -> tuple[str, ...]:
    """The arguments the owner typed after a learn command, from the main chain only.

    Claude Code echoes a slash command as a user turn that starts with `<command-name>`. The
    expanded skill text that follows is marked as meta and is not read here.
    """
    found: list[str] = []
    for entry in parsed:
        if entry.get("type") != "user" or entry.get("isMeta") or entry.get("isCompactSummary"):
            continue
        for block in blocks(entry):
            text = str(block.get("text") or "") if block.get("type") == "text" else ""
            name, args = _NAME.search(text), _ARGS.search(text)
            if name and args and name.group(1) in names and args.group(1).strip():
                found.append(args.group(1).strip())
    return tuple(found)


def outside(path: str, base: str, inside: Iterable[str], home: str) -> bool:
    """Whether a source lies outside every folder that counts as the project or as trusted."""
    full = home + path[1:] if path.startswith("~") else path
    full = posixpath.normpath(full if full.startswith("/") else posixpath.join(base, full))
    return not any(within(root, full) for root in inside if root)


def _flat(text: str) -> str:
    return " ".join(text.split())


def check_draft(p: Proposal, owner_text: str, *, sourced: bool, min_chars: int) -> Err | None:
    """What a learn draft must show on top of the judge's rules, or the reason it is refused.

    It creates a skill, cites the owner's own words, and cites the tool call that read the source
    when there is one.
    """
    if p.kind != "create":
        return err(ErrorCode.PROPOSAL_INVALID, detail="a learn draft creates a skill")
    said = _flat(owner_text)
    quotes = [_flat(e.text) for e in p.evidence if e.kind == "quote"]
    if not any(len(q) >= min_chars and q in said for q in quotes):
        return err(ErrorCode.PROPOSAL_EVIDENCE_NOT_OWNER)
    if sourced and not any(e.kind == "tool_call" for e in p.evidence):
        return err(ErrorCode.PROPOSAL_NO_EVIDENCE)
    return None
