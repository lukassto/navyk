# SPDX-License-Identifier: MIT
"""Scores the agent-made skills of a project. Reads only, the score changes nothing by itself."""

from navyk.app import evals, fsresult
from navyk.app.deps import Deps
from navyk.app.rule_votes import SkillVotes, skill_votes
from navyk.app.rulesets import lint_limits, score_rules
from navyk.core.curate import ORIGIN
from navyk.core.lint import lint_skill
from navyk.core.models import SkillInfo
from navyk.core.paths import parent
from navyk.core.result import Ok
from navyk.core.skill_score import ScoreInput, SkillScore, score_skill


def _text(deps: Deps, skill: SkillInfo) -> str:
    done = fsresult.read(deps.fs, skill.path)
    return done.value if isinstance(done, Ok) else ""


def score_skills(deps: Deps, project: str, skills: list[SkillInfo]) -> list[SkillScore]:
    """Agent-made skills (with use signals), weakest first. Hand-written skills are not scored.

    Every skill is compared with all other skills of the library, whoever wrote them.
    """
    library = [s for s in skills if not s.flat]
    texts = {s.name: _text(deps, s) for s in library}
    rules = score_rules(deps.settings, deps.catalog)
    limits = lint_limits(deps.settings, deps.catalog)
    verdicts, votes = evals.verdicts(deps, project), skill_votes(deps, project)
    scored: list[SkillScore] = []
    for skill in (s for s in library if s.origin == ORIGIN):
        files = deps.fs.walk_files(parent(skill.path))
        found = lint_skill(skill.name, texts[skill.name], files, limits)
        vote = votes.get(skill.name, SkillVotes())
        item = ScoreInput(
            name=skill.name,
            text=texts[skill.name],
            findings=tuple((f.level, f.rule) for f in found),
            recent_uses=skill.recent_uses,
            patches=skill.patches,
            uses=skill.uses,
            reused_after_patch=skill.reused_after_patch,
            eval_verdict=verdicts.get(skill.name, ""),
            helpful_votes=vote.helpful,
            harmful_votes=vote.harmful,
            others={n: t for n, t in texts.items() if n != skill.name},
        )
        scored.append(score_skill(item, rules))
    return sorted(scored, key=lambda s: (s.total, s.name))
