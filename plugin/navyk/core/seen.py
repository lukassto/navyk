# SPDX-License-Identifier: MIT
"""Read before write: a change to a skill needs the pass to have been shown the skill's text."""

import hashlib
from collections.abc import Mapping

from navyk.core.models import Proposal

# Kinds that change or remove a skill that already exists. A new skill has nothing to read.
GUARDED = ("patch", "write_file", "archive")


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def block(name: str, text: str) -> list[str]:
    """The lines that show one skill's text in a digest.

    Every line is marked, so text inside the skill cannot pass for a heading of the digest.
    """
    return [f"### {name}", *(f"| {line}" for line in text.splitlines()), ""]


def was_read(p: Proposal, seen: Mapping[str, str] | None, current: str | None) -> bool:
    """True when the proposal needs no reading, or the pass saw exactly the text now on disk."""
    if seen is None or p.kind not in GUARDED or current is None:
        return True
    return seen.get(p.skill) == current
