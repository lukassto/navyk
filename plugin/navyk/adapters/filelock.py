# SPDX-License-Identifier: MIT
"""A blocking operating system lock on a side file, for read-then-write steps across processes."""

import contextlib
import os
import sys
from collections.abc import Iterator
from pathlib import Path

from navyk.adapters.atomic import make_dirs
from navyk.core.modes import PRIVATE_DIR, PRIVATE_FILE

if sys.platform != "win32":
    import fcntl


@contextlib.contextmanager
def exclusive(path: str) -> Iterator[None]:
    """Holds an advisory lock on `path` (created when missing). Raises OSError.

    The kernel releases it when the process ends, so a crash never leaves it held. Where the
    platform has no `flock` the step runs unlocked, as before.
    """
    if sys.platform == "win32":
        yield
        return
    make_dirs(Path(path).parent, PRIVATE_DIR)
    descriptor = os.open(path, os.O_RDWR | os.O_CREAT, PRIVATE_FILE)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)
