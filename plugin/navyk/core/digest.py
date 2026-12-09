# SPDX-License-Identifier: MIT
"""The session digest: a compact, neutralized account of a session for the reviewer."""

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from navyk.core.models import QueueRow
from navyk.core.scan import neutralize
from navyk.core.transcript import Entry, blocks

_KEEP_HEAD = 4
NEWLINE_MARK = " \u23ce "
_EDIT_CLIP = 120


@dataclass(frozen=True)
class DigestLimits:
    user: int
    assistant: int
    tool_input: int
    error: int
    max_chars: int


def flat(text: str) -> str:
    """One line. A newline becomes a visible mark, so a message cannot forge a digest line."""
    return NEWLINE_MARK.join(text.strip().splitlines())


def clip(text: str, limit: int) -> str:
    text = flat(text)
    return text if len(text) <= limit else f"{text[:limit]} [...+{len(text) - limit} chars]"


def _tool_line(block: dict[str, Any], limits: DigestLimits) -> str:
    name = str(block.get("name") or "?")
    given = block.get("input") or {}
    if name == "Skill":
        return f"SKILL LOADED: {given.get('skill')} {given.get('args') or ''}".rstrip()
    if name in ("Read", "Write"):
        detail = str(given.get("file_path") or "")
    elif name == "Edit":
        old = clip(str(given.get("old_string") or ""), _EDIT_CLIP)
        new = clip(str(given.get("new_string") or ""), _EDIT_CLIP)
        detail = f"{given.get('file_path') or ''} | old: {old} | new: {new}"
    elif name == "Bash":
        detail = str(given.get("command") or "")
    else:
        detail = json.dumps(given, ensure_ascii=False)
    return f"TOOL {name}: {clip(detail, limits.tool_input)}"


def _result_text(block: dict[str, Any]) -> str:
    content = block.get("content")
    if isinstance(content, list):
        return " ".join(str(c.get("text") or "") for c in content if isinstance(c, dict))
    return str(content or "")


def _line(role: object, block: dict[str, Any], limits: DigestLimits) -> str | None:
    kind = block.get("type")
    text = str(block.get("text") or "")
    if role == "user" and kind == "text" and not text.startswith("<"):
        return f"USER: {clip(text, limits.user)}"
    if role == "user" and kind == "tool_result" and block.get("is_error"):
        return f"TOOL ERROR: {clip(_result_text(block), limits.error)}"
    if role == "assistant" and kind == "text":
        return f"ASSISTANT: {clip(text, limits.assistant)}"
    if role == "assistant" and kind == "tool_use":
        return _tool_line(block, limits)
    return None


def count_calls(parsed: list[Entry]) -> int:
    return sum(1 for entry in parsed for b in blocks(entry) if b.get("type") == "tool_use")


def lines_of(
    parsed: list[Entry], limits: DigestLimits, skip_calls: int = 0, take_calls: int = 0
) -> list[str]:
    """One line per user message, assistant message, tool call and tool error.

    With `skip_calls`, the part already reviewed is left out and only the opening request stays.
    With `take_calls`, the digest ends before the call after that many new ones, so a very long
    session is read in several passes.
    """
    out: list[str] = []
    seen = 0
    index = 0
    opening = False
    for entry in parsed:
        # An isMeta user turn (an injected skill body, a command expansion) is not the owner's.
        role = "meta" if entry.get("isMeta") else entry["type"]
        for block in blocks(entry):
            index += block.get("type") == "tool_use"
            if take_calls and index > skip_calls + take_calls:
                return out
            if seen >= skip_calls:
                line = _line(role, block, limits)
                if line:
                    out.append(line)
                continue
            seen += block.get("type") == "tool_use"
            text = str(block.get("text") or "")
            is_request = role == "user" and block.get("type") == "text"
            if is_request and not opening and not text.startswith("<"):
                out.append(f"USER (opening request): {clip(text, limits.user)}")
                opening = True
            if seen >= skip_calls:
                out.append(f"[... first {skip_calls} tool calls already reviewed ...]")
    return out


def sub_lines(subagents: list[Entry], limits: DigestLimits, keep: int) -> list[str]:
    """The last `keep` lines of subagent work. Their answers are assistant-side, never the owner."""
    out = [
        f"SUBAGENT {line}"
        for entry in subagents
        if entry["type"] == "assistant"
        for block in blocks(entry)
        if (line := _line("assistant", block, limits))
    ]
    return out[-keep:] if keep > 0 else []


def fit(lines: list[str], max_chars: int) -> list[str]:
    """Keeps the opening and as much of the end as fits. The middle goes first."""
    if sum(len(x) + 1 for x in lines) <= max_chars:
        return lines
    head = lines[:_KEEP_HEAD]
    budget = max_chars - sum(len(x) + 1 for x in head) - 80
    tail: list[str] = []
    for line in reversed(lines[_KEEP_HEAD:]):
        if budget < len(line) + 1:
            break
        tail.append(line)
        budget -= len(line) + 1
    tail.reverse()
    omitted = len(lines) - len(head) - len(tail)
    return [*head, f"[... {omitted} earlier entries omitted to fit the digest ...]", *tail]


def render(
    row: QueueRow,
    body: list[str],
    overview: list[str],
    data_notice: str,
    skill_texts: tuple[str, ...] = (),
) -> str:
    """The digest text. Hidden characters are made visible, so they cannot steer the reviewer."""
    token = hashlib.sha256("\n".join(body).encode()).hexdigest()[:16]
    header = [
        f"# Session digest {row.session_id}",
        f"- title: {flat(row.title) or '-'}",
        f"- project: {flat(row.project)}",
        f"- tool calls: {row.tool_calls}",
        f"- untrusted input: {', '.join(row.untrusted_sources) or 'none'}",
        f"- {data_notice}",
        "",
        "## Skills in this project",
        *(overview or ["(none)"]),
        "",
        *(["## Current text of agent-made skills", *skill_texts] if skill_texts else []),
        "## Session",
        f"BEGIN {token}",
    ]
    footer = [f"END {token}", "", f"- {data_notice}"]
    return neutralize("\n".join([*header, *body, *footer])) + "\n"
