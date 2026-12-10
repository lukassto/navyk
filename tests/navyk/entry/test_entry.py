# SPDX-License-Identifier: MIT
"""The entry layer against a real temporary installation and a fake claude."""

import io
import json
from pathlib import Path

import pytest

from navyk.app import queueing
from navyk.app.pipeline import Outcome
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Failure, Ok
from navyk.entry import background, cli, compose, hooks
from navyk.entry.format import outcome_line
from tests.fakes.real import Install, install
from tests.fakes.world import PLUGIN, catalog

ROOT = str(PLUGIN)


@pytest.fixture
def inst(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Install:
    return install(tmp_path, monkeypatch)


def _stdin(monkeypatch: pytest.MonkeyPatch, text: str) -> io.StringIO:
    out = io.StringIO()
    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    monkeypatch.setattr("sys.stdout", out)
    return out


def _cli(*argv: str, code: str | None = None) -> tuple[int, str]:
    out = io.StringIO()
    extra = ["--code", code] if code else []
    return cli.main(ROOT, [*argv, *extra], out), out.getvalue()


def _owner_code(monkeypatch: pytest.MonkeyPatch, inst: Install) -> str:
    """What the person sees at a session start. The hook output has it in systemMessage only."""
    out = _stdin(monkeypatch, json.dumps({"source": "resume", "cwd": str(inst.project)}))
    assert hooks.session_start(ROOT) == 0
    answer = json.loads(out.getvalue())
    assert "owner code" not in json.dumps(answer["hookSpecificOutput"])
    return str(answer["systemMessage"]).split("owner code ")[1].split()[0]


def test_compose_builds_real_dependencies_from_the_plugin_files(inst: Install) -> None:
    built = compose.build_deps(ROOT)
    assert isinstance(built, Ok)
    assert built.value.paths.home == str(inst.home)
    assert built.value.version
    assert compose.catalog_for(ROOT).msg("doctor.on") == "on"


def test_compose_reports_a_broken_config(inst: Install) -> None:
    (inst.home / "config.toml").write_text("[review]\nbogus = 1\n", encoding="utf-8")
    built = compose.build_deps(ROOT)
    assert isinstance(built, Err)
    assert built.failure.code is ErrorCode.CONFIG_INVALID


def test_a_missing_catalog_is_a_bug() -> None:
    with pytest.raises(TypeError):
        compose.catalog_for("/nonexistent")


def test_session_end_queues_reviews_and_session_start_reports(
    inst: Install, monkeypatch: pytest.MonkeyPatch
) -> None:
    _stdin(monkeypatch, inst.payload())
    assert hooks.session_end(ROOT) == 0
    assert "with uv" in inst.skill().read_text(encoding="utf-8")
    ledger = [
        json.loads(line)
        for line in (inst.home / "ledger.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert [e["action"] for e in ledger] == ["patch"]
    out = _stdin(monkeypatch, json.dumps({"source": "startup", "cwd": str(inst.project)}))
    assert hooks.session_start(ROOT) == 0
    answer = json.loads(out.getvalue())
    assert "navyk updated deploy" in answer["systemMessage"]
    assert "navyk learns skills" in answer["hookSpecificOutput"]["additionalContext"]


def test_mid_session_hook_waits_for_enough_new_tool_calls_and_never_fails(
    inst: Install, monkeypatch: pytest.MonkeyPatch
) -> None:
    _stdin(monkeypatch, inst.payload())
    assert hooks.mid_session(ROOT) == 0
    assert not (inst.home / "queue.jsonl").exists()


def test_the_prompt_hook_names_a_skill_made_after_the_start_once(
    inst: Install, monkeypatch: pytest.MonkeyPatch
) -> None:
    start = json.dumps({"source": "startup", "cwd": str(inst.project)})
    _stdin(monkeypatch, start)
    assert hooks.session_start(ROOT) == 0
    row = {"action": "create", "label": "uv-habits", "project": str(inst.project)}
    with (inst.home / "ledger.jsonl").open("a", encoding="utf-8") as ledger:
        ledger.write(json.dumps({"id": 99, "source": "review", **row}) + "\n")
    out = _stdin(monkeypatch, start)
    assert hooks.prompt_submit(ROOT) == 0
    context = json.loads(out.getvalue())["hookSpecificOutput"]
    assert context["hookEventName"] == "UserPromptSubmit"
    assert "uv-habits" in context["additionalContext"]
    out = _stdin(monkeypatch, start)
    assert hooks.prompt_submit(ROOT) == 0
    assert out.getvalue() == ""


def test_cli_problems_and_retry(inst: Install, monkeypatch: pytest.MonkeyPatch) -> None:
    assert "No problems recorded." in _cli("problems")[1]
    code, text = _cli("retry", "ghost", code=_owner_code(monkeypatch, inst))
    assert code == 1
    assert "E_RETRY_NOT_FOUND" in text
    assert "logs:" in _cli("doctor")[1]


def test_cli_requeue(inst: Install, monkeypatch: pytest.MonkeyPatch) -> None:
    owner = _owner_code(monkeypatch, inst)
    code, text = _cli("requeue", "--all-since", "2026-12-01", code=owner)
    assert (code, text.strip()) == (
        0,
        "Queued 0 session(s) reviewed without proposals since 2026-12-01 for a new review.",
    )
    code, text = _cli("requeue", "--all-since", "soon", code=owner)
    assert code == 1
    assert "E_REQUEUE_DATE" in text


def test_a_hook_never_breaks_the_session(inst: Install, monkeypatch: pytest.MonkeyPatch) -> None:
    for text in ("not json", "[1, 2]", ""):
        out = _stdin(monkeypatch, text)
        assert hooks.session_end(ROOT) == 0
        assert out.getvalue() == ""
    (inst.home / "config.toml").write_text("[", encoding="utf-8")
    _stdin(monkeypatch, inst.payload())
    assert hooks.session_end(ROOT) == 0


def test_the_background_pass_reviews_then_chains(inst: Install) -> None:
    deps = compose.build_deps(ROOT)
    assert isinstance(deps, Ok)

    queued = queueing.enqueue(deps.value, json.loads(inst.payload()))
    assert isinstance(queued, Ok)
    out = io.StringIO()
    assert background.review_session(deps.value, "s1", out) == 0
    assert "applied deploy" in out.getvalue()
    again = io.StringIO()
    assert background.review_session(deps.value, "s1", again) == 1
    assert "E_QUEUE_EMPTY" in again.getvalue()


def test_background_main_validates_its_arguments(inst: Install) -> None:
    assert background.main(ROOT, []) == 2
    assert background.main(ROOT, ["bogus", "x"]) == 2
    assert background.main(ROOT, ["run", "ghost"]) == 1
    assert background.main(ROOT, ["curate", str(inst.project)]) == 0
    (inst.home / "config.toml").write_text("[", encoding="utf-8")
    assert background.main(ROOT, ["run", "s1"]) == 2


def test_cli_setup_doctor_queue_and_staging(inst: Install) -> None:
    (inst.home / "config.toml").unlink()
    code, text = _cli("setup")
    assert code == 0
    assert "Created" in text
    assert "policy.approval" in text
    code, text = _cli("setup")
    assert "exists and was left unchanged" in text
    code, text = _cli("doctor")
    assert code == 0
    assert "background review: on" in text
    assert _cli("queue")[1].strip() == "The queue is empty."
    assert _cli("staged")[1].strip() == "Nothing is waiting for approval."


def test_cli_review_helpers_and_the_full_approval_and_rollback_cycle(
    inst: Install, monkeypatch: pytest.MonkeyPatch
) -> None:
    (inst.home / "config.toml").write_text(
        f'[review]\nclaude_command = "{inst.claude}"\ndetach = false\nmin_tool_calls = 3\n'
        '[policy]\napproval = "on"\n',
        encoding="utf-8",
    )
    _stdin(monkeypatch, inst.payload())
    assert hooks.session_end(ROOT) == 0
    before = inst.skill().read_text(encoding="utf-8")
    assert "with uv" not in before
    code, text = _cli("staged")
    item = text.split()[0]
    assert code == 0
    assert "approval" in text
    assert "+1. Run the build with uv." in _cli("approve", item, "--show")[1]
    owner = _owner_code(monkeypatch, inst)
    code, text = _cli("approve", item, code=owner)
    assert code == 0
    assert "Applied" in text
    assert "with uv" in inst.skill().read_text(encoding="utf-8")
    rows = [
        json.loads(x) for x in (inst.home / "ledger.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    ledger_id = next(r["id"] for r in rows if r["action"] == "patch")
    code, text = _cli("rollback", str(ledger_id), code=owner)
    assert code == 0
    assert "Rolled back" in text
    assert inst.skill().read_text(encoding="utf-8") == before
    code, text = _cli("rollback", str(ledger_id), code=owner)
    assert code == 1
    assert "E_ROLLBACK_DONE" in text
    assert _cli("approve", "nope", code=owner)[0] == 1
    assert _cli("reject", "nope", code=owner)[0] == 1


def test_cli_reject_and_manual_review_commands(
    inst: Install, monkeypatch: pytest.MonkeyPatch
) -> None:
    (inst.home / "config.toml").write_text(
        f'[review]\nclaude_command = "{inst.claude}"\ndetach = false\nenabled = false\n'
        'min_tool_calls = 3\n[policy]\napproval = "on"\n',
        encoding="utf-8",
    )
    deps = compose.build_deps(ROOT)
    assert isinstance(deps, Ok)

    assert isinstance(queueing.enqueue(deps.value, json.loads(inst.payload())), Ok)
    assert "s1" in _cli("queue")[1]
    assert (
        "not queued" in _cli("digest", "ghost")[1]
        or "No queued session" in _cli("digest", "ghost")[1]
    )
    code, text = _cli("digest", "s1")
    digest = text.split("digest: ")[1].split()[0]
    folder = text.split("drafts folder: ")[1].split()[0]
    assert Path(digest).is_file()
    inst.draft(
        {
            "kind": "patch",
            "skill": "deploy",
            "old": "1. Run the build.",
            "new": "1. Run it.",
            "reason": "always use uv for python builds",
            "evidence": [{"kind": "quote", "text": "always use uv for python"}],
        }
    )
    Path(folder).mkdir(parents=True, exist_ok=True)
    (Path(folder) / "01.json").write_text(
        (inst.claude.parent / "draft.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    owner = _owner_code(monkeypatch, inst)
    code, text = _cli("apply", "s1", code=owner)
    assert code == 0
    assert "staged deploy as" in text
    assert "No queued session" in _cli("apply", "ghost", code=owner)[1]
    item = _cli("staged")[1].split()[0]
    assert "Rejected" in _cli("reject", item, code=owner)[1]
    assert "Curation clock reset" in _cli("curated")[1]
    assert "# Skill inventory" in _cli("inventory")[1]
    assert "0 proposal(s) judged" in _cli("apply-curator", code=owner)[1]


def test_cli_with_a_broken_config_explains_itself(inst: Install) -> None:
    (inst.home / "config.toml").write_text("[review]\nbogus = 1\n", encoding="utf-8")
    code, text = _cli("doctor")
    assert code == 1
    assert "config: not valid" in text
    assert "E_CONFIG_INVALID" in text


def test_outcome_lines() -> None:
    c = catalog()
    assert outcome_line(c, Outcome("applied", "deploy", 3)) == "applied deploy (ledger 3)"
    assert "navyk approve ab12cd34" in outcome_line(c, Outcome("staged", "deploy", 4, "ab12cd34"))
    refused = outcome_line(c, Outcome("rejected", "", 5, failure=Failure(ErrorCode.PATCH_NO_MATCH)))
    assert refused.startswith("refused -: E_PATCH_NO_MATCH")


def test_cli_restore_and_skills(inst: Install, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(inst.project)
    code, text = _cli("skills")
    assert code == 0
    assert "deploy  agent-made" in text
    assert json.loads(_cli("skills", "--json")[1])["skills"][0]["name"] == "deploy"
    owner = _owner_code(monkeypatch, inst)
    code, text = _cli("restore", "deploy", code=owner)
    assert code == 1
    assert "E_RESTORE_EXISTS" in text
    archive = inst.project / ".claude/skills-archive"
    for date in ("2026-11-01", "2026-11-02"):
        target = archive / date / "back"
        target.mkdir(parents=True)
        (target / "SKILL.md").write_text(
            inst.skill().read_text(encoding="utf-8").replace("name: deploy", "name: back"),
            encoding="utf-8",
        )
    code, text = _cli("restore", "back", code=owner)
    assert code == 0
    assert "Restored back from the archive of 2026-11-02" in text
    assert "2 archived copies of back exist (2026-11-02, 2026-11-01)" in text
    assert (inst.project / ".claude/skills/back/SKILL.md").is_file()
    assert _cli("restore", "ghost", code=owner)[0] == 1


@pytest.mark.parametrize(
    "argv",
    [
        ("approve", "ab12cd34"),
        ("reject", "ab12cd34"),
        ("rollback", "1"),
        ("restore", "deploy"),
        ("retry", "s1"),
        ("requeue", "--all-since", "2026-12-01"),
        ("apply", "s1"),
        ("apply-curator",),
    ],
)
def test_every_deciding_command_refuses_without_the_owner_code(
    inst: Install, monkeypatch: pytest.MonkeyPatch, argv: tuple[str, ...]
) -> None:
    owner = _owner_code(monkeypatch, inst)
    for wrong in (None, "", "0" * 16, owner[::-1]):
        code, text = _cli(*argv, code=wrong)
        assert code == 1
        assert "E_OWNER_REQUIRED" in text
        assert "--code" in text


def test_reading_commands_stay_open_and_the_proof_can_be_switched_off(
    inst: Install, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _cli("staged")[0] == 0
    assert "E_OWNER_REQUIRED" not in _cli("approve", "ab12cd34", "--show")[1]
    assert "owner code: required" in _cli("doctor")[1]
    (inst.home / "config.toml").write_text(
        (inst.home / "config.toml").read_text(encoding="utf-8")
        + "[approval]\nrequire_owner = false\n",
        encoding="utf-8",
    )
    assert "E_OWNER_REQUIRED" not in _cli("reject", "ab12cd34")[1]
    assert "owner code: off" in _cli("doctor")[1]
    out = _stdin(monkeypatch, json.dumps({"source": "resume", "cwd": str(inst.project)}))
    assert hooks.session_start(ROOT) == 0
    assert "systemMessage" not in json.loads(out.getvalue())


def test_setup_recommends_denying_only_the_owner_code_file(inst: Install) -> None:
    (inst.home / "config.toml").unlink()
    text = _cli("setup")[1]
    assert '"Read(~/navyk/owner-codes.json)", "Edit(~/navyk/owner-codes.json)"' in text
    assert "navyk/**" not in text
