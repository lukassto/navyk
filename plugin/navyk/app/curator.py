# SPDX-License-Identifier: MIT
"""The curator: a deterministic archive pass, then a model pass that merges overlapping skills."""

from collections.abc import Mapping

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
from navyk.core.codes import ErrorCode
from navyk.core.curate import managed, plan
from navyk.core.lint import flat_file
from navyk.core.models import CLEAN, TAINTED, Provenance, SkillInfo
from navyk.core.paths import join, slug
from navyk.core.result import Err, Ok, Result, err
from navyk.ports.reviewer import ReviewRequest


def archive_pass(deps: Deps, project: str) -> list[str]:
    """Archives agent-made skills idle for long enough and reports the stale ones."""
    skills, starts = with_usage(deps, project, list_skills(deps, project))
    actions = plan(skills, deps.clock.now().date(), curator_rules(deps.settings), starts)
    lines: list[str] = []
    for action in actions:
        name = action.skill.name
        if action.kind == "archive":
            planned = prepare_archive(deps, project, name)
            if isinstance(planned, Ok):
                commit(deps, planned.value, CommitMeta(project, Provenance(source="curator")))
                lines.append(
                    deps.catalog.msg(
                        "curator.archived",
                        name=name,
                        days=action.idle_days,
                        sessions=action.idle_sessions,
                    )
                )
        else:
            lines.append(deps.catalog.msg("curator.stale", name=name, days=action.idle_days))
    return lines


def _library(deps: Deps, skills: list[SkillInfo]) -> str:
    texts = [fsresult.read(deps.fs, s.path) for s in skills]
    return "\n".join(t.value for t in texts if isinstance(t, Ok))


def inventory_text(deps: Deps, project: str, shown: Shown | None = None) -> str:
    """The library as the curator sees it: provenance, use and the rules that misled sessions."""
    skills, _ = with_usage(deps, project, list_skills(deps, project))
    flagged_rules = flagged(deps, project)
    rows = [
        f"- {s.name} | origin={s.origin or 'hand-written'} | provenance={s.provenance} "
        f"| uses={s.uses} "
        f"| last_used={s.last_used or '-'} | pinned={s.pinned} | locked={s.locked}"
        for s in skills
        if not s.flat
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
        drafts_service.clear(deps, folder)
        shown = shown_skills(deps, project)
        fsresult.write(deps.fs, inventory, inventory_text(deps, project, shown))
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
