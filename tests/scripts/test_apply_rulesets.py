# SPDX-License-Identifier: MIT
import json
import subprocess
from pathlib import Path

import pytest

from scripts import apply_rulesets

RULESETS = Path(__file__).resolve().parents[2] / ".github" / "rulesets"


def test_plan_creates_unknown_and_updates_known_rulesets() -> None:
    rulesets = [("a.json", {"name": "main"}), ("b.json", {"name": "next"})]
    calls = apply_rulesets.plan_calls("o/r", rulesets, {"next": 7})
    assert [(c.method, c.path) for c in calls] == [
        ("POST", "repos/o/r/rulesets"),
        ("PUT", "repos/o/r/rulesets/7"),
    ]


def test_rulesets_have_the_required_fields() -> None:
    rulesets = apply_rulesets.load_rulesets(RULESETS)
    assert [name for name, _ in rulesets] == ["main.json", "next.json", "tags.json"]
    for _, body in rulesets:
        assert {"name", "target", "enforcement", "conditions", "rules"} <= body.keys()
    by_name = {body["name"]: body for _, body in rulesets}
    for branch, method in (("main", "rebase"), ("next", "squash")):
        rules = {rule["type"]: rule for rule in by_name[branch]["rules"]}
        assert rules["pull_request"]["parameters"]["allowed_merge_methods"] == [method]
        checks = rules["required_status_checks"]["parameters"]["required_status_checks"]
        assert [check["context"] for check in checks] == ["gate", "attribution"]


def test_dry_run_prints_and_changes_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    assert apply_rulesets.main(["--repo", "o/r"]) == 0
    out = capsys.readouterr().out
    assert out.count("DRY RUN POST") == 3
    assert "Nothing changed" in out


def test_rejects_a_bad_repo_name() -> None:
    assert apply_rulesets.main(["--repo", "nope"]) == 2


def test_apply_lists_then_sends(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[list[str]] = []

    def fake_gh(args: list[str], payload: str | None = None) -> str:
        sent.append(list(args))
        if payload is None:
            return json.dumps([{"name": "main", "id": 3}])
        return ""

    monkeypatch.setattr(apply_rulesets, "gh", fake_gh)
    assert apply_rulesets.main(["--repo", "o/r", "--apply"]) == 0
    methods = [args[args.index("--method") + 1] for args in sent if "--method" in args]
    assert methods == ["PUT", "POST", "POST"]


def test_gh_runs_the_cli_and_returns_stdout(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen["command"] = command
        seen["input"] = kwargs["input"]
        return subprocess.CompletedProcess(command, 0, stdout="out", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert apply_rulesets.gh(["api", "x"], "payload") == "out"
    assert seen == {"command": ["gh", "api", "x"], "input": "payload"}
