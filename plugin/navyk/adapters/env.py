# SPDX-License-Identifier: MIT
"""The real process environment."""

import os
import secrets
import sys
from pathlib import Path


class ProcessEnvironment:
    def get(self, key: str) -> str | None:
        return os.environ.get(key) or None

    def all(self) -> dict[str, str]:
        return dict(os.environ)

    def home(self) -> str:
        return str(Path.home())

    def cwd(self) -> str:
        return str(Path.cwd())

    def token_hex(self, nbytes: int) -> str:
        return secrets.token_hex(nbytes)

    def is_terminal(self) -> bool:
        return sys.stdin.isatty() and sys.stdout.isatty()

    def python_version(self) -> tuple[int, int]:
        return (sys.version_info.major, sys.version_info.minor)
