# SPDX-License-Identifier: MIT
"""A real, temporary installation for entry tests: real adapters, a fake claude, no model."""

import json
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

from tests.fakes.scenes import long_session, skill_text
from tests.fakes.world import PLUGIN

QUOTE = "always use uv for python in this project"
# The fake reviewer: it finds the drafts folder in its prompt and writes the drafts a test asks for
# through the draft.json next to it. `plugin eval` calls get a canned report. No model starts.
FAKE_CLAUDE = """#!{python}
import json, os, sys
args = sys.argv[1:]
if args[:2] == ["plugin", "eval"]:
    report = {{"aggregates": {{"overallScore": 1, "meanDelta": 0.5}}}}
    json.dump(report, open(args[args.index("--json") + 1], "w"))
    sys.exit(0)
prompt = args[args.index("-p") + 1]
folder = prompt.split("write draft files into ")[1].split(". ")[0]
os.makedirs(folder, exist_ok=True)
with open(os.path.join(os.path.dirname(__file__), "draft.json")) as source:
    open(os.path.join(folder, "01.json"), "w").write(source.read())
print("fake review done")
"""


@dataclass
class Install:
    home: Path
    project: Path
    claude: Path
    transcript: Path
    plugin_root: str = str(PLUGIN)

    def env(self) -> dict[str, str]:
        return {
            "NAVYK_HOME": str(self.home),
            "PATH": "/usr/bin:/bin",
            "HOME": str(self.home.parent),
        }

    def draft(self, document: object) -> None:
        (self.claude.parent / "draft.json").write_text(json.dumps(document), encoding="utf-8")

    def payload(self, session: str = "s1") -> str:
        return json.dumps(
            {
                "session_id": session,
                "transcript_path": str(self.transcript),
                "cwd": str(self.project),
            }
        )

    def skill(self, name: str = "deploy") -> Path:
        return self.project / ".claude" / "skills" / name / "SKILL.md"


def install(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch | None = None, config: str = ""
) -> Install:
    home, project = tmp_path / "state" / "navyk", tmp_path / "project"
    claude = tmp_path / "bin" / "fake-claude"
    claude.parent.mkdir(parents=True)
    claude.write_text(FAKE_CLAUDE.format(python=sys.executable), encoding="utf-8")
    claude.chmod(0o755)
    home.mkdir(parents=True)
    settings = (
        f'[review]\nclaude_command = "{claude}"\ndetach = false\nmin_tool_calls = 3\n{config}'
    )
    (home / "config.toml").write_text(settings, encoding="utf-8")
    skill = project / ".claude" / "skills" / "deploy" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text(skill_text("deploy"), encoding="utf-8")
    transcript = tmp_path / "state" / "navyk" / "projects" / "-p" / "s1.jsonl"
    transcript.parent.mkdir(parents=True)
    transcript.write_text(long_session(calls=4).text(), encoding="utf-8")
    result = Install(home, project, claude, transcript)
    result.draft(
        {
            "kind": "patch",
            "skill": "deploy",
            "old": "1. Run the build.",
            "new": "1. Run the build with uv.",
            "reason": "always use uv for python builds",
            "evidence": [{"kind": "quote", "text": QUOTE}],
        }
    )
    if monkeypatch is not None:
        for key, value in result.env().items():
            monkeypatch.setenv(key, value)
        monkeypatch.delenv("NAVYK_CHILD", raising=False)
        monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
        monkeypatch.delenv("NAVYK_PROJECTS_DIR", raising=False)
    return result
