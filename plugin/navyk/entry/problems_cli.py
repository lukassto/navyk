# SPDX-License-Identifier: MIT
"""`navyk problems`, `retry` and `requeue`: what went wrong in the background, and how to retry."""

import argparse
import json
from itertools import groupby
from typing import TextIO

from navyk.app import problems, requeue, retry
from navyk.app.deps import Deps
from navyk.core.problem import Problem
from navyk.core.result import Err, Ok, Result


def add_problems_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--session", default="", help="only the rows of one session")
    parser.add_argument("--limit", type=int, default=None, help="how many of the newest rows")
    parser.add_argument("--json", action="store_true")


def add_retry_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("session")


def add_requeue_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--all-since",
        required=True,
        metavar="DATE",
        help="review again every session reviewed without proposals since this date (YYYY-MM-DD)",
    )


def _group_text(deps: Deps, code: str, items: list[Problem]) -> list[str]:
    msg = deps.catalog.msg
    newest = items[-1]
    lines = [
        msg("problems.group", code=code, count=len(items), message=newest.message),
        msg("problems.hint", hint=deps.catalog.hint(code, {"session": newest.session or "<id>"})),
    ]
    lines += [
        msg(
            "problems.row",
            at=p.at,
            kind=p.kind,
            stage=p.stage,
            session=p.session or "-",
            attempt=p.attempt,
            outcome=p.outcome,
            subject=p.subject or "-",
        )
        for p in items
    ]
    return lines


def _pass_lines(deps: Deps, session: str) -> list[str]:
    """One line per pass of a session: digest numbers and the outcome, never text."""
    msg = deps.catalog.msg
    done = next((r for r in deps.queue.reviewed() if r.get("session_id") == session), {})
    lines: list[str] = []
    for n, p in enumerate(done.get("passes") or [], 1):
        refused = p.get("refused") or []
        parts = [msg("passes.drafts", count=p.get("drafts", 0))] if p.get("drafts") else []
        parts += [msg("passes.refused", codes=", ".join(refused))] if refused else []
        lines.append(
            msg(
                "passes.line",
                n=n,
                at=p.get("at", "-"),
                window=p.get("owner_window", 0),
                kept=p.get("owner_kept", 0),
                clipped=p.get("owner_clipped", 0),
                omitted=p.get("omitted", 0),
                summaries=p.get("summaries", 0),
                chars=p.get("chars", 0),
                first=p.get("first_call", "-"),
                last=p.get("last_call", "-"),
                outcome=", ".join(parts) or msg("passes.none"),
            )
        )
    return lines


def run_problems(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    limit = args.limit or deps.settings.number("problems.default_limit")
    found = [p for p in problems.rows(deps) if not args.session or p.session == args.session]
    shown = found[-limit:]
    passes = _pass_lines(deps, args.session) if args.session and not args.json else []
    if args.json:
        out.write(json.dumps([p.to_json() for p in shown], indent=2) + "\n")
        return Ok(None)
    if not shown:
        out.write(deps.catalog.msg("problems.none") + "\n")
        out.writelines(line + "\n" for line in passes)
        return Ok(None)
    ordered = sorted(shown, key=lambda p: p.code)
    for code, items in groupby(ordered, key=lambda p: p.code):
        out.writelines(line + "\n" for line in _group_text(deps, code, list(items)))
    out.writelines(line + "\n" for line in passes)
    return Ok(None)


def run_retry(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    done = retry.retry(deps, args.session)
    if isinstance(done, Err):
        return done
    out.write(deps.catalog.msg("cli.retried", id=args.session) + "\n")
    return Ok(None)


def run_requeue(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    done = requeue.requeue_since(deps, args.all_since)
    if isinstance(done, Err):
        return done
    out.write(deps.catalog.msg("cli.requeued", count=len(done.value), date=args.all_since) + "\n")
    return Ok(None)
