# SPDX-License-Identifier: MIT
"""The plain data the layers pass around."""

from dataclasses import dataclass
from typing import Any

KINDS: tuple[str, ...] = ("create", "patch", "write_file", "memory", "archive")
MEMORY_TYPES: tuple[str, ...] = ("user", "project", "feedback", "reference")
CLEAN = "clean"
TAINTED = "tainted"


@dataclass(frozen=True)
class Evidence:
    kind: str  # "quote" or "tool_call"
    text: str


@dataclass(frozen=True)
class EvalCase:
    name: str
    prompt: str
    criteria: str


@dataclass(frozen=True)
class Proposal:
    """One suggested change. The reviewer writes it as JSON, the writer decides on it."""

    kind: str
    skill: str = ""
    file: str = "SKILL.md"
    text: str = ""
    old: str = ""
    new: str = ""
    reason: str = ""
    memory_type: str = ""
    description: str = ""
    quote: str = ""
    from_skills: tuple[str, ...] = ()
    evidence: tuple[Evidence, ...] = ()
    eval_cases: tuple[EvalCase, ...] = ()

    def written_text(self) -> tuple[str, ...]:
        """Every text the proposal would put into a skill or into memory."""
        return tuple(t for t in (self.text, self.new, self.description) if t)


@dataclass(frozen=True)
class Provenance:
    """Where a change came from. Stored in the skill metadata and in the ledger."""

    taint: str = CLEAN
    session: str = ""
    source: str = "review"

    @property
    def tainted(self) -> bool:
        return self.taint == TAINTED


@dataclass(frozen=True)
class QueueRow:
    session_id: str
    project: str
    transcript_path: str
    tool_calls: int
    ended_at: str
    cwd: str = ""
    started_at: str = ""
    title: str = ""
    reviewed_tool_calls: int = 0
    attempts: int = 0
    deferred: int = 0  # reviews stopped by a limit or a denial, which cost no attempt
    retry_after: str = ""
    defer_reason: str = ""
    defer_drafts: str = ""  # the drafts folder in use when the review was deferred
    untrusted_sources: tuple[str, ...] = ()
    local_sources: tuple[str, ...] = ()  # mild: local files outside the project, no taint

    def to_json(self) -> dict[str, Any]:
        return {
            **self.__dict__,
            "untrusted_sources": list(self.untrusted_sources),
            "local_sources": list(self.local_sources),
        }

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "QueueRow | None":
        try:
            return cls(
                session_id=str(data["session_id"]),
                project=str(data["project"]),
                transcript_path=str(data["transcript_path"]),
                tool_calls=int(data["tool_calls"]),
                ended_at=str(data.get("ended_at", "")),
                cwd=str(data.get("cwd", "")),
                started_at=str(data.get("started_at", "")),
                title=str(data.get("title", "")),
                reviewed_tool_calls=int(data.get("reviewed_tool_calls", 0)),
                attempts=int(data.get("attempts", 0)),
                deferred=int(data.get("deferred", 0)),
                retry_after=str(data.get("retry_after", "")),
                defer_reason=str(data.get("defer_reason", "")),
                defer_drafts=str(data.get("defer_drafts", "")),
                untrusted_sources=tuple(str(s) for s in data.get("untrusted_sources", ())),
                local_sources=tuple(str(s) for s in data.get("local_sources", ())),
            )
        except (KeyError, TypeError, ValueError):
            return None


@dataclass(frozen=True)
class SessionFacts:
    """What a session verifiably contained. Evidence and risky claims are checked against it."""

    owner_text: str = ""
    assistant_text: str = ""
    ran: tuple[str, ...] = ()  # inputs of tool calls that succeeded
    attempted: tuple[str, ...] = ()  # inputs of every tool call
    untrusted: tuple[str, ...] = ()  # sources of outside content, which taint the session
    local: tuple[str, ...] = ()  # local files outside the project, recorded, no taint
    loaded_skills: tuple[str, ...] = ()
    tool_calls: int = 0  # tool calls in the part of the transcript that was read

    @property
    def tainted(self) -> bool:
        return bool(self.untrusted)


@dataclass(frozen=True)
class SkillInfo:
    name: str
    path: str
    description: str = ""
    origin: str = ""
    provenance: str = CLEAN
    created: str = ""
    pinned: bool = False
    locked: bool = False
    flat: bool = False
    uses: int = 0
    last_used: str = ""
    recent_uses: int = 0  # uses inside `curator.usage_window_days`
    patches: int = 0  # applied patches in the ledger
    last_patched: str = ""
    reused_after_patch: bool | None = None  # None when never patched
