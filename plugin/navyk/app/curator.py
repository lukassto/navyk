# SPDX-License-Identifier: MIT
"""The curator: a deterministic archive pass, then a model pass that merges overlapping skills."""

from collections.abc import Mapping
from dataclasses import dataclass

from navyk.app import drafts as drafts_service
from navyk.app import fsresult, lock
from navyk.app.apply_drafts import apply_drafts
from navyk.app.commit import CommitMeta, commit
from navyk.app.deps import Deps
from navyk.app.inventory import list_skills, with_usage
from navyk.app.pipeline import Context
from navyk.app.prompts import allowed_tools, curate_prompt
from navyk.app.rule_votes import flagged
from navyk.app.rulesets import curator_rules
from navyk.app.seen import Shown, shown_skills
from navyk.app.skill_plan import prepare_archive
from navyk.app.skill_scoring import score_skills
from navyk.core.codes import ErrorCode
from navyk.core.curate import Action, managed, plan
from navyk.core.lint import flat_file
from navyk.core.models import CLEAN, TAINTED, Provenance, SkillInfo
from navyk.core.modes import PRIVATE_FILE
from navyk.core.paths import join, slug
from navyk.core.result import Err, Ok, Result, err
from navyk.ports.reviewer import ReviewRequest


@dataclass(frozen=True)
class ArchiveRun:
    """What the deterministic pass did, or in a dry run would do. Names only."""

    seen: int
    archived: tuple[str, ...]
    stale: tuple[str, ...]
    review: tuple[str, ...]
    lines: tuple[str, ...]


# Reason codes of the catalog, one per kind of action.
REASONS = {
    "archive": "curator.reason_idle",
    "stale": "curator.reason_stale",
    "review": "curator.reason_patched",
}
_WOULD = {
    "archive": "curator.would_archive",
    "stale": "curator.would_stale",
    "review": "curator.would_review",
}


def run_archive(deps: Deps, project: str, *, dry_run: bool = False) -> ArchiveRun:
    """Archives agent-made skills idle for long enough, reports stale ones, flags patched ones.

    A dry run takes the same decisions, with the same plans, and writes nothing.
    """
    skills, starts = with_usage(deps, project, list_skills(deps, project))
    actions = plan(skills, deps.clock.now().date(), curator_rules(deps.settings), starts)
    lines: list[str] = []
    names: dict[str, list[str]] = {"archive": [], "stale": [], "review": []}
    for action in actions:
        name = action.skill.name
        if action.kind == "archive":
            planned = prepare_archive(deps, project, name)
            if not isinstance(planned, Ok):
                continue
            if not dry_run:
                commit(deps, planned.value, CommitMeta(project, Provenance(source="curator")))
        names[action.kind].append(name)
        lines.append(_line(deps, action, dry_run=dry_run))
    return ArchiveRun(
        sum(1 for s in skills if not s.flat),
        tuple(names["archive"]),
        tuple(names["stale"]),
        tuple(names["review"]),
        tuple(lines),
    )


def _line(deps: Deps, action: Action, *, dry_run: bool) -> str:
    msg, name = deps.catalog.msg, action.skill.name
    if dry_run:
        return msg(_WOULD[action.kind], name=name, reason=msg(REASONS[action.kind]))
    if action.kind == "archive":
        return msg(
            "curator.archived", name=name, days=action.idle_days, sessions=action.idle_sessions
        )
    if action.kind == "review":
        return msg("curator.review", name=name, patches=action.skill.patches)
    return msg("curator.stale", name=name, days=action.idle_days)


def archive_pass(deps: Deps, project: str) -> list[str]:
    """The lines of one deterministic pass."""
    return list(run_archive(deps, project).lines)


def _again(skill: SkillInfo) -> str:
    value = skill.reused_after_patch
    return "-" if value is None else "yes" if value else "no"


def _library(deps: Deps, skills: list[SkillInfo]) -> str:
    texts = [fsresult.read(deps.fs, s.path) for s in skills]
    return "\n".join(t.value for t in texts if isinstance(t, Ok))


def inventory_text(deps: Deps, project: str, shown: Shown | None = None) -> str:
    """The library as the curator sees it: provenance, use and the rules that misled sessions."""
    skills, _ = with_usage(deps, project, list_skills(deps, project))
    flagged_rules = flagged(deps, project)
    scores = {s.name: s.total for s in score_skills(deps, project, skills)}
    # Weak skills first, so the curator looks at them before the good ones.
    listed = sorted(
        (s for s in skills if not s.flat),
        key=lambda s: (s.name not in scores, scores.get(s.name, 0)),
    )
    rows = [
        f"- {s.name} | origin={s.origin or 'hand-written'} | provenance={s.provenance} "
        f"| uses={s.uses} "
        f"| last_used={s.last_used or '-'} | pinned={s.pinned} | locked={s.locked} "
        f"| recent_uses={s.recent_uses} | patches={s.patches} "
        f"| reused_after_patch={_again(s)} | score={scores.get(s.name, '-')}"
        for s in listed
    ]
    rules = [
        f"- {r['skill']}: {r['rule']} (harmful {r['harmful']}, helpful {r['helpful']})"
        for r in flagged_rules
    ]
    layout = [f"- {flat_file(s.name)}" for s in skills if s.flat]
    sections = [
        "# Skill inventory",
        *rows,
        "",
        "# Layout warnings",
        *(layout or ["(none)"]),
        "",
        "# Rules that misled sessions",
        *(rules or ["(none)"]),
        *(
            ["", "# Current text of agent-made skills", *shown.lines]
            if shown and shown.lines
            else []
        ),
    ]
    return "\n".join(sections) + "\n"


def apply_curator_drafts(deps: Deps, project: str, seals: Mapping[str, str] | None = None) -> int:
    """Lets the writer decide on the curator's drafts. Returns how many proposals were judged."""
    skills = list_skills(deps, project)
    dirty = [x for x in skills if x.provenance == TAINTED]
    clean = [x for x in skills if x.provenance != TAINTED]
    ctx = Context(
        project,
        Provenance(CLEAN, "", "curator"),
        None,
        _library(deps, clean),  # a tainted skill never grounds a claim
        frozenset(x.name for x in dirty),
        _library(deps, dirty),
        seals,
    )
    folder = drafts_service.folder_for(deps, f"curate-{slug(project)}")
    return len(apply_drafts(deps, folder, ctx).outcomes)


def consolidate(deps: Deps, project: str) -> Result[int]:
    """Asks the model for merge proposals and lets the writer decide. Returns the count judged."""
    s = deps.settings
    skills, _ = with_usage(deps, project, list_skills(deps, project))
    mine = [x for x in skills if managed(x)]
    misled = flagged(deps, project)
    if len(mine) < 2 and not misled:  # noqa: PLR2004 - two skills are the least that can overlap
        return Ok(0)
    if not deps.reviewer.available(s.string("review.claude_command")):
        return err(ErrorCode.REVIEW_NO_CLAUDE)
    taken = lock.acquire(deps, f"curate {project}")
    if isinstance(taken, Err):
        return taken
    token = taken.value
    try:
        name = f"curate-{slug(project)}"
        folder, inventory = (
            drafts_service.folder_for(deps, name),
            join(deps.paths.digests, f"{name}.md"),
        )
        ready = drafts_service.prepare(deps, folder)
        if isinstance(ready, Err):
            return ready
        shown = shown_skills(deps, project)
        fsresult.write(deps.fs, inventory, inventory_text(deps, project, shown), PRIVATE_FILE)
        result = deps.reviewer.run(
            ReviewRequest(
                s.string("review.claude_command"),
                curate_prompt(deps, project, inventory, folder),
                s.string("review.model"),
                s.number("review.max_turns"),
                allowed_tools(deps, folder),
                project,
                {
                    **deps.env.all(),
                    s.string("env.child"): "1",
                    s.string("env.project_dir"): project,
                },
                s.number("review.timeout_seconds"),
            )
        )
        if result.returncode != 0:
            return err(ErrorCode.REVIEW_FAILED, session=name, status=result.returncode)
        return Ok(apply_curator_drafts(deps, project, shown.seals))
    finally:
        lock.release(deps, token)
