# SPDX-License-Identifier: MIT
import argparse
import io
import json

from navyk.app import curator
from navyk.app.inventory import list_skills, with_usage
from navyk.app.rule_votes import record_votes, skill_votes
from navyk.app.skill_scoring import score_skills
from navyk.app.skills_view import survey
from navyk.core.models import SessionFacts
from navyk.core.timeline import Event
from navyk.core.timeline_rows import from_ledger
from navyk.entry import skills_cli
from navyk.entry.format import skills_text
from tests.fakes.scenes import add_skill
from tests.fakes.world import PROJECT, World, make_world

GOOD = "# Deploy\n1. Run `uv run poe build`.\n2. Copy dist/app.tar to the server.\n"


def _run(w: World, *, as_json: bool = False, score: bool = True) -> str:
    out = io.StringIO()
    args = argparse.Namespace(json=as_json, score=score)
    done = skills_cli.run(w.deps, args, out)
    assert done.__class__.__name__ == "Ok"
    return out.getvalue()


def test_the_score_lists_parts_with_reasons_and_unknown_effect_for_agent_made_skills() -> None:
    w = make_world()
    add_skill(w, "deploy", body=GOOD)
    add_skill(w, "mine", origin="")
    text = _run(w)
    assert text.splitlines()[0].startswith("The score is a heuristic proxy and can be wrong")
    assert "deploy  score " in text
    assert "mine  score" not in text  # hand-written skills are not scored
    assert "  form " in text
    assert "no lint findings" in text
    assert "  effect        unknown  no eval result and no votes yet, not counted" in text


def test_the_score_json_has_stable_keys_and_null_for_unknown_parts() -> None:
    w = make_world()
    add_skill(w, "deploy", body=GOOD)
    document = json.loads(_run(w, as_json=True))
    [skill] = document["skills"]
    assert (document["project"], skill["name"]) == (PROJECT, "deploy")
    assert isinstance(skill["score"], int)
    parts = {p["part"]: p for p in skill["parts"]}
    assert list(parts) == [
        "form",
        "generality",
        "concreteness",
        "findability",
        "usage",
        "stability",
        "redundancy",
        "effect",
    ]
    assert parts["effect"]["value"] is None
    assert parts["effect"]["reason"] == "effect_unknown"
    assert parts["form"]["reason"] == "form_clean"
    assert "proxy" in document["notice"]


def test_nothing_to_score_says_so() -> None:
    w = make_world()
    assert "No agent-made skills to score." in _run(w)
    assert json.loads(_run(w, as_json=True))["skills"] == []


def test_the_listing_without_score_still_works_and_shows_probation() -> None:
    w = make_world()
    add_skill(w, "deploy", body=GOOD)
    plain = _run(w, score=False)
    assert "on probation until 2026-01-08 and 3 more use(s)" in plain or "probation" in plain
    assert "score" not in plain
    assert json.loads(_run(w, as_json=True, score=False))["skills"][0]["probation"] == "probation"


def test_weak_skills_come_first_and_the_inventory_carries_the_score() -> None:
    w = make_world()
    add_skill(w, "good", body=GOOD)
    add_skill(w, "weak", body="Today the build does not work, since 2026-12-01.\n")
    add_skill(w, "mine", origin="")
    skills, _ = with_usage(w.deps, PROJECT, list_skills(w.deps, PROJECT))
    scored = score_skills(w.deps, PROJECT, skills)
    assert [s.name for s in scored] == ["weak", "good"]
    assert scored[0].total < scored[1].total
    rows = [r for r in curator.inventory_text(w.deps, PROJECT).splitlines() if r.startswith("- ")]
    assert [r.split(" |")[0] for r in rows] == ["- weak", "- good", "- mine"]
    assert rows[2].endswith("score=-")
    assert f"score={scored[0].total}" in rows[0]


def test_eval_results_and_votes_feed_the_effect_part() -> None:
    w = make_world()
    add_skill(w, "deploy", body="Always squash\n" + GOOD)
    w.ledger.rows.append(
        {"action": "eval", "label": "deploy", "project": PROJECT, "verdict": "keep"}
    )
    skills, _ = with_usage(w.deps, PROJECT, list_skills(w.deps, PROJECT))
    [kept] = score_skills(w.deps, PROJECT, skills)
    assert next(p for p in kept.parts if p.name == "effect").value == 100
    vote = {"skill": "deploy", "rule": "Always squash", "verdict": "harmful", "evidence": "lost it"}
    assert record_votes(w.deps, PROJECT, [vote], SessionFacts(owner_text="lost it"), "s1") == 1
    [mixed] = score_skills(w.deps, PROJECT, skills)
    assert next(p for p in mixed.parts if p.name == "effect").value == 50


def test_other_skills_are_compared_for_redundancy_whoever_wrote_them() -> None:
    w = make_world()
    add_skill(w, "deploy", body=GOOD)
    add_skill(w, "twin", origin="", body=GOOD)
    skills, _ = with_usage(w.deps, PROJECT, list_skills(w.deps, PROJECT))
    [scored] = score_skills(w.deps, PROJECT, skills)
    part = next(p for p in scored.parts if p.name == "redundancy")
    assert (part.value, part.detail) == (0, "twin")


def test_votes_note_distinct_sessions_only_for_harm_with_evidence() -> None:
    w = make_world()
    add_skill(w, "deploy", body="Always squash\nthen push\n")
    facts = SessionFacts(owner_text="it lost history")
    harm = {
        "skill": "deploy",
        "rule": "Always squash",
        "verdict": "harmful",
        "evidence": "it lost history",
    }
    help_ = {**harm, "verdict": "helpful"}
    record_votes(w.deps, PROJECT, [harm, harm, help_], facts, "s1")
    record_votes(w.deps, PROJECT, [{**harm, "evidence": ""}], facts, "s2")
    record_votes(w.deps, PROJECT, [harm], facts)  # no session known
    votes = skill_votes(w.deps, PROJECT)["deploy"]
    assert (votes.helpful, votes.harmful) == (1, 4)
    assert votes.harm_sessions == frozenset({"s1"})
    assert skill_votes(w.deps, "/other") == {}


def test_counters_off_means_no_votes() -> None:
    w = make_world("[rules]\ncounters = false\n")
    assert skill_votes(w.deps, PROJECT) == {}


def test_the_listing_text_names_a_proven_skill() -> None:
    w = make_world()
    add_skill(w, "deploy", body=GOOD)
    w.ledger.rows.append(
        {
            "at": "2026-12-01T00:00:00+00:00",
            "action": "proven",
            "label": "deploy",
            "project": PROJECT,
        }
    )
    assert skills_text(w.deps.catalog, survey(w.deps, PROJECT)).splitlines()[0].endswith("  proven")


def _event(row: dict[str, object]) -> Event:
    event = from_ledger({"at": "2026-12-08T10:00:00+00:00", "label": "deploy", **row})
    assert event is not None
    return event


def test_the_timeline_shows_probation_archives_flags_and_proven_marks() -> None:
    archived = _event(
        {"action": "archive", "source": "probation", "reasons": ["scan-hidden", "votes"]}
    )
    assert archived.key == "timeline.probation_archived"
    assert archived.params == {"label": "deploy", "reasons": "scan-hidden, votes"}
    assert _event({"action": "probation_flag", "source": "probation"}).params["reasons"] == "-"
    assert _event({"action": "proven", "source": "probation"}).key == "timeline.probation_proven"
    assert _event({"action": "archive", "source": "curator"}).key == "timeline.change_archive"
