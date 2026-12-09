# SPDX-License-Identifier: MIT
"""Whether a new text copies something out of a tainted one. Taint must survive a merge."""

from navyk.core import risk

# A verbatim run of this many characters (whitespace collapsed) counts as a copy.
_SPAN = 40


def _flat(text: str) -> str:
    return " ".join(text.split())


def copies(text: str, source: str) -> bool:
    """True when the text shares a risky claim or a long verbatim span with the source."""
    if not text or not source:
        return False
    flat_text, flat_source = _flat(text), _flat(source)
    if set(risk.risky_claims(text)) & set(risk.risky_claims(source)):
        return True
    seen = {hash(flat_source[i : i + _SPAN]) for i in range(len(flat_source) - _SPAN + 1)}
    return any(hash(flat_text[i : i + _SPAN]) in seen for i in range(len(flat_text) - _SPAN + 1))
