# SPDX-License-Identifier: MIT
"""Runs the reviewer as a headless `claude -p` call. The only code that starts a model."""

from collections.abc import Sequence

from navyk.ports.process import ProcessRunner, RunResult
from navyk.ports.reviewer import ReviewRequest

# Never available to a reviewer, whatever the allow list says: code, and the open web. A reviewer
# reads untrusted digests, so it must not be able to run or fetch what a digest tells it to.
_DENIED_TOOLS = "Bash,WebFetch,WebSearch"


class ClaudeReviewer:
    def __init__(self, runner: ProcessRunner, fallbacks: Sequence[str]) -> None:
        self._runner = runner
        self._fallbacks = tuple(fallbacks)

    def _resolve(self, command: str) -> str | None:
        for candidate in (command, *self._fallbacks):
            found = self._runner.find_executable(candidate)
            if found:
                return found
        return None

    def available(self, command: str) -> bool:
        return self._resolve(command) is not None

    def run(self, request: ReviewRequest) -> RunResult:
        executable = self._resolve(request.command)
        if executable is None:
            return RunResult(127, "", "claude not found")
        # dontAsk: nothing outside the allowed tools can run. No session is persisted.
        argv = [
            executable,
            "-p",
            request.prompt,
            "--model",
            request.model,
            "--max-turns",
            str(request.max_turns),
            "--permission-mode",
            "dontAsk",
            "--allowedTools",
            ",".join(request.allowed_tools),
            "--disallowedTools",
            _DENIED_TOOLS,
            "--no-session-persistence",
        ]
        return self._runner.run(argv, request.cwd, request.env, request.timeout)
