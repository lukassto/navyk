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


def test_release_please_does_not_list_the_lockfile() -> None:
    # Its TOML updater silently matches nothing in uv.lock. The release workflow runs `uv lock`
    # on the release branch instead, see docs/how-to/release.md.
    config = json.loads((ROOT / "release-please-config.json").read_text(encoding="utf-8"))
    paths = [extra["path"] for extra in config["packages"]["."]["extra-files"]]
    assert "/uv.lock" not in paths
    workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    assert "uv lock" in workflow
    docs = (ROOT / "docs/how-to/release.md").read_text(encoding="utf-8")
    assert "uv-lock" in docs


def test_promote_workflow_only_opens_the_weekly_pull_request() -> None:
    text = (ROOT / ".github/workflows/promote.yml").read_text(encoding="utf-8")
    assert 'cron: "0 7 * * 2"' in text
    assert "workflow_dispatch:" in text
    assert "\npermissions: {}\n" in text
    assert "contents: read" in text
    assert "pull-requests: write" in text
    assert "contents: write" not in text
    for forbidden in ("pr merge", "--auto", "pr review", "pr ready", "git push", "--approve"):
        assert forbidden not in text
    docs = (ROOT / "docs/how-to/release.md").read_text(encoding="utf-8")
    assert "promote" in docs
    assert "gh workflow run promote.yml --ref main" in docs


def test_a_manifest_without_a_string_version_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest = tmp_path / "plugin.json"
    manifest.write_text('{"version": 1}', encoding="utf-8")
    monkeypatch.setattr(navyk, "_MANIFEST", manifest)
    with pytest.raises(TypeError, match="not a string"):
        navyk._read_version()
