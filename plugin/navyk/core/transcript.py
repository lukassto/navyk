# SPDX-License-Identifier: MIT
"""Reading Claude Code transcripts (JSONL) into entries, a summary and verifiable facts."""

import json
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Any

from navyk.core.models import SessionFacts
from navyk.core.taint import LOCAL_PREFIX, TaintRules, classify

type Entry = dict[str, Any]
# Inputs of these keys count as "ran": the text names something that was executed or fetched.
UNREADABLE_SUBAGENT = "subagent:unreadable"
_RAN_KEYS = ("command", "url", "query", "file_path", "path", "pattern")


@dataclass(frozen=True)
class Summary:
    tool_calls: int
    is_review: bool
    first_ts: str
    title: str
    untrusted: tuple[str, ...]
    local: tuple[str, ...] = ()


def _any_entry(line: str) -> Entry | None:
    if '"user"' not in line and '"assistant"' not in line:
        return None
    try:
        entry = json.loads(line)
    except json.JSONDecodeError:
        return None
    kept = isinstance(entry, dict) and entry.get("type") in ("user", "assistant")
    return entry if kept else None


def entry_of(line: str) -> Entry | None:
    """The main-chain user or assistant entry of one line. Sidechains are subagent turns."""
    entry = _any_entry(line)
    return None if entry is None or entry.get("isSidechain") else entry


def sub_entries(lines: Iterable[str]) -> Iterator[Entry]:
    """The turns of one subagent transcript file. Every one of them is subagent work."""
    for line in lines:
        entry = _any_entry(line)
        if entry is not None:
            yield entry


def launched_agents(parsed: Iterable[Entry]) -> tuple[str, ...]:
    """Ids of the subagents the main chain started, from the results of its Agent calls."""
    found: list[str] = []
    for entry in parsed:
        result = entry.get("toolUseResult")
        agent = result.get("agentId") if isinstance(result, dict) else None
        if isinstance(agent, str) and agent:
            found.append(agent)
    return tuple(dict.fromkeys(found))


def entries(lines: Iterable[str]) -> Iterator[Entry]:
    for line in lines:
        entry = entry_of(line)
        if entry is not None:
            yield entry


def is_summary(entry: Entry, prefix: str) -> bool:
    """A user entry the model wrote: the summary Claude Code stores after a context compaction.

    The key `isCompactSummary` marks it in real transcripts. The prefix is a second check for
    transcripts or versions without the key. Either way it is not the owner's words.
    """
    if entry.get("isCompactSummary"):
        return True
    if not prefix or entry.get("type") != "user":
        return False
    return any(
        b.get("type") == "text" and str(b.get("text") or "").startswith(prefix)
        for b in blocks(entry)
    )


def blocks(entry: Entry) -> list[dict[str, Any]]:
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    if isinstance(content, list):
        return [b for b in content if isinstance(b, dict)]
    return []


def summarize(
    lines: Iterable[str], rules: TaintRules, markers: tuple[str, ...], cap: int = 0
) -> Summary:
    """One pass over the lines. With `cap`, reading stops once that many tool calls are counted.

    A hook has seconds, and a transcript can be a gigabyte. The cap bounds the work, and the
    background review reads the whole file again for its own facts.
    """
    tool_calls = 0
    first_ts = title = ""
    is_review = False
    untrusted: set[str] = set()
    local: set[str] = set()
    for line in lines:
        is_review = is_review or any(marker in line for marker in markers)
        if not title and '"ai-title"' in line:
            title = _title_of(line)
        entry = entry_of(line)
        if entry is None:
            continue
        if entry["type"] == "user":
            first_ts = first_ts or str(entry.get("timestamp") or "")
            continue
        for block in blocks(entry):
            if block.get("type") == "tool_use":
                tool_calls += 1
                source = classify(block, rules)
                if source:
                    (local if source.local else untrusted).add(source.name)
        if cap and tool_calls >= cap:
            break
    return Summary(
        tool_calls, is_review, first_ts, title, tuple(sorted(untrusted)), tuple(sorted(local))
    )


def _title_of(line: str) -> str:
    try:
        return str(json.loads(line).get("aiTitle") or "")
    except (json.JSONDecodeError, AttributeError):
        return ""


def _leaf_strings(value: object, keys: tuple[str, ...]) -> list[str]:
    if isinstance(value, dict):
        return [s for k, v in value.items() if k in keys and isinstance(v, str) for s in (v,)]
    return []


def _input_texts(block: dict[str, Any]) -> list[str]:
    """What a tool call ran. Written file content is not here: writing text is not running it."""
    given = block.get("input") or {}
    texts = _leaf_strings(given, _RAN_KEYS)
    if str(block.get("name") or "").startswith("mcp__"):
        texts += (
            [v for v in given.values() if isinstance(v, str)] if isinstance(given, dict) else []
        )
    return texts


def _result_text(block: dict[str, Any]) -> str:
    content = block.get("content")
    if isinstance(content, list):
        return " ".join(str(c.get("text") or "") for c in content if isinstance(c, dict))
    return str(content or "")


def _subagent_local(name: str) -> str:
    """`local:Read` seen in a subagent becomes `local:subagent:Read`."""
    return f"{LOCAL_PREFIX}subagent:{name.removeprefix(LOCAL_PREFIX)}"


class _Facts:
    """Collects what the main chain and the subagents said and ran.

    Only a user turn of the main chain is owner text. A subagent's "user" turn is the prompt the
    model wrote for it, and its answers are assistant text.
    """

    def __init__(self, rules: TaintRules, summary_prefix: str = "") -> None:
        self.rules = rules
        self.summary_prefix = summary_prefix
        self.owner: list[str] = []
        self.assistant: list[str] = []
        self.calls: dict[str, list[str]] = {}
        self.failed: set[str] = set()
        self.loaded: list[str] = []
        self.untrusted: set[str] = set()
        self.local: set[str] = set()
        self.tool_calls = 0

    def add(self, entry: Entry, *, sub: bool = False) -> None:
        # isMeta user turns (skill bodies, command expansions) and compaction summaries are not
        # the owner's words.
        meta = bool(entry.get("isMeta")) or is_summary(entry, self.summary_prefix)
        for block in blocks(entry):
            kind = block.get("type")
            if entry["type"] == "user" and kind == "text":
                text = str(block.get("text") or "")
                if not sub and not meta and not text.startswith("<"):
                    self.owner.append(text)
            elif entry["type"] == "assistant" and kind == "text":
                self.assistant.append(str(block.get("text") or ""))
            elif kind == "tool_use":
                self._call(block, sub=sub)
            elif kind == "tool_result" and block.get("is_error"):
                self.failed.add(self._key(str(block.get("tool_use_id")), sub=sub))

    @staticmethod
    def _key(call: str, *, sub: bool) -> str:
        return f"sub:{call}" if sub else call

    def _call(self, block: dict[str, Any], *, sub: bool) -> None:
        self.tool_calls += 0 if sub else 1
        self.calls[self._key(str(block.get("id")), sub=sub)] = _input_texts(block)
        source = classify(block, self.rules)
        if source and source.local:
            self.local.add(_subagent_local(source.name) if sub else source.name)
        elif source:
            self.untrusted.add(f"subagent:{source.name}" if sub else source.name)
        if block.get("name") == "Skill" and not sub:
            self.loaded.append(str((block.get("input") or {}).get("skill") or ""))

    def facts(self, lost: tuple[str, ...]) -> SessionFacts:
        attempted = tuple(t for texts in self.calls.values() for t in texts)
        ran = tuple(t for key, texts in self.calls.items() if key not in self.failed for t in texts)
        untrusted = set(self.untrusted)
        if lost:
            untrusted.add(UNREADABLE_SUBAGENT)
        return SessionFacts(
            owner_text="\n".join(self.owner),
            assistant_text="\n".join(self.assistant),
            ran=ran,
            attempted=attempted,
            untrusted=tuple(sorted(untrusted)),
            local=tuple(sorted(self.local)),
            loaded_skills=tuple(dict.fromkeys(s for s in self.loaded if s)),
            tool_calls=self.tool_calls,
        )


def build_facts(
    parsed: Iterable[Entry],
    rules: TaintRules,
    subagents: Iterable[Entry] = (),
    lost: tuple[str, ...] = (),
    summary_prefix: str = "",
) -> SessionFacts:
    """Facts of a session. `lost` names subagents whose transcript could not be read: they taint.

    A compaction summary (see `is_summary`) is model-written and never owner text.
    """
    collected = _Facts(rules, summary_prefix)
    for entry in parsed:
        collected.add(entry)
    for entry in subagents:
        collected.add(entry, sub=True)
    return collected.facts(lost)
