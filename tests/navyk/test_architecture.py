# SPDX-License-Identifier: MIT
"""Architecture rules that import-linter cannot express: calls, not imports.

Layers and forbidden imports are enforced by `uv run poe layers`. This test covers what a call
graph shows: the pure layers never read the clock or open files, and the entry scripts stay thin.
"""

import ast
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
PURE = ("core", "ports", "app")
CLOCK_RECEIVERS = {"datetime", "date", "time"}  # `deps.clock.now()` is the port and is fine
CLOCK_CALLS = {"now", "today", "utcnow", "time", "monotonic", "sleep"}  # fromisoformat only parses
BIN_MAX_LINES = 20
GUARD = "_guard.py"


def _calls(path: Path) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call):
            func = node.func
            if (
                isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Name)
                and func.value.id in CLOCK_RECEIVERS
                and func.attr in CLOCK_CALLS
            ):
                found.append((node.lineno, f"{func.value.id}.{func.attr}"))
            if isinstance(func, ast.Name) and func.id in {"open", "print", "input"}:
                found.append((node.lineno, func.id))
    return found


def test_pure_layers_neither_read_the_clock_nor_touch_files_or_the_terminal() -> None:
    offenders = {
        f"{path.relative_to(PLUGIN)}:{line}": name
        for layer in PURE
        for path in sorted((PLUGIN / "navyk" / layer).rglob("*.py"))
        for line, name in _calls(path)
    }
    assert offenders == {}


def test_entry_scripts_are_thin() -> None:
    for script in sorted(s for s in (PLUGIN / "bin").glob("*.py") if s.name != GUARD):
        tree = ast.parse(script.read_text(encoding="utf-8"))
        imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        imported |= {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert imported <= {"sys", "pathlib", "navyk.entry", "_guard"}, script.name
        assert "_guard.require(" in script.read_text(encoding="utf-8"), script.name
        assert not [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef | ast.ClassDef)], (
            script.name
        )
        assert len(script.read_text(encoding="utf-8").splitlines()) <= BIN_MAX_LINES, script.name


def test_every_layer_has_a_package_and_nothing_else_lives_in_the_package_root() -> None:
    root = PLUGIN / "navyk"
    assert {p.name for p in root.iterdir() if p.is_dir() and p.name != "__pycache__"} == {
        "core",
        "ports",
        "app",
        "adapters",
        "entry",
        "config",
        "messages",
    }
    assert [p.name for p in root.glob("*.py")] == ["__init__.py"]


def test_every_entry_script_calls_the_guard_before_it_imports_the_package() -> None:
    for script in sorted(s for s in (PLUGIN / "bin").glob("*.py") if s.name != GUARD):
        source = script.read_text(encoding="utf-8")
        assert source.index("_guard.require(") < source.index("from navyk.entry"), script.name


def test_the_guard_imports_only_the_standard_library() -> None:
    tree = ast.parse((PLUGIN / "bin" / GUARD).read_text(encoding="utf-8"))
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert imported == {"os", "sys"}
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
