# SPDX-License-Identifier: MIT
"""The decision on one proposal: refuse, apply or hold it. Pure and model-free."""

import posixpath
import re
from collections.abc import Iterable
from dataclasses import dataclass

from navyk.core import memory, risk
from navyk.core.codes import ErrorCode
from navyk.core.models import Proposal, Provenance, SessionFacts
from navyk.core.patching import apply_patch
from navyk.core.result import Err, Ok, Result, err
from navyk.core.scan import ScanReport, introduced, merge, scan_text
from navyk.core.topic import shared

APPLY = "apply"
STAGE = "stage"
# A tainted session may create and patch skills. It may not add files, archive or write facts
# of any type but `project`.
_TAINT_KINDS = ("create", "patch", "memory")
# The approval modes that hold a proposal from a tainted session for the owner.
_STAGE_TAINTED = ("tainted", "on")
CURATOR = "curator"
# The curator has no session to quote, so what it creates or remembers waits for the owner.
_CURATOR_STAGED = ("create", "memory")


@dataclass(frozen=True)
class JudgeRules:
    web_learning: str
    approval: str
    evals: str
    memory_enabled: bool
    memory_auto_types: tuple[str, ...]
    patterns: tuple[re.Pattern[str], ...]
    secrets: tuple[re.Pattern[str], ...]
    on_injection: str
    general: re.Pattern[str]
    evidence_min_chars: int
    evidence_min_overlap: int = 2
    memory_patterns: tuple[re.Pattern[str], ...] = ()
    memory_max_chars: int = 1200


@dataclass(frozen=True)
class Verdict:
    route: str
    reasons: tuple[str, ...] = ()


def _flat(text: str) -> str:
    return " ".join(text.split())


_OWNER_KINDS = ("create", "patch", "write_file")


def _owner_link(p: Proposal, facts: SessionFacts, rules: JudgeRules) -> Err | None:
    """A skill a clean session writes must rest on the owner's words about that very lesson.

    Presence in the session is not enough: the assistant, a subagent or an echoed page can all
    produce text of 12 characters. Only a main-chain user turn is the owner.
    """
    owner = _flat(facts.owner_text)
    quotes = [_flat(e.text) for e in p.evidence if e.kind == "quote"]
    mine = [q for q in quotes if len(q) >= rules.evidence_min_chars and q in owner]
    if not mine:
        return err(ErrorCode.PROPOSAL_EVIDENCE_NOT_OWNER)
    topic = [p.reason, *p.written_text()]
    if not any(shared(q, topic) >= rules.evidence_min_overlap for q in mine):
        return err(ErrorCode.PROPOSAL_EVIDENCE_UNRELATED)
    return None


def check_evidence(
    p: Proposal, facts: SessionFacts, prov: Provenance, min_chars: int
) -> Err | None:
    if not p.evidence:
        return err(ErrorCode.PROPOSAL_NO_EVIDENCE)
    said = _flat("\n".join([facts.owner_text, facts.assistant_text, *facts.attempted]))
    ran = _flat("\n".join(facts.attempted))
    for item in p.evidence:
        haystack = ran if item.kind == "tool_call" else said
        needle = _flat(item.text)
        if len(needle) < min_chars or needle not in haystack:
            return err(ErrorCode.PROPOSAL_EVIDENCE_MISSING, text=needle[:60])
    if prov.tainted and not any(item.kind == "tool_call" for item in p.evidence):
        return err(ErrorCode.PROPOSAL_NO_EVIDENCE)
    return None


def _memory_basics(p: Proposal, prov: Provenance, rules: JudgeRules) -> Err | None:
    if not rules.memory_enabled:
        return err(ErrorCode.MEMORY_OFF)
    if not memory.NAME.match(p.skill):
        return err(ErrorCode.MEMORY_NAME)
    if not memory.valid_type(p.memory_type):
        return err(ErrorCode.MEMORY_TYPE, type=p.memory_type)
    if prov.tainted and p.memory_type != "project":
        return err(ErrorCode.POLICY_TAINT_KIND, kind=f"memory:{p.memory_type}")
    return None


def _memory_quote(p: Proposal, facts: SessionFacts | None, rules: JudgeRules) -> Err | None:
    if p.memory_type == "feedback":
        owner = facts.owner_text if facts else ""
        return (
            None
            if memory.quote_is_general(p.quote, owner, rules.general)
            else err(ErrorCode.MEMORY_QUOTE)
        )
    if p.memory_type not in rules.memory_auto_types:
        return err(ErrorCode.MEMORY_TYPE, type=p.memory_type)
    return None


def _memory_content(p: Proposal, rules: JudgeRules) -> Err | None:
    """A fact enters every later prompt, so it is short and carries no link or command."""
    if len(p.text) > rules.memory_max_chars:
        return err(ErrorCode.MEMORY_TOO_LONG, chars=len(p.text), limit=rules.memory_max_chars)
    found = memory.links_or_commands(p.text) + memory.links_or_commands(p.description)
    return err(ErrorCode.MEMORY_LINK, found=" | ".join(found[:3])) if found else None


def check_memory(
    p: Proposal, prov: Provenance, facts: SessionFacts | None, rules: JudgeRules
) -> Err | None:
    return (
        _memory_basics(p, prov, rules)
        or _memory_quote(p, facts, rules)
        or _memory_content(p, rules)
    )


def _is_code(p: Proposal) -> bool:
    """Support files that are not markdown (scripts, templates) are code, not prose."""
    return p.kind in ("write_file", "patch") and not posixpath.normpath(p.file).endswith(".md")


def check_risk(p: Proposal, prov: Provenance, ground: str, web_learning: str) -> Err | None:
    texts, raw = p.written_text(), _is_code(p)
    if prov.tainted:
        found = [c for t in texts for c in risk.risky_claims(t, raw=raw)]
        return err(ErrorCode.RISK_TAINTED, claims=", ".join(found[:3])) if found else None
    if web_learning == "on":
        return None
    missing = risk.ungrounded(texts, ground, risky_only=web_learning == "risky-grounded", raw=raw)
    return err(ErrorCode.RISK_UNGROUNDED, claims=", ".join(missing[:3])) if missing else None


def _scanned(p: Proposal, *, content: bool = True) -> Iterable[str]:
    cases = [t for c in p.eval_cases for t in (c.name, c.prompt, c.criteria)]
    evidence = [e.text for e in p.evidence]
    written = p.written_text() if content else ()
    return [*written, p.skill, p.file, p.reason, p.quote, *cases, *evidence]


def after_write(p: Proposal, before: str) -> str | None:
    """The target file once the change is applied, or None when it cannot be."""
    if p.kind == "write_file":
        return p.text
    patched = apply_patch(before, p.old, p.new)
    return patched.value if isinstance(patched, Ok) else None


def _report(p: Proposal, prov: Provenance, rules: JudgeRules, before: str | None) -> ScanReport:
    """What the scan holds against the write. Only what it adds to an existing file counts.

    A tainted session, a new file and a change that cannot be applied are scanned in full.
    """
    patterns = rules.patterns + (rules.memory_patterns if p.kind == "memory" else ())
    after = None if before is None or prov.tainted else after_write(p, before)
    if before is None or after is None:
        return scan_text(_scanned(p), patterns)
    return merge(
        scan_text(_scanned(p, content=False), patterns), introduced(before, after, patterns)
    )


def _secret_failure(p: Proposal, rules: JudgeRules) -> Err | None:
    """No key or token is written, quoted or staged. The value is never echoed."""
    texts = list(_scanned(p))
    hits = sum(1 for pattern in rules.secrets for text in texts if pattern.search(text))
    return err(ErrorCode.SCAN_SECRET, count=hits) if hits else None


def _policy(p: Proposal, prov: Provenance, rules: JudgeRules) -> Err | None:
    if p.kind == "archive" and prov.source != CURATOR:
        return err(ErrorCode.PROPOSAL_INVALID, detail="only the curator may archive a skill")
    if p.kind == "create" and prov.source == CURATOR and not p.from_skills:
        return err(ErrorCode.PROPOSAL_INVALID, detail="a curator create must list from_skills")
    if prov.tainted and p.kind not in _TAINT_KINDS:
        return err(ErrorCode.POLICY_TAINT_KIND, kind=p.kind)
    if prov.tainted and rules.web_learning == "off":
        return err(ErrorCode.POLICY_WEB_OFF)
    return None


def _evidence_failure(
    p: Proposal, prov: Provenance, facts: SessionFacts | None, rules: JudgeRules
) -> Err | None:
    """Session proposals must quote the session. Only the curator has none, and it has no facts."""
    if prov.source == CURATOR:
        return None
    if facts is None:
        return err(ErrorCode.PROPOSAL_NO_EVIDENCE)
    return check_evidence(p, facts, prov, rules.evidence_min_chars)


def _owner_failure(
    p: Proposal, prov: Provenance, facts: SessionFacts | None, rules: JudgeRules
) -> Err | None:
    """Runs after the scan, so a hidden character or a secret is named as such first."""
    if prov.tainted or prov.source == CURATOR or facts is None or p.kind not in _OWNER_KINDS:
        return None
    return _owner_link(p, facts, rules)


def _scan_failure(report: ScanReport, rules: JudgeRules, p: Proposal) -> Err | None:
    if report.hidden:
        return err(ErrorCode.SCAN_HIDDEN_CHARS, chars=", ".join(report.hidden))
    # A fact is read by the model unreviewed, so phrasing in one is never only held.
    if report.injections and (rules.on_injection == "reject" or p.kind == "memory"):
        return err(ErrorCode.SCAN_INJECTION, found=" | ".join(report.injections))
    return None


def _cases_failure(p: Proposal, facts: SessionFacts | None, rules: JudgeRules) -> Err | None:
    if p.kind == "create" and rules.evals != "off" and not p.eval_cases and facts is not None:
        return err(ErrorCode.EVAL_CASES_MISSING)
    return None


def composed_reasons(
    writes: Iterable[tuple[str, str | None]], rules: JudgeRules
) -> Result[tuple[str, ...]]:
    """Scans the files as they will be after the write. Only what the change adds counts.

    A phrase split across `old`, `new` and the text around them is invisible to the per-field
    scan, so the whole file is read. A phrase the file held before is not the change's doing.
    """
    for text, before in writes:
        after = scan_text([text], rules.patterns)
        was = scan_text([before or ""], rules.patterns)
        new_hidden = [c for c in after.hidden if c not in was.hidden]
        if new_hidden:
            return err(ErrorCode.SCAN_HIDDEN_CHARS, chars=", ".join(new_hidden))
        added = [i for i in after.injections if i not in was.injections]
        if added and rules.on_injection == "reject":
            return err(ErrorCode.SCAN_INJECTION, found=" | ".join(added))
        if added:
            return Ok(("injection",))
    return Ok(())


def judge(
    p: Proposal,
    prov: Provenance,
    facts: SessionFacts | None,
    ground: str,
    rules: JudgeRules,
    before: str | None = None,
) -> Result[Verdict]:
    """Checks a proposal against the policy. A refusal is an error code, never an exception.

    `before` is the text of the file a patch or a file write changes, if there is one.
    """
    failure = _policy(p, prov, rules) or _evidence_failure(p, prov, facts, rules)
    if failure is None and p.kind == "memory":
        failure = check_memory(p, prov, facts, rules)
    report = _report(p, prov, rules, before)
    failure = (
        failure
        or _secret_failure(p, rules)
        or _scan_failure(report, rules, p)
        or check_risk(p, prov, ground, rules.web_learning)
        or _cases_failure(p, facts, rules)
        or _owner_failure(p, prov, facts, rules)
    )
    if failure:
        return failure
    reasons = [
        reason
        for reason, held in (
            ("tainted", prov.tainted and rules.approval in _STAGE_TAINTED),
            ("curator", prov.source == CURATOR and p.kind in _CURATOR_STAGED),
            ("approval", rules.approval == "on"),
            ("injection", bool(report.injections)),
        )
        if held
    ]
    return Ok(Verdict(STAGE if reasons else APPLY, tuple(reasons)))
