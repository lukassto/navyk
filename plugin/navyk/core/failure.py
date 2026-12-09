# SPDX-License-Identifier: MIT
"""Telling a reviewer failure that will pass (a limit, a denial) from one that will not."""

import re
from collections.abc import Sequence

LIMIT = "limit"
DENIED = "denied"


def _matches(text: str, patterns: Sequence[str]) -> bool:
    for source in patterns:
        try:
            if re.search(source, text, re.IGNORECASE):
                return True
        except re.error:
            continue  # a broken pattern from the config must not break a review
    return False


def classify(output: str, limit_patterns: Sequence[str], denied_patterns: Sequence[str]) -> str:
    """`limit`, `denied` or an empty string for any other failure."""
    if _matches(output, limit_patterns):
        return LIMIT
    return DENIED if _matches(output, denied_patterns) else ""
