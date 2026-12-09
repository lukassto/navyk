# SPDX-License-Identifier: MIT
"""The pure rules of bounded logs: when a file rotates, what is cut, and what is pruned."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

_ROTATED = re.compile(r"\.(\d+)$")
_DAY_SECONDS = 86400


@dataclass(frozen=True)
class LogLimits:
    max_bytes: int  # one live file, before it rotates
    keep: int  # rotated files kept next to the live one
    budget_bytes: int  # the whole logs folder
    max_age_days: int
    capture_bytes: int  # captured output of one reviewer run


@dataclass(frozen=True)
class LogFile:
    name: str
    size: int
    age_seconds: float


def is_rotated(name: str) -> bool:
    return _ROTATED.search(name) is not None


def base_name(name: str) -> str:
    return _ROTATED.sub("", name)


def truncate(text: str, limit: int, template: str) -> str:
    """The first `limit` bytes of the text and a visible marker that says how many were cut."""
    raw = text.encode("utf-8")
    if len(raw) <= limit:
        return text
    kept = raw[:limit].decode("utf-8", errors="ignore")
    cut = len(raw) - len(kept.encode("utf-8"))
    return kept + template.replace("{n}", str(cut))


def tail(text: str, limit: int, template: str) -> str:
    """The last `limit` bytes of the text, after a marker that says how many were cut."""
    raw = text.encode("utf-8")
    if len(raw) <= limit:
        return text
    kept = raw[len(raw) - limit :].decode("utf-8", errors="ignore")
    cut = len(raw) - len(kept.encode("utf-8"))
    return template.replace("{n}", str(cut)) + kept


def rotation_names(name: str, keep: int) -> list[tuple[str, str]]:
    """The moves of one rotation, last first: `name.2` to `name.3`, `name.1` to `name.2`, ..."""
    if keep <= 0:
        return []
    moves = [(f"{name}.{i}", f"{name}.{i + 1}") for i in range(keep - 1, 0, -1)]
    return [*moves, (name, f"{name}.1")]


def needs_rotation(size: int, incoming: int, limits: LogLimits) -> bool:
    return size > 0 and size + incoming > limits.max_bytes


def doomed(files: Sequence[LogFile], live: Iterable[str], limits: LogLimits) -> list[str]:
    """Files to delete: older than the age limit, then oldest first until the budget holds.

    The live files in `live` are never chosen, so a log that is being written stays. Only logs are
    ever deleted by this rule.
    """
    protected = set(live)
    candidates = sorted((f for f in files if f.name not in protected), key=lambda f: -f.age_seconds)
    limit_age = limits.max_age_days * _DAY_SECONDS
    chosen = [f for f in candidates if f.age_seconds > limit_age]
    total = sum(f.size for f in files) - sum(f.size for f in chosen)
    for f in candidates:
        if total <= limits.budget_bytes:
            break
        if f not in chosen:
            chosen.append(f)
            total -= f.size
    return [f.name for f in chosen]
