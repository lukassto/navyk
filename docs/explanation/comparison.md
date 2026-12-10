# How navyk compares

This page compares navyk with other ways to keep what an agent learned, by category and not by product, says when to pick them instead and states what was not checked. It describes approaches in general, so a given tool may differ in details.

## What differs?

| Approach | Who writes the lesson | Checks before it is kept | Can it be undone | Cost |
| --- | --- | --- | --- | --- |
| Hand-written skills only | The person | The person's own reading | Through version control | The person's time, and lessons that nobody writes down are lost |
| An agent that writes its own skills freely | The model, during or after the session | The model's own judgement | Only if the person set up version control | None up front, and any text the agent reads can become a rule |
| A scanner on top of such an agent | The model, then a filter | Patterns for known attack phrasing | Depends on the setup | A filter is a net, and what it does not know passes |
| Auto-memory of the agent | The model, during the session | None added by the memory feature itself | By editing the files | Fast and convenient, and the facts are loaded in every later session |
| navyk | The model proposes, a script writes | Evidence from the session, taint, scan, risky-claim check, lint | Snapshot, ledger, archive and `navyk rollback` | Background model calls, and a lesson that arrives after the work |

## Where is navyk weaker?

- **A lesson arrives later.** The review runs in the background, in parts while a long session runs (`review.mid_session`, on by default) and after it ends. A session that was killed is queued by the next start of the same project. A lesson reaches the running session only as a named skill at its next prompt, and reaches the next session in full.
- **It works with Claude Code only.** It reads Claude Code transcripts, skill folders and memory, and runs through the `claude` command.
- **It refuses good lessons.** A lesson without a quote from the session is refused, and so is a useful URL that never ran. Some value is lost on purpose.
- **It needs background model calls.** One per review pass, plus test runs of new skills (`policy.evals`) and a weekly curator pass. They use your Claude Code usage, with `review.model`, `review.max_turns`, `evals.max_cost_usd` and timeouts as limits.
- **It runs Python.** The plugin needs `python3` 3.12 or newer and nothing else, which is less than most tools and more than a folder of Markdown files.
- **It is young and its effect is not measured.** Whether the combination of checks reduces poisoning in practice is not shown by an evaluation yet. The tests show that each check does what it says.

## When should you pick something else?

- **Hand-written skills only** when a few skills cover your work and you want every word to be yours. navyk does not touch hand-written skills unless you adopt one, so you can use both.
- **A free-writing agent or auto-memory** when you work alone on a throwaway project, read nothing from outside and accept that a bad lesson costs you a cleanup.
- **A scanner** when you already have an agent that writes skills and want one more check on top. A scanner and navyk do not exclude each other.

## When does navyk fit?

- You want the agent to keep what it learned, and you read web pages, issues or tool output in the same sessions.
- You want to know who wrote each line of a skill, from which session, and to undo it.
- You want a tool you can read: standard library only, tests that run offline, no telemetry.

## What was checked?

The approaches are described from their general shape, not measured against specific products, and no benchmark compares them. The facts about navyk come from this repository and are linked from the [threat model](threat-model.md) and [how learning works](how-learning-works.md). For related research, see [prior art](prior-art.md).
