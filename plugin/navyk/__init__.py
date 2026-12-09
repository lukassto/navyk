# SPDX-License-Identifier: MIT
"""navyk: safe, auditable skill learning for Claude Code."""

import json
from pathlib import Path

# The plugin manifest is the single source of the version. release-please updates it, and
# tests/navyk/test_version.py checks that pyproject.toml agrees.
_MANIFEST = Path(__file__).resolve().parent.parent / ".claude-plugin" / "plugin.json"


def _read_version() -> str:
    manifest = json.loads(_MANIFEST.read_text(encoding="utf-8"))
    version = manifest["version"]
    if not isinstance(version, str):
        message = f"version in {_MANIFEST} is not a string"
        raise TypeError(message)
    return version


__version__ = _read_version()
