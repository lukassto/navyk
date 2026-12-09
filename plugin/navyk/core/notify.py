# SPDX-License-Identifier: MIT
"""The notification rows: what a person is told about background work, and nothing else.

A row holds a time, a kind, a skill name, the source of the change and an error code. Free text
from transcripts or skill bodies never enters: a name is cut to its safe characters and length.
"""

import json
import re
from collections.abc import Mapping
from typing import Any

CREATED, UPDATED, ARCHIVED, RESTORED, STAGED, PROBLEM = (
    "created",
    "updated",
    "archived",
    "restored",
    "staged",
    "problem",
)
KINDS = (CREATED, UPDATED, ARCHIVED, RESTORED, STAGED, PROBLEM)
# The ledger action that names each kind. Rejections and memory facts are not a skill change.
_BY_ACTION: Mapping[str, str] = {
    "create": CREATED,
    "patch": UPDATED,
    "write_file": UPDATED,
    "archive": ARCHIVED,
    "restore": RESTORED,
    "stage": STAGED,
}
# A change the owner made or approved by hand needs no announcement.
_OWNER = "owner"
_SAFE_NAME = re.compile(r"[A-Za-z0-9._-]+")
_SAFE_CODE = re.compile(r"E_[A-Z0-9_]+")
_CODE_MAX = 64
_PLACEHOLDER = "-"


def safe_name(value: object, limit: int) -> str:
    """The text when it is plain and short, else a dash. Names are never repaired."""
    text = str(value)
    return text if len(text) <= limit and _SAFE_NAME.fullmatch(text) else _PLACEHOLDER


def safe_code(value: object) -> str:
    text = str(value)
    return text if len(text) <= _CODE_MAX and _SAFE_CODE.fullmatch(text) else ""


def kind_of(entry: Mapping[str, Any]) -> str | None:
    """The kind a ledger entry is announced as, or None when it is not announced."""
    if entry.get("approved_by") == _OWNER or entry.get("source") == _OWNER:
        return None
    return _BY_ACTION.get(str(entry.get("action", "")))


def row_text(stamp: int, kind: str, name: str, source: str, code: str, limit: int) -> str:
    """One JSON line. `ts` counts milliseconds and grows with every row."""
    body: dict[str, Any] = {
        "ts": stamp,
        "kind": kind,
        "name": safe_name(name, limit),
        "source": safe_name(source, limit),
        "code": safe_code(code),
    }
    return json.dumps(body) + "\n"


def last_stamp(text: str) -> int:
    """The `ts` of the newest readable row, 0 when there is none."""
    for line in reversed(text.split("\n")):
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            continue
        stamp = data.get("ts") if isinstance(data, dict) else None
        if isinstance(stamp, int) and not isinstance(stamp, bool):
            return stamp
    return 0
