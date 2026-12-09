# SPDX-License-Identifier: MIT
"""Runs a hook handler. A hook must never break the session: every failure exits with 0."""

import contextlib
import json
from collections.abc import Callable
from typing import Any, TextIO

from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.result import Ok
from navyk.entry.compose import build_deps

type Handler = Callable[[Deps, dict[str, Any]], str | None]


def log_line(deps: Deps, line: str) -> None:
    deps.logs.append(deps.settings.string("files.hook_log"), line + "\n")


def _log_failure(deps: Deps, handler: Handler, error: Exception) -> None:
    """One line: time, code, hook and exception type. Never the message, it may quote a session."""
    log_line(
        deps,
        deps.catalog.msg(
            "log.hook_failed",
            at=deps.now_iso(),
            code=ErrorCode.HOOK_FAILED,
            hook=handler.__name__.lstrip("_"),
            exception=type(error).__name__,
        ),
    )


def run_hook(handler: Handler, plugin_root: str, stdin: TextIO, stdout: TextIO) -> int:
    deps: Deps | None = None
    try:
        built = build_deps(plugin_root)
        if isinstance(built, Ok):
            deps = built.value
            payload = json.loads(stdin.read() or "{}")
            if isinstance(payload, dict):
                output = handler(deps, payload)
                if output:
                    stdout.write(output + "\n")
    except Exception as error:  # noqa: BLE001 - a broken hook must not break the owner's session
        if deps is not None:
            with contextlib.suppress(Exception):  # logging must never undo the exit status
                _log_failure(deps, handler, error)
    return 0
