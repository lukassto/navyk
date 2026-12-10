# Evals of new skills

A new skill carries one to three test cases. After the review, navyk runs them with and without the skill, and the result can archive the skill if it made the answers worse. This page says what runs, when, what it costs and what the verdicts mean.

## What runs?

Every new skill that the writer creates has `evals/` cases, each a prompt with criteria. Without them the writer refuses the skill with `E_EVAL_CASES_MISSING`, unless `policy.evals` is `off`. `proposal.max_eval_cases` (3) caps the cases kept.

The eval is `claude plugin eval` on a throwaway plugin that holds only that skill and its cases, run with the review model (`review.model`), `evals.runs` (2) runs per arm and the tools Bash, Write, Edit, Read, Glob and Grep disallowed. The cases allow only the `Skill` tool, so the answer comes from the case text and the skill, not from files of your project. A case prompt therefore has to describe the situation itself. It is a real model call, so it uses your Claude Code login like the review does.

## When does it run?

At the end of a background review pass, under the same lock, for each created skill that has cases and no result yet. With `policy.evals = "off"` nothing runs. Each result is a ledger entry with the action `eval`, and `navyk log --kind eval` shows it, for example `evaluated skill git-fix: helps`.

## What does it cost?

`evals.max_cost_usd` (1.5 US dollars) caps one skill eval, and `evals.timeout_seconds` (3600) stops a slow one. There is no other dollar cap in navyk. A skill is evaluated once, not on every patch.

## What do the verdicts mean?

| Verdict | Meaning |
| --- | --- |
| `keep` | The skill did better than no skill. |
| `no-gain` | The cases passed, but not better with the skill. |
| `negative` | The cases passed, but the answers were worse with the skill. |
| `inconclusive` | Nothing passed even with the skill. The case itself is probably broken, so it is not held against the skill. |
| `unknown` | There is no result: `claude` was not found, the cases were missing, the run was cut short or the report could not be read. A run that failed leaves a problem with `E_EVAL_FAILED`, see [see what went wrong](see-what-went-wrong.md). |

## What does the policy do with them?

`policy.evals` is `lenient` by default:

- `off`: no evals.
- `lenient`: a skill with the verdict `negative` is archived. Every other verdict keeps the skill, `no-gain` included, because a rule the model can also find in your project shows no gain in a test ([why](../explanation/design-choices.md#an-eval-tie-keeps-a-skill)). The verdict stays in the ledger, and `navyk skills` shows it, for example `eval: no gain, kept`.
- `strict`: a skill is archived unless its verdict is `keep`. That includes `no-gain`, `inconclusive` and `unknown`.

An archived skill is in `.claude/skills-archive/`, and [restore a skill](restore-a-skill.md) brings it back. A `negative` result also counts as one signal in [skill probation](skill-probation.md), where `no-gain`, `inconclusive` and a missing result never count.

The keys are in the [configuration reference](../reference/config.md).
