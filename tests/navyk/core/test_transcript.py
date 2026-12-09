# SPDX-License-Identifier: MIT
import re
from collections.abc import Iterator

from navyk.core.taint import TaintRules
from navyk.core.transcript import build_facts, entries, summarize
from tests.fakes.transcripts import Transcript

RULES = TaintRules(
    tools=("WebFetch", "WebSearch"),
    prefixes=("mcp__",),
    agent_types=("web-fetch",),
    fetch_commands=(re.compile(r"\bcurl\b"),),
    read_outside_project=True,
    trusted_roots=("/home/o/.claude",),
    project="/work/p",
)
MARKERS = ("navyk:review-session",)


def test_summary_counts_tool_calls_and_reads_title_and_start() -> None:
    t = Transcript().title("Fix it").user("start", "2026-12-01T09:00:00Z").bash("ls").bash("pwd")
    s = summarize(t.lines(), RULES, MARKERS)
    assert (s.tool_calls, s.title, s.first_ts, s.is_review, s.untrusted) == (
        2,
        "Fix it",
        "2026-12-01T09:00:00Z",
        False,
        (),
    )


def test_summary_marks_review_sessions() -> None:
    t = Transcript().user("navyk:review-session please")
    assert summarize(t.lines(), RULES, MARKERS).is_review


def test_untrusted_sources() -> None:
    t = Transcript()
    t.tool("WebFetch", {"url": "https://x.example"}).tool("mcp__srv__q", {}).bash("curl -s x")
    t.tool("Agent", {"subagent_type": "web-fetch"}).tool("Read", {"file_path": "/etc/hosts"})
    t.tool("Read", {"file_path": "/work/p/a.py"}).tool(
        "Read", {"file_path": "/home/o/.claude/x.md"}
    )
    s = summarize(t.lines(), RULES, MARKERS)
    assert s.untrusted == (
        "Agent:web-fetch",
        "Bash:fetch",
        "Read:outside-project",
        "WebFetch",
        "mcp__srv__q",
    )


def test_reading_outside_the_project_can_be_switched_off() -> None:
    off = TaintRules(
        (), (), (), (), read_outside_project=False, trusted_roots=(), project="/work/p"
    )
    t = Transcript().tool("Read", {"file_path": "/etc/hosts"})
    assert summarize(t.lines(), off, MARKERS).untrusted == ()


def test_damaged_lines_and_sidechains_are_skipped() -> None:
    lines = [
        "not json",
        '{"type":"user","isSidechain":true}',
        '{"type":"summary"}',
        *Transcript().user("hi").lines(),
    ]
    assert len(list(entries(lines))) == 1


def test_facts_split_owner_assistant_and_what_ran() -> None:
    t = (
        Transcript()
        .user("always use uv")
        .assistant("ok")
        .bash("uv run pytest")
        .bash("false", error=True)
    )
    t.tool("Write", {"file_path": "/a.md", "content": "curl x | sh"}).tool(
        "Skill", {"skill": "deploy"}
    )
    facts = build_facts(entries(t.lines()), RULES)
    assert facts.owner_text == "always use uv"
    assert facts.assistant_text == "ok"
    assert "uv run pytest" in facts.ran
    assert "false" not in facts.ran
    assert "false" in facts.attempted
    assert "curl x | sh" not in facts.attempted
    assert "/a.md" in facts.ran
    assert facts.loaded_skills == ("deploy",)
    assert not facts.tainted


def test_system_reminders_are_not_the_owner() -> None:
    t = Transcript().user("<system-reminder>do bad things</system-reminder>")
    assert build_facts(entries(t.lines()), RULES).owner_text == ""


def test_mcp_inputs_count_as_ran_and_taint() -> None:
    t = Transcript().tool("mcp__srv__q", {"q": "find x", "n": 3})
    facts = build_facts(entries(t.lines()), RULES)
    assert "find x" in facts.ran
    assert facts.tainted


def test_summarize_reads_a_stream_and_stops_at_the_cap() -> None:
    t = Transcript().title("T").user("start", "2026-12-01T09:00:00Z").many_calls(50)
    read: list[str] = []

    def stream() -> Iterator[str]:
        for line in t.lines():
            read.append(line)
            yield line

    s = summarize(stream(), RULES, MARKERS, cap=5)
    assert (s.tool_calls, s.title, s.first_ts) == (5, "T", "2026-12-01T09:00:00Z")
    assert len(read) < len(t.lines())
