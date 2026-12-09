# SPDX-License-Identifier: MIT
"""The real process runner."""

import os
import shutil
import subprocess
import sys
import warnings
from collections.abc import Mapping, Sequence
from pathlib import Path

from navyk.ports.process import RunResult

_NOT_FOUND = 127
_TIMED_OUT = 124


class LocalProcessRunner:
    def run(
        self, command: Sequence[str], cwd: str, env: Mapping[str, str], timeout: int
    ) -> RunResult:
        try:
            done = subprocess.run(  # noqa: S603 - the command is built by navyk, never by a shell
                list(command),
                cwd=cwd,
                env=dict(env),
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
                stdin=subprocess.DEVNULL,
            )
        except FileNotFoundError as error:
            return RunResult(_NOT_FOUND, "", str(error))
        except subprocess.TimeoutExpired:
            return RunResult(_TIMED_OUT, "", "timed out")
        except OSError as error:
            return RunResult(_NOT_FOUND, "", str(error))
        return RunResult(done.returncode, done.stdout, done.stderr)

    def start_detached(
        self,
        command: Sequence[str],
        cwd: str,
        env: Mapping[str, str],
        log_path: str,
        *,
        detach: bool,
    ) -> None:
        Path(log_path).parent.mkdir(parents=True, exist_ok=True)
        argv, environment = list(command), dict(env)
        with Path(log_path).open("w", encoding="utf-8") as log:
            if not detach:
                subprocess.run(  # noqa: S603 - built by navyk, no shell
                    argv,
                    cwd=cwd,
                    env=environment,
                    stdin=subprocess.DEVNULL,
                    stdout=log,
                    stderr=log,
                    check=False,
                )
                return
            # The child outlives this process on purpose, so the Popen object is dropped
            # while it still runs. That is the situation the resource warning is about.
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", ResourceWarning)
                subprocess.Popen(  # noqa: S603 - built by navyk, no shell
                    argv,
                    cwd=cwd,
                    env=environment,
                    stdin=subprocess.DEVNULL,
                    stdout=log,
                    stderr=log,
                    start_new_session=True,
                )

    def find_executable(self, name: str) -> str | None:
        if "/" in name:
            return name if os.access(name, os.X_OK) and Path(name).is_file() else None
        return shutil.which(name)

    def python(self) -> str:
        return sys.executable
