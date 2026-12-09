# SPDX-License-Identifier: MIT
"""The Python floor: the oldest interpreter the plugin runs on, and how to show a version."""

from navyk.core.codes import ErrorCode
from navyk.core.result import Ok, Result, err

type Version = tuple[int, int]


def parse_floor(text: str) -> Result[Version]:
    """Reads `major.minor` from the shared floor file, the same text the entry guard reads."""
    parts = text.strip().split(".")
    if len(parts) != 2 or not all(p.isdigit() for p in parts):  # noqa: PLR2004 - major.minor
        return err(ErrorCode.CONFIG_INVALID, detail=f"python floor {text.strip()!r}")
    return Ok((int(parts[0]), int(parts[1])))


def show(version: Version) -> str:
    return f"{version[0]}.{version[1]}"
