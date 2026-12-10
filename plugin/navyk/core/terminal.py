# SPDX-License-Identifier: MIT
"""Text that is safe to print to a terminal, whatever model or file it came from.

An escape sequence can move the cursor, rewrite the screen or set the title. A line break can
forge a line of output. Bidirectional and zero-width characters can reorder or hide text. All of
them are replaced by a visible `?`.
"""

import unicodedata

_HIDDEN = frozenset({"Cf", "Cc", "Cs", "Co", "Cn", "Zl", "Zp"})
_REPLACEMENT = "?"


def clean(value: object, keep: str = "") -> str:
    """The text with every control, format and unassigned character replaced.

    `keep` names characters that stay, for a text whose own line structure is trusted.
    """
    return "".join(
        _REPLACEMENT if c not in keep and unicodedata.category(c) in _HIDDEN else c
        for c in str(value)
    )
