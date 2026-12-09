# SPDX-License-Identifier: MIT
"""Starting the background passes: a review of one session, or the weekly curator."""

from navyk.app import lock, queueing
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.models import QueueRow
from navyk.core.paths import join, slug
from navyk.core.result import Err, Ok, Result, err


def _guard(deps: Deps) -> Err | None:
    s = deps.settings
    if not s.flag("review.enabled") or deps.fs.exists(deps.paths.off_switch):
        return err(ErrorCode.REVIEW_OFF)
    if deps.env.get(s.string("env.child")):
        return err(ErrorCode.REVIEW_CHILD)
    if lock.held(deps):
        return err(ErrorCode.REVIEW_BUSY)
    if not deps.reviewer.available(s.string("review.claude_command")):
        return err(ErrorCode.REVIEW_NO_CLAUDE)
    return None


def _start(deps: Deps, args: list[str], project: str, log_name: str) -> Result[None]:
    command = [deps.runner.python(), "-B", "-I", join(deps.plugin_root, "bin", "review.py"), *args]
    env = {**deps.env.all(), deps.settings.string("env.project_dir"): project}
    deps.runner.start_detached(
        command,
        project,
        env,
        join(deps.paths.logs, f"{log_name}.log"),
        detach=deps.settings.flag("review.detach"),
    )
    return Ok(None)


def spawn_review(deps: Deps, row: QueueRow) -> Result[None]:
    return _guard(deps) or _start(deps, ["run", row.session_id], row.project, row.session_id)


def spawn_curate(deps: Deps, project: str) -> Result[None]:
    return _guard(deps) or _start(deps, ["curate", project], project, f"curate-{slug(project)}")


def spawn_next(deps: Deps) -> Result[None]:
    """Drains the queue one session at a time: called when a pass ends and at session start."""
    row = queueing.next_pending(deps)
    return spawn_review(deps, row) if row else err(ErrorCode.QUEUE_EMPTY)
