# SPDX-License-Identifier: MIT
import json
import tomllib
from pathlib import Path

import pytest

import navyk

ROOT = Path(__file__).resolve().parents[2]


def test_version_comes_from_the_plugin_manifest() -> None:
    manifest = json.loads((ROOT / "plugin/.claude-plugin/plugin.json").read_text(encoding="utf-8"))
    assert navyk.__version__ == manifest["version"]


def test_version_matches_pyproject() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert navyk.__version__ == pyproject["project"]["version"]


def test_release_please_keeps_the_manifest_in_step() -> None:
    config = json.loads((ROOT / "release-please-config.json").read_text(encoding="utf-8"))
    paths = [extra["path"] for extra in config["packages"]["."]["extra-files"]]
    assert "/plugin/.claude-plugin/plugin.json" in paths


def test_a_manifest_without_a_string_version_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest = tmp_path / "plugin.json"
    manifest.write_text('{"version": 1}', encoding="utf-8")
    monkeypatch.setattr(navyk, "_MANIFEST", manifest)
    with pytest.raises(TypeError, match="not a string"):
        navyk._read_version()
