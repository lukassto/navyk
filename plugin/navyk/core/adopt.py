# SPDX-License-Identifier: MIT
"""Taking a hand-written skill under navyk's management, and giving it back. Pure text rules."""

import re
from collections.abc import Sequence

from navyk.core import frontmatter
from navyk.core.curate import ORIGIN
from navyk.core.models import CLEAN
from navyk.core.result import Ok, Result

# What adoption sets and what releasing takes away. `created` stays: it may have been there before.
RELEASED_KEYS = ("origin", "provenance", "adopted")


def adopted_text(text: str, today: str) -> Result[str]:
    """The skill text with the keys that mark it as managed. `created` is kept when present."""
    stamped = frontmatter.stamp(text, {"created": today})
    if not isinstance(stamped, Ok):
        return stamped
    out = stamped.value
    for key, value in (("origin", ORIGIN), ("provenance", CLEAN), ("adopted", today)):
        done = frontmatter.set_key(out, key, value)
        if not isinstance(done, Ok):
            return done
        out = done.value
    return Ok(out)


def released_text(text: str, keys: Sequence[str] = RELEASED_KEYS) -> str:
    """The skill text without the management keys. A text with no frontmatter is unchanged."""
    parts = frontmatter.split(text)
    if parts is None:
        return text
    head = parts[0]
    for key in keys:
        head = re.sub(rf"^{re.escape(key)}:.*\n?", "", head, flags=re.MULTILINE)
    return "---" + head.rstrip("\n") + "\n---" + text[3 + len(parts[0]) + 4 :]
