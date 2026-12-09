# SPDX-License-Identifier: MIT
"""Cutting a digest to size without losing the owner's turns."""

import re
from dataclasses import dataclass

OWNER_MARK = "USER"
# A line that starts like this is a short notice of ours and always stays.
_NOTICE_MARK = "["
_CLIPPED = re.compile(r"\[\.\.\.\+\d+ chars\]$")
_OMITTED = "[... {count} entries omitted to fit the digest ...]"
_MARK_ROOM = len(_OMITTED.format(count=999999)) + 1


@dataclass(frozen=True)
class Fitted:
    lines: list[str]
    owner_turns: int
    owner_clipped: int  # owner turns that end in a cut marker, from the line cap or from fitting
    omitted: int = 0  # assistant and tool entries left out


def _size(line: str) -> int:
    return len(line) + 1


def _is_owner(line: str) -> bool:
    return line.startswith(OWNER_MARK)


def _cut(line: str, cap: int) -> str:
    if len(line) <= cap:
        return line
    return f"{line[:cap]} [...+{len(line) - cap} chars]"


def _owner_cap(sizes: list[int], budget: int, floor: int) -> int:
    """The largest line length at which all owner lines fit the budget, but at least `floor`."""
    low, high = floor, max(sizes)
    while low < high:
        mid = (low + high + 1) // 2
        if sum(min(s, mid + 1) for s in sizes) <= budget:
            low = mid
        else:
            high = mid - 1
    return low


def _shrink_owners(lines: list[str], budget: int, floor: int) -> list[str]:
    owners = [x for x in lines if _is_owner(x)]
    if not owners or sum(map(_size, owners)) <= budget:
        return lines
    cap = _owner_cap([_size(x) for x in owners], budget, floor)
    return [_cut(x, cap) if _is_owner(x) else x for x in lines]


def _with_markers(lines: list[str], keep: set[int]) -> list[str]:
    out: list[str] = []
    gap = 0
    for i, line in enumerate(lines):
        if i in keep:
            if gap:
                out.append(_OMITTED.format(count=gap))
                gap = 0
            out.append(line)
        else:
            gap += 1
    if gap:
        out.append(_OMITTED.format(count=gap))
    return out


def fit(lines: list[str], max_chars: int, owner_share: int = 60, owner_floor: int = 300) -> Fitted:
    """Fits the lines into `max_chars`. Priority: every owner turn, the tail, the opening.

    `owner_share` percent of `max_chars` is held for the owner's turns, and they may take more
    when the other lines need less. Owner turns are cut evenly, never below `owner_floor`, only
    when they do not fit. Assistant and tool lines go first, from the middle, and a marker with
    their count stays where they were. The order stays chronological. A run of omitted lines
    costs one marker, so room for the most runs there can be is held back. With very many owner
    turns the result may exceed `max_chars`, by the floor.
    """
    if sum(map(_size, lines)) > max_chars:
        others = sum(_size(x) for x in lines if not _is_owner(x))
        budget = max(max_chars * owner_share // 100, max_chars - others)
        lines = _shrink_owners(lines, budget, owner_floor)
    owners = [x for x in lines if _is_owner(x)]
    clipped = sum(1 for x in owners if _CLIPPED.search(x))
    if sum(map(_size, lines)) <= max_chars:
        return Fitted(lines, len(owners), clipped, 0)
    must = {i for i, x in enumerate(lines) if _is_owner(x) or x.startswith(_NOTICE_MARK)}
    room = max_chars - sum(_size(lines[i]) for i in must) - _MARK_ROOM * (len(must) + 1)
    keep = set(must)
    rest = [i for i in range(len(lines)) if i not in must]
    tail = 0
    for i in reversed(rest):
        if room < _size(lines[i]):
            break
        keep.add(i)
        room -= _size(lines[i])
        tail = i
    for i in rest:
        if (tail and i >= tail) or room < _size(lines[i]):
            break
        keep.add(i)
        room -= _size(lines[i])
    return Fitted(_with_markers(lines, keep), len(owners), clipped, len(lines) - len(keep))
