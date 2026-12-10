# SPDX-License-Identifier: MIT
"""Evaluates a skill with `claude plugin eval`, in a throwaway plugin so the skill stands alone."""

import json
from collections.abc import Sequence

from navyk.core import evalverdict
from navyk.core.modes import PRIVATE_FILE
from navyk.core.paths import join
from navyk.ports.errors import PortError
from navyk.ports.evaluator import EvalRequest, EvalResult
from navyk.ports.filesystem import FileSystem
from navyk.ports.process import ProcessRunner

# Read-free on purpose: an answer drawn from the project's files shows what the repo already says,
# not what the skill adds. Cases written before this change may still allow Read, so it is
# denied here as well.
_DISALLOWED = ("Bash", "Write", "Edit", "Read", "Glob", "Grep")


class ClaudeEvaluator:
    def __init__(self, fs: FileSystem, runner: ProcessRunner, fallbacks: Sequence[str]) -> None:
        self._fs = fs
        self._runner = runner
        self._fallbacks = tuple(fallbacks)

    def _executable(self, command: str) -> str | None:
        for candidate in (command, *self._fallbacks):
            found = self._runner.find_executable(candidate)
            if found:
                return found
        return None

    def evaluate(self, request: EvalRequest) -> EvalResult:
        executable = self._executable(request.command)
        if executable is None or not self._fs.is_dir(join(request.skill_dir, "evals")):
            return EvalResult(evalverdict.UNKNOWN, detail="no claude or no eval cases")
        name = request.skill_dir.rstrip("/").rsplit("/", 1)[-1]
        work = self._fs.make_temp_dir("navyk-eval-")
        try:
            plugin, out = join(work, "plugin"), join(work, "result.json")
            self._fs.write_text(
                join(plugin, ".claude-plugin", "plugin.json"),
                json.dumps({"name": f"eval-{name}", "version": "0.0.0"}),
                PRIVATE_FILE,
            )
            self._fs.copy_tree(request.skill_dir, join(plugin, "skills", name), ("evals",))
            self._fs.copy_tree(join(request.skill_dir, "evals"), join(plugin, "evals"), ())
            argv = [
                executable,
                "plugin",
                "eval",
                plugin,
                "--runs",
                str(request.runs),
                "--max-cost-usd",
                str(request.max_cost_usd),
                "--model",
                request.model,
                "--json",
                out,
                "--no-publish",
                "--trust-plugin",
                "--disallow-tools",
                *_DISALLOWED,
            ]
            done = self._runner.run(argv, work, request.env, request.timeout)
            if not self._fs.is_file(out):
                return EvalResult(evalverdict.UNKNOWN, detail=done.stderr[-300:])
            result = evalverdict.parse_report(json.loads(self._fs.read_text(out)))
        except (PortError, json.JSONDecodeError) as error:
            return EvalResult(evalverdict.UNKNOWN, detail=str(error))
        finally:
            self._fs.remove_tree(work)
        return EvalResult(evalverdict.verdict(result), result.get("delta"))
