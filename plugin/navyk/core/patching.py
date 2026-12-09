# SPDX-License-Identifier: MIT
"""Exact-span patches and unified diffs."""

import difflib

from navyk.core.codes import ErrorCode
from navyk.core.result import Ok, Result, err


def apply_patch(text: str, old: str, new: str) -> Result[str]:
    """Replaces `old` by `new` only when `old` occurs exactly once."""
    count = text.count(old) if old else 0
    if count == 0:
        return err(ErrorCode.PATCH_NO_MATCH)
    if count > 1:
        return err(ErrorCode.PATCH_AMBIGUOUS, count=count)
    return Ok(text.replace(old, new, 1))


def unified_diff(path: str, before: str | None, after: str) -> str:
    lines = difflib.unified_diff(
        (before or "").splitlines(keepends=True),
        after.splitlines(keepends=True),
        fromfile=path if before is not None else "/dev/null",
        tofile=path,
    )
    return "".join(lines)
