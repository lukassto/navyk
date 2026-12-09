# SPDX-License-Identifier: MIT
"""Port: running other programs."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

# The return code of a run that was stopped at its timeout.
TIMED_OUT = 124


@dataclass(frozen=True)
class RunResult:
    returncode: int
    stdout: str = ""
    stderr: str = ""


class ProcessRunner(Protocol):
    def run(
        self, command: Sequence[str], cwd: str, env: Mapping[str, str], timeout: int
    ) -> RunResult:
        """Runs to the end. A timeout or a missing program is a nonzero return code."""
        ...

    def start_detached(
        self,
        command: Sequence[str],
        cwd: str,
        env: Mapping[str, str],
        log_path: str,
        *,
        detach: bool,
    ) -> None:
        """Starts a program that outlives the caller. Without `detach` it runs to the end first."""
        ...

    def find_executable(self, name: str) -> str | None: ...

    def python(self) -> str:
        """The interpreter that runs the plugin."""
        ...
