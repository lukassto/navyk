# SPDX-License-Identifier: MIT
"""Putting finished sessions into the recall index: text only, secrets taken out."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from navyk.app import fsresult, queueing, subagents
from navyk.app.deps import Deps
from navyk.app.rulesets import redactor, taint_rules
from navyk.core.codes import ErrorCode
from navyk.core.paths import join
from navyk.core.recall import Passage, RecallDoc, day_of, passages_of, session_cwd
from navyk.core.result import Err, Ok, Result, err
from navyk.core.scan import compile_patterns, scan_text
from navyk.core.transcript import build_facts, entries, summarize
from navyk.ports.errors import PortError

_SUFFIX = ".jsonl"
# A session with nothing to search is recorded as seen, so a later run does not read it again.
_NOT_SEARCHABLE = (ErrorCode.RECALL_NO_TEXT, ErrorCode.RECALL_REVIEW_SESSION)


@dataclass(frozen=True)
class IndexRun:
    indexed: int
    skipped: int
    failed: int
    remaining: int


def require_on(deps: Deps) -> Err | None:
    return None if deps.settings.flag("recall.enabled") else err(ErrorCode.RECALL_OFF)


def _flagged(text: str, patterns: Sequence[re.Pattern[str]]) -> bool:
    """Whole passage, once. A phrase cut by the edge of a snippet window is still caught here."""
    return not scan_text([" ".join(text.split())], patterns).clean


def build_doc(
    deps: Deps, session_id: str, lines: list[str], project: str, path: str = ""
) -> Result[RecallDoc]:
    """What the index keeps of a session. Review runs of navyk itself and empty sessions are not."""
    s = deps.settings
    parsed = list(entries(lines))
    where = project or session_cwd(parsed)
    rules = taint_rules(
        s, where, deps.env.home(), resolve=deps.fs.resolve, raw=(session_cwd(parsed),)
    )
    summary = summarize(lines, rules, s.words("review.session_markers"))
    found = redactor(s)
    if not isinstance(found, Ok):
        return found
    if summary.is_review:
        return err(ErrorCode.RECALL_REVIEW_SESSION)
    raw = passages_of(
        parsed, s.number("recall.max_passage_chars"), s.number("recall.max_session_chars")
    )
    patterns = compile_patterns(s.words("scan.injection_patterns"))
    if not isinstance(patterns, Ok):
        return patterns
    withheld = deps.catalog.msg("recall.withheld_passage")
    texts = [
        Passage(p.role, withheld if _flagged(redacted, patterns.value) else redacted)
        for p in raw
        for redacted in (found.value.apply(p.text),)
    ]
    if not texts:
        return err(ErrorCode.RECALL_NO_TEXT)
    subs = subagents.load(deps, path, parsed, session_id, "recall") if path else None
    tainted = build_facts(
        parsed, rules, subs.entries if subs else (), subs.lost if subs else ()
    ).tainted
    day = day_of(summary.first_ts) or deps.today()
    return Ok(RecallDoc(session_id, where, day, summary.title[:120], tainted, tuple(texts)))


def _store(deps: Deps, doc: RecallDoc) -> Result[int]:
    try:
        deps.recall.add_session(doc)
    except PortError as error:
        return err(ErrorCode.RECALL_INDEX, detail=error)
    return Ok(len(doc.passages))


def index_transcript(deps: Deps, session_id: str, path: str, project: str) -> Result[int]:
    text = fsresult.read(deps.fs, path)
    if not isinstance(text, Ok):
        return text
    doc = build_doc(deps, session_id, text.value.splitlines(), project, path)
    return _store(deps, doc.value) if isinstance(doc, Ok) else doc


def index_finished(deps: Deps, payload: Mapping[str, Any]) -> Result[int]:
    """The SessionEnd hook. Off or inside a navyk background pass it does nothing."""
    session = str(payload.get("session_id") or "")
    transcript = str(payload.get("transcript_path") or "")
    if not deps.settings.flag("recall.enabled") or deps.env.get(deps.settings.string("env.child")):
        return Ok(0)
    if not session or not deps.fs.is_file(transcript):
        return err(ErrorCode.QUEUE_NO_TRANSCRIPT)
    return index_transcript(deps, session, transcript, queueing.project_of(deps, payload))


def _transcripts(deps: Deps) -> list[tuple[str, str, str]]:
    """(session id, path, project folder name) of every transcript, in a stable order."""
    root, found = deps.paths.projects, []
    for folder in deps.fs.list_dir(root):
        for name in deps.fs.list_dir(join(root, folder)):
            path = join(root, folder, name)
            if name.endswith(_SUFFIX) and deps.fs.is_file(path):
                found.append((name.removesuffix(_SUFFIX), path, folder))
    return found


def _settled(deps: Deps, path: str) -> bool:
    changed = deps.fs.modified(path)
    wait = timedelta(seconds=deps.settings.number("recall.settle_seconds"))
    return changed is not None and deps.clock.now() - changed >= wait


def _one(deps: Deps, session: str, path: str, folder: str) -> Result[int]:
    done = index_transcript(deps, session, path, "")
    if isinstance(done, Err) and done.failure.code in _NOT_SEARCHABLE:
        _store(deps, RecallDoc(session, folder, deps.today(), "", tainted=False, passages=()))
    return done


def index_pending(deps: Deps, *, everything: bool) -> Result[IndexRun]:
    """Indexes the finished sessions the index has not seen, or all of them again."""
    off = require_on(deps)
    if off:
        return off
    try:
        known = frozenset() if everything else deps.recall.indexed_ids()
    except PortError as error:
        return err(ErrorCode.RECALL_INDEX, detail=error)
    due = [t for t in _transcripts(deps) if t[0] not in known and _settled(deps, t[1])]
    batch = due[: deps.settings.number("recall.index_batch_max")]
    indexed = skipped = failed = 0
    for session, path, folder in batch:
        done = _one(deps, session, path, folder)
        if isinstance(done, Ok):
            indexed += 1
        elif done.failure.code in _NOT_SEARCHABLE:
            skipped += 1
        elif done.failure.code is ErrorCode.RECALL_INDEX:
            return done  # the store itself is broken: the rest would fail the same way
        else:
            failed += 1
    return Ok(IndexRun(indexed, skipped, failed, len(due) - len(batch)))
