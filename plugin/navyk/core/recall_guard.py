# SPDX-License-Identifier: MIT
"""A past session is data. A snippet is shown only after the same scan that guards every write."""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from navyk.core.recall import show_marks, strip_marks
from navyk.core.scan import scan_text


@dataclass(frozen=True)
class Checked:
    """The text to show, or empty with the reason it was withheld."""

    text: str
    hidden: tuple[str, ...] = ()
    injected: bool = False

    @property
    def withheld(self) -> bool:
        return bool(self.hidden) or self.injected


def check_snippet(snippet: str, patterns: Sequence[re.Pattern[str]]) -> Checked:
    """Scans the text as it will be read, without the marks, so a mark cannot split a phrase."""
    plain = " ".join(strip_marks(snippet).split())
    report = scan_text([plain], patterns)
    if not report.clean:
        return Checked("", report.hidden, bool(report.injections))
    return Checked(show_marks(" ".join(snippet.split())))
