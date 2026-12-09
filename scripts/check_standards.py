# SPDX-License-Identifier: MIT
"""The code standards that ruff cannot enforce.

Limits come from `[tool.navyk-standards]` in pyproject.toml:
file size, function size, forbidden comment words and hardcoded literals.
"""

import ast
import io
import re
import sys
import tokenize
import tomllib
from dataclasses import dataclass
from pathlib import Path

from scripts._walk import iter_files, repo_root

URL = re.compile(r"\b(?:https?|ftp|wss?)://", re.IGNORECASE)
LOCALHOST = re.compile(r"\blocalhost\b", re.IGNORECASE)
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
HEX_COLOUR = re.compile(r"#[0-9a-fA-F]{3,8}\b")
PORT_NAME = re.compile(r"(?:^|_)port$", re.IGNORECASE)
LITERAL_PATTERNS = (
    (URL, "URL"),
    (LOCALHOST, "host name"),
    (IPV4, "IPv4 address"),
    (HEX_COLOUR, "hex colour"),
)


@dataclass(frozen=True)
class Standards:
    roots: tuple[str, ...]
    max_file_lines: int
    max_test_file_lines: int
    max_function_lines: int
    forbidden_comment_words: tuple[str, ...]
    literal_roots: tuple[str, ...]
    literal_allow: frozenset[str]


def load_standards(root: Path) -> Standards:
    data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    table = data["tool"]["navyk-standards"]
    return Standards(
        roots=tuple(table["roots"]),
        max_file_lines=table["max-file-lines"],
        max_test_file_lines=table["max-test-file-lines"],
        max_function_lines=table["max-function-lines"],
        forbidden_comment_words=tuple(table["forbidden-comment-words"]),
        literal_roots=tuple(table["literal-roots"]),
        literal_allow=frozenset(table["literal-allow"]),
    )


def check_file_size(rel: str, text: str, limits: Standards) -> list[str]:
    limit = limits.max_test_file_lines if rel.startswith("tests/") else limits.max_file_lines
    count = len(text.splitlines())
    return [f"{rel}: {count} lines, limit {limit}"] if count > limit else []


def check_function_sizes(rel: str, tree: ast.AST, lines: list[str], limit: int) -> list[str]:
    problems: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        body = lines[node.lineno - 1 : node.end_lineno]
        size = sum(1 for line in body if line.strip() and not line.strip().startswith("#"))
        if size > limit:
            name = node.name
            problems.append(f"{rel}:{node.lineno}: function {name} has {size} lines, limit {limit}")
    return problems


def check_comments(rel: str, text: str, words: tuple[str, ...]) -> list[str]:
    pattern = re.compile(r"\b(?:" + "|".join(map(re.escape, words)) + r")\b", re.IGNORECASE)
    return [
        f"{rel}:{token.start[0]}: forbidden word in comment"
        for token in tokenize.generate_tokens(io.StringIO(text).readline)
        if token.type == tokenize.COMMENT and pattern.search(token.string)
    ]


def docstring_nodes(tree: ast.AST) -> set[int]:
    """Ids of the string constants that are bare expression statements (docstrings)."""
    return {
        id(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
    }


def port_assignments(tree: ast.AST) -> list[int]:
    """Line numbers where an integer literal is bound to a name that ends in `port`."""
    lines: list[int] = []
    for node in ast.walk(tree):
        names: list[str] = []
        value: ast.expr | None = None
        if isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            value = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names, value = [node.target.id], node.value
        elif isinstance(node, ast.keyword) and node.arg:
            names, value = [node.arg], node.value
        is_int = isinstance(value, ast.Constant) and isinstance(value.value, int)
        if is_int and any(PORT_NAME.search(name) for name in names):
            lines.append(node.lineno if hasattr(node, "lineno") else 0)
    return sorted(lines)


def check_literals(rel: str, tree: ast.AST) -> list[str]:
    skip = docstring_nodes(tree)
    problems: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip:
            problems.extend(
                f"{rel}:{node.lineno}: hardcoded {label}, read it from config or the catalog"
                for pattern, label in LITERAL_PATTERNS
                if pattern.search(node.value)
            )
    problems.extend(
        f"{rel}:{line}: hardcoded port, read it from config" for line in port_assignments(tree)
    )
    return problems


def check_source(rel: str, text: str, limits: Standards) -> list[str]:
    tree = ast.parse(text)
    problems = check_file_size(rel, text, limits)
    problems += check_function_sizes(rel, tree, text.splitlines(), limits.max_function_lines)
    problems += check_comments(rel, text, limits.forbidden_comment_words)
    in_literal_root = rel.split("/", 1)[0] in limits.literal_roots
    if in_literal_root and rel not in limits.literal_allow:
        problems += check_literals(rel, tree)
    return problems


def find_problems(root: Path) -> list[str]:
    limits = load_standards(root)
    problems: list[str] = []
    for name in limits.roots:
        base = root / name
        if not base.is_dir():
            continue
        for path in iter_files(base, frozenset({".py"})):
            rel = path.relative_to(root).as_posix()
            problems.extend(check_source(rel, path.read_text(encoding="utf-8"), limits))
    return problems


def main(root: Path | None = None) -> int:
    problems = find_problems(root or repo_root())
    if problems:
        print("Code standards violated:", file=sys.stderr)
        print("\n".join(problems), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
