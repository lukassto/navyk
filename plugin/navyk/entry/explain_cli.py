# SPDX-License-Identifier: MIT
"""`navyk explain`: why a session taught nothing, as numbers and verdicts."""

import argparse
from typing import TextIO

from navyk.app.deps import Deps
from navyk.app.explain import explain_session
from navyk.core.explain import Report
from navyk.core.messages import Catalog
from navyk.core.result import Err, Ok, Result


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("session", help="a session id or the path of a transcript")
    parser.add_argument("--json", action="store_true")


def _queue_line(c: Catalog, r: Report) -> str:
    q = r.queue
    if q.queued and q.defer_reason:
        return c.msg("explain.queue_deferred", reason=q.defer_reason, at=q.retry_after or "-")
    if q.queued:
        return c.msg(
            "explain.queue_queued",
            attempts=q.attempts,
            max_attempts=q.max_attempts,
            deferred=q.deferred,
            max_deferrals=q.max_deferrals,
        )
    if q.reviewed:
        return c.msg(
            "explain.queue_reviewed", at=q.reviewed_at, calls=q.reviewed_calls, note=q.note
        )
    return c.msg("explain.queue_none")


def _taint_lines(c: Catalog, r: Report) -> list[str]:
    local = (
        c.msg("explain.local_some", count=len(r.local), sources=", ".join(r.local))
        if r.local
        else c.msg("explain.local_none")
    )
    if not r.taint:
        return [c.msg("explain.taint_none"), local]
    meaning = "explain.taint_staged" if r.approval != "off" else "explain.taint_meaning"
    return [
        c.msg("explain.taint_some", count=len(r.taint), sources=", ".join(r.taint)),
        c.msg(meaning),
        local,
    ]


def render(c: Catalog, r: Report) -> list[str]:
    w, d = r.window, r.digest
    evidence = (
        c.msg("explain.evidence_some", count=w.quotable)
        if w.quotable
        else c.msg("explain.evidence_none")
    )
    return [
        c.msg("explain.header", session=r.session),
        c.msg(
            "explain.window",
            calls=w.tool_calls,
            owner=w.owner_turns,
            quotable=w.quotable,
            summaries=w.summaries,
            meta=w.meta,
            damaged=w.damaged,
        ),
        c.msg("explain.subagents", found=r.subagents_found, lost=r.subagents_lost),
        c.msg(
            "explain.digest",
            chars=d.chars,
            max=d.max_chars,
            skills=d.skills_chars,
            percent=d.skills_percent,
        ),
        c.msg("explain.pass", first=d.first_call + 1, last=d.last_call, total=d.total_calls),
        c.msg(
            "explain.owners",
            window=d.owner_window,
            kept=d.owner_kept,
            clipped=d.owner_clipped,
            dropped=d.owner_dropped,
        ),
        c.msg("explain.omitted", omitted=d.omitted),
        *_taint_lines(c, r),
        evidence,
        c.msg(
            "explain.settings", enabled=r.review_enabled, min=r.min_tool_calls, mid=r.mid_session
        ),
        _queue_line(c, r),
        c.msg("explain.verdict_line", text=c.msg(r.verdict)),
        c.msg("explain.next_line", text=c.msg(r.next_step, **r.next_params)),
    ]


def run(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    done = explain_session(deps, args.session)
    if isinstance(done, Err):
        return done
    if args.json:
        out.write(done.value.to_json() + "\n")
    else:
        out.writelines(line + "\n" for line in render(deps.catalog, done.value))
    return Ok(None)
