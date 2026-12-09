# SPDX-License-Identifier: MIT
"""Entry script: Stop and PreCompact hook. It holds no logic and builds nothing, see navyk.entry."""

import sys
from pathlib import Path

sys.dont_write_bytecode = True  # before any navyk import: keep the installed folder unchanged

BIN = Path(__file__).resolve().parent
sys.path.insert(0, str(BIN))
import _guard  # noqa: E402 - the import path is set on the line above

_guard.require()
PLUGIN_ROOT = BIN.parent
sys.path.insert(0, str(PLUGIN_ROOT))

from navyk.entry import hooks  # noqa: E402 - the import path is set on the line above

if __name__ == "__main__":
    sys.exit(hooks.mid_session(str(PLUGIN_ROOT)))
