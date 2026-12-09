# SPDX-License-Identifier: MIT
"""Turns the reviewer's JSON into proposals. The JSON is untrusted: every field is checked."""

from collections.abc import Mapping
from typing import Any

from navyk.core.codes import ErrorCode
from navyk.core.models import KINDS, EvalCase, Evidence, Proposal
from navyk.core.result import Ok, Result, err

_EVIDENCE_KINDS = ("quote", "tool_call")
_TEXT_FIELDS = (
    "skill",
    "file",
    "text",
    "old",
    "new",
    "reason",
    "memory_type",
    "description",
    "quote",
)


def _evidence(raw: object) -> Result[tuple[Evidence, ...]]:
    if not isinstance(raw, list):
        return err(ErrorCode.PROPOSAL_INVALID, detail="evidence must be a list")
    items: list[Evidence] = []
    for item in raw:
        if not isinstance(item, Mapping) or item.get("kind") not in _EVIDENCE_KINDS:
            return err(
                ErrorCode.PROPOSAL_INVALID, detail="evidence item needs kind quote or tool_call"
            )
        items.append(Evidence(str(item["kind"]), str(item.get("text") or "")))
    return Ok(tuple(items))


def _cases(raw: object, limit: int) -> tuple[EvalCase, ...]:
    if not isinstance(raw, list):
        return ()
    cases = [
        EvalCase(str(c.get("name") or f"case-{i}"), str(c["prompt"]), str(c["criteria"]))
        for i, c in enumerate(raw)
        if isinstance(c, Mapping) and c.get("prompt") and c.get("criteria")
    ]
    return tuple(cases[:limit])


def _text_fields(raw: Mapping[str, Any], max_chars: int) -> Result[dict[str, Any]]:
    fields: dict[str, Any] = {}
    for key in _TEXT_FIELDS:
        value = raw.get(key, "")
        if not isinstance(value, str):
            return err(ErrorCode.PROPOSAL_INVALID, detail=f"{key} must be text")
        if len(value) > max_chars:
            return err(ErrorCode.PROPOSAL_INVALID, detail=f"{key} is longer than {max_chars} chars")
        fields[key] = value
    fields["file"] = fields["file"] or "SKILL.md"
    return Ok(fields)


def parse_proposal(raw: object, max_chars: int, max_cases: int) -> Result[Proposal]:
    if not isinstance(raw, Mapping):
        return err(ErrorCode.PROPOSAL_INVALID, detail="not a JSON object")
    kind = raw.get("kind")
    if kind not in KINDS:
        return err(ErrorCode.PROPOSAL_INVALID, detail=f"kind must be one of {', '.join(KINDS)}")
    fields = _text_fields(raw, max_chars)
    evidence = _evidence(raw.get("evidence", []))
    sources = raw.get("from_skills", [])
    if not isinstance(fields, Ok):
        return fields
    if not isinstance(evidence, Ok):
        return evidence
    if not isinstance(sources, list) or not all(isinstance(s, str) for s in sources):
        return err(ErrorCode.PROPOSAL_INVALID, detail="from_skills must be a list of names")
    return Ok(
        Proposal(
            kind=str(kind),
            from_skills=tuple(sources),
            evidence=evidence.value,
            eval_cases=_cases(raw.get("eval_cases"), max_cases),
            **fields.value,
        )
    )


def to_json(p: Proposal) -> dict[str, Any]:
    """The proposal as the JSON a reviewer would have written, for the staging area."""
    return {
        "kind": p.kind,
        "skill": p.skill,
        "file": p.file,
        "text": p.text,
        "old": p.old,
        "new": p.new,
        "reason": p.reason,
        "memory_type": p.memory_type,
        "description": p.description,
        "quote": p.quote,
        "from_skills": list(p.from_skills),
        "evidence": [{"kind": e.kind, "text": e.text} for e in p.evidence],
        "eval_cases": [
            {"name": c.name, "prompt": c.prompt, "criteria": c.criteria} for c in p.eval_cases
        ],
    }
