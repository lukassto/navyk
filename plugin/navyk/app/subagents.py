# SPDX-License-Identifier: MIT
"""Subagent transcripts: where Claude Code keeps them and how a review reads them.

A session `<id>.jsonl` keeps its subagents in `<id>/subagents/agent-<agent id>.jsonl`. The main
chain names the agents it started in the results of its Agent calls. Every one of them must be
readable: a subagent that cannot be read may have fetched anything, so the session counts as
tainted and the failure is written to the problem record.
"""

from dataclasses import dataclass

from navyk.app import fsresult, problems
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.problem import SKIPPED
from navyk.core.result import Ok, err
from navyk.core.transcript import Entry, launched_agents, sub_entries

_PREFIX = "agent-"
_SUFFIX = ".jsonl"


@dataclass(frozen=True)
class Subagents:
    entries: list[Entry]
    lost: tuple[str, ...] = ()
    found: int = 0  # subagent transcripts that were read


def folder_of(transcript: str) -> str:
    return transcript.removesuffix(_SUFFIX) + "/subagents"


def load(
    deps: Deps,
    transcript: str,
    parsed: list[Entry],
    session: str,
    kind: str,
    *,
    record: bool = True,
) -> Subagents:
    """Reads the subagents of a session: those listed on disk and those the main chain started.

    With `record` off an unreadable one is not written to the problem record, for read-only use.
    """
    folder = folder_of(transcript)
    listed = [
        n.removeprefix(_PREFIX).removesuffix(_SUFFIX)
        for n in deps.fs.list_dir(folder)
        if n.startswith(_PREFIX) and n.endswith(_SUFFIX)
    ]
    found: list[Entry] = []
    readable = 0
    lost: list[str] = []
    for agent in dict.fromkeys([*launched_agents(parsed), *listed]):
        path = f"{folder}/{_PREFIX}{agent}{_SUFFIX}"
        read = fsresult.read_through(deps.fs, path, lambda lines: list(sub_entries(lines)))
        if isinstance(read, Ok):
            found.extend(read.value)
            readable += 1
            continue
        lost.append(agent)
        if not record:
            continue
        failure = err(ErrorCode.SUBAGENT_UNREADABLE, agent=agent).failure
        problems.record(
            deps, kind, failure, session=session, outcome=SKIPPED, subject=agent, once=True
        )
    return Subagents(found, tuple(lost), readable)
