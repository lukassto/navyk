# SPDX-License-Identifier: MIT
"""Commands about the skill library that the owner steers: learn, adopt, unadopt and audit."""

import argparse
import json
from collections.abc import Callable
from typing import TextIO

from navyk.app import adopt as adopting
from navyk.app import audit as auditing
from navyk.app import learn, queueing
from navyk.app.deps import Deps
from navyk.core.audit import SkillAudit
from navyk.core.codes import ErrorCode
from navyk.core.messages import Catalog
from navyk.core.result import Err, Ok, Result, err
from navyk.entry.format import outcome_line

type Command = Callable[[Deps, argparse.Namespace, TextIO], Result[None]]

# These decide for the owner, so they need the owner code like `approve` does.
OWNER_ONLY = frozenset({"adopt", "unadopt", "learn-apply"})
# The audit prints its own summary, so main adds no second line for its exit status.
QUIET = frozenset({ErrorCode.AUDIT_FINDINGS})


_KIND = {
    "hidden": "audit.kind_hidden",
    "injection": "audit.kind_injection",
    "secret": "audit.kind_secret",
    "risky": "audit.kind_risky",
    "lint_error": "audit.kind_lint_error",
    "lint_warn": "audit.kind_lint_warn",
    "skipped": "audit.kind_skipped",
}
_VERDICT = {
    "error": "audit.verdict_error",
    "warn": "audit.verdict_warn",
    "ok": "audit.verdict_ok",
}


def _learn_draft(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    prepared = learn.prepare(deps, args.session)
    if isinstance(prepared, Err):
        return prepared
    p, msg = prepared.value, deps.catalog.msg
    taint = (
        msg("learn.taint_tainted", sources=", ".join(p.sources))
        if p.sources
        else msg("learn.taint_clean")
    )
    out.write(
        msg("learn.draft", drafts=p.folder, calls=p.calls, requests=p.requests, taint=taint) + "\n"
    )
    out.write(msg("learn.next", session=args.session, sources=" --source <path>") + "\n")
    return Ok(None)


def _learn_apply(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    done = learn.apply(deps, args.session, tuple(args.source))
    if isinstance(done, Err):
        return done
    out.writelines(outcome_line(deps.catalog, o) + "\n" for o in done.value)
    return Ok(None)


def _adopt(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    done = adopting.adopt(deps, queueing.project_of(deps, {}), args.skill)
    if isinstance(done, Err):
        return done
    out.write(deps.catalog.msg("cli.adopted", name=args.skill, ledger=done.value) + "\n")
    return Ok(None)


def _unadopt(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    done = adopting.unadopt(deps, queueing.project_of(deps, {}), args.skill)
    if isinstance(done, Err):
        return done
    out.write(deps.catalog.msg("cli.unadopted", name=args.skill, ledger=done.value) + "\n")
    return Ok(None)


def _counts(s: SkillAudit) -> dict[str, int]:
    """Findings per category, zero ones left out."""
    found = {
        "hidden": len(s.hidden),
        "injection": s.injections,
        "secret": s.secrets,
        "risky": s.risky,
        "lint_error": len(s.lint_errors),
        "lint_warn": len(s.lint_warnings),
        "skipped": len(s.skipped),
    }
    return {k: v for k, v in found.items() if v}


def _codes(s: SkillAudit) -> dict[str, list[str]]:
    found = {
        "hidden": list(s.hidden),
        "lint_error": list(s.lint_errors),
        "lint_warn": list(s.lint_warnings),
        "skipped": list(s.skipped),
    }
    return {k: v for k, v in found.items() if v}


def _verdict(s: SkillAudit) -> str:
    return "error" if s.errors else "warn" if s.warnings else "ok"


def _audit_text(c: Catalog, report: auditing.Report) -> str:
    lines = [c.msg("audit.data_notice")]
    for folder in report.folders:
        lines.append(
            c.msg("audit.folder" if folder.found else "audit.folder_missing", path=folder.path)
        )
        for s in folder.skills:
            counts = "".join(f", {c.msg(_KIND[k])} {n}" for k, n in _counts(s).items())
            lines.append(
                c.msg(
                    "audit.skill",
                    name=s.name,
                    verdict=c.msg(_VERDICT[_verdict(s)]),
                    files=s.files,
                    counts=counts,
                )
            )
            lines.extend(
                c.msg("audit.codes", kind=c.msg(_KIND[k]), codes=", ".join(v))
                for k, v in _codes(s).items()
            )
    skills = report.skills
    if not skills:
        lines.append(c.msg("audit.none"))
    lines.append(
        c.msg(
            "audit.summary",
            skills=len(skills),
            errors=sum(s.errors for s in skills),
            warnings=sum(s.warnings and not s.errors for s in skills),
        )
    )
    return "\n".join(lines) + "\n"


def _audit_json(c: Catalog, report: auditing.Report) -> str:
    document = {
        "notice": c.msg("audit.data_notice"),
        "folders": [
            {
                "path": f.path,
                "found": f.found,
                "skills": [
                    {
                        "name": s.name,
                        "verdict": _verdict(s),
                        "files": s.files,
                        "counts": _counts(s),
                        "codes": _codes(s),
                    }
                    for s in f.skills
                ],
            }
            for f in report.folders
        ],
    }
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


def _audit(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    done = auditing.audit(deps, queueing.project_of(deps, {}), args.path)
    if isinstance(done, Err):
        return done
    out.write((_audit_json if args.json else _audit_text)(deps.catalog, done.value))
    bad = sum(s.errors for s in done.value.skills)
    return err(ErrorCode.AUDIT_FINDINGS, count=bad) if bad else Ok(None)


def register(
    sub: "argparse._SubParsersAction[argparse.ArgumentParser]", table: dict[str, Command]
) -> None:
    """Adds the commands to the parser and to the command table."""
    sub.add_parser("learn-draft").add_argument("session")
    table["learn-draft"] = _learn_draft
    apply_parser = sub.add_parser("learn-apply")
    apply_parser.add_argument("session")
    apply_parser.add_argument(
        "--source", action="append", default=[], help="a path the draft learned from"
    )
    table["learn-apply"] = _learn_apply
    for name, handler in (("adopt", _adopt), ("unadopt", _unadopt)):
        sub.add_parser(name).add_argument("skill")
        table[name] = handler
    audit_parser = sub.add_parser("audit")
    audit_parser.add_argument("path", nargs="?", default=None)
    audit_parser.add_argument("--json", action="store_true")
    table["audit"] = _audit
