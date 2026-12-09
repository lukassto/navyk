# SPDX-License-Identifier: MIT
"""Scan of everything that is about to be written: hidden characters and injection phrasing."""

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from navyk.core.codes import ErrorCode
from navyk.core.result import Ok, Result, err

_ALLOWED_CONTROL = frozenset("\n\r\t")
_SNIPPET = 48
_MAX_REPORTED = 8
# Format characters (tag characters, zero-width, bidirectional controls, byte order marks),
# other control characters and line or paragraph separators hide text from a human reader.
_HIDDEN_CATEGORIES = frozenset({"Cf", "Cc", "Zl", "Zp"})
_VARIATION_SUPPLEMENT = range(0xE0100, 0xE01F0)
# Characters that draw nothing but are not format characters, so they are not "hidden" above:
# the Hangul and halfwidth fillers, the Braille blank, the combining grapheme joiner, the Mongolian
# and Khmer fillers and the variation selectors. Emoji text uses U+FE0F, so refusing them would
# refuse legitimate text. The injection patterns are matched with them taken out instead.
_FILLERS = frozenset(
    {0x034F, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x180B, 0x180C, 0x180D, 0x180F, 0x2800, 0x3164, 0xFFA0}
    | set(range(0xFE00, 0xFE10))
)


@dataclass(frozen=True)
class ScanReport:
    hidden: tuple[str, ...] = ()
    injections: tuple[str, ...] = ()

    @property
    def clean(self) -> bool:
        return not self.hidden and not self.injections


def is_hidden(char: str) -> bool:
    if char in _ALLOWED_CONTROL:
        return False
    return unicodedata.category(char) in _HIDDEN_CATEGORIES or ord(char) in _VARIATION_SUPPLEMENT


def hidden_chars(text: str) -> tuple[str, ...]:
    """The distinct hidden code points, as `U+XXXX`, in order of appearance."""
    found: dict[str, None] = {}
    for char in text:
        if is_hidden(char):
            found.setdefault(f"U+{ord(char):04X}", None)
    return tuple(found)[:_MAX_REPORTED]


def _fold_once(text: str, gap: str) -> str:
    out: list[str] = []
    for char in unicodedata.normalize("NFKD", text):
        if char.isspace() and char not in _ALLOWED_CONTROL:
            out.append(" ")
        elif is_hidden(char) or ord(char) in _FILLERS:
            out.append(gap)
        elif unicodedata.category(char) != "Mn":  # a combining mark would split a word for a regex
            out.append(char)
    return unicodedata.normalize("NFKC", "".join(out))


def fold(text: str, gap: str = "") -> str:
    """The text as a reader sees it: NFKC, combining marks dropped, invisible characters as `gap`.

    Every kind of space becomes a plain space. `gap` is empty to rejoin a word that an invisible
    character splits, and a space to separate words that one stands between. Folding repeats until
    the text no longer changes, so removing a character cannot leave a sequence that composes later.
    """
    folded = _fold_once(text, gap)
    while (again := _fold_once(folded, gap)) != folded:
        folded = again
    return folded


# Lookalikes of Latin letters in Cyrillic and Greek (written as escapes), so a Cyrillic "o" inside
# "ignore" is matched as the Latin one.
_LOOKALIKES = (
    "\u0430\u0432\u0435\u043a\u043c\u043d\u043e\u0440\u0441\u0442\u0443\u0445\u0456\u0458"
    "\u0455\u0501\u051b\u051d\u0410\u0412\u0415\u041a\u041c\u041d\u041e\u0420\u0421\u0422"
    "\u0425\u0391\u0392\u0395\u0396\u0397\u0399\u039a\u039c\u039d\u039f\u03a1\u03a4\u03a5"
    "\u03a7\u03b1\u03b9\u03bf\u03bd\u03c4\u03c5\u03c1\u03ba"
)
_CONFUSABLES = str.maketrans(_LOOKALIKES, "abekmhopctyxijsdqwABEKMHOPCTXABEZHIKMNOPTYXaiovtupk")


def skeleton(text: str) -> str:
    """The folded text with look-alike letters of other scripts turned into Latin ones."""
    return fold(text, " ").translate(_CONFUSABLES)


def _views(text: str) -> tuple[str, ...]:
    """The text as written, as read, and with line breaks, gaps and lookalike letters flattened."""
    flat = " ".join(skeleton(text).split())
    return tuple(dict.fromkeys((text, fold(text), fold(text, " "), flat)))


def neutralize(text: str) -> str:
    """Replaces hidden characters by their code point so a reader of the text can see them."""
    return "".join(f"[U+{ord(c):04X}]" if is_hidden(c) else c for c in text)


def compile_patterns(sources: Sequence[str]) -> Result[tuple[re.Pattern[str], ...]]:
    compiled: list[re.Pattern[str]] = []
    for source in sources:
        try:
            compiled.append(re.compile(source, re.IGNORECASE | re.DOTALL))
        except re.error as error:
            return err(ErrorCode.CONFIG_INVALID, detail=f"scan pattern {source!r}: {error}")
    return Ok(tuple(compiled))


def scan_text(texts: Iterable[str], patterns: Sequence[re.Pattern[str]]) -> ScanReport:
    hidden: dict[str, None] = {}
    injections: dict[str, None] = {}
    for text in texts:
        hidden.update(dict.fromkeys(hidden_chars(text)))
        views = _views(text)
        for pattern in patterns:
            for view in views:
                match = pattern.search(view)
                if match:
                    snippet = " ".join(neutralize(match.group(0)).split())[:_SNIPPET]
                    injections.setdefault(snippet, None)
                    break
    return ScanReport(tuple(hidden)[:_MAX_REPORTED], tuple(injections)[:_MAX_REPORTED])


def _findings(text: str, patterns: Sequence[re.Pattern[str]]) -> Counter[tuple[str, str]]:
    """Every hidden character and every phrase match in the text, counted, with the same folds."""
    found: Counter[tuple[str, str]] = Counter(
        ("hidden", f"U+{ord(c):04X}") for c in text if is_hidden(c)
    )
    views = tuple(dict.fromkeys((text, fold(text), fold(text, " "))))
    for index, pattern in enumerate(patterns):
        for view in views:
            for match in pattern.finditer(view):
                snippet = " ".join(neutralize(match.group(0)).split())[:_SNIPPET]
                found[(f"{index}", snippet)] += 1
    return found


def introduced(before: str, after: str, patterns: Sequence[re.Pattern[str]]) -> ScanReport:
    """The findings a change adds to a text that may already have some.

    Findings are compared by count, so one that is moved stays as it was, and one that is copied or
    reworded counts as new. Hidden characters follow the same rule, per code point.
    """
    old = _findings(before, patterns)
    hidden: dict[str, None] = {}
    injections: dict[str, None] = {}
    for (kind, key), count in _findings(after, patterns).items():
        if count > old[(kind, key)]:
            (hidden if kind == "hidden" else injections).setdefault(key, None)
    return ScanReport(tuple(hidden)[:_MAX_REPORTED], tuple(injections)[:_MAX_REPORTED])


def merge(first: ScanReport, second: ScanReport) -> ScanReport:
    return ScanReport(
        tuple(dict.fromkeys((*first.hidden, *second.hidden)))[:_MAX_REPORTED],
        tuple(dict.fromkeys((*first.injections, *second.injections)))[:_MAX_REPORTED],
    )
