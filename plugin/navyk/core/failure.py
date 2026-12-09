# SPDX-License-Identifier: MIT
"""Telling why a reviewer run failed: a limit, a login, a denial, or something else."""

import re
from collections.abc import Sequence

LIMIT = "limit"
DENIED = "denied"
AUTH = "auth"

# The short reason of any other failure, for the problem row.
TIMEOUT = "timeout"
CRASHED = "crashed"
EMPTY = "empty"
ERROR = "error"

_SIGNAL_EXIT = 128  # a shell reports a process killed by a signal as 128 plus the signal number


def _matches(text: str, patterns: Sequence[str]) -> bool:
    for source in patterns:
        try:
            if re.search(source, text, re.IGNORECASE):
                return True
        except re.error:
            continue  # a broken pattern from the config must not break a review
    return False


def classify(
    output: str,
    limit_patterns: Sequence[str],
    denied_patterns: Sequence[str],
    auth_patterns: Sequence[str] = (),
) -> str:
    """`limit`, `auth`, `denied` or an empty string for any other failure."""
    if _matches(output, limit_patterns):
        return LIMIT
    if _matches(output, auth_patterns):
        return AUTH
    return DENIED if _matches(output, denied_patterns) else ""


def reason_of(returncode: int, output: str, timed_out_code: int) -> str:
    """The short reason of a failure that is not a limit, a login or a denial."""
    if returncode == timed_out_code:
        return TIMEOUT
    if returncode < 0 or returncode > _SIGNAL_EXIT:
        return CRASHED
    return ERROR if output.strip() else EMPTY
