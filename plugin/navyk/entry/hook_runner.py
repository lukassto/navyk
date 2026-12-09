# SPDX-License-Identifier: MIT
"""Runs a hook handler. A hook must never break the session: every failure exits with 0."""

import contextlib
import json
from collections.abc import Callable
from typing import Any, TextIO

from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.messages import Catalog
from navyk.core.result import Failure, Ok
from navyk.entry.compose import build_deps, catalog_for

type Handler = Callable[[Deps, dict[str, Any]], str | None]
# What to say when the configuration is not valid and the hook cannot do its work.
type InvalidNotice = Callable[[Catalog, Failure, dict[str, Any]], str | None]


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


def _invalid_output(
    plugin_root: str, failure: Failure, payload: dict[str, Any], notice: InvalidNotice | None
) -> str | None:
    """Without a valid configuration the hook can do nothing, but silence would hide why."""
    if notice is None or failure.code is not ErrorCode.CONFIG_INVALID:
        return None
    return notice(catalog_for(plugin_root), failure, payload)


def run_hook(
    handler: Handler,
    plugin_root: str,
    stdin: TextIO,
    stdout: TextIO,
    on_invalid: InvalidNotice | None = None,
) -> int:
    deps: Deps | None = None
    try:
        built = build_deps(plugin_root)
        deps = built.value if isinstance(built, Ok) else None
        payload = json.loads(stdin.read() or "{}")
        if isinstance(payload, dict):
            if isinstance(built, Ok):
                output = handler(built.value, payload)
            else:
                output = _invalid_output(plugin_root, built.failure, payload, on_invalid)
            if output:
                stdout.write(output + "\n")
    except Exception as error:  # noqa: BLE001 - a broken hook must not break the owner's session
        if deps is not None:
            with contextlib.suppress(Exception):  # logging must never undo the exit status
                _log_failure(deps, handler, error)
    return 0
