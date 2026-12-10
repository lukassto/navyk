# SPDX-License-Identifier: MIT
"""The `navyk` command line: setup, doctor, review helpers, staged approval and rollback."""

import argparse
import sys
from collections.abc import Callable
from typing import TextIO, cast

from navyk.app import (
    automatic,
    curator,
    curator_dry,
    curator_report,
    doctor,
    drafts_where,
    fsresult,
    owner,
    queueing,
    seen,
    staging,
)
from navyk.app import drafts as drafts_service
from navyk.app.apply_by_hand import all_refused, apply_by_hand
from navyk.app.deps import Deps
from navyk.app.inventory import list_skills, overview
from navyk.app.restore import restore
from navyk.app.rollback import rollback
from navyk.app.session_data import load
from navyk.app.setup import run_setup
from navyk.core.codes import ErrorCode
from navyk.core.modes import PRIVATE_FILE
from navyk.core.owner_commands import OWNER_ONLY
from navyk.core.paths import join, slug
from navyk.core.result import Err, Ok, Result, err
from navyk.entry import explain_cli, library_cli, log_cli, problems_cli, recall_cli, skills_cli
from navyk.entry.code_cli import run as show_code
from navyk.entry.compose import build_deps, catalog_for
from navyk.entry.format import outcome_line, queue_lines
from navyk.entry.safe_out import SafeOut

_OWNER_ONLY = OWNER_ONLY

type Command = Callable[[Deps, argparse.Namespace, TextIO], Result[None]]
type Plain = Callable[[Deps, TextIO], Result[None]]


def _plain(handler: Plain) -> Command:
    """Adapts a handler that takes no arguments to the common command signature."""

    def command(deps: Deps, _args: argparse.Namespace, out: TextIO) -> Result[None]:
        return handler(deps, out)

    return command


def _setup(deps: Deps, out: TextIO) -> Result[None]:
    done = run_setup(deps)
    if isinstance(done, Err):
        return done
    key = "cli.setup_created" if done.value.created else "cli.setup_exists"
    out.write(deps.catalog.msg(key, path=done.value.path) + "\n")
    if done.value.tightened:
        out.write(deps.catalog.msg("cli.setup_tightened", count=done.value.tightened) + "\n")
    if done.value.skills_folder:
        out.write(deps.catalog.msg("skills_folder.created", path=done.value.skills_folder) + "\n")
    out.write("\n".join(drafts_where.lines(deps)) + "\n")
    out.write(automatic.scope_line(deps) + "\n")
    off = automatic.review_off_line(deps)
    if off:
        out.write(off + "\n")
    if done.value.created:
        out.write(deps.catalog.msg("setup.explain") + "\n")
        if deps.settings.flag("approval.require_owner"):
            out.write(deps.catalog.msg("setup.permissions", path=owner.deny_path(deps)) + "\n")
    return Ok(None)


def _doctor(deps: Deps, out: TextIO) -> Result[None]:
    out.write(doctor.report(deps) + "\n")
    return Ok(None)


def _queue(deps: Deps, out: TextIO) -> Result[None]:
    out.writelines(line + "\n" for line in queue_lines(deps.catalog, list(deps.queue.rows())))
    return Ok(None)


def _digest(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    row = queueing.find(deps, args.session)
    if row is None:
        out.write(deps.catalog.msg("cli.not_queued", id=args.session) + "\n")
        return Ok(None)
    data = load(deps, row, overview(list_skills(deps, row.project)))
    if isinstance(data, Err):
        return data
    path = join(deps.paths.digests, f"{row.session_id}.md")
    written = fsresult.write(deps.fs, path, data.value.digest, PRIVATE_FILE)
    if isinstance(written, Err):
        return written
    seen.save(deps, row.session_id, data.value.seals)
    folder = drafts_service.folder_for(deps, row.session_id)
    out.write(deps.catalog.msg("cli.digest", digest=path, drafts=folder) + "\n")
    return Ok(None)


def _apply(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    row = queueing.find(deps, args.session)
    if row is None:
        out.write(deps.catalog.msg("cli.not_queued", id=args.session) + "\n")
        return Ok(None)
    done = apply_by_hand(deps, args.session)
    if isinstance(done, Err):
        return done
    out.writelines(outcome_line(deps.catalog, o) + "\n" for o in done.value.outcomes)
    # A script reads the exit status: refused drafts alone are a failure, no drafts is not.
    return err(ErrorCode.APPLY_REFUSED, session=args.session) if all_refused(done) else Ok(None)


def _inventory(deps: Deps, out: TextIO) -> Result[None]:
    project = queueing.project_of(deps, {})
    out.write(curator.inventory_text(deps, project))
    out.write(
        deps.catalog.msg(
            "cli.drafts_at", drafts=drafts_service.folder_for(deps, f"curate-{slug(project)}")
        )
        + "\n"
    )
    return Ok(None)


def _apply_curator(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    project = queueing.project_of(deps, {})
    if args.dry_run:
        out.writelines(line + "\n" for line in curator_dry.dry_run(deps, project))
        return Ok(None)
    count = curator_report.apply_by_hand(deps, project)
    out.write(deps.catalog.msg("cli.judged", count=count) + "\n")
    return Ok(None)


def _staged(deps: Deps, out: TextIO) -> Result[None]:
    items = staging.pending(deps)
    out.writelines(
        deps.catalog.msg(
            "cli.staged_row",
            id=item["id"],
            kind=item["kind"],
            label=item["label"],
            reasons=", ".join(item["reasons"]),
        )
        + "\n"
        for item in items
    )
    if not items:
        out.write(deps.catalog.msg("cli.staged_none") + "\n")
    return Ok(None)


def _approve(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    if args.show:
        shown = staging.show(deps, args.id)
        if isinstance(shown, Err):
            return shown
        out.write(shown.value)
        return Ok(None)
    done = staging.approve(deps, args.id)
    if isinstance(done, Err):
        return done
    out.write(deps.catalog.msg("cli.approved", id=args.id, ledger=done.value) + "\n")
    return Ok(None)


def _reject(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    done = staging.reject(deps, args.id)
    if isinstance(done, Err):
        return done
    out.write(deps.catalog.msg("cli.rejected_staged", id=args.id) + "\n")
    return Ok(None)


def _rollback(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    done = rollback(deps, args.id, force=args.force)
    if isinstance(done, Err):
        return done
    out.write(deps.catalog.msg("cli.rolled_back", id=args.id, ledger=done.value) + "\n")
    return Ok(None)


def _restore(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    done = restore(deps, queueing.project_of(deps, {}), args.name)
    if isinstance(done, Err):
        return done
    out.write(
        deps.catalog.msg(
            "cli.restored", name=args.name, date=done.value.date, ledger=done.value.ledger_id
        )
        + "\n"
    )
    if len(done.value.copies) > 1:
        out.write(
            deps.catalog.msg(
                "cli.restored_newest",
                count=len(done.value.copies),
                name=args.name,
                dates=", ".join(done.value.copies),
            )
            + "\n"
        )
    return Ok(None)


def _curated(deps: Deps, out: TextIO) -> Result[None]:
    project = queueing.project_of(deps, {})
    stamp = join(deps.paths.curated, f"manual-{slug(project)}")
    stamped = fsresult.write(deps.fs, stamp, deps.now_iso() + "\n", PRIVATE_FILE)
    if isinstance(stamped, Err):
        return stamped
    out.write(deps.catalog.msg("cli.curated", project=project) + "\n")
    return Ok(None)


def _parser() -> tuple[argparse.ArgumentParser, dict[str, Command]]:
    parser = argparse.ArgumentParser(prog="navyk")
    sub = parser.add_subparsers(dest="command", required=True)
    table: dict[str, Command] = {}
    plain: tuple[tuple[str, Plain], ...] = (
        ("setup", _setup),
        ("doctor", _doctor),
        ("queue", _queue),
        ("staged", _staged),
        ("inventory", _inventory),
        ("curated", _curated),
    )
    for name, handler in plain:
        sub.add_parser(name)
        table[name] = _plain(handler)
    for name, session_handler in (("digest", _digest), ("apply", _apply)):
        sub.add_parser(name).add_argument("session")
        table[name] = session_handler
    sub.add_parser("apply-curator").add_argument("--dry-run", action="store_true")
    table["apply-curator"] = _apply_curator
    sub.add_parser("approve").add_argument("id")
    sub.choices["approve"].add_argument("--show", action="store_true")
    table["approve"] = _approve
    sub.add_parser("reject").add_argument("id")
    table["reject"] = _reject
    sub.add_parser("rollback").add_argument("id", type=int)
    sub.choices["rollback"].add_argument("--force", action="store_true")
    table["rollback"] = _rollback
    sub.add_parser("restore").add_argument("name")
    table["restore"] = _restore
    skills_cli.add_arguments(sub.add_parser("skills"))
    table["skills"] = skills_cli.run
    problems_cli.add_problems_arguments(sub.add_parser("problems"))
    table["problems"] = problems_cli.run_problems
    problems_cli.add_retry_arguments(sub.add_parser("retry"))
    table["retry"] = problems_cli.run_retry
    problems_cli.add_requeue_arguments(sub.add_parser("requeue"))
    table["requeue"] = problems_cli.run_requeue
    sub.add_parser("code")
    table["code"] = show_code
    explain_cli.add_arguments(sub.add_parser("explain"))
    table["explain"] = explain_cli.run
    log_cli.add_arguments(sub.add_parser("log"))
    table["log"] = log_cli.run
    recall_cli.add_arguments(sub.add_parser("recall"))
    table["recall"] = recall_cli.run
    library_cli.register(sub, table)
    for name in _OWNER_ONLY:
        sub.choices[name].add_argument("--code", default=None, help="the owner code")
    return parser, table


def _owner_gate(deps: Deps, args: argparse.Namespace) -> Err | None:
    """One place for every command that decides on staged items or changes history."""
    if args.command not in _OWNER_ONLY or getattr(args, "show", False):
        return None
    if getattr(args, "dry_run", False):  # a dry run reads only
        return None
    proof = owner.require(deps, args.code)
    return proof if isinstance(proof, Err) else None


def main(plugin_root: str, argv: list[str], out: TextIO = sys.stdout) -> int:
    parser, table = _parser()
    args = parser.parse_args(argv)
    out = cast("TextIO", SafeOut(out))  # a stream that only offers what the commands call
    deps = build_deps(plugin_root)
    if isinstance(deps, Err):
        out.write(doctor.failure_report(catalog_for(plugin_root), deps.failure) + "\n")
        return 1
    done = _owner_gate(deps.value, args) or table[args.command](deps.value, args, out)
    if isinstance(done, Err):
        if done.failure.code not in library_cli.QUIET:
            out.write(deps.value.catalog.describe(done.failure) + "\n")
        return 1
    return 0
