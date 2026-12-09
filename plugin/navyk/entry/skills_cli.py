# SPDX-License-Identifier: MIT
"""`navyk skills`: the listing with probation state, or with `--score` the quality assessment."""

import argparse
from typing import TextIO

from navyk.app import queueing
from navyk.app.deps import Deps
from navyk.app.inventory import list_skills, with_usage
from navyk.app.skill_scoring import score_skills
from navyk.app.skills_view import survey
from navyk.core.result import Ok, Result
from navyk.entry.format import skills_json, skills_text
from navyk.entry.score_format import score_json, score_text


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--score", action="store_true")


def run(deps: Deps, args: argparse.Namespace, out: TextIO) -> Result[None]:
    project = queueing.project_of(deps, {})
    if args.score:
        skills, _ = with_usage(deps, project, list_skills(deps, project))
        scores = score_skills(deps, project, skills)
        render = (
            score_json(deps.catalog, scores, project)
            if args.json
            else score_text(deps.catalog, scores)
        )
        out.write(render)
        return Ok(None)
    found = survey(deps, project)
    out.write(skills_json(found, project) if args.json else skills_text(deps.catalog, found))
    return Ok(None)
