# SPDX-License-Identifier: MIT
"""Builds the rule objects of the core from the settings. The one place that knows both."""

import re
from collections.abc import Callable, Sequence

from navyk.core.curate import CuratorRules
from navyk.core.digest import DigestLimits
from navyk.core.friction import FrictionRules, phrase_pattern
from navyk.core.judge import JudgeRules
from navyk.core.lint import LintLimits
from navyk.core.lint_shape import NEGATIVE_CLAIM, SESSION_ID, SESSION_REFERENCE, ShapeRules
from navyk.core.logpolicy import LogLimits
from navyk.core.messages import Catalog
from navyk.core.probation import ProbationRules
from navyk.core.redact import Redactor, compile_redactor
from navyk.core.result import Err, Ok, Result
from navyk.core.scan import compile_patterns
from navyk.core.scope import scope_roots
from navyk.core.settings import Settings
from navyk.core.skill_score import ScoreRules
from navyk.core.taint import TaintRules


def _shape(s: Settings, catalog: Catalog) -> ShapeRules:
    """The session-log checks. A bad pattern is refused at load by `pattern_failure`."""
    keys = {
        SESSION_REFERENCE: ("lint.session_reference_patterns", "lint.session_reference"),
        SESSION_ID: ("lint.session_id_patterns", "lint.session_id"),
        NEGATIVE_CLAIM: ("lint.negative_claim_patterns", "lint.negative_claim"),
    }
    patterns: dict[str, tuple[re.Pattern[str], ...]] = {}
    for rule, (setting, _) in keys.items():
        compiled = compile_patterns(s.words(setting))
        patterns[rule] = compiled.value if isinstance(compiled, Ok) else ()
    return ShapeRules(
        s.number("lint.session_log_hits_min"),
        patterns,
        {rule: catalog.msg(text) for rule, (_, text) in keys.items()},
    )


def lint_limits(s: Settings, catalog: Catalog) -> LintLimits:
    return LintLimits(
        name_max=s.number("lint.name_max"),
        description_hard=s.number("lint.description_hard_max"),
        description_soft=s.number("lint.description_soft_max"),
        body_max_chars=s.number("lint.body_max_chars"),
        body_max_lines=s.number("lint.body_max_lines"),
        references_max=s.number("lint.references_max"),
        shape=_shape(s, catalog),
    )


def digest_limits(s: Settings) -> DigestLimits:
    return DigestLimits(
        user=s.number("digest.user_chars"),
        assistant=s.number("digest.assistant_chars"),
        tool_input=s.number("digest.tool_input_chars"),
        error=s.number("digest.error_chars"),
        max_chars=s.number("digest.max_chars"),
        owner_share=s.number("digest.owner_share_percent"),
        user_floor=s.number("digest.user_floor_chars"),
        summary_prefix=s.string("digest.summary_prefix"),
    )


def curator_rules(s: Settings) -> CuratorRules:
    return CuratorRules(
        review_patches=s.number("curator.review_patches"),
        auto_archive=s.flag("curator.auto_archive"),
        archive_after_sessions=s.number("curator.archive_after_sessions"),
        archive_after_days=s.number("curator.archive_after_days"),
        stale_after_days=s.number("curator.stale_after_days"),
    )


def score_rules(s: Settings, catalog: Catalog) -> ScoreRules:
    triggers = compile_patterns(s.words("score.trigger_patterns"))
    weights = {
        "form": s.number("score.weight_form"),
        "generality": s.number("score.weight_generality"),
        "concreteness": s.number("score.weight_concreteness"),
        "findability": s.number("score.weight_findability"),
        "usage": s.number("score.weight_usage"),
        "stability": s.number("score.weight_stability"),
        "redundancy": s.number("score.weight_redundancy"),
        "effect": s.number("score.weight_effect"),
    }
    return ScoreRules(
        weights=weights,
        shape=_shape(s, catalog),
        triggers=triggers.value if isinstance(triggers, Ok) else (),
        redundancy_threshold=s.ratio("score.redundancy_threshold"),
        usage_full_uses=s.number("score.usage_full_uses"),
        description_min=s.number("score.description_min_chars"),
        description_soft=s.number("lint.description_soft_max"),
    )


def probation_rules(s: Settings) -> ProbationRules:
    return ProbationRules(
        enabled=s.flag("probation.enabled"),
        auto_archive=s.flag("probation.auto_archive"),
        days=s.number("probation.days"),
        uses=s.number("probation.uses"),
        tainted_days=s.number("probation.tainted_days"),
        tainted_uses=s.number("probation.tainted_uses"),
        votes_sessions=s.number("probation.votes_sessions"),
        correction_sessions=s.number("probation.correction_sessions"),
        error_sessions=s.number("probation.error_sessions"),
        harm_points=s.number("probation.harm_points"),
        tainted_harm_points=s.number("probation.tainted_harm_points"),
        tainted_discount=s.number("probation.tainted_discount"),
        settled_votes_sessions=s.number("probation.settled_votes_sessions"),
        settled_correction_sessions=s.number("probation.settled_correction_sessions"),
        settled_error_sessions=s.number("probation.settled_error_sessions"),
        settled_harm_points=s.number("probation.settled_harm_points"),
    )


def friction_rules(s: Settings) -> FrictionRules:
    return FrictionRules(
        phrase_pattern(s.words("probation.correction_phrases")),
        s.number("probation.correction_chars"),
        s.number("probation.error_window"),
        s.number("probation.error_hits"),
    )


def log_limits(s: Settings) -> LogLimits:
    return LogLimits(
        max_bytes=s.number("logs.max_bytes"),
        keep=s.number("logs.keep"),
        budget_bytes=s.number("logs.budget_bytes"),
        max_age_days=s.number("logs.max_age_days"),
        capture_bytes=s.number("logs.capture_bytes"),
    )


def live_logs(s: Settings) -> tuple[str, ...]:
    """The logs that are appended to for a long time. Pruning never deletes them."""
    return (s.string("files.hook_log"), s.string("files.problems"), s.string("files.notifications"))


def _expand(home: str, folders: Sequence[str]) -> tuple[str, ...]:
    return tuple(home + f[1:] if f.startswith("~") else f for f in folders)


def local_roots(
    s: Settings, project: str, home: str, resolve: Callable[[str], str] | None
) -> tuple[str, ...]:
    """The folders whose files count as local: the scope of `taint.local_scope` and the extras."""
    as_is = (lambda path: path) if resolve is None else resolve
    extra = tuple(as_is(f) for f in _expand(home, s.words("taint.local_roots")))
    homes = (home, as_is(home))
    return scope_roots(s.string("taint.local_scope"), as_is(project), homes, extra)


def taint_rules(
    s: Settings,
    project: str,
    home: str,
    *,
    resolve: Callable[[str], str] | None = None,
    raw: Sequence[str] = (),
) -> TaintRules:
    """Compiles the taint settings. `~` in a trusted root means the user's home folder.

    The transcript holds the paths as the tools saw them, the project is resolved. Both spellings
    count as inside: `raw` are the unresolved folders, `resolve` resolves them and the roots.
    """
    roots = _expand(home, s.words("taint.trusted_roots"))
    never = _expand(home, s.words("taint.never_local"))
    folders = tuple(dict.fromkeys(f for f in (project, *raw) if f))
    resolved = tuple(resolve(f) for f in folders) if resolve else ()
    readers = s.words("taint.bash_readers")
    return TaintRules(
        tools=s.words("taint.tools"),
        prefixes=s.words("taint.tool_prefixes"),
        agent_types=s.words("taint.agent_types"),
        fetch_commands=tuple(re.compile(p) for p in s.words("taint.fetch_commands")),
        mild_commands=tuple(re.compile(p) for p in s.words("taint.mild_commands")),
        read_outside_project=s.flag("taint.read_outside_project"),
        trusted_roots=(*roots, *(resolve(r) for r in roots)) if resolve else roots,
        project=project,
        project_aliases=tuple(dict.fromkeys((*folders, *resolved))),
        home=home,
        path_tools=s.words("taint.path_tools"),
        bash_readers=re.compile(r"\b(" + "|".join(map(re.escape, readers)) + r")\b")
        if readers
        else None,
        bash_safe_paths=s.words("taint.bash_safe_paths"),
        local_roots=local_roots(s, project, home, resolve),
        never_local=(*never, *(resolve(n) for n in never)) if resolve else never,
        resolve=resolve,
    )


def judge_rules(s: Settings) -> Result[JudgeRules]:
    patterns = compile_patterns(s.words("scan.injection_patterns"))
    if not isinstance(patterns, Ok):
        return patterns
    secrets = compile_patterns(s.words("recall.redact_patterns"))
    if not isinstance(secrets, Ok):
        return secrets
    extra = compile_patterns(s.words("scan.memory_patterns"))
    if not isinstance(extra, Ok):
        return extra
    general = re.compile(
        r"\b(" + "|".join(map(re.escape, s.words("memory.general_words"))) + r")\b", re.IGNORECASE
    )
    return Ok(
        JudgeRules(
            web_learning=s.string("policy.web_learning"),
            approval=s.string("policy.approval"),
            evals=s.string("policy.evals"),
            memory_enabled=s.flag("memory.enabled"),
            memory_auto_types=s.words("memory.auto_types"),
            patterns=patterns.value,
            secrets=secrets.value,
            on_injection=s.string("scan.on_injection"),
            general=general,
            evidence_min_chars=s.number("evidence.min_chars"),
            evidence_min_overlap=s.number("evidence.min_overlap_words"),
            memory_patterns=extra.value,
            memory_max_chars=s.number("memory.max_chars"),
        )
    )


def redactor(s: Settings) -> Result[Redactor]:
    return compile_redactor(s.words("recall.redact_patterns"), s.string("recall.redaction_mark"))


_PATTERN_KEYS = (
    "taint.fetch_commands",
    "taint.mild_commands",
    "scan.injection_patterns",
    "recall.redact_patterns",
    "lint.session_reference_patterns",
    "lint.session_id_patterns",
    "lint.negative_claim_patterns",
    "score.trigger_patterns",
)


def pattern_failure(s: Settings) -> Err | None:
    """The first pattern setting that does not compile, so a bad one fails at load, not later."""
    for key in _PATTERN_KEYS:
        compiled = compile_patterns(s.words(key))
        if not isinstance(compiled, Ok):
            return compiled
    return None
