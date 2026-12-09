# SPDX-License-Identifier: MIT
"""Fakes of the process, reviewer and evaluator ports."""

from collections.abc import Callable, Mapping, Sequence

from navyk.ports.evaluator import EvalRequest, EvalResult
from navyk.ports.process import RunResult
from navyk.ports.reviewer import ReviewRequest


class FakeProcessRunner:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []
        self.detached: list[tuple[list[str], str, bool]] = []
        self.installed: set[str] = {"claude", "git"}
        self.results: dict[str, RunResult] = {}

    def run(
        self, command: Sequence[str], cwd: str, env: Mapping[str, str], timeout: int
    ) -> RunResult:
        self.calls.append(list(command))
        return self.results.get(command[0], RunResult(0))

    def start_detached(
        self,
        command: Sequence[str],
        cwd: str,
        env: Mapping[str, str],
        log_path: str,
        *,
        detach: bool,
    ) -> None:
        self.detached.append((list(command), log_path, detach))

    def find_executable(self, name: str) -> str | None:
        return name if name in self.installed else None

    def python(self) -> str:
        return "python3"


class FakeReviewer:
    """Records the request. A script may write drafts the way a real reviewer would."""

    def __init__(self) -> None:
        self.requests: list[ReviewRequest] = []
        self.present = True
        self.returncode = 0
        self.stdout = "out"
        self.stderr = "err"
        self.script: Callable[[ReviewRequest], None] | None = None

    def available(self, command: str) -> bool:
        return self.present

    def run(self, request: ReviewRequest) -> RunResult:
        self.requests.append(request)
        if self.script:
            self.script(request)
        return RunResult(self.returncode, self.stdout, self.stderr)


class FakeEvaluator:
    def __init__(self) -> None:
        self.requests: list[EvalRequest] = []
        self.verdict = "keep"
        self.detail = ""

    def evaluate(self, request: EvalRequest) -> EvalResult:
        self.requests.append(request)
        return EvalResult(self.verdict, 1.0, self.detail)
