# SPDX-License-Identifier: MIT
"""The advisory audit of one skill: counts and codes of findings, never the text that caused them.

Pure rules. The files are read by the service. A heuristic aid, not a security boundary.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from navyk.core import risk
from navyk.core.lint import LintLimits, lint_skill
from navyk.core.scan import hidden_chars, is_hidden, scan_text

SKILL_FILE = "SKILL.md"
SYMLINK = "symlink"
TOO_MANY = "too-many-files"
TOO_LARGE = "too-large"
BINARY = "binary"
# Skips that leave part of a skill unread are a warning. A link is an error: it is never read.
_SKIP_WARN = (TOO_MANY, TOO_LARGE, BINARY)
_SEPARATORS = "\n\r\t"


@dataclass(frozen=True)
class SkillAudit:
    name: str  # already safe to print
    files: int = 0
    hidden: tuple[str, ...] = ()  # code points such as U+202E
    injections: int = 0
    secrets: int = 0
    risky: int = 0
    lint_errors: tuple[str, ...] = ()  # rule names
    lint_warnings: tuple[str, ...] = ()
    skipped: tuple[str, ...] = ()

    @property
    def errors(self) -> bool:
        return bool(
            self.hidden
            or self.injections
            or self.secrets
            or self.lint_errors
            or SYMLINK in self.skipped
        )

    @property
    def warnings(self) -> bool:
        return bool(self.risky or self.lint_warnings or any(s in self.skipped for s in _SKIP_WARN))


def safe_name(name: str, limit: int) -> str:
    """A name for output: hidden characters and line breaks become code points, and it is cut."""
    shown = "".join(f"[U+{ord(c):04X}]" if is_hidden(c) or c in _SEPARATORS else c for c in name)
    return shown[:limit]


def _count(patterns: Sequence[re.Pattern[str]], text: str) -> int:
    return sum(len(p.findall(text)) for p in patterns)


def _unique(items: Sequence[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(items))


def audit_skill(
    name: str,
    texts: Mapping[str, str],
    skipped: Sequence[str],
    injection: Sequence[re.Pattern[str]],
    secrets: Sequence[re.Pattern[str]],
    limits: LintLimits,
) -> SkillAudit:
    """Scans every text of a skill (path to content) and lints its SKILL.md."""
    hidden: list[str] = []
    phrases: list[str] = []
    leaked = risky = 0
    for path, text in texts.items():
        hidden.extend(hidden_chars(text))
        phrases.extend(scan_text([text], injection).injections)
        leaked += _count(secrets, text)
        risky += len(risk.risky_claims(text, raw=not path.endswith(".md")))
    found = lint_skill(name, texts.get(SKILL_FILE, ""), list(texts), limits)
    return SkillAudit(
        name=name,
        files=len(texts),
        hidden=_unique(hidden),
        injections=len(set(phrases)),
        secrets=leaked,
        risky=risky,
        lint_errors=_unique([f.rule for f in found if f.level == "error"]),
        lint_warnings=_unique([f.rule for f in found if f.level == "warn"]),
        skipped=_unique(skipped),
    )
