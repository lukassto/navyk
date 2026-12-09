# SPDX-License-Identifier: MIT
"""Searching past sessions: what is stored, how a query is read and how a snippet is cut.

Pure rules. Storage is the recall port's job. Only the words that people and Claude wrote are
stored, never what a tool returned, because tool output holds secrets, file contents and web pages.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from navyk.core.transcript import Entry, blocks

# Private-use characters mark the matched words inside a snippet. The index strips them from every
# stored text, so a session can never forge a mark. They become visible brackets at the very end.
MARK_OPEN = ""
MARK_CLOSE = ""
SHOWN_OPEN = "[["
SHOWN_CLOSE = "]]"
ELLIPSIS = "..."
_MAX_TERM = 64
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_TERM = re.compile(r"[^\W_]+")
# Words that are operators in a search box. A person typing them means "and", which is the default.
_OPERATORS = frozenset({"and", "or", "not", "near"})


@dataclass(frozen=True)
class Passage:
    role: str  # "user" or "assistant"
    text: str


@dataclass(frozen=True)
class RecallDoc:
    """One finished session as the index stores it. No passages means: seen, nothing to search."""

    session_id: str
    project: str
    day: str
    title: str
    tainted: bool
    passages: tuple[Passage, ...]


@dataclass(frozen=True)
class RecallQuery:
    terms: tuple[str, ...]
    project: str = ""
    since: str = ""
    limit: int = 5


@dataclass(frozen=True)
class RecallHit:
    session_id: str
    project: str
    day: str
    snippet: str  # with MARK_OPEN and MARK_CLOSE around the matched words
    tainted: bool
    passage: int = 0  # 1-based position of the matching passage in its session, 0 when unknown


@dataclass(frozen=True)
class RecallPassage:
    number: int  # 1-based position in the session
    role: str
    text: str


@dataclass(frozen=True)
class RecallWindow:
    """A run of the stored passages of one session, for browsing around a hit."""

    session_id: str
    project: str
    day: str
    tainted: bool
    total: int
    passages: tuple[RecallPassage, ...]


@dataclass(frozen=True)
class RecallStats:
    sessions: int
    passages: int
    fts5: bool  # whether searches rank with FTS5 (False: plain scan)


def strip_marks(text: str) -> str:
    return text.replace(MARK_OPEN, "").replace(MARK_CLOSE, "")


def show_marks(text: str) -> str:
    return text.replace(MARK_OPEN, SHOWN_OPEN).replace(MARK_CLOSE, SHOWN_CLOSE)


def terms_of(text: str, limit: int) -> tuple[str, ...]:
    """The distinct lower-case words of a query. Punctuation, quotes and operator words are dropped.

    Every term is letters and digits only, so it is safe inside an FTS5 phrase and inside a LIKE.
    """
    found = (word.casefold()[:_MAX_TERM] for word in _TERM.findall(text))
    return tuple(dict.fromkeys(w for w in found if w not in _OPERATORS))[:limit]


def match_expression(terms: Iterable[str]) -> str:
    """An FTS5 query that requires every term: one quoted phrase per term, joined by a space."""
    return " ".join(f'"{term}"' for term in terms)


def valid_day(text: str) -> bool:
    return bool(_DAY.fullmatch(text))


def day_of(timestamp: str) -> str:
    """The date part of an ISO time stamp, or an empty string."""
    head = timestamp[:10]
    return head if valid_day(head) else ""


def project_matches(stored: str, wanted: str) -> bool:
    """The whole path, or its last folder names: `navyk` matches `/work/navyk`."""
    if not wanted:
        return True
    return stored == wanted or stored.endswith("/" + wanted.lstrip("/"))


def session_cwd(parsed: Iterable[Entry]) -> str:
    return next((str(e["cwd"]) for e in parsed if e.get("cwd")), "")


def passages_of(parsed: Iterable[Entry], max_chars: int, max_total: int) -> tuple[Passage, ...]:
    """The text blocks of the owner's turns and of the replies. Tool calls and results never."""
    found: list[Passage] = []
    total = 0
    for entry in parsed:
        if entry.get("isMeta"):
            continue
        for block in blocks(entry):
            text = str(block.get("text") or "").strip()[:max_chars]
            # A user turn that starts with "<" is a command echo or a system reminder, not words.
            if block.get("type") != "text" or not text or text.startswith("<"):
                continue
            if total + len(text) > max_total:
                return tuple(found)
            total += len(text)
            found.append(Passage(str(entry["type"]), strip_marks(text)))
    return tuple(found)


def _marker(terms: Iterable[str]) -> re.Pattern[str] | None:
    words = sorted({re.escape(t) for t in terms if t}, key=len, reverse=True)
    return re.compile("|".join(words), re.IGNORECASE) if words else None


def occurrences(text: str, terms: Iterable[str]) -> int:
    marker = _marker(terms)
    return len(marker.findall(text)) if marker else 0


def make_snippet(text: str, terms: tuple[str, ...], words: int) -> str:
    """About `words` words around the first match, with the matched words marked."""
    marker = _marker(terms)
    parts = text.split()
    first = next((i for i, w in enumerate(parts) if marker and marker.search(w)), 0)
    start = max(first - words // 4, 0)
    window = parts[start : start + words]
    body = " ".join(window)
    if marker:
        body = marker.sub(lambda m: f"{MARK_OPEN}{m.group(0)}{MARK_CLOSE}", body)
    head = ELLIPSIS + " " if start > 0 else ""
    tail = " " + ELLIPSIS if start + words < len(parts) else ""
    return head + body + tail


def window_bounds(total: int, around: int | None, size: int) -> tuple[int, int]:
    """First and last passage number to show: `size` on each side of `around`, else the start."""
    if around is None:
        return 1, min(total, 2 * size + 1)
    return max(around - size, 1), min(around + size, total)


def parse_around(text: str, session: str) -> int | None:
    """A passage number, or a hit id written as `session#number`. None when it is neither."""
    head, sep, tail = text.rpartition("#")
    if sep and head != session:
        return None
    return int(tail) if tail.isascii() and tail.isdigit() and int(tail) > 0 else None
