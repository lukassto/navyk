# SPDX-License-Identifier: MIT
"""The detached background passes: review one session, or run the curator for a project."""

import sys
from typing import TextIO

from navyk.app import curator, curator_report, housekeeping, launcher, lock, probation, problems
from navyk.app.curator import ArchiveRun
from navyk.app.deps import Deps
from navyk.app.review import run_pass
from navyk.core.problem import SKIPPED
from navyk.core.result import Err, Ok, Result
from navyk.entry.compose import build_deps
from navyk.entry.format import outcome_line


def review_session(deps: Deps, session_id: str, out: TextIO) -> int:
    """Review, then evaluate new skills, then start the next queued session."""
    try:
        passed = run_pass(deps, session_id)
        result = passed.review
        if isinstance(result, Ok):
            out.writelines(
                outcome_line(deps.catalog, outcome) + "\n" for outcome in result.value.outcomes
            )
        else:
            out.write(deps.catalog.describe(result.failure) + "\n")
        out.writelines(f"eval {line}\n" for line in passed.evals)
        out.writelines(f"{line}\n" for line in passed.probation)
    finally:
        housekeeping.run(deps)
        launcher.spawn_next(deps)
    return 0 if isinstance(result, Ok) else 1


def _shown(deps: Deps, done: Result[int]) -> str:
    return str(done.value) if isinstance(done, Ok) else deps.catalog.describe(done.failure)


def curate_project(deps: Deps, project: str, out: TextIO) -> int:
    taken = lock.acquire(deps, f"archive {project}")
    run = ArchiveRun(0, (), (), (), ())
    if isinstance(taken, Ok):
        try:
            run = curator.run_archive(deps, project)
            out.writelines(line + "\n" for line in run.lines)
            out.writelines(
                line + "\n" for line in probation.lines(deps, probation.sweep(deps, project))
            )
        finally:
            lock.release(deps, taken.value)
    else:
        out.write(deps.catalog.describe(taken.failure) + "\n")
    merge_from = deps.ledger.next_id()
    if deps.settings.flag("curator.auto_consolidate"):
        done = curator.consolidate(deps, project)
        out.write(f"consolidation {_shown(deps, done)}\n")
        if isinstance(done, Err):
            problems.record(deps, "curate", done.failure, outcome=SKIPPED)
    curator_report.record(deps, project, run, merge_from)
    return 0


def main(plugin_root: str, argv: list[str]) -> int:
    deps = build_deps(plugin_root)
    if not isinstance(deps, Ok) or len(argv) != 2 or argv[0] not in ("run", "curate"):  # noqa: PLR2004
        return 2
    if argv[0] == "run":
        return review_session(deps.value, argv[1], sys.stdout)
    return curate_project(deps.value, argv[1], sys.stdout)
