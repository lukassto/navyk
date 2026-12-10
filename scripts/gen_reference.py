# SPDX-License-Identifier: MIT
"""Generates the reference pages from the catalogs, and checks that they have not drifted.

- docs/reference/config.md from plugin/navyk/config/defaults.toml (a comment is its key's meaning)
- docs/reference/error-codes.md from the `errors` tables of plugin/navyk/messages/en.toml
- docs/reference/hooks.md from plugin/hooks/hooks.json

`python -m scripts.gen_reference` writes the pages, `--check` fails when a page differs.
"""

import json
import re
import sys
import tomllib
from pathlib import Path

from scripts._walk import repo_root

DEFAULTS = "plugin/navyk/config/defaults.toml"
MESSAGES = "plugin/navyk/messages/en.toml"
HOOKS = "plugin/hooks/hooks.json"
PAGES = {
    "config": "docs/reference/config.md",
    "error-codes": "docs/reference/error-codes.md",
    "hooks": "docs/reference/hooks.md",
}
SECTION = re.compile(r"^\[([a-z_.]+)\]\s*$")
KEY = re.compile(r"^([a-z0-9_]+)\s*=")
LONG_VALUE = 70
# What each hook event does, in the owner's terms. The commands come from hooks.json.
HOOK_SUMMARIES = {
    "SessionStart": (
        "Injects the short navyk rule, shows what the background review did since the last "
        "start, runs the probation sweep, drains the review queue, and starts the weekly curator."
    ),
    "SessionEnd": (
        "Queues the finished session when it had enough tool calls, "
        "and starts the background review. When `recall.enabled` is on, it also adds the "
        "session to the recall index."
    ),
    "UserPromptSubmit": (
        "Tells the session about a skill that the background review wrote after the session "
        "started, once, as added context for the prompt. Does nothing when there is no new skill."
    ),
    "Stop": ("Reviews the running session in parts, on by default (`review.mid_session`)."),
    "PreCompact": (
        "Reviews the session before a compaction, on by default (`review.mid_session`)."
    ),
}


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def _shown(value: object) -> str:
    text = json.dumps(value, ensure_ascii=False)
    if len(text) > LONG_VALUE and isinstance(value, list):
        return f"{len(value)} items, see defaults.toml"
    return f"`{_cell(text)}`"


def config_entries(text: str) -> list[tuple[str, str, str]]:
    """(dotted key, shown default, meaning) in file order, the meaning being the comment above.

    A run of keys under one comment shares it. A blank line or a new section ends the run.
    """
    values = tomllib.loads(text)
    entries: list[tuple[str, str, str]] = []
    section, after_key = "", False
    comment: list[str] = []
    for line in text.splitlines():
        if line.startswith("#"):
            if after_key:
                comment, after_key = [], False
            comment.append(line.lstrip("# ").rstrip())
        elif SECTION.match(line):
            section = SECTION.match(line).group(1)  # type: ignore[union-attr]  # matched above
            comment, after_key = [], False
        elif KEY.match(line):
            name = KEY.match(line).group(1)  # type: ignore[union-attr]  # matched above
            entries.append((f"{section}.{name}", _shown(values[section][name]), " ".join(comment)))
            after_key = True  # keys that follow with no comment of their own share this one
        elif not line.strip():
            comment = []
    return entries


def render_config(text: str) -> str:
    lines = [
        "# Configuration reference",
        "",
        (
            "Generated from `plugin/navyk/config/defaults.toml` by `scripts/gen_reference.py`. "
            "Do not edit by hand."
        ),
        "",
        (
            "Override a key in `~/.claude/navyk/config.toml`, or in `$NAVYK_HOME/config.toml`. "
            "`navyk setup` writes that file with every default commented out. An unknown key or a "
            "value of the wrong type makes the whole file invalid, and `navyk doctor` says which."
        ),
        "",
    ]
    current = ""
    for key, default, meaning in config_entries(text):
        section = key.split(".")[0]
        if section != current:
            current = section
            lines += [
                f"## Section {section}",
                "",
                "| Key | Default | Meaning |",
                "| --- | --- | --- |",
            ]
        lines.append(f"| `{key}` | {default} | {_cell(meaning)} |")
    return "\n".join(_with_blank_lines(lines)) + "\n"


def _with_blank_lines(lines: list[str]) -> list[str]:
    """A blank line before each section heading, so the tables stay separate."""
    out: list[str] = []
    for line in lines:
        if line.startswith("## ") and out and out[-1]:
            out.append("")
        out.append(line)
    return out


def render_errors(text: str) -> str:
    table = tomllib.loads(text)["errors"]
    lines = [
        "# Error codes",
        "",
        (
            "Generated from the `errors` tables of `plugin/navyk/messages/en.toml` by "
            "`scripts/gen_reference.py`. Do not edit by hand."
        ),
        "",
        (
            "Expected failures are returned as a result with one of these stable codes. "
            "They appear in the command line output, in the ledger entry of a refused "
            "proposal, and in `navyk doctor`. A `{name}` in a message is filled in when shown."
        ),
        "",
        "| Code | Meaning | Fix |",
        "| --- | --- | --- |",
    ]
    lines += [
        f"| `{code}` | {_cell(item['message'])} | {_cell(item['hint'])} |"
        for code, item in table.items()
    ]
    return "\n".join(lines) + "\n"


def render_hooks(text: str) -> str:
    events = json.loads(text)["hooks"]
    lines = [
        "# Hooks reference",
        "",
        (
            "Generated from `plugin/hooks/hooks.json` by `scripts/gen_reference.py`. "
            "Do not edit by hand."
        ),
        "",
        (
            "Every hook runs `python3 -B -I` on a thin entry script in `plugin/bin/`. Every entry "
            "script also sets `sys.dont_write_bytecode` before its first navyk import, so no "
            "`__pycache__` appears in the installed plugin folder, however the script is started. "
            "A hook never "
            "fails the session: any error ends in exit code 0, and leaves one line in "
            "`logs/hooks.log` with the hook name and the exception type."
        ),
        "",
        "| Event | Matcher | Command | Timeout | What it does |",
        "| --- | --- | --- | --- | --- |",
    ]
    for event, groups in events.items():
        for group in groups:
            for hook in group["hooks"]:
                matcher = f"`{_cell(group['matcher'])}`" if "matcher" in group else "all"
                command = _cell(hook["command"])
                lines.append(
                    f"| {event} | {matcher} | `{command}` | {hook['timeout']} s "
                    f"| {_cell(HOOK_SUMMARIES[event])} |"
                )
    return "\n".join(lines) + "\n"


def _read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8")


def render_all(root: Path) -> dict[str, str]:
    return {
        PAGES["config"]: render_config(_read(root, DEFAULTS)),
        PAGES["error-codes"]: render_errors(_read(root, MESSAGES)),
        PAGES["hooks"]: render_hooks(_read(root, HOOKS)),
    }


def main(root: Path | None = None, argv: list[str] | None = None) -> int:
    root = root or repo_root()
    check = "--check" in (sys.argv[1:] if argv is None else argv)
    drift: list[str] = []
    for rel, text in render_all(root).items():
        path = root / rel
        if check:
            if not path.is_file() or path.read_text(encoding="utf-8") != text:
                drift.append(rel)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
    if drift:
        print(
            "Generated reference pages are out of date, run "
            "`uv run python -m scripts.gen_reference`:",
            file=sys.stderr,
        )
        print("\n".join(drift), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
