# How learning works

navyk turns what happened in a session into better skills, in four steps. The model takes part in two of them and never writes anything.

## What happens after a session?

1. **Digest.** When a session ends, or runs on, with at least `review.min_tool_calls` tool calls, a hook queues it. A pass covers at most `review.pass_tool_calls` new tool calls, and a longer session is continued by the next pass, from the first tool call no pass covered. The reviewed record keeps the exact number of tool calls covered, so a session of 14 calls is never read again until it grows. A session that grows after a pass, or that ends while a mid-session pass is still reading it, goes back into the queue with the calls no pass covered, however few they are: a session of 12 calls whose first pass covered 10 is queued again for calls 11 and 12, and the `review.min_tool_calls` floor applies to the whole session, not to the unread tail. The digest of a queued session lists the task, the commands, the errors they gave and the corrections the person made. Hidden characters are made visible and a line break inside a message becomes a visible mark, so a message cannot forge a digest line. When the digest is too big for `digest.max_chars`, every owner turn of the pass stays: assistant and tool lines go first, from the middle, and a marker such as `[... 120 entries omitted to fit the digest ...]` stays where they were. If the owner turns alone do not fit, each is cut evenly, never below `digest.user_floor_chars`, and `digest.owner_share_percent` of the size is held for them. The digest header says how many owner turns it holds and how many were cut short. The summary Claude Code writes at a context compaction is not the owner's words: it shows as one `[summary of earlier work, N chars]` line and counts as no evidence. The session part sits between `BEGIN` and `END` lines with a token derived from its content, and the data notice is repeated after it. It also records whether the session read outside content ([taint](design-choices.md#taint-has-two-tiers)).
2. **Review.** A background `claude -p` run reads the digest and writes drafts: one JSON file per proposal in a drafts folder. Its tools are `Read`, `Grep`, `Glob` and a write limited to that folder. It cannot change a skill ([why](design-choices.md#the-reviewer-writes-drafts-the-writer-reads-them)).
3. **Write.** The writer reads the drafts and decides on each one. It is the only code that changes a skill or a memory file.
4. **Curate.** Once a week the curator archives agent-made skills that went unused, and a model pass proposes merges of overlapping ones. Its drafts go through the same writer, with three differences: a curator draft has no session to quote, so it needs no evidence. A new skill from a merge must name the skills it merges (`from_skills`) and waits for the owner, as does a memory fact. Tainted skills never count as ground for a claim, and a draft that copies a risky claim or a long span from a tainted skill is tainted, whatever it says about its sources. The curator also sees, per skill, the recent uses, the number of patches and whether a session used the skill again after its last patch. A skill patched `curator.review_patches` times and not used since is flagged for review. Every pass writes one report row (counts, names, reason codes) to the ledger, which `navyk log` shows, and `navyk apply-curator --dry-run` shows what a pass would do without changing anything ([why](design-choices.md#lessons-are-linted-for-shape-and-skills-carry-usage-signals)).

One review runs at a time. When it ends, the next queued session starts, and every session start drains the queue as well. A session whose review failed twice is left alone, see [see what went wrong](../how-to/see-what-went-wrong.md). A review that stopped at a usage limit or a permission denial does not count as a failure: it waits and is tried again ([why](design-choices.md#learning-does-not-depend-on-sessionend)).

## In which order does the reviewer prefer changes?

The smallest change that fits: patch an agent-made skill first, then add a support file, and create a new skill last. This keeps the library small and each skill specific. See [prior art](prior-art.md) for how this relates to other systems.

## What does the writer check?

For every proposal, in this order:

1. **Kind and taint.** A tainted session may only create or patch skills and write project memory. With `policy.web_learning = "off"` it teaches nothing. A session is tainted by a strict source only. Reading a local file near the project (`taint.local_scope`) is recorded as `local:<kind>` and does not taint ([why](design-choices.md#taint-has-two-tiers)).
2. **Evidence.** Each cited quote or tool call must occur in the session. A clean session must cite at least one quote that is the owner's own message in the main conversation and shares at least `evidence.min_overlap_words` content words with the reason or the written text. Text of the assistant, of a subagent, of a skill body or of a command expansion never counts as the owner's words. A tainted session needs a tool call among the evidence instead. A lesson without evidence is refused ([why](design-choices.md#evidence-is-the-owners-words-about-the-lesson)). Only the curator may archive a skill, a review may not.
3. **Scan.** Hidden characters are refused, and so is anything that looks like a key, token or password (`E_SCAN_SECRET`, the value is never echoed). Injection phrasing is held for approval, also when it hides behind fullwidth letters, fillers, look-alike spaces, combining marks, look-alike letters of other scripts or a line break. After a patch the whole file is scanned again, so a phrase split between the old text and the new one is seen ([why](design-choices.md#the-scan-sees-folded-text)).
4. **Risky claims.** A URL (any scheme, `www.` host or bare `host/path`), remote code, `sudo`, `ssh` or a recursive delete must have run in the session or come from the owner, never in a tainted session. It counts in prose, in an indented block, in any fence and with a placeholder next to it. Every line of a script is read as code. Setting `policy.web_learning` chooses how strict this is for other claims.
5. **Plan.** The target must be inside the project's `.claude/skills/`, and a link that leads out of the skill folder is refused. Hand-written, pinned and locked skills are never patched. A patch must match exactly one text span. The result must pass the lint rules, which refuse frontmatter keys that run code or widen permissions (`allowed-tools`, `hooks`, `model` and the like), and a patch may not change the keys navyk sets (`origin`, `provenance`, `created`, `source_session`, `pinned`, `locked`). A path must be written in its simplest form: `references/../SKILL.md` is refused. A memory fact is merged only into a fact navyk wrote, and never replaces a hand-written file.
6. **Route.** The change is applied, the default. It is staged for the owner when `policy.approval` is `on`, when it is `tainted` and the session was tainted, or when the scan flagged the text ([staged approval](design-choices.md#staged-approval), [taint tiers](design-choices.md#taint-has-two-tiers)). A tainted session that is applied keeps every other guard and its skill is marked `tainted`.
7. **Apply.** A snapshot is taken, the files are written, and the change lands in the ledger with its evidence, provenance and snapshot. Each file is written through a temporary file and renamed, so a crash leaves the old file or the new one. A failed write restores the snapshot.

New skills must carry eval cases. After the review they are tested with and without the skill. With `policy.evals = "lenient"` a skill that proves to add nothing is archived, with `"strict"` only skills that prove a gain stay.

## When does a lesson become a skill and when a memory fact?

The reviewer is told to decide this first, in plain words: a skill is a procedure or rule about how to work that applies to a class of future tasks, such as "use pnpm, not npm, in this project", "run the linter before every commit" or how to deploy. A memory fact is something that is true and is not a set of steps: who the owner is, the state of the project, a preference that is not a procedure, an external reference.

A repeated owner instruction or correction about how to do work is a skill candidate first. Repeated means two or more times, or once with "always", "never" or "from now on". The reviewer patches an agent-made skill on the topic before it creates a new one, and writes a memory fact only for the part that is not procedural. A lesson with both parts becomes a patch or a skill for the procedure and a short fact for the rest. The deterministic side does not favour either kind: the same evidence, scan and lint rules apply, and a memory fact may not hold a command or an instruction to the assistant, which is one more reason a procedure belongs in a skill.

## What about memory?

The review may write facts about the owner or the project into the project's auto memory, in the format Claude Code loads: a topic file with `name`, `description` and `metadata.type`, and one line in `MEMORY.md`. Types `user` and `project` are written when the session supports them. `feedback` needs the owner's own general words (such as "always" or "never"), quoted exactly from the session. A fact that says nearly the same as an existing one updates it.

## What are rule votes?

For skills loaded in a session, the review may score a rule as helpful or harmful. A rule with `rules.harmful_votes_to_flag` harmful votes, and more harmful than helpful, is flagged in the session notice and shown to the curator.

## What about subagents?

A session can teach from work its subagents did. The review reads each subagent transcript from the `subagents` folder next to the session file and classifies its tool calls like the main conversation's. A subagent that used the web, an MCP tool, a fetching command or a file outside the project taints the session. A subagent whose transcript cannot be read does too, and the problem record says which one. A subagent that stayed inside the project does not. What a subagent wrote is assistant-side evidence, never the owner's words ([why](design-choices.md#subagents-teach-without-tainting-every-session)).

## What happens to a new skill?

A new skill is active at once, so learning stays automatic. For `probation.days` days and `probation.uses` uses, whichever comes later, it is on probation: each session start and each background pass re-scans it with the current scanner and lint, and counts harm signals. A skill from a tainted session is watched longer and archived on weaker evidence. A harmful skill is archived through the normal writer, with a snapshot and a ledger entry, and can be restored. After probation without findings it is marked proven. The checks use no model, and nothing here touches hand-written, pinned or locked skills. See [skill probation](../how-to/skill-probation.md) and [why scores and probation](design-choices.md#skills-are-scored-and-new-ones-are-on-probation).

## What happens to old skills?

Nothing is deleted. A skill that is no longer wanted is moved to `.claude/skills-archive/<date>/`, where it stays recoverable. Any change can be undone with [`navyk rollback`](../how-to/rollback.md).

See [why a deterministic writer](why-a-deterministic-writer.md) for the reasoning and the [threat model](threat-model.md) for what this protects against.

## What is not worth a lesson

The reviewer is told to leave out failures that came from one machine or one setup, claims that a tool does not work, transient errors, problems that stayed unresolved, and the owner's frustration as a reason for a skill. A lesson is a class of problem with the way out. One fact lives in one place, so the reviewer patches the umbrella skill before it adds a near-duplicate, and a new skill needs a description that says when to use it. The deterministic side backs this up with lint warnings for skills that read like a session log: references to today or to this session, session ids and negative claims. The patterns are in the `[lint]` section of the defaults. A warning does not stop a write, it lands in the ledger entry.
