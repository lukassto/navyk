# SPDX-License-Identifier: MIT
"""The rows of the problem record: what failed, where, and what happens next."""

import re
from dataclasses import dataclass
from typing import Any

from navyk.core.codes import ErrorCode

RETRY = "retry"
GIVEN_UP = "given_up"
SKIPPED = "skipped"
KINDS = ("review", "curate", "eval", "recall")
# What the stage of a refused proposal is, from the code. A code not listed here is a write.
_STAGES: tuple[tuple[str, str], ...] = (
    ("E_EVAL_FAILED", "eval"),
    ("E_REVIEW_LOCK", "lock"),
    ("E_REVIEW_GIVEN_UP", "queue"),
    ("E_STATE_", "state"),
    ("E_SCAN_", "scan"),
    ("E_RISK_", "judge"),
    ("E_POLICY_", "judge"),
    ("E_PROPOSAL_", "judge"),
    ("E_EVAL_", "judge"),
    ("E_MEMORY_", "judge"),
    ("E_SKILL_UNREADABLE", "read"),
    ("E_SUBAGENT_UNREADABLE", "read"),
    ("E_SKILL_", "plan"),
    ("E_PATCH_", "plan"),
    ("E_LINT_", "plan"),
    ("E_SCOPE_", "plan"),
    ("E_QUEUE_", "queue"),
    ("E_REVIEW_BUSY", "lock"),
    ("E_REVIEW_", "reviewer"),
    ("E_STAGE_", "write"),
    ("E_IO_READ", "read"),
    ("E_RECALL_", "index"),
)
_SAFE = re.compile(r"[\w.,:/ \-]{1,80}")


@dataclass(frozen=True)
class Problem:
    at: str
    kind: str
    stage: str
    code: str
    message: str
    session: str = ""
    attempt: int = 0
    outcome: str = RETRY
    subject: str = ""

    def to_json(self) -> dict[str, Any]:
        return dict(self.__dict__)

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Problem | None":
        try:
            return cls(
                at=str(data["at"]),
                kind=str(data["kind"]),
                stage=str(data["stage"]),
                code=str(data["code"]),
                message=str(data.get("message", "")),
                session=str(data.get("session", "")),
                attempt=int(data.get("attempt", 0)),
                outcome=str(data.get("outcome", RETRY)),
                subject=str(data.get("subject", "")),
            )
        except (KeyError, TypeError, ValueError):
            return None


def stage_of(code: ErrorCode | str) -> str:
    text = str(code)
    return next((stage for prefix, stage in _STAGES if text.startswith(prefix)), "write")


def safe_value(value: object) -> bool:
    """A parameter short and plain enough to keep in a row. Anything else is replaced."""
    return _SAFE.fullmatch(str(value)) is not None
