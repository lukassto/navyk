# SPDX-License-Identifier: MIT
"""Subagent transcripts: read, classified like the main chain, never the owner's words."""

from navyk.app import problems, session_data
from navyk.core.codes import ErrorCode
from navyk.core.judge import judge
from navyk.core.models import CLEAN, Evidence, Proposal, Provenance, SessionFacts
from navyk.core.result import Err, Ok
from tests.fakes.scenes import long_session, queue_session
from tests.fakes.transcripts import Transcript
from tests.fakes.world import World, make_world
from tests.navyk.core.test_judge import RULES

FOLDER = "/state/projects/-work-project/s1/subagents"


def put(w: World, agent: str, t: Transcript) -> None:
    w.fs.write_text(f"{FOLDER}/agent-{agent}.jsonl", t.sidechain().text())


def facts_of(w: World, main: Transcript) -> SessionFacts:
    loaded = session_data.load(w.deps, queue_session(w, main), [])
    assert isinstance(loaded, Ok)
    return loaded.value.facts


def test_a_subagent_that_stayed_inside_the_project_does_not_taint() -> None:
    w = make_world()
    put(
        w,
        "a1",
        Transcript()
        .assistant("found it in the build file")
        .bash("ls")
        .tool("Read", {"file_path": "/work/project/x.md"}),
    )
    facts = facts_of(w, long_session().agent_call("a1"))
    assert facts.untrusted == ()
    assert "found it in the build file" in facts.assistant_text


def test_a_subagent_that_fetched_the_web_taints_the_session() -> None:
    w = make_world()
    put(w, "a1", Transcript().tool("WebFetch", {"url": "https://x.example"}))
    facts = facts_of(w, long_session().agent_call("a1"))
    assert facts.untrusted == ("subagent:WebFetch",)
    assert facts.tainted


def test_a_subagent_that_ran_curl_or_read_outside_the_project_taints() -> None:
    w = make_world()
    put(w, "a1", Transcript().bash("curl -s x"))
    put(w, "a2", Transcript().tool("Read", {"file_path": "/etc/hosts"}))
    put(w, "a3", Transcript().tool("mcp__srv__q", {}))
    facts = facts_of(w, long_session().agent_call("a1").agent_call("a2").agent_call("a3"))
    assert facts.untrusted == (
        "subagent:Bash:fetch",
        "subagent:Read:outside-project",
        "subagent:mcp__srv__q",
    )


def test_a_subagent_the_main_chain_started_but_that_has_no_file_taints_and_is_logged() -> None:
    w = make_world()
    facts = facts_of(w, long_session().agent_call("gone"))
    assert facts.untrusted == ("subagent:unreadable",)
    [row] = problems.rows(w.deps)
    assert (row.code, row.session, row.subject) == ("E_SUBAGENT_UNREADABLE", "s1", "gone")


def test_a_subagent_file_that_cannot_be_read_taints() -> None:
    w = make_world()
    put(w, "a1", Transcript().bash("ls"))
    w.fs.broken.add("agent-a1")
    facts = facts_of(w, long_session().agent_call("a1"))
    assert facts.tainted
    assert problems.rows(w.deps)[0].subject == "a1"


def test_a_subagent_file_on_disk_is_read_even_if_the_main_chain_does_not_name_it() -> None:
    w = make_world()
    put(w, "nested", Transcript().tool("WebSearch", {"query": "x"}))
    assert facts_of(w, long_session()).untrusted == ("subagent:WebSearch",)


def test_no_subagents_means_no_change() -> None:
    w = make_world()
    assert facts_of(w, long_session()).untrusted == ()
    assert problems.rows(w.deps) == []


def test_subagent_tool_calls_do_not_count_as_main_tool_calls() -> None:
    w = make_world()
    put(w, "a1", Transcript().many_calls(5))
    main = long_session().agent_call("a1")
    assert facts_of(w, main).tool_calls == long_session().agent_call("a1").text().count(
        '"tool_use"'
    )


def test_the_digest_shows_subagent_work_as_subagent_lines() -> None:
    w = make_world()
    put(w, "a1", Transcript().user("the prompt the model wrote").assistant("my finding").bash("ls"))
    loaded = session_data.load(w.deps, queue_session(w, long_session().agent_call("a1")), [])
    assert isinstance(loaded, Ok)
    assert "SUBAGENT ASSISTANT: my finding" in loaded.value.digest
    assert "SUBAGENT TOOL Bash: ls" in loaded.value.digest
    assert "the prompt the model wrote" not in loaded.value.digest


QUOTE_TEXT = "never push without running the linter first"


def _patch(quote: str) -> Proposal:
    return Proposal(
        kind="patch",
        skill="deploy",
        old="a",
        new="Run the linter before every push.",
        reason="never push without the linter",
        evidence=(Evidence("quote", quote),),
    )


def test_words_only_a_subagent_wrote_are_not_owner_words() -> None:
    w = make_world()
    put(w, "a1", Transcript().assistant(QUOTE_TEXT).user(QUOTE_TEXT))
    loaded = session_data.load(w.deps, queue_session(w, long_session().agent_call("a1")), [])
    assert isinstance(loaded, Ok)
    facts = loaded.value.facts
    assert QUOTE_TEXT in facts.assistant_text
    assert QUOTE_TEXT not in facts.owner_text

    result = judge(_patch(QUOTE_TEXT), Provenance(CLEAN, "s1"), facts, loaded.value.ground, RULES)
    assert isinstance(result, Err)
    assert result.failure.code is ErrorCode.PROPOSAL_EVIDENCE_NOT_OWNER
