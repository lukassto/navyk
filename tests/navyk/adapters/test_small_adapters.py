# SPDX-License-Identifier: MIT
import json
import sys
import time
from datetime import UTC
from pathlib import Path

import pytest

from navyk.adapters.claude_evaluator import ClaudeEvaluator
from navyk.adapters.claude_reviewer import ClaudeReviewer
from navyk.adapters.clock import SystemClock
from navyk.adapters.env import ProcessEnvironment
from navyk.adapters.fs import LocalFileSystem
from navyk.adapters.jsonl import append_row, read_rows, write_rows
from navyk.adapters.ledger import JsonlLedger
from navyk.adapters.process import LocalProcessRunner
from navyk.adapters.queue import JsonlQueue
from navyk.adapters.snapshots import TarSnapshotStore
from navyk.core.models import QueueRow
from navyk.ports.errors import PortError
from navyk.ports.evaluator import EvalRequest
from navyk.ports.reviewer import ReviewRequest
from tests.fakes.runners import FakeProcessRunner

FS = LocalFileSystem()
RUNNER = LocalProcessRunner()
ENV = {"PATH": "/usr/bin:/bin"}


def test_clock_and_environment() -> None:
    assert SystemClock().now().tzinfo is UTC
    env = ProcessEnvironment()
    assert env.get("NAVYK_SURELY_UNSET") is None
    assert "PATH" in env.all()
    assert env.home()
    assert Path(env.cwd()).is_dir()
    assert env.python_version() == sys.version_info[:2]


def test_jsonl_is_tolerant_and_the_ledger_numbers_entries(tmp_path: Path) -> None:
    path = str(tmp_path / "l.jsonl")
    assert read_rows(FS, path) == []
    FS.write_text(path, 'not json\n{"id": 4}\n[1]\n', 0o644)
    assert read_rows(FS, path) == [{"id": 4}]
    ledger = JsonlLedger(FS, path)
    assert ledger.next_id() == 5
    assert ledger.append({"action": "x"}) == 5
    assert [e["id"] for e in ledger.entries()] == [4, 5]
    write_rows(FS, path, [{"a": 1}])
    append_row(FS, path, {"b": 2})
    assert read_rows(FS, path) == [{"a": 1}, {"b": 2}]


def test_queue_round_trip_and_damaged_rows(tmp_path: Path) -> None:
    queue = JsonlQueue(FS, str(tmp_path / "q.jsonl"), str(tmp_path / "r.jsonl"))
    row = QueueRow("s", "/p", "/t", 3, "now")
    queue.save([row])
    FS.append_text(str(tmp_path / "q.jsonl"), '{"session_id": "x"}\n', 0o644)
    assert queue.rows() == [row]
    queue.save_reviewed([{"session_id": "s"}])
    assert queue.reviewed() == [{"session_id": "s"}]


def test_snapshots_restore_prune_and_refuse_escapes(tmp_path: Path) -> None:
    root = tmp_path / "project"
    FS.write_text(str(root / "skills" / "a" / "SKILL.md"), "before", 0o644)
    store = TarSnapshotStore(str(tmp_path / "snaps"))
    snap = store.create("000001", str(root), ["skills/a", "skills/missing"])
    FS.write_text(str(root / "skills" / "a" / "SKILL.md"), "after", 0o644)
    assert store.exists(snap)
    store.restore(snap, str(root))
    assert FS.read_text(str(root / "skills" / "a" / "SKILL.md")) == "before"
    store.create("000002", str(root), ["skills/a"])
    store.create("000003", str(root), ["skills/a"])
    store.prune(2)
    assert not store.exists(snap)
    store.prune(5)
    with pytest.raises(PortError):
        store.restore(str(tmp_path / "none.tar.gz"), str(root))
    (tmp_path / "file").write_text("x")
    with pytest.raises(PortError):
        TarSnapshotStore(str(tmp_path / "file" / "sub")).create("1", str(root), ["skills"])


def test_the_process_runner() -> None:
    ok = RUNNER.run([sys.executable, "-c", "print('hi')"], "/", ENV, 10)
    assert (ok.returncode, ok.stdout.strip()) == (0, "hi")
    assert RUNNER.run(["/nonexistent/program"], "/", ENV, 10).returncode == 127
    assert (
        RUNNER.run([sys.executable, "-c", "import time; time.sleep(5)"], "/", ENV, 1).returncode
        == 124
    )
    assert RUNNER.run([sys.executable], "/nonexistent-dir", ENV, 1).returncode == 127
    assert RUNNER.python() == sys.executable
    assert RUNNER.find_executable(sys.executable) == sys.executable
    assert RUNNER.find_executable("/nonexistent/program") is None
    assert RUNNER.find_executable("definitely-not-a-program") is None
    assert RUNNER.find_executable("sh")


def test_start_runs_to_the_end_when_not_detached(tmp_path: Path) -> None:
    _start_and_read_log(tmp_path, detach=False)


def test_start_detached_logs_and_survives(tmp_path: Path) -> None:
    _start_and_read_log(tmp_path, detach=True)


def _start_and_read_log(tmp_path: Path, *, detach: bool) -> None:
    log = tmp_path / "logs" / "x.log"
    RUNNER.start_detached(
        [sys.executable, "-c", "print('from child')"], str(tmp_path), ENV, str(log), detach=detach
    )
    if detach:
        for _ in range(100):
            if log.is_file() and "from child" in log.read_text():
                break
            time.sleep(0.05)
    assert "from child" in log.read_text()


def _fake_claude(tmp_path: Path) -> str:
    script = tmp_path / "fake-claude"
    script.write_text(f"#!{sys.executable}\nimport sys\nprint(' '.join(sys.argv[1:4]))\n")
    script.chmod(0o755)
    return str(script)


def test_the_reviewer_builds_the_headless_command(tmp_path: Path) -> None:
    fake = _fake_claude(tmp_path)
    reviewer = ClaudeReviewer(RUNNER, [str(tmp_path / "none")])
    assert reviewer.available(fake)
    assert not reviewer.available("/nonexistent/claude")
    request = ReviewRequest(
        fake, "the prompt", "sonnet", 5, ["Read", "Grep"], str(tmp_path), ENV, 10
    )
    done = reviewer.run(request)
    assert (done.returncode, done.stdout.strip()) == (0, "-p the prompt --model")
    assert ClaudeReviewer(RUNNER, [fake]).available("not-on-path")
    missing = ClaudeReviewer(RUNNER, []).run(
        ReviewRequest("/nonexistent/claude", "p", "m", 1, [], "/", ENV, 1)
    )
    assert missing.returncode == 127


def test_the_evaluator_wraps_the_skill_in_a_throwaway_plugin(tmp_path: Path) -> None:
    skill = tmp_path / "skills" / "fresh"
    FS.write_text(str(skill / "SKILL.md"), "s", 0o644)
    FS.write_text(str(skill / "evals" / "c" / "prompt.md"), "p", 0o644)
    script = tmp_path / "eval-claude"
    script.write_text(
        f"#!{sys.executable}\nimport json, sys\nout = sys.argv[sys.argv.index('--json') + 1]\n"
        "json.dump({'aggregates': {'overallScore': 1, 'meanDelta': 0.5}}, open(out, 'w'))\n"
    )
    script.chmod(0o755)
    request = EvalRequest(str(script), str(skill), "sonnet", 1, 1.0, 30, ENV)
    result = ClaudeEvaluator(FS, RUNNER, []).evaluate(request)
    assert (result.verdict, result.delta) == ("keep", 0.5)


def test_the_evaluator_keeps_file_tools_from_every_case(tmp_path: Path) -> None:
    skill = tmp_path / "skills" / "fresh"
    FS.write_text(str(skill / "SKILL.md"), "s", 0o644)
    FS.write_text(str(skill / "evals" / "c" / "prompt.md"), "p", 0o644)
    seen = tmp_path / "argv.json"
    script = tmp_path / "argv-claude"
    script.write_text(
        f"#!{sys.executable}\nimport json, sys\njson.dump(sys.argv, open({str(seen)!r}, 'w'))\n"
        "json.dump({}, open(sys.argv[sys.argv.index('--json') + 1], 'w'))\n"
    )
    script.chmod(0o755)
    ClaudeEvaluator(FS, RUNNER, []).evaluate(
        EvalRequest(str(script), str(skill), "sonnet", 1, 1.0, 30, ENV)
    )
    argv = json.loads(seen.read_text())
    denied = argv[argv.index("--disallow-tools") + 1 :]
    assert {"Read", "Glob", "Grep", "Bash", "Write", "Edit"} <= set(denied)


def test_the_evaluator_reports_unknown_when_it_cannot_measure(tmp_path: Path) -> None:
    skill = tmp_path / "skills" / "fresh"
    FS.write_text(str(skill / "SKILL.md"), "s", 0o644)
    evaluator = ClaudeEvaluator(FS, RUNNER, [])
    no_cases = evaluator.evaluate(EvalRequest(sys.executable, str(skill), "m", 1, 1.0, 30, ENV))
    assert no_cases.verdict == "unknown"
    FS.write_text(str(skill / "evals" / "c" / "prompt.md"), "p", 0o644)
    silent = evaluator.evaluate(EvalRequest(sys.executable, str(skill), "m", 1, 1.0, 30, ENV))
    assert silent.verdict == "unknown"
    broken = tmp_path / "broken-claude"
    broken.write_text(
        f"#!{sys.executable}\nimport sys\n"
        "open(sys.argv[sys.argv.index('--json') + 1], 'w').write('{')\n"
    )
    broken.chmod(0o755)
    assert (
        evaluator.evaluate(EvalRequest(str(broken), str(skill), "m", 1, 1.0, 30, ENV)).verdict
        == "unknown"
    )
    nothing = ClaudeEvaluator(FS, RUNNER, []).evaluate(
        EvalRequest("/nonexistent/claude", str(skill), "m", 1, 1.0, 30, ENV)
    )
    assert nothing.verdict == "unknown"


def test_the_reviewer_never_gets_code_or_web_tools() -> None:
    runner = FakeProcessRunner()
    request = ReviewRequest("claude", "p", "sonnet", 5, ["Read", "Grep"], "/", ENV, 10)
    ClaudeReviewer(runner, []).run(request)
    [argv] = runner.calls
    assert argv[argv.index("--disallowedTools") + 1] == "Bash,WebFetch,WebSearch"
    assert argv[argv.index("--allowedTools") + 1] == "Read,Grep"
