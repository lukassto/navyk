# SPDX-License-Identifier: MIT
"""`navyk explain`: numbers and verdicts about why a session taught something or nothing.

Everything here is pure. The app layer runs the same steps as the review and hands the results
in. No field holds session text, only counts, source names and codes.
"""

import json
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from typing import Any

from navyk.core.transcript import Entry, blocks, is_summary

# The verdicts and next steps are catalog keys, so the key check sees them used.
SHORT = "explain.verdict.short"
NO_OWNER_TURNS = "explain.verdict.no_owner_turns"
OWNER_LOST = "explain.verdict.owner_lost"
NOT_QUOTABLE = "explain.verdict.not_quotable"
TAINTED = "explain.verdict.tainted"
ENOUGH = "explain.verdict.enough"

DONE = "explain.next.done"
ENABLE = "explain.next.enable"
RETRY = "explain.next.retry"
WAIT_DEFERRED = "explain.next.wait_deferred"
WAIT_QUEUED = "explain.next.wait_queued"
REQUEUE = "explain.next.requeue"
WAIT_SHORT = "explain.next.wait_short"
CATCH_UP = "explain.next.catch_up"

_MARKERS = ('"user"', '"assistant"')


@dataclass(frozen=True)
class Window:
    """What the transcript holds, counted the way the review counts it."""

    tool_calls: int = 0
    owner_turns: int = 0  # main chain, plain text, not injected and not model-written
    quotable: int = 0  # owner turns long enough to serve as evidence
    summaries: int = 0  # compaction summaries, written by the model
    meta: int = 0  # injected user entries (skill bodies, command expansions)
    damaged: int = 0  # lines that look like a turn but are not valid JSON


@dataclass(frozen=True)
class DigestNumbers:
    chars: int = 0
    max_chars: int = 0
    skills_chars: int = 0
    owner_window: int = 0  # owner turns in the part this pass reads
    owner_kept: int = 0
    owner_clipped: int = 0
    omitted: int = 0  # assistant and tool entries left out to fit
    summaries_skipped: int = 0
    first_call: int = 0  # the pass reads tool calls first_call + 1 to last_call
    last_call: int = 0
    total_calls: int = 0

    @property
    def owner_dropped(self) -> int:
        return max(0, self.owner_window - self.owner_kept)

    @property
    def skills_percent(self) -> int:
        return self.skills_chars * 100 // self.chars if self.chars else 0


@dataclass(frozen=True)
class QueueState:
    queued: bool = False
    attempts: int = 0
    max_attempts: int = 0
    deferred: int = 0
    max_deferrals: int = 0
    defer_reason: str = ""
    retry_after: str = ""
    reviewed: bool = False
    note: str = ""
    reviewed_at: str = ""
    reviewed_calls: int = 0
    no_proposals: bool = False

    @property
    def exhausted(self) -> bool:
        return self.queued and (
            self.attempts >= self.max_attempts or self.deferred >= self.max_deferrals
        )


@dataclass(frozen=True)
class Report:
    session: str
    window: Window
    subagents_found: int
    subagents_lost: int
    digest: DigestNumbers
    taint: tuple[str, ...]
    local: tuple[str, ...]
    approval: str
    queue: QueueState
    min_tool_calls: int
    review_enabled: bool
    mid_session: bool
    verdict: str
    next_step: str
    next_params: Mapping[str, str] = field(default_factory=dict)

    def to_json(self) -> str:
        body: dict[str, Any] = asdict(self)
        body["digest"].update(
            owner_dropped=self.digest.owner_dropped, skills_percent=self.digest.skills_percent
        )
        return json.dumps(body, indent=2, sort_keys=True)


def _damaged(line: str) -> bool:
    if not any(m in line for m in _MARKERS):
        return False
    try:
        json.loads(line)
    except json.JSONDecodeError:
        return True
    return False


def _owner_texts(entry: Entry) -> Iterable[str]:
    for block in blocks(entry):
        text = str(block.get("text") or "")
        if block.get("type") == "text" and not text.startswith("<"):
            yield text


def count_window(
    lines: Iterable[str], parsed: list[Entry], prefix: str, tool_calls: int, quote_min: int
) -> Window:
    """Counts what the review would see. `parsed` is the main-chain entries of `lines`."""
    owner = quotable = summaries = meta = 0
    for entry in parsed:
        if is_summary(entry, prefix):
            summaries += 1
        elif entry.get("isMeta"):
            meta += 1
        elif entry["type"] == "user":
            for text in _owner_texts(entry):
                owner += 1
                quotable += len(" ".join(text.split())) >= quote_min
    return Window(tool_calls, owner, quotable, summaries, meta, sum(_damaged(x) for x in lines))


def verdict(window: Window, digest: DigestNumbers, *, min_tool_calls: int, tainted: bool) -> str:
    """The first thing that stops a session from teaching, or that it has enough material."""
    if window.tool_calls < min_tool_calls:
        return SHORT
    if window.owner_turns == 0:
        return NO_OWNER_TURNS
    if digest.owner_kept == 0:
        return OWNER_LOST
    if window.quotable == 0:
        return NOT_QUOTABLE
    return TAINTED if tainted else ENOUGH


def _waiting(queue: QueueState, session: str) -> tuple[str, dict[str, str]]:
    """The next step of a session that is in the queue."""
    if queue.exhausted:
        return RETRY, {"id": session}
    if queue.defer_reason:
        return WAIT_DEFERRED, {"reason": queue.defer_reason, "at": queue.retry_after or "-"}
    return WAIT_QUEUED, {}


def next_step(
    queue: QueueState, session: str, *, short: bool, review_enabled: bool
) -> tuple[str, dict[str, str]]:
    """What to do next, as a catalog key and its parameters."""
    if queue.reviewed and not queue.queued and not queue.no_proposals:
        return DONE, {}
    if not review_enabled:
        return ENABLE, {}
    if queue.queued:
        return _waiting(queue, session)
    if queue.reviewed:
        return REQUEUE, {"date": queue.reviewed_at[:10]}
    return (WAIT_SHORT, {}) if short else (CATCH_UP, {})
