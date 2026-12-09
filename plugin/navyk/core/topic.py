# SPDX-License-Identifier: MIT
"""Content words, to tell whether a quote is about the lesson that cites it."""

import re

_WORD = re.compile(r"[^\W\d_]{4,}")


def content_words(text: str) -> frozenset[str]:
    """Lower-case words of four letters or more. Short words carry no topic."""
    return frozenset(w.casefold() for w in _WORD.findall(text))


def shared(quote: str, others: list[str]) -> int:
    """How many content words the quote has in common with the other texts."""
    return len(content_words(quote) & content_words(" ".join(others)))
