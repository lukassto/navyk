# SPDX-License-Identifier: MIT
"""How often and when skills were used, read from transcript lines."""

import re
from collections.abc import Iterable

from navyk.core.transcript import blocks, entries

_COMMAND = re.compile(r"<command-name>/?([\w:.-]+)</command-name>")


def _name_from_path(path: str) -> str | None:
    parts = path.split("/")
    if parts[-1] == "SKILL.md" and len(parts) > 1:
        return parts[-2]
    if "skills" in parts[:-1]:
        index = len(parts) - 2 - parts[-2::-1].index("skills")
        return parts[index + 1].removesuffix(".md") if index + 1 < len(parts) else None
    return None


def skill_hits(lines: Iterable[str]) -> list[tuple[str, str]]:
    """(skill name, timestamp) for each Skill call, slash command and read of a skill file."""
    hits: list[tuple[str, str]] = []
    for entry in entries(lines):
        stamp = str(entry.get("timestamp") or "")
        for block in blocks(entry):
            given = block.get("input") or {}
            if block.get("type") == "tool_use" and block.get("name") == "Skill":
                hits.append((str(given.get("skill") or "").split(":")[-1], stamp))
            elif block.get("type") == "tool_use" and block.get("name") == "Read":
                name = _name_from_path(str(given.get("file_path") or ""))
                if name:
                    hits.append((name, stamp))
            elif entry["type"] == "user" and block.get("type") == "text":
                hits += [
                    (m.split(":")[-1], stamp)
                    for m in _COMMAND.findall(str(block.get("text") or ""))
                ]
    return [(name, stamp) for name, stamp in hits if name]


def start_date(lines: Iterable[str]) -> str:
    for line in lines:
        match = re.search(r'"timestamp":\s*"(\d{4}-\d{2}-\d{2})', line)
        if match:
            return match.group(1)
    return ""
