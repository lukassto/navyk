# SPDX-License-Identifier: MIT
"""A queued session as the review sees it: verifiable facts and a neutralized digest."""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from navyk.app import fsresult, subagents
from navyk.app.deps import Deps
from navyk.app.rulesets import digest_limits, taint_rules
from navyk.app.seen import shown_skills
from navyk.core import digest
from navyk.core.digest import SUMMARY_MARK
from navyk.core.digest_fit import OWNER_MARK, fit
from navyk.core.models import QueueRow, SessionFacts
from navyk.core.result import Ok, Result
from navyk.core.transcript import Entry, build_facts, entries


@dataclass(frozen=True)
class SessionData:
    row: QueueRow
    facts: SessionFacts
    digest: str
    seals: Mapping[str, str] = field(default_factory=dict)  # skill texts the digest shows
    covered: int = 0  # tool calls reviewed once this pass is done
    total: int = 0  # tool calls the session has now
    stats: Mapping[str, int] = field(default_factory=dict)  # numbers about the digest, no text
    subagents: tuple[int, int] = (0, 0)  # transcripts read, transcripts that could not be read
    skills_chars: int = 0  # characters of agent-made skill text in the digest

    @property
    def ground(self) -> str:
        """What may ground a claim: the owner's own words and the inputs of tool calls that ran."""
        return "\n".join([self.facts.owner_text, *self.facts.ran])


def read_lines(deps: Deps, path: str) -> Result[list[str]]:
    text = fsresult.read(deps.fs, path)
    return Ok(text.value.splitlines()) if isinstance(text, Ok) else text


def load(deps: Deps, row: QueueRow, overview: list[str]) -> Result[SessionData]:
    lines = read_lines(deps, row.transcript_path)
    if not isinstance(lines, Ok):
        return lines
    return Ok(assemble(deps, row, overview, list(entries(lines.value))))


def assemble(
    deps: Deps, row: QueueRow, overview: list[str], parsed: list[Entry], *, record: bool = True
) -> SessionData:
    """Facts and digest of a session, from its parsed entries. `record` off reads only."""
    subs = subagents.load(
        deps, row.transcript_path, parsed, row.session_id, "review", record=record
    )
    rules = taint_rules(
        deps.settings, row.project, deps.env.home(), resolve=deps.fs.resolve, raw=(row.cwd,)
    )
    limits = digest_limits(deps.settings)
    facts = build_facts(parsed, rules, subs.entries, subs.lost, limits.summary_prefix)
    total = digest.count_calls(parsed)
    take = deps.settings.number("review.pass_tool_calls")
    covered = min(total, row.reviewed_tool_calls + take)
    window = digest.lines_of(parsed, limits, row.reviewed_tool_calls, take)
    window += digest.sub_lines(subs.entries, limits, deps.settings.number("digest.subagent_lines"))
    fitted = fit(window, limits.max_chars, limits.owner_share, limits.user_floor)
    notice = deps.catalog.msg("digest.data_notice")
    shown = shown_skills(deps, row.project)
    marked = replace(row, untrusted_sources=facts.untrusted, local_sources=facts.local)
    owners = deps.catalog.msg(
        "digest.owner_turns", count=fitted.owner_turns, clipped=fitted.owner_clipped
    )
    text = digest.render(marked, fitted.lines, overview, notice, shown.lines, owners)
    stats = {
        "owner_window": sum(x.startswith(OWNER_MARK) for x in window),
        "owner_kept": fitted.owner_turns,
        "owner_clipped": fitted.owner_clipped,
        "omitted": fitted.omitted,
        "summaries": sum(x.startswith(SUMMARY_MARK) for x in window),
        "chars": len(text),
        "first_call": row.reviewed_tool_calls,
        "last_call": covered,
    }
    skills_chars = sum(len(x) + 1 for x in shown.lines)
    found = (subs.found, len(subs.lost))
    return SessionData(
        row, facts, text, shown.seals or {}, covered, total, stats, found, skills_chars
    )
