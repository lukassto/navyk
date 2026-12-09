# SPDX-License-Identifier: MIT
"""The timeline: one chronological list of what navyk did, merged from its records.

Pure rules. An event holds ids, names, counts and codes, never transcript text, skill content or
free text from a draft. Every value that came from a file is neutralised before it is kept.
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

REVIEW = "review"
CHANGE = "change"
PROBLEM = "problem"
STAGED = "staged"
REQUEUE = "requeue"
ROLLBACK = "rollback"
EVAL = "eval"
KINDS = (REVIEW, CHANGE, PROBLEM, STAGED, REQUEUE, ROLLBACK, EVAL)
TODAY = "today"
SHORT_ID = 8
_SHOWN = 80
_UNSEEN = "-"
_HIDDEN = frozenset({"Cf", "Cc", "Cs", "Co", "Cn", "Zl", "Zp"})
_PLAIN = re.compile(r"[\w.,:/ \-]{1,40}")
_DAYS = re.compile(r"(\d{1,4})d")


@dataclass(frozen=True)
class Event:
    at: datetime
    kind: str
    key: str  # the message catalog key of the text
    params: Mapping[str, str] = field(default_factory=dict)
    session: str = ""
    code: str = ""
    note: str = ""  # catalog key of a mark appended to the text
    note_params: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Selection:
    since: datetime | None = None
    session: str = ""
    kind: str = ""
    limit: int = 50


def neutral(value: object) -> str:
    """Text safe to print: hidden and control characters become `?`, long text is cut."""
    text = "".join("?" if unicodedata.category(c) in _HIDDEN else c for c in str(value)).strip()
    return text if len(text) <= _SHOWN else text[: _SHOWN - 1] + "…"


def plain(value: object) -> str:
    """A short value of a closed set, like a verdict or a reason. Anything else shows as `-`."""
    text = str(value)
    return text if _PLAIN.fullmatch(text) else _UNSEEN


def count(value: object) -> str:
    """A number from a record, or `-` when it is not one."""
    return str(value) if isinstance(value, int) and not isinstance(value, bool) else _UNSEEN


def short(session: str) -> str:
    return session[:SHORT_ID] if session else _UNSEEN


def moment(value: object) -> datetime | None:
    """An ISO time as an aware datetime. A time without an offset counts as UTC."""
    if not isinstance(value, str):
        return None
    try:
        at = datetime.fromisoformat(value)
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=UTC)


def parse_since(text: str, now: datetime) -> datetime | None:
    """`today`, `7d` (the last seven days) or a date, as the instant the timeline starts."""
    word = text.strip().lower()
    if word == TODAY:
        return now.replace(hour=0, minute=0, second=0, microsecond=0)
    days = _DAYS.fullmatch(word)
    if days:
        return now - timedelta(days=int(days.group(1)))
    try:
        day = datetime.fromisoformat(word)
    except ValueError:
        return None
    return day if day.tzinfo else day.replace(tzinfo=now.tzinfo or UTC)


def select(events: Iterable[Event], pick: Selection) -> list[Event]:
    """The newest `limit` events that match, oldest first. Equal times keep their input order."""
    kept = [
        e
        for e in events
        if (pick.since is None or e.at >= pick.since)
        and (not pick.session or e.session.startswith(pick.session))
        and (not pick.kind or e.kind == pick.kind)
    ]
    kept.sort(key=lambda e: e.at)
    return kept[-pick.limit :] if pick.limit > 0 else []
