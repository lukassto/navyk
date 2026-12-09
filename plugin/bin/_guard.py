# SPDX-License-Identifier: MIT
"""Python version guard for the entry scripts.

Hooks call `python3 -I`, and on a machine with an old python3 the plugin would fail with a syntax
or import error that no user can read. This module is the first thing every entry script imports.
It must stay valid Python 3.6: no f-strings, no walrus, no match and no type hints except
comments. The floor is read from `plugin/python-floor.txt`, the one place the guard and the
package share. The message lives here because the message catalog cannot load on an old
interpreter. `tests/navyk/test_guard.py` checks that it agrees with the catalog.
"""

import os
import sys

MESSAGE = (
    "navyk needs Python {floor} or newer (found {found}). "
    "Install it and make python3 point to it, see the install guide."
)
FLOOR_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python-floor.txt"
)


def read_floor():
    # type: () -> tuple[int, int]
    """The (major, minor) floor from the shared file. Raises OSError or ValueError."""
    with open(FLOOR_FILE) as handle:
        major, minor = handle.read().strip().split(".")
    return int(major), int(minor)


def require(version=None, status=0):
    # type: (tuple[int, ...] | None, int) -> None
    """Ends the script below the floor with one plain line and `status`.

    `version` is for tests. It defaults to the running interpreter.

    Hook scripts keep the default status 0, which keeps a hook from breaking a session. The
    command line and the background review pass 1, so a script or an agent that runs them sees
    the failure. An unreadable floor file lets the script run,
    because the package then reports its own problem in a readable way.
    """
    try:
        floor = read_floor()
    except (OSError, ValueError):
        return
    found = tuple(sys.version_info[:2] if version is None else version[:2])
    if found >= floor:
        return
    sys.stderr.write(
        MESSAGE.format(floor="{}.{}".format(*floor), found="{}.{}".format(*found)) + "\n"
    )
    sys.exit(status)
