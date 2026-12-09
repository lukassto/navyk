# SPDX-License-Identifier: MIT
"""How often and when skills were used, read from transcript lines."""

import re
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta

from navyk.core.transcript import Entry, blocks, entries

_COMMAND = re.compile(r"<command-name>/?([\w:.-]+)</command-name>")


def _name_from_path(path: str) -> str | None:
    parts = path.split("/")
    if parts[-1] == "SKILL.md" and len(parts) > 1:
        return parts[-2]
    if "skills" in parts[:-1]:
        index = len(parts) - 2 - parts[-2::-1].index("skills")
        return parts[index + 1].removesuffix(".md") if index + 1 < len(parts) else None
    return None


def entry_hits(entry: Entry) -> list[str]:
    """The skill names one transcript entry uses: Skill calls, slash commands, reads of a file."""
    names: list[str] = []
    for block in blocks(entry):
        given = block.get("input") or {}
        if block.get("type") == "tool_use" and block.get("name") == "Skill":
            names.append(str(given.get("skill") or "").split(":")[-1])
        elif block.get("type") == "tool_use" and block.get("name") == "Read":
            names.append(_name_from_path(str(given.get("file_path") or "")) or "")
        elif entry["type"] == "user" and block.get("type") == "text":
            names += [m.split(":")[-1] for m in _COMMAND.findall(str(block.get("text") or ""))]
    return [name for name in names if name]


def skill_hits(lines: Iterable[str]) -> list[tuple[str, str]]:
    """(skill name, timestamp) for each Skill call, slash command and read of a skill file."""
    return [
        (name, str(entry.get("timestamp") or ""))
        for entry in entries(lines)
        for name in entry_hits(entry)
    ]


def start_date(lines: Iterable[str]) -> str:
    for line in lines:
        match = re.search(r'"timestamp":\s*"(\d{4}-\d{2}-\d{2})', line)
        if match:
            return match.group(1)
    return ""


def _moment(value: str) -> datetime | None:
    try:
        at = datetime.fromisoformat(value)
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=UTC)


def recent_count(stamps: Iterable[str], today: date, days: int) -> int:
    """Uses on or after `days` days before today. A use without a date is not recent."""
    cutoff = (today - timedelta(days=days)).isoformat()
    return sum(1 for stamp in stamps if stamp[:10] >= cutoff)


def reused_after(stamps: Iterable[str], patched_at: str) -> bool:
    """Whether any use happened after the moment of the last patch. Unreadable times say no."""
    patched = _moment(patched_at)
    if patched is None:
        return False
    return any((at := _moment(stamp)) is not None and at > patched for stamp in stamps)
