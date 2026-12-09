# SPDX-License-Identifier: MIT
"""A short hash of file text, to tell later whether a written file is still as it was written."""

import hashlib


def fingerprint(text: str) -> str:
    """Line endings are normalised, because reading a file back translates them."""
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()
