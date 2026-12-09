# SPDX-License-Identifier: MIT
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_license_text_matches_the_pinned_hash() -> None:
    pin = json.loads((ROOT / "LICENSE.pin.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256((ROOT / pin["file"]).read_bytes()).hexdigest()
    assert digest == pin["sha256"]
