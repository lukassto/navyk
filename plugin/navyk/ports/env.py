# SPDX-License-Identifier: MIT
"""Port: the process environment."""

from typing import Protocol


class Environment(Protocol):
    def get(self, key: str) -> str | None: ...

    def all(self) -> dict[str, str]: ...

    def home(self) -> str:
        """The user's home folder."""
        ...

    def cwd(self) -> str: ...

    def token_hex(self, nbytes: int) -> str:
        """Random hex text from the operating system's secure source."""
        ...

    def is_terminal(self) -> bool:
        """True when both standard input and standard output are a terminal."""
        ...

    def python_version(self) -> tuple[int, int]:
        """The (major, minor) of the interpreter that runs navyk."""
        ...
