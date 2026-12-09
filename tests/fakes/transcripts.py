# SPDX-License-Identifier: MIT
"""Fabricated Claude Code transcripts, as JSON Lines."""

import json
from typing import Any


class Transcript:
    """Builds a session turn by turn."""

    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self._ids = 0

    def user(self, text: str, ts: str = "2026-12-01T10:00:00Z") -> "Transcript":
        message = {"role": "user", "content": [{"type": "text", "text": text}]}
        self.rows.append({"type": "user", "timestamp": ts, "message": message})
        return self

    def meta_user(self, text: str) -> "Transcript":
        """An injected user turn (skill body, command expansion): Claude Code marks it isMeta."""
        self.user(text)
        self.rows[-1]["isMeta"] = True
        return self

    def agent_call(self, agent: str, kind: str = "general-purpose") -> "Transcript":
        """A call of the Agent tool whose result names the subagent that ran."""
        self.tool("Agent", {"subagent_type": kind, "prompt": "do it"})
        self.rows[-1]["toolUseResult"] = {"agentId": agent, "status": "completed"}
        return self

    def sidechain(self) -> "Transcript":
        """Marks every row as subagent work, as in a subagents/agent-<id>.jsonl file."""
        for row in self.rows:
            row["isSidechain"] = True
        return self

    def assistant(self, text: str) -> "Transcript":
        message = {"role": "assistant", "content": [{"type": "text", "text": text}]}
        self.rows.append({"type": "assistant", "message": message})
        return self

    def tool(self, name: str, given: dict[str, Any], *, error: bool = False) -> "Transcript":
        """A tool call and its result."""
        self._ids += 1
        call = f"t{self._ids}"
        block = {"type": "tool_use", "id": call, "name": name, "input": given}
        self.rows.append(
            {"type": "assistant", "message": {"role": "assistant", "content": [block]}}
        )
        result = {
            "type": "tool_result",
            "tool_use_id": call,
            "is_error": error,
            "content": "output",
        }
        self.rows.append({"type": "user", "message": {"role": "user", "content": [result]}})
        return self

    def bash(self, command: str, *, error: bool = False) -> "Transcript":
        return self.tool("Bash", {"command": command}, error=error)

    def title(self, text: str) -> "Transcript":
        self.rows.append({"type": "ai-title", "aiTitle": text})
        return self

    def lines(self) -> list[str]:
        return [json.dumps(row) for row in self.rows]

    def text(self) -> str:
        return "\n".join(self.lines()) + "\n"

    def many_calls(self, count: int) -> "Transcript":
        for index in range(count):
            self.bash(f"echo step {index}")
        return self
