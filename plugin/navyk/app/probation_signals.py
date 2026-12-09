# SPDX-License-Identifier: MIT
"""Gathers the harm signals of skills: the re-scan, and the sessions that used them.

Everything here is deterministic and bounded: a few newest transcripts, a time budget, no model.
"""

from dataclasses import dataclass, field
from datetime import datetime

from navyk.app import fsresult
from navyk.app.audit import audit_dir
from navyk.app.deps import Deps
from navyk.app.inventory import transcripts
from navyk.app.rulesets import friction_rules
from navyk.core.friction import friction_of
from navyk.core.models import TAINTED, SkillInfo
from navyk.core.paths import parent
from navyk.core.result import Ok
from navyk.core.transcript import entries


@dataclass(frozen=True)
class Sessions:
    """Per skill name: uses, and distinct sessions with a correction or with tool errors."""

    uses: dict[str, int] = field(default_factory=dict)
    corrected: dict[str, int] = field(default_factory=dict)
    errored: dict[str, int] = field(default_factory=dict)


def scan_reasons(deps: Deps, skills: list[SkillInfo]) -> dict[str, tuple[str, ...]]:
    """Reason codes of error-level findings per skill. A clean skill has no entry.

    This is the audit with the scanner and lint of the current version. A risky claim in a skill
    from a session that used outside content counts as an error, because such a skill may not
    carry one. A link or a skill that cannot be scanned is not a finding.
    """
    found: dict[str, tuple[str, ...]] = {}
    for skill in skills:
        folder = parent(parent(skill.path))
        done = audit_dir(deps, folder, skill.name)
        if not isinstance(done, Ok):
            continue
        a = done.value
        wanted = (
            ("scan-hidden", bool(a.hidden)),
            ("scan-injection", a.injections > 0),
            ("scan-secret", a.secrets > 0),
            ("scan-lint", bool(a.lint_errors)),
            ("scan-risky", a.risky > 0 and skill.provenance == TAINTED),
        )
        codes = tuple(code for code, on in wanted if on)
        if codes:
            found[skill.name] = codes
    return found


def _newest(deps: Deps, project: str, since: str) -> list[str]:
    """Main-session transcripts changed on or after `since`, newest first, at most the cap."""
    stamped = []
    for is_main, path in transcripts(deps, project):
        at = deps.fs.modified(path)
        if is_main and at is not None and at.date().isoformat() >= since:
            stamped.append((at, path))
    ordered = sorted(stamped, reverse=True)
    return [path for _, path in ordered[: deps.settings.number("probation.max_transcripts")]]


def read_sessions(
    deps: Deps, project: str, names: set[str], since: str, deadline: datetime
) -> Sessions:
    """Reads the newest transcripts of the project until the budget or the cap is reached."""
    rules = friction_rules(deps.settings)
    biggest = deps.settings.number("probation.max_transcript_bytes")
    uses: dict[str, int] = {}
    corrected: dict[str, int] = {}
    errored: dict[str, int] = {}
    for path in _newest(deps, project, since):
        if deps.clock.now() >= deadline:
            break
        if (deps.fs.size(path) or 0) > biggest:
            continue
        text = fsresult.read(deps.fs, path)
        if not isinstance(text, Ok):
            continue
        for name, friction in friction_of(entries(text.value.splitlines()), names, rules).items():
            uses[name] = uses.get(name, 0) + friction.uses
            corrected[name] = corrected.get(name, 0) + friction.corrected
            errored[name] = errored.get(name, 0) + friction.errors
    return Sessions(uses, corrected, errored)
