# SPDX-License-Identifier: MIT
"""Lint rules for a skill. Errors stop a write, warnings are reported."""

import re
from collections.abc import Collection
from dataclasses import dataclass, field

from navyk.core.frontmatter import PROTECTED_KEYS, parse, stray_lines, top_level_keys
from navyk.core.lint_shape import ShapeRules, shape_findings

NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}\Z")
_MARKETING = ("powerful", "comprehensive", "seamless", "advanced", "cutting-edge", "robust")
_INCIDENT = re.compile(
    r"(?:\bPR\s*#\d+|\bMR\s*!\d+|(?<![\w/])[#!]\d{2,6}\b|\bissue\s+#?\d+)", re.IGNORECASE
)
_DATE = re.compile(r"\b20\d\d-\d\d-\d\d\b")
_LINK = re.compile(r"(?<![\w/.-])((?:references|scripts|templates|assets)/[\w./-]+\.\w+)")
_CODE = re.compile(r"```.*?```", re.DOTALL)
# Claude Code reads more from skill frontmatter than text: `allowed-tools` pre-approves tools,
# `hooks` runs commands, `shell`, `model`, `agent` and `context` change how the skill runs. A
# skill written by the review may carry none of them, so only these inert keys pass.
_ALLOWED_KEYS = frozenset(
    {"name", "description", "when_to_use", "license", "compatibility", "metadata"}
    | set(PROTECTED_KEYS)
)
_FORBIDDEN_FILES = ("README.md", "CHANGELOG.md", ".env", ".env.example")
_INCIDENT_MIN = 4
_DATES_MIN = 3


@dataclass(frozen=True)
class LintLimits:
    name_max: int
    description_hard: int
    description_soft: int
    body_max_chars: int
    body_max_lines: int
    references_max: int
    shape: ShapeRules = field(default_factory=ShapeRules)


@dataclass(frozen=True)
class Finding:
    level: str  # "error" or "warn"
    rule: str
    message: str

    def __str__(self) -> str:
        return f"{self.level} {self.rule}: {self.message}"


def _description(meta: dict[str, str], body: str, limits: LintLimits) -> list[Finding]:
    desc = meta.get("description", "")
    found: list[Finding] = []
    if not desc:
        found.append(Finding("error", "missing-description", "the description routes the skill"))
    elif len(desc) > limits.description_hard:
        found.append(
            Finding(
                "error", "description-length", f"{len(desc)} chars, limit {limits.description_hard}"
            )
        )
    elif len(desc) > limits.description_soft:
        found.append(
            Finding(
                "warn",
                "description-length",
                f"{len(desc)} chars, keep under {limits.description_soft}",
            )
        )
    hype = [w for w in _MARKETING if re.search(rf"\b{w}\b", desc, re.IGNORECASE)]
    if hype:
        found.append(Finding("warn", "description-marketing", f"uses {', '.join(hype)}"))
    trigger = f"{desc} {meta.get('when_to_use', '')}".lower()
    if (
        desc
        and "when" not in trigger
        and not re.search(r"^#+\s*when to use", body, re.IGNORECASE | re.MULTILINE)
    ):
        found.append(Finding("warn", "missing-trigger", "no 'Use when ...' trigger"))
    return found


def _body(body: str, limits: LintLimits) -> list[Finding]:
    prose = _CODE.sub("", body)
    found = [Finding("warn", rule, text) for rule, text in shape_findings(prose, limits.shape)]
    incidents = _INCIDENT.findall(prose)
    if len(incidents) >= _INCIDENT_MIN:
        found.append(
            Finding("warn", "incident-log-shape", f"{len(incidents)} PR or issue references")
        )
    dates = _DATE.findall(prose)
    if len(dates) >= _DATES_MIN:
        found.append(Finding("warn", "dated-content", f"{len(dates)} dates in prose"))
    lines = body.count("\n") + 1
    if len(body) > limits.body_max_chars or lines > limits.body_max_lines:
        found.append(Finding("warn", "oversized-body", f"{lines} lines, {len(body)} chars"))
    return found


def _layout(body: str, files: Collection[str], limits: LintLimits) -> list[Finding]:
    found: list[Finding] = []
    refs = [f for f in files if f.startswith("references/") and f.endswith(".md")]
    if len(refs) > limits.references_max:
        found.append(Finding("warn", "references-sprawl", f"{len(refs)} reference files"))
    found += [
        Finding("warn", "dangling-reference", f"links {link}, which does not exist")
        for link in sorted(set(_LINK.findall(body)))
        if link not in files
    ]
    found += [
        Finding("warn", "forbidden-file", f"ships {name}")
        for name in _FORBIDDEN_FILES
        if name in files
    ]
    return found


def _keys(skill_md: str) -> list[Finding]:
    found = [
        Finding("error", "frontmatter-key", f"'{key}' is not allowed in a written skill")
        for key in dict.fromkeys(top_level_keys(skill_md))
        if key not in _ALLOWED_KEYS
    ]
    found += [
        Finding("error", "frontmatter-line", f"'{line[:40]}' is not a plain key: value line")
        for line in stray_lines(skill_md)
    ]
    return found


def lint_skill(
    name: str, skill_md: str, files: Collection[str], limits: LintLimits
) -> list[Finding]:
    """Lints one skill directory: its name, its SKILL.md text and the files it holds."""
    meta, body = parse(skill_md)
    found: list[Finding] = []
    if not meta:
        found.append(Finding("error", "missing-frontmatter", "no YAML frontmatter"))
    found.extend(
        Finding("error", "name-format", f"'{candidate}' is not a valid name")
        for candidate in dict.fromkeys((meta.get("name", name), name))
        if not NAME.match(candidate) or len(candidate) > limits.name_max
    )
    if "name" in meta and meta["name"] != name:
        found.append(
            Finding("error", "name-dir-mismatch", f"name '{meta['name']}' differs from '{name}'")
        )
    return [
        *found,
        *_keys(skill_md),
        *_description(meta, body, limits),
        *_body(body, limits),
        *_layout(body, files, limits),
    ]


def flat_file(name: str) -> Finding:
    """Claude Code discovers only `<name>/SKILL.md`, so a flat file in skills/ is not a skill."""
    return Finding(
        "warn", "flat-file", f"{name}.md in skills/ is not discovered, move it to {name}/SKILL.md"
    )
