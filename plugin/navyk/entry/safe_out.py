# SPDX-License-Identifier: MIT
"""An output stream that cannot carry control sequences to the terminal."""

from collections.abc import Iterable
from typing import TextIO

from navyk.core.terminal import clean

_KEEP = "\n"  # the line structure is navyk's own, a message parameter cannot add one


class SafeOut:
    """Wraps a stream and passes everything written through `clean`.

    An escape sequence from a draft name or a skill file never reaches the terminal, even where a
    line is built by hand.
    """

    def __init__(self, inner: TextIO) -> None:
        self._inner = inner

    def write(self, text: str) -> int:
        return self._inner.write(clean(text, _KEEP))

    def writelines(self, lines: Iterable[str]) -> None:
        for line in lines:
            self.write(line)

    def flush(self) -> None:
        self._inner.flush()
