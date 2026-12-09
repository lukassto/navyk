# SPDX-License-Identifier: MIT
"""Fails on a config or message key that no code uses, and on code using a missing key.

Keys are dotted names: `review.enabled` in config/defaults.toml, `notice.queue` in messages/en.toml.
A key counts as used when its full name appears as a string constant in the plugin code. The
`errors.<CODE>.message` and `.hint` keys count as used when the code itself is named in the code.
"""

import ast
import re
import sys
import tomllib
from pathlib import Path

from scripts._walk import iter_files, repo_root

DEFAULTS = "plugin/navyk/config/defaults.toml"
MESSAGES = "plugin/navyk/messages/en.toml"
CODE_ROOT = "plugin"
ACCESSORS = {"flag", "number", "ratio", "string", "words", "msg"}
FILE_SUFFIXES = (".py", ".md", ".toml", ".json", ".jsonl", ".lock", ".log", ".tar.gz")
ERRORS = "errors"
DOTTED = re.compile(r"^[a-z_]+(\.[a-z_]+)+$")


def flatten(table: dict[str, object], prefix: str = "") -> set[str]:
    """The dotted names of every leaf. Lists and strings are leaves."""
    keys: set[str] = set()
    for name, value in table.items():
        if isinstance(value, dict):
            keys |= flatten(value, f"{prefix}{name}.")
        else:
            keys.add(f"{prefix}{name}")
    return keys


def docstrings(tree: ast.AST) -> set[int]:
    return {
        id(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
    }


def collect(root: Path) -> tuple[set[str], set[tuple[str, str]]]:
    """All string constants in the plugin code, and the (accessor, key) pairs passed directly."""
    constants: set[str] = set()
    direct: set[tuple[str, str]] = set()
    for path in iter_files(root / CODE_ROOT, frozenset({".py"})):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        skip = docstrings(tree)
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and id(node) not in skip
            ):
                constants.add(node.value)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                first = node.args[0] if node.args else None
                if (
                    node.func.attr in ACCESSORS
                    and isinstance(first, ast.Constant)
                    and isinstance(first.value, str)
                ):
                    direct.add((node.func.attr, first.value))
    return constants, direct


def _sections(keys: set[str]) -> set[str]:
    return {key.split(".", 1)[0] for key in keys}


def find_problems(root: Path) -> list[str]:
    config = flatten(tomllib.loads((root / DEFAULTS).read_text(encoding="utf-8")))
    messages = flatten(tomllib.loads((root / MESSAGES).read_text(encoding="utf-8")))
    constants, direct = collect(root)
    problems: list[str] = []
    problems.extend(
        f"{DEFAULTS}: config key {key} is not used in the code"
        for key in sorted(config - constants)
    )
    for key in sorted(messages):
        owner = key.split(".")[1] if key.startswith(f"{ERRORS}.") else None
        if (owner is None and key not in constants) or (
            owner is not None and owner not in constants
        ):
            problems.append(f"{MESSAGES}: message key {key} is not used in the code")
    for accessor, key in sorted(direct):
        known = messages if accessor == "msg" else config
        if key not in known and not (accessor == "msg" and key.startswith(f"{ERRORS}.")):
            problems.append(f"{accessor}({key!r}) names a key that does not exist")
    sections = _sections(config) | _sections(messages)
    for text in sorted(constants):
        looks_like_key = DOTTED.match(text) and text.split(".", 1)[0] in sections
        if looks_like_key and not text.endswith(FILE_SUFFIXES) and text not in config | messages:
            problems.append(f"the code refers to {text!r}, which is no config or message key")
    return problems


def main(root: Path | None = None) -> int:
    problems = find_problems(root or repo_root())
    if problems:
        print("Config and message keys do not match the code:", file=sys.stderr)
        print("\n".join(problems), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
