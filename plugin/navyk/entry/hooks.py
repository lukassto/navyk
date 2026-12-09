# SPDX-License-Identifier: MIT
"""The hook handlers: what each Claude Code event does."""

import json
import sys
from typing import Any

from navyk.app import announce, checkpoint, launcher, notice, problems, queueing, recall_index
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.messages import Catalog
from navyk.core.problem import SKIPPED
from navyk.core.result import Err, Failure, Ok
from navyk.entry.hook_runner import log_line, run_hook

# The skips of indexing (no text, a navyk pass) are normal. Only real problems are logged.
_LOGGED = (ErrorCode.RECALL_INDEX, ErrorCode.IO_READ)


def _session_start(deps: Deps, payload: dict[str, Any]) -> str:
    return json.dumps(notice.session_start(deps, payload))


def _session_end(deps: Deps, payload: dict[str, Any]) -> None:
    queued = queueing.enqueue(deps, payload)
    indexed = recall_index.index_finished(deps, payload)
    if isinstance(queued, Ok):
        launcher.spawn_review(deps, queued.value)
    # Indexing is a courtesy: it never fails the hook, it leaves one line in the hook log.
    if isinstance(indexed, Err) and indexed.failure.code in _LOGGED:
        log_line(
            deps,
            deps.catalog.msg("log.recall_failed", at=deps.now_iso(), code=indexed.failure.code),
        )
        problems.record(
            deps,
            "recall",
            indexed.failure,
            session=str(payload.get("session_id") or ""),
            outcome=SKIPPED,
        )


def _prompt(deps: Deps, payload: dict[str, Any]) -> str | None:
    found = announce.on_prompt(deps, payload)
    return json.dumps(found) if found else None


def _checkpoint(deps: Deps, payload: dict[str, Any]) -> None:
    checkpoint.checkpoint(deps, payload, str(payload.get("hook_event_name") or ""))


def _config_notice(catalog: Catalog, failure: Failure, payload: dict[str, Any]) -> str | None:
    """Tells the owner, and only the owner, that navyk is off because the config is not valid.

    Only `systemMessage` is shown to the person without entering the model's context. A compaction
    is not a start the person sees, so it stays quiet.
    """
    if payload.get("source", "startup") == "compact":
        return None
    detail = failure.params.get("detail", "?")
    return json.dumps({"systemMessage": catalog.msg("notice.config_invalid", detail=detail)})


def session_start(plugin_root: str) -> int:
    return run_hook(_session_start, plugin_root, sys.stdin, sys.stdout, _config_notice)


def session_end(plugin_root: str) -> int:
    return run_hook(_session_end, plugin_root, sys.stdin, sys.stdout)


def prompt_submit(plugin_root: str) -> int:
    return run_hook(_prompt, plugin_root, sys.stdin, sys.stdout)


def mid_session(plugin_root: str) -> int:
    return run_hook(_checkpoint, plugin_root, sys.stdin, sys.stdout)
