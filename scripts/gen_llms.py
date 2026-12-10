# SPDX-License-Identifier: MIT
"""Generates llms-agents.txt, the one file an agent reads first, and checks that it has not drifted.

It is built from the skills, docs/agents/safety.md and the generated reference pages, so it cannot
disagree with them. `python -m scripts.gen_llms` writes it, `--check` fails when it differs.
"""

import sys
import tomllib
from pathlib import Path

from scripts._llms_sources import (
    drop_title,
    flatten_links,
    plain_cell,
    shift_headings,
    split_frontmatter,
    table_rows,
)
from scripts._walk import repo_root
from scripts.gen_reference import DEFAULTS, PAGES, config_entries

OUTPUT = "llms-agents.txt"
SAFETY = "docs/agents/safety.md"
SKILLS_DIR = "plugin/skills"
NUMBER_WORDS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
# The settings an agent meets most. Each must exist in defaults.toml, or the build fails.
KEYS = (
    "review.enabled",
    "review.min_tool_calls",
    "review.mid_session",
    "policy.approval",
    "policy.web_learning",
    "policy.evals",
    "memory.enabled",
    "memory.auto_types",
    "scan.on_injection",
    "evidence.min_chars",
    "curator.auto_archive",
    "curator.auto_consolidate",
    "snapshots.keep",
    "taint.local_scope",
    "probation.enabled",
    "probation.auto_archive",
    "recall.enabled",
    "skills.scope",
    "approval.require_owner",
)
INTRO = (
    "# navyk for agents\n\n"
    "> navyk lets Claude Code learn skills without making the learning an attack surface. After a "
    "long session a background review writes draft proposals, and a deterministic script, the "
    "writer, is the only thing that changes skills or memory. This file holds the safety rules, "
    "the {skills} skills, the hooks, the error codes and the main settings. Generated: do not edit it "
    "by hand, run `uv run python -m scripts.gen_llms`. Full docs: llms.txt.\n"
)


class MissingKeyError(KeyError):
    """A key named in KEYS is not in defaults.toml."""


def count_word(count: int) -> str:
    return NUMBER_WORDS[count] if count < len(NUMBER_WORDS) else str(count)


def skill_names(root: Path) -> list[str]:
    """Every skill folder that holds a SKILL.md, so a new skill cannot be left out."""
    return sorted(p.parent.name for p in (root / SKILLS_DIR).glob("*/SKILL.md"))


def _read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8")


def safety_section(root: Path) -> str:
    body = drop_title(flatten_links(_read(root, SAFETY), SAFETY))
    return "## What navyk lets an agent do\n\n" + shift_headings(body, 1)


def skills_section(root: Path) -> str:
    parts = ["## The skills"]
    for name in skill_names(root):
        rel = f"{SKILLS_DIR}/{name}/SKILL.md"
        fields, body = split_frontmatter(_read(root, rel))
        text = shift_headings(drop_title(body), 2)
        parts.append(f"### {fields['name']}\n\n{fields['description']}\n\n{text}")
    return "\n\n".join(p.strip() for p in parts)


def hooks_section(root: Path) -> str:
    lines = ["## Hooks", ""]
    for event, matcher, _command, timeout, summary in table_rows(_read(root, PAGES["hooks"])):
        when = "" if matcher == "all" else f" on {plain_cell(matcher)}"
        lines.append(f"- {event}{when} ({timeout}): {summary}")
    return "\n".join(lines)


def codes_section(root: Path) -> str:
    lines = ["## Error codes", ""]
    for code, message, fix in table_rows(_read(root, PAGES["error-codes"])):
        lines.append(f"- {plain_cell(code)}: {message} Fix: {fix}")
    return "\n".join(lines)


def config_section(root: Path, keys: tuple[str, ...] = KEYS) -> str:
    known = {
        key: (default, meaning) for key, default, meaning in config_entries(_read(root, DEFAULTS))
    }
    missing = [key for key in keys if key not in known]
    if missing:
        raise MissingKeyError(", ".join(missing))
    lines = ["## Settings that matter", ""]
    for key in keys:
        default, meaning = known[key]
        lines.append(f"- `{key}`, default {default}: {meaning}")
    return "\n".join(lines)


def render(root: Path, keys: tuple[str, ...] | None = None) -> str:
    sections = [
        safety_section(root),
        skills_section(root),
        hooks_section(root),
        codes_section(root),
        config_section(root, KEYS if keys is None else keys),
    ]
    intro = INTRO.replace("{skills}", count_word(len(skill_names(root))))
    return intro + "\n" + "\n\n".join(s.strip() for s in sections) + "\n"


def main(root: Path | None = None, argv: list[str] | None = None) -> int:
    root = root or repo_root()
    check = "--check" in (sys.argv[1:] if argv is None else argv)
    try:
        text = render(root)
    except (MissingKeyError, tomllib.TOMLDecodeError, OSError) as error:
        print(f"Cannot build {OUTPUT}: {error}", file=sys.stderr)
        return 1
    path = root / OUTPUT
    if not check:
        path.write_text(text, encoding="utf-8")
        return 0
    if not path.is_file() or path.read_text(encoding="utf-8") != text:
        print(f"{OUTPUT} is out of date, run `uv run python -m scripts.gen_llms`.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
