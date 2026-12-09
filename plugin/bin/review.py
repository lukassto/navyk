# SPDX-License-Identifier: MIT
"""Entry script: background review and curator pass. No logic here, see navyk.entry."""

import sys
from pathlib import Path

BIN = Path(__file__).resolve().parent
sys.path.insert(0, str(BIN))
import _guard  # noqa: E402 - the import path is set on the line above

_guard.require(status=1)
PLUGIN_ROOT = BIN.parent
sys.path.insert(0, str(PLUGIN_ROOT))

from navyk.entry import background  # noqa: E402 - the import path is set on the line above

if __name__ == "__main__":
    sys.exit(background.main(str(PLUGIN_ROOT), sys.argv[1:]))
