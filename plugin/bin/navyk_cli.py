# SPDX-License-Identifier: MIT
"""Entry script: the navyk command line. It holds no logic and builds nothing, see navyk.entry."""

import sys
from pathlib import Path

sys.dont_write_bytecode = True  # before any navyk import: keep the installed folder unchanged

BIN = Path(__file__).resolve().parent
sys.path.insert(0, str(BIN))
import _guard  # noqa: E402 - the import path is set on the line above

_guard.require(status=1)
PLUGIN_ROOT = BIN.parent
sys.path.insert(0, str(PLUGIN_ROOT))

from navyk.entry import cli  # noqa: E402 - the import path is set on the line above

if __name__ == "__main__":
    sys.exit(cli.main(str(PLUGIN_ROOT), sys.argv[1:]))
