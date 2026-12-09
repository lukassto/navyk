# SPDX-License-Identifier: MIT
"""Port: the model that reviews a session. The only place a model call can start."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from navyk.ports.process import RunResult


@dataclass(frozen=True)
class ReviewRequest:
    command: str
    prompt: str
    model: str
    max_turns: int
    allowed_tools: Sequence[str]
    cwd: str
    env: Mapping[str, str]
    timeout: int


class ReviewerRunner(Protocol):
    def available(self, command: str) -> bool: ...

    def run(self, request: ReviewRequest) -> RunResult: ...
