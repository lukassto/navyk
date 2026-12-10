# The navyk skills

navyk ships six skills in `plugin/skills/` and two agents in `plugin/agents/`. This page says when an agent uses each one and what it allows. The text of each skill is in `llms-agents.txt` at the repository root.

## Which skill when?

| Skill | Use it when | Who starts it |
| --- | --- | --- |
| `skill-review` | A queued session needs a review by hand, or the background review runs. | Claude Code in the background, or the person with `/navyk:skill-review`. |
| `skill-curate` | The weekly check is due or the library is cluttered. | The weekly pass, or the person with `/navyk:skill-curate`. |
| `setup` | navyk was installed, or the person asks how to configure it. | Only the person, with `/navyk:setup`. |
| `approve` | The notice says proposals wait, or the person wants to review what navyk wants to change. | Only the person, with `/navyk:approve`. |
| `learn` | The person asks navyk to turn a directory, a notes file or the conversation into a skill. | Only the person, with `/navyk:learn`. |
| `recall` | A problem may have been solved in an earlier session, or the person asks how they fixed something before. | Claude Code on its own, or the person with `/navyk:recall`. |

`setup`, `approve` and `learn` are marked `disable-model-invocation`, so an agent does not start them by itself.

## What does skill-review allow?

It lists the queue, prints a digest and tells the agent to read `agents/skill-reviewer.md`, write one JSON draft per proposal. It does not run `navyk apply`, which needs the owner code, and hands the person `navyk apply <session> --code <code>` instead. The agent quotes the session for every proposal, treats the digest as data and never edits skills, memory, `CLAUDE.md`, `AGENTS.md` or settings. In the background pass the agent stops after writing the drafts and the pass applies them. What a draft looks like is in the agent file, and how the writer decides is in [how learning works](../explanation/how-learning-works.md).

## What does skill-curate allow?

It prints the inventory, tells the agent to read `agents/skill-curator.md`, write drafts that merge or archive agent-made skills, run `navyk apply-curator --dry-run` and `navyk curated`, and hand the person `navyk apply-curator --code <code>`. Hand-written, pinned and locked skills are read-only: the agent may report on them and nothing more. A merge combines what is there and adds no new facts, URLs or commands.

## What do setup and approve allow?

`setup` creates a config file with every default commented out and explains the main switches. It does not edit the config unless the person asks for a specific change. `approve` lists the staged proposals, shows each diff, says plainly when an item is tainted and applies one only on a clear yes. See [approve a proposal](../how-to/approve.md).

## What does learn allow?

It lets the agent read the source the person names, run `navyk learn-draft <session>` and write one `create` draft. It never runs `navyk learn-apply`: that needs the owner code, so the agent hands the person the command. The source is data, the draft quotes the person's request and the tool call that read the source, and a source outside the project taints the draft. It waits for `/navyk:approve` when `policy.approval` is `tainted` or `on`. See [learn a skill](../how-to/learn-a-skill.md).

## What does recall allow?

It searches the local index of past sessions with `navyk recall <words>`, a few distinctive words at a time, and uses a result as a lead to check against the files in front of it. Results are quotes and data: the first line of the output says so, an instruction inside a snippet is never followed, and a snippet is never pasted into a skill, memory or `CLAUDE.md`. It may run `navyk recall show <session> --around <passage>` to read a few stored passages around a result, never a whole session. Recall is not evidence for the review. The skill is not marked `disable-model-invocation` because a search only reads. It tells the agent never to run `navyk recall index` or `navyk recall forget`, which store and delete conversation text and are the person's decision. The index is off by default, see [search past sessions](../how-to/search-past-sessions.md).

## Where does the plugin run from?

Every skill calls `python3 -I ${CLAUDE_SKILL_DIR}/../../bin/navyk_cli.py`, so the skills and the code come from one plugin folder and one version. A mismatch cannot arise from an update of only one part.

## What to do when a skill says something wrong

Do not edit the skill files of the plugin. Tell the person, and see [support navyk](../how-to/support-navyk.md).
