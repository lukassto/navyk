# SPDX-License-Identifier: MIT
"""A hook round trip through the real entry scripts under `python3 -I`, with a fake claude.

No model is called: the fake claude only writes the draft a test gives it.
"""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from tests.fakes.real import Install, install

BIN = Path(__file__).resolve().parents[2] / "plugin" / "bin"


def _run(
    inst: Install, script: str, *args: str, stdin: str = ""
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed interpreter and repository scripts
        [sys.executable, "-I", str(BIN / script), *args],
        input=stdin,
        capture_output=True,
        text=True,
        env=inst.env(),
        cwd=str(inst.project),
        timeout=60,
        check=False,
    )


def _owner_code(answer: dict[str, Any]) -> str:
    return str(answer["systemMessage"]).split("owner code ")[1].split()[0]


def test_hook_round_trip(tmp_path: Path) -> None:
    inst = install(tmp_path)
    ended = _run(inst, "session_end.py", stdin=inst.payload())
    assert (ended.returncode, ended.stdout) == (0, "")
    assert "with uv" in inst.skill().read_text(encoding="utf-8")
    started = _run(
        inst, "session_start.py", stdin=json.dumps({"source": "startup", "cwd": str(inst.project)})
    )
    answer = json.loads(started.stdout)
    assert "navyk updated deploy" in answer["systemMessage"]
    assert "navyk learns skills" in answer["hookSpecificOutput"]["additionalContext"]
    doctor = _run(inst, "navyk_cli.py", "doctor")
    assert doctor.returncode == 0
    assert "ledger: 1 entries" in doctor.stdout
    assert _run(inst, "navyk_cli.py", "rollback", "1").returncode == 1
    back = _run(inst, "navyk_cli.py", "rollback", "1", "--code", _owner_code(answer))
    assert back.returncode == 0, back.stderr
    assert "with uv" not in inst.skill().read_text(encoding="utf-8")


def test_a_tainted_session_waits_for_approval_with_approval_tainted(tmp_path: Path) -> None:
    inst = install(tmp_path, config="[policy]\napproval = 'tainted'\n")
    inst.transcript.write_text(
        inst.transcript.read_text(encoding="utf-8")
        + json.dumps(
            {
                "type": "assistant",
                "message": {
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "w",
                            "name": "WebFetch",
                            "input": {"url": "https://x.example"},
                        }
                    ]
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )
    inst.draft(
        {
            "kind": "patch",
            "skill": "deploy",
            "old": "1. Run the build.",
            "new": "1. Run the build with uv.",
            "evidence": [{"kind": "tool_call", "text": "uv run pytest -q"}],
        }
    )
    _run(inst, "session_end.py", stdin=inst.payload())
    assert "with uv" not in inst.skill().read_text(encoding="utf-8")
    staged = _run(inst, "navyk_cli.py", "staged")
    assert "tainted" in staged.stdout
    item = staged.stdout.split()[0]
    shown = _run(inst, "navyk_cli.py", "approve", item, "--show")
    assert "provenance: tainted" in shown.stdout
    assert _run(inst, "navyk_cli.py", "approve", item).returncode == 1  # no owner code
    started = _run(
        inst, "session_start.py", stdin=json.dumps({"source": "resume", "cwd": str(inst.project)})
    )
    code = _owner_code(json.loads(started.stdout))
    assert _run(inst, "navyk_cli.py", "approve", item, "--code", code).returncode == 0
    text = inst.skill().read_text(encoding="utf-8")
    assert "with uv" in text
    assert "provenance: tainted" in text


def test_hooks_survive_garbage_and_a_missing_home(tmp_path: Path) -> None:
    inst = install(tmp_path)
    for script in ("session_start.py", "session_end.py", "checkpoint.py"):
        done = _run(inst, script, stdin="garbage")
        assert done.returncode == 0
    assert _run(inst, "review.py").returncode == 2
