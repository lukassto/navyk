# SPDX-License-Identifier: MIT
"""Reading and stamping the YAML frontmatter of a SKILL.md, top-level scalars only."""

import re
from collections.abc import Mapping

from navyk.core.codes import ErrorCode
from navyk.core.result import Ok, Result, err

_KEY = re.compile(r"^[A-Za-z_][\w-]*:")
_BLOCK_MARKS = (">", ">-", "|", "|-")
# Set by navyk, so a model cannot forge or clear them: where a skill came from and whether it
# may be touched.
PROTECTED_KEYS = (
    "origin",
    "provenance",
    "created",
    "source_session",
    "pinned",
    "locked",
    "adopted",
)


def split(text: str) -> tuple[str, str] | None:
    """The frontmatter block and the body, or None when there is no closed block."""
    if not text.startswith("---"):
        return None
    head, closed, rest = text[3:].partition("\n---")
    if not closed:
        return None
    return head, rest.lstrip("\n") if rest.startswith("\n") else rest


def parse(text: str) -> tuple[dict[str, str], str]:
    parts = split(text)
    if parts is None:
        return {}, text
    meta: dict[str, str] = {}
    key = ""
    for line in parts[0].splitlines():
        if _KEY.match(line):
            key, _, value = line.partition(":")
            key, value = key.strip(), value.strip()
            meta[key] = "" if value in _BLOCK_MARKS else value.strip("\"'")
        elif key and line.startswith((" ", "\t")) and line.strip():
            meta[key] = f"{meta[key]} {line.strip()}".strip()
    return meta, parts[1]


def stamp(text: str, items: Mapping[str, str]) -> Result[str]:
    """Adds the keys that are missing. Existing keys keep their value."""
    parts = split(text)
    if parts is None:
        return err(ErrorCode.SKILL_FRONTMATTER)
    head = parts[0]
    for key, value in items.items():
        if not re.search(rf"^{re.escape(key)}:", head, re.MULTILINE):
            head = f"{head.rstrip()}\n{key}: {value}\n"
    return Ok("---" + head.rstrip("\n") + "\n---" + text[3 + len(parts[0]) + 4 :])


def set_key(text: str, key: str, value: str) -> Result[str]:
    """Sets one key, replacing an existing line."""
    parts = split(text)
    if parts is None:
        return err(ErrorCode.SKILL_FRONTMATTER)
    head = re.sub(rf"^{re.escape(key)}:.*\n?", "", parts[0], flags=re.MULTILINE)
    return Ok("---" + head.rstrip("\n") + f"\n{key}: {value}\n---" + text[3 + len(parts[0]) + 4 :])


def changed_protected(before: str, after: str) -> str | None:
    """The first navyk-owned key whose value differs between two texts, or None."""
    old, new = parse(before)[0], parse(after)[0]
    return next((key for key in PROTECTED_KEYS if old.get(key) != new.get(key)), None)


def top_level_keys(text: str) -> list[str]:
    """Every key at the top level of the frontmatter, in order."""
    parts = split(text)
    if parts is None:
        return []
    return [line.partition(":")[0].strip() for line in parts[0].splitlines() if _KEY.match(line)]


def stray_lines(text: str) -> list[str]:
    """Top-level lines that are not `key: value`, which a YAML reader may still take as keys."""
    parts = split(text)
    if parts is None:
        return []
    return [
        line
        for line in parts[0].splitlines()
        if line.strip()
        and not line.startswith((" ", "\t", "#", "- "))
        and line != "-"
        and not _KEY.match(line)
    ]
