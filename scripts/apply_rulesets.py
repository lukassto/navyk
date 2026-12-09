# SPDX-License-Identifier: MIT
"""Creates or updates the repository rulesets in .github/rulesets/*.json through the gh CLI.

Dry run by default: it prints the API calls and changes nothing until --apply is given.
Run: uv run python -m scripts.apply_rulesets --repo lukassto/navyk [--apply]
"""

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from scripts._walk import repo_root

REPO_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


@dataclass(frozen=True)
class Call:
    file: str
    method: str
    path: str
    body: dict[str, Any]


def load_rulesets(directory: Path) -> list[tuple[str, dict[str, Any]]]:
    return [
        (path.name, json.loads(path.read_text(encoding="utf-8")))
        for path in sorted(directory.glob("*.json"))
    ]


def plan_calls(
    repo: str, rulesets: list[tuple[str, dict[str, Any]]], existing: dict[str, int]
) -> list[Call]:
    """One call per ruleset: update when the name exists, create otherwise."""
    calls: list[Call] = []
    for file, body in rulesets:
        known = existing.get(body["name"])
        if known is None:
            calls.append(Call(file, "POST", f"repos/{repo}/rulesets", body))
        else:
            calls.append(Call(file, "PUT", f"repos/{repo}/rulesets/{known}", body))
    return calls


def gh(args: Sequence[str], payload: str | None = None) -> str:
    result = subprocess.run(  # noqa: S603
        ["gh", *args],  # noqa: S607
        input=payload,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def list_existing(repo: str) -> dict[str, int]:
    rows = json.loads(gh(["api", "--paginate", f"repos/{repo}/rulesets"]))
    return {row["name"]: row["id"] for row in rows}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    if not REPO_PATTERN.match(args.repo):
        print("Pass --repo <owner>/<name>.", file=sys.stderr)
        return 2
    rulesets = load_rulesets(repo_root() / ".github" / "rulesets")
    existing = list_existing(args.repo) if args.apply else {}
    for call in plan_calls(args.repo, rulesets, existing):
        print(f"{'APPLY' if args.apply else 'DRY RUN'} {call.method} {call.path} ({call.file})")
        if args.apply:
            gh(["api", "--method", call.method, call.path, "--input", "-"], json.dumps(call.body))
    if not args.apply:
        print("Nothing changed. Run again with --apply to send these calls.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
