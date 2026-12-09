# SPDX-License-Identifier: MIT
"""Memory facts in the format of Claude Code's auto memory: a topic file and an index line."""

import re
from collections.abc import Mapping

from navyk.core import risk
from navyk.core.codes import ErrorCode
from navyk.core.models import MEMORY_TYPES
from navyk.core.result import Ok, Result, err
from navyk.core.scan import fold

NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}\Z")
_ORIGIN = re.compile(r"^\s*origin:\s*navyk\s*$", re.MULTILINE)
_WORD = re.compile(r"[a-z0-9]+")
_MIN_WORD = 3
_DESCRIPTION_MAX = 200
_TLDS = (
    "com|org|net|io|dev|app|ai|de|ru|cn|xyz|info|biz|ly|cc|tk|top|site|online|cloud|page|link"
    "|su|ua|eu|uk|fr|nl|ch"
)
# What a fact must not carry: a scheme, a host name, an address, or a shell line. A fact states
# something about the owner or the project in words. Anything that could be followed is out.
_LINK = re.compile(
    r"\b[a-z][a-z0-9+.-]*://|\b(?:www|ftp)\.|\b(?:javascript|vbscript):|\bdata:[\w/+-]+[;,]"
    r"|\b(?:file|mailto):\S"
    rf"|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:{_TLDS})\b(?![\w-])"
    r"|\b\d{1,3}(?:\.\d{1,3}){3}\b|\b[\w.+-]+@[\w-]+\.[a-z]{2,}\b",
    re.IGNORECASE,
)
_SHELL_LINE = re.compile(r"(^|\n)\s*(\$\s+|#!)\S")


def render_fact(name: str, description: str, kind: str, body: str, extra: Mapping[str, str]) -> str:
    meta = "".join(f"  {key}: {value}\n" for key, value in extra.items())
    return (
        f"---\nname: {name}\ndescription: {description}\nmetadata:\n  type: {kind}\n{meta}---\n\n"
        f"{body.strip()}\n"
    )


def clean_description(text: str) -> str:
    return " ".join(text.split())[:_DESCRIPTION_MAX]


def words(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if len(w) >= _MIN_WORD}


def similarity(a: str, b: str) -> float:
    wa, wb = words(a), words(b)
    return len(wa & wb) / len(wa | wb) if wa and wb else 0.0


def is_navyk_fact(text: str) -> bool:
    """True for a fact that navyk wrote. Only those are ever merged into or replaced."""
    return bool(_ORIGIN.search(text))


def find_twin(
    existing: Mapping[str, str], kind: str, description: str, threshold: float
) -> str | None:
    """The file name of a fact of navyk's own, of the same type, that already says the same."""
    for file, text in existing.items():
        if f"type: {kind}" not in text or not is_navyk_fact(text):
            continue
        match = re.search(r"^description:\s*(.+)$", text, re.MULTILINE)
        if match and similarity(description, match.group(1)) >= threshold:
            return file.removesuffix(".md")
    return None


def update_index(
    index: str, name: str, description: str, max_lines: int, max_bytes: int
) -> Result[str]:
    """The index with one line for the fact. Refuses to outgrow what Claude Code loads."""
    lines = [line for line in index.splitlines() if f"]({name}.md)" not in line]
    lines.append(f"- [{name}]({name}.md) · {description}")
    text = "\n".join(lines) + "\n"
    if len(lines) > max_lines or len(text.encode("utf-8")) > max_bytes:
        return err(ErrorCode.MEMORY_FULL, lines=max_lines)
    return Ok(text)


def quote_is_general(quote: str, owner_text: str, general: re.Pattern[str]) -> bool:
    """Feedback needs the owner's own general words, and they must really be in the session."""
    flat = " ".join(quote.split())
    return bool(flat) and bool(general.search(flat)) and flat in " ".join(owner_text.split())


def valid_type(kind: str) -> bool:
    return kind in MEMORY_TYPES


def links_or_commands(text: str) -> list[str]:
    """URLs, host names, addresses and commands in the text, on the raw and the folded views."""
    found: dict[str, None] = {}
    for view in dict.fromkeys((text, fold(text), fold(text, " "))):
        for match in _LINK.finditer(view):
            found.setdefault(match.group(0), None)
        for match in _SHELL_LINE.finditer(view):
            found.setdefault(match.group(0).strip(), None)
        for claim in (*risk.claims(view), *risk.risky_claims(view)):
            found.setdefault(claim, None)
        for match in risk.RISKY.finditer(view):
            found.setdefault(match.group(0).strip(), None)
    return list(found)
