# SPDX-License-Identifier: MIT
"""The plugin runs from a plain `python3 -I` call, so it may import only the standard library."""

import ast
import sys
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / "plugin"


def imported_roots(path: Path) -> set[str]:
    roots: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
    return roots


# `_guard` is the version guard in plugin/bin, which the entry scripts import by name.
def test_plugin_imports_only_the_standard_library_and_itself() -> None:
    allowed = set(sys.stdlib_module_names) | {"navyk", "_guard"}
    offenders = {
        str(path.relative_to(PACKAGE)): sorted(imported_roots(path) - allowed)
        for path in PACKAGE.rglob("*.py")
        if imported_roots(path) - allowed
    }
    assert offenders == {}
