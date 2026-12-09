# SPDX-License-Identifier: MIT
"""`navyk apply` as real processes on a temporary installation, with no model."""

import json
import subprocess
import sys
from pathlib import Path

from tests.fakes.real import Install, install
from tests.fakes.world import PLUGIN

# The review is off, so a finished session is queued and nobody spawns a pass.
CONFIG = "enabled = false\n[approval]\nrequire_owner = false\n"


def _run(
    inst: Install, script: str, *args: str, stdin: str = ""
) -> subprocess.CompletedProcess[str]:
    command = [sys.executable, "-I", str(PLUGIN / "bin" / script), *args]
    return subprocess.run(  # noqa: S603 - our own interpreter and our own entry script
        command, input=stdin, capture_output=True, text=True, env=inst.env(), check=False
    )


def _ready(tmp_path: Path) -> Install:
    inst = install(tmp_path, config=CONFIG)
    assert _run(inst, "session_end.py", stdin=inst.payload()).returncode == 0
    digest = _run(inst, "navyk_cli.py", "digest", "s1")
    folder = Path(digest.stdout.split("drafts folder: ")[1].split()[0])
    folder.mkdir(parents=True, exist_ok=True)
    draft = (inst.claude.parent / "draft.json").read_text(encoding="utf-8")
    (folder / "01.json").write_text(draft, encoding="utf-8")
    return inst


def _ledger(inst: Install) -> list[dict[str, object]]:
    path = inst.home / "ledger.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    return [json.loads(line) for line in lines]


def test_an_apply_while_the_lock_is_held_writes_nothing_and_fails(tmp_path: Path) -> None:
    inst = _ready(tmp_path)
    lock = inst.home / "review.lock"
    lock.write_text("another run\n", encoding="utf-8")
    busy = _run(inst, "navyk_cli.py", "apply", "s1")
    assert busy.returncode == 1
    assert "E_APPLY_BUSY" in busy.stdout
    assert _ledger(inst) == []
    assert "with uv" not in inst.skill().read_text(encoding="utf-8")
    lock.unlink()
    done = _run(inst, "navyk_cli.py", "apply", "s1")
    assert done.returncode == 0
    assert "applied" in done.stdout
    assert len(_ledger(inst)) == 1


def test_two_simultaneous_applies_of_one_session_write_one_change(tmp_path: Path) -> None:
    inst = _ready(tmp_path)
    command = [sys.executable, "-I", str(PLUGIN / "bin" / "navyk_cli.py"), "apply", "s1"]
    runs = [
        subprocess.Popen(  # noqa: S603 - our own interpreter and our own entry script
            command, env=inst.env(), stdout=subprocess.PIPE, text=True
        )
        for _ in range(2)
    ]
    [run.communicate() for run in runs]
    assert len([e for e in _ledger(inst) if e["action"] == "patch"]) == 1


def test_apply_exits_1_when_every_draft_was_refused(tmp_path: Path) -> None:
    inst = _ready(tmp_path)
    folder = next((inst.home / "drafts").iterdir())
    refused = json.loads((folder / "01.json").read_text(encoding="utf-8"))
    refused["skill"] = "ghost"
    (folder / "01.json").write_text(json.dumps(refused), encoding="utf-8")
    done = _run(inst, "navyk_cli.py", "apply", "s1")
    assert done.returncode == 1
    assert "refused" in done.stdout
    assert "E_APPLY_REFUSED" in done.stdout


def test_apply_exits_0_when_there_is_nothing_to_do(tmp_path: Path) -> None:
    inst = _ready(tmp_path)
    folder = next((inst.home / "drafts").iterdir())
    (folder / "01.json").unlink()
    done = _run(inst, "navyk_cli.py", "apply", "s1")
    assert done.returncode == 0
