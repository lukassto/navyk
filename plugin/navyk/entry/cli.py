# SPDX-License-Identifier: MIT
"""The `navyk` command line: setup, doctor, review helpers, staged approval and rollback."""

import argparse
import sys
from collections.abc import Callable
from typing import TextIO

from navyk.app import (
    automatic,
    curator,
    curator_dry,
    curator_report,
    doctor,
    fsresult,
    owner,
    queueing,
    seen,
    staging,
)
from navyk.app import drafts as drafts_service
from navyk.app.deps import Deps
from navyk.app.inventory import list_skills, overview
from navyk.app.restore import restore
from navyk.app.review import apply_session
from navyk.app.rollback import rollback
from navyk.app.session_data import load
from navyk.app.setup import run_setup
from navyk.app.skills_view import survey
from navyk.core.paths import join, slug
from navyk.core.result import Err, Ok, Result
from navyk.entry import explain_cli, log_cli, problems_cli, recall_cli
from navyk.entry.compose import build_deps, catalog_for
from navyk.entry.format import outcome_line, skills_json, skills_text

# `approve --show` and `staged` only read, so they stay open to the agent.
_OWNER_ONLY = frozenset(
    {"approve", "reject", "rollback", "restore", "retry", "requeue", "apply", "apply-curator"}
)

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
    if done.value.skills_folder:
        out.write(deps.catalog.msg("skills_folder.created", path=done.value.skills_folder) + "\n")
    out.write(automatic.scope_line(deps) + "\n")
    if done.value.created:
        out.write(deps.catalog.msg("setup.explain") + "\n")
        if deps.settings.flag("approval.require_owner"):
            out.write(deps.catalog.msg("setup.permissions", path=owner.deny_path(deps)) + "\n")
    return Ok(None)


def _doctor(deps: Deps, out: TextIO) -> Result[None]:
    out.write(doctor.report(deps) + "\n")
    return Ok(None)


def _queue(deps: Deps, out: TextIO) -> Result[None]:
    rows = sorted(deps.queue.rows(), key=lambda r: r.ended_at)
    out.writelines(
        deps.catalog.msg(
            "cli.queue_row", id=row.session_id, calls=row.tool_calls, title=row.title or "-"
        )
        + "\n"
        for row in rows
    )
    if not rows:
        out.write(deps.catalog.msg("cli.queue_empty") + "\n")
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
    written = fsresult.write(deps.fs, path, data.value.digest)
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
    done = apply_session(deps, row)
    if isinstance(done, Err):
        return done
    out.writelines(outcome_line(deps.catalog, o) + "\n" for o in done.value.outcomes)
    return Ok(None)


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


def _skills(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    project = queueing.project_of(deps, {})
    found = survey(deps, project)
    out.write(skills_json(found, project) if args.json else skills_text(deps.catalog, found))
    return Ok(None)


def _curated(deps: Deps, out: TextIO) -> Result[None]:
    project = queueing.project_of(deps, {})
    stamp = join(deps.paths.curated, f"manual-{slug(project)}")
    stamped = fsresult.write(deps.fs, stamp, deps.now_iso() + "\n")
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
    sub.add_parser("skills").add_argument("--json", action="store_true")
    table["skills"] = _skills
    problems_cli.add_problems_arguments(sub.add_parser("problems"))
    table["problems"] = problems_cli.run_problems
    problems_cli.add_retry_arguments(sub.add_parser("retry"))
    table["retry"] = problems_cli.run_retry
    problems_cli.add_requeue_arguments(sub.add_parser("requeue"))
    table["requeue"] = problems_cli.run_requeue
    explain_cli.add_arguments(sub.add_parser("explain"))
    table["explain"] = explain_cli.run
    log_cli.add_arguments(sub.add_parser("log"))
    table["log"] = log_cli.run
    recall_cli.add_arguments(sub.add_parser("recall"))
    table["recall"] = recall_cli.run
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
    deps = build_deps(plugin_root)
    if isinstance(deps, Err):
        out.write(doctor.failure_report(catalog_for(plugin_root), deps.failure) + "\n")
        return 1
    done = _owner_gate(deps.value, args) or table[args.command](deps.value, args, out)
    if isinstance(done, Err):
        out.write(deps.value.catalog.describe(done.failure) + "\n")
        return 1
    return 0
