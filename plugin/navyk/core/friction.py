# SPDX-License-Identifier: MIT
"""Weak harm signals in one session: the owner corrects right after a skill was used, tools fail."""

import re
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from typing import Any

from navyk.core.transcript import Entry, blocks
from navyk.core.usage import entry_hits


@dataclass(frozen=True)
class FrictionRules:
    phrases: re.Pattern[str] | None = None  # None turns the correction signal off
    chars: int = 200  # leading characters of the owner's next turn that are checked
    window: int = 3  # tool results after a read that are checked for errors
    hits: int = 2  # errors among them that make the session count


@dataclass(frozen=True)
class Friction:
    uses: int = 0
    corrected: bool = False
    errors: bool = False


def phrase_pattern(phrases: Iterable[str]) -> re.Pattern[str] | None:
    """Whole-phrase matcher for the correction list. An empty list gives no matcher."""
    parts = [re.escape(" ".join(p.split())) for p in phrases if p.strip()]
    if not parts:
        return None
    return re.compile(r"(?<!\w)(?:" + "|".join(parts) + r")(?!\w)", re.IGNORECASE)


def _owner_text(entry: Entry) -> str | None:
    """The words of a main-chain user turn written by the owner, or None for any other turn."""
    if entry["type"] != "user" or entry.get("isMeta") or entry.get("isCompactSummary"):
        return None
    for block in blocks(entry):
        text = str(block.get("text") or "")
        if block.get("type") == "text" and text and not text.startswith("<"):
            return text
    return None


def _corrected(parsed: list[Entry], index: int, rules: FrictionRules) -> bool:
    """Whether the owner's next turn after entry `index` is a correction."""
    if rules.phrases is None:
        return False
    for entry in parsed[index + 1 :]:
        text = _owner_text(entry)
        if text is not None:
            return bool(rules.phrases.search(" ".join(text.split())[: rules.chars]))
    return False


def _results(entry: Entry) -> list[dict[str, Any]]:
    return [b for b in blocks(entry) if b.get("type") == "tool_result"]


def _errors(parsed: list[Entry], index: int, rules: FrictionRules) -> bool:
    """Whether enough of the next tool results after entry `index` are errors."""
    seen = failed = 0
    for entry in parsed[index + 1 :]:
        for result in _results(entry):
            seen += 1
            failed += bool(result.get("is_error"))
            if seen >= rules.window:
                return failed >= rules.hits
    return failed >= rules.hits > 0


def friction_of(
    parsed: Iterable[Entry], names: Collection[str], rules: FrictionRules
) -> dict[str, Friction]:
    """Per named skill: uses in the session and whether it showed friction after a use."""
    entries = list(parsed)
    found: dict[str, Friction] = {}
    for index, entry in enumerate(entries):
        for name in entry_hits(entry):
            if name not in names:
                continue
            old = found.get(name, Friction())
            found[name] = Friction(
                old.uses + 1,
                old.corrected or _corrected(entries, index, rules),
                old.errors or _errors(entries, index, rules),
            )
    return found
