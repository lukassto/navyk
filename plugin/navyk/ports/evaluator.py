# SPDX-License-Identifier: MIT
"""Port: measuring whether a skill helps, by running its eval cases with and without it."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class EvalRequest:
    command: str
    skill_dir: str
    model: str
    runs: int
    max_cost_usd: float
    timeout: int
    env: Mapping[str, str]


@dataclass(frozen=True)
class EvalResult:
    verdict: str
    delta: float | None = None
    detail: str = ""


class SkillEvaluator(Protocol):
    def evaluate(self, request: EvalRequest) -> EvalResult: ...
