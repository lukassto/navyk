# What we do not stop

navyk limits what a learned skill or memory fact can contain and records where it came from. This page lists where the limits end, so nobody relies on more than is there. The model is in the [threat model](threat-model.md).

## A poisoned user turn

Evidence proves that something was said or ran in the session, not that it was wise. If the person types an instruction, or approves a command, because a page talked them into it, navyk treats it as theirs.

What to do: read what an agent proposes before you accept it, and keep `policy.approval = "tainted"` or `"on"` for projects where you cannot watch the sessions. See [approve a proposal](../how-to/approve.md).

## A poisoned session that teaches automatically

With the default `policy.approval = "off"`, a session that read a poisoned web page, MCP result or downloaded file can add or patch a skill without a human seeing it first. Nothing is staged.

What still limits it: the writer allows create and patch, and project memory, with no archive and no file writes. The lesson needs a tool call that ran as evidence. A URL, remote code, `sudo`, `ssh` or a recursive delete never enters it, whether it ran or not. Hidden characters, secrets and injection phrasing are refused or held for you. The skill is marked `provenance: tainted`, and so is every skill that copies from it, so the curator never lets it ground a claim. Every change takes a snapshot and lands in the ledger, `navyk log` and the session notice name it, and `navyk rollback <id>` undoes it. A lesson that is wrong but plain, such as a bad habit written in harmless words, passes all of this.

What to do: set `[policy]` `approval = "tainted"` so that proposals from such sessions wait for `/navyk:approve`, or `"on"` for all. `navyk doctor` shows the mode and counts the tainted changes of the last seven days. See [why](design-choices.md#taint-has-two-tiers).

## A tainted agent that gets the owner code

`approve`, `reject`, `rollback`, `restore`, `retry`, `requeue`, `apply`, `apply-curator`, `adopt`, `unadopt` and `learn-apply` need a code that the owner sees at session start and the model never receives ([why](design-choices.md#deciding-commands-need-an-owner-code)). That stops a session that read a poisoned page from approving its own proposal through the navyk command line. It does not stop an agent that can run any program: it can read the hash file in the navyk home and write its own hash there. Claude Code also keeps the output of a SessionStart hook in the session transcript, so an agent allowed to read that folder can find a code that is still valid. A code typed after `!` enters the conversation.

`navyk code` prints a fresh code, and it refuses with `E_CODE_NO_TERMINAL` unless both standard input and standard output are a terminal. The shell of the agent's Bash tool has none, so a plain `navyk code` there fails. That is a check of the environment and not a proof of a person: an agent that runs the command inside a pseudo terminal (for example with `script` or a Python `pty`) passes a terminal check, gets a code, and can then decide. What limits this: the deny rule on the owner code file and the short lifetime of a code (`approval.code_minutes`, 60 by default, at most `approval.codes_max` valid at once) cap what a stolen or self-issued code is worth, every decision still takes a snapshot and lands in the ledger, and nothing new is stored beyond the existing hashes. An agent that is allowed to run arbitrary programs can also write its own hash into the file, so treat the permission system of Claude Code as the boundary and keep the agent out of the navyk home. Other users of the machine are kept out by the file modes: navyk creates the hash file and the state folder private to you, see [state and disk use](state-and-disk-use.md#who-can-read-and-change-it). Anything that runs as you is not.

What to do: add the deny rules that `navyk setup` prints for the owner code file (`Read` and `Edit`). Name only that file: a rule on the whole navyk home also blocks the digests the background reviewer reads, so every review fails, see [install navyk](../how-to/install.md#how-do-i-protect-the-owner-code). A `Read` deny on the file is not full protection, because a Bash command can still read it. Consider the same `Read` rule for `~/.claude/projects`. Claude Code says such rules cover its file tools and common file commands, not a script that opens the file itself, so use its sandbox where the risk is real. Run the deciding commands in a separate terminal, not after `!`.

## Drafts outside the navyk home

The reviewer cannot write below a `.claude` folder in dontAsk mode, so its drafts live in `~/.local/state/navyk/drafts` (or below `XDG_STATE_HOME`, or `paths.drafts_root`). No drafts folder ever has a `.claude` component: a `NAVYK_HOME` below it moves the drafts to the state folder default, and a `paths.drafts_root` below it is refused at load. This is measured with a real `claude -p` and the same flags: a write below `.claude` was denied and the same write below `state/drafts` succeeded, see [design choices](design-choices.md#drafts-live-outside-the-claude-folder). The deny rules that `navyk setup` prints cover the owner code file, not this folder. Any program of yours can write a draft there. That adds no trust: the writer reads every draft as untrusted input and still needs evidence from the session.

## A compromised plugin cache or Python install

The writer is code. Whoever can change the plugin files, the Python that runs them or the standard library can change the checks. navyk has no integrity check of its own installation.

What to do: install only from the official source named in the [security policy](../../SECURITY.md), and keep your machine's own protections on. See [supply chain](supply-chain.md).

## A malicious hand-written skill

navyk reads hand-written skills for the curator's report and never changes them unless you adopt one. It does not scan them on its own (`navyk audit` does when you ask), and it does not judge what they tell Claude Code to do. A skill copied from somewhere else is as trusted as you make it.

What to do: read third-party skills before you add them, as you would read a script.

## An attacker who edits files directly

The writer guards its own path. It does not stop another process or person from editing `.claude/skills`, the memory folder, `config.toml` or the files under the navyk home, including the ledger. The ledger is a plain file, and an attacker with write access can append to it or lower a guard in the config.

What to do: keep the project and your home folder under version control or backups, and check changes to `.claude/skills` in review like any other code. The skills a person writes are not recorded in the ledger, only what navyk changed.

## Model mistakes that pass the checks

A lesson can be quoted correctly, ran in the session and still be wrong or too broad. The checks look at origin and shape, not truth. A skill that misleads sessions is flagged by rule votes and the curator, which needs the sessions to show the problem first.

What to do: read the ledger from time to time, roll back what misled you ([roll back a change](../how-to/rollback.md)), and set `policy.evals` to `strict`, which keeps only new skills that prove a gain.

## Scan evasion

The scan is a list of regular expressions for phrasing aimed at an AI, plus a check for hidden characters. A phrasing that the list does not know passes it. The phrase check runs on a folded copy of the text (compatibility forms, look-alike spaces and invisible fillers are normalised, see [why](design-choices.md#the-scan-sees-folded-text)), so those disguises are caught. Common Cyrillic and Greek letters that resemble Latin ones are mapped before matching, rarer ones are not. The hidden-character check is exact, the phrase check is a net. For a session that read outside content, the rules do not depend on the scan: such a session cannot teach risky claims, must cite a tool call, and waits for the owner when `policy.approval` is `tainted` or `on`.

What to do: leave `scan.on_injection` at `stage`, so a match waits for you instead of being refused and rewritten by someone else, and read the diff of every staged proposal.

## Outside content that taint tracking does not see

Taint tracking matches tool calls, it does not read what came back. A shell command that builds its fetch at run time (`$(...)`, a variable, a script that fetches) matches no pattern. A symlink inside the project that points outside is read as inside, because the transcript holds only the path and navyk does not touch the disk for it. A tool the config does not list is not checked. A subagent is judged by what its own transcript shows, so the same blind spots apply inside it, and a subagent that wrote an instruction into a project file is not noticed by taint tracking, only by the owner-quote rule and the scan. If Claude Code stores a subagent transcript somewhere other than the `subagents` folder next to the session, the session is tainted as unreadable, which is safe but noisy. A hook reads a transcript only up to `review.tool_call_cap` tool calls, and the background review recomputes the taint from the whole file.

What to do: keep `taint.fetch_commands` and `taint.bash_readers` up to date for the tools you use.

A plain install of the project's own dependencies (`npm install`, `pnpm add`, `pip install`, `uv add`, `cargo add`, `go get` and the like, listed in `taint.mild_commands`) is a mild source: recorded as `local:install`, not tainting. Install output can carry text that an attacker wrote, such as a package's post-install message, but the model rarely reads it as instructions, and package scripts are run by the package manager, not by navyk. A session that installs a package is therefore still clean, and a package that prints a planted instruction is not noticed by taint tracking, only by the owner-quote rule and the scan. A command that names a URL or a git address, a global install, and anything that runs from a registry (`npx`, `uvx`, `pnpx`, `dlx`, `exec`, `create`) stay strict, and so does a command that also fetches (`curl`, `git clone`). Empty `taint.mild_commands` if you want every install to taint. See [why](design-choices.md#taint-has-two-tiers).

The mild tier widens this on purpose. A file in a neighbouring project counts as local, so text planted there is read without tainting the session. Set `taint.local_scope = "project"` to count only the project, or add folders to `taint.never_local`.

## Races and platform limits

- A start that moved a fresh pass lock aside by mistake puts it back with an exclusive create. A third start that creates the lock in the instant between the move and the put-back wins, so the first holder runs without its lock. The window is two calls wide, and the ledger and the snapshots stay consistent because they do not depend on the pass lock.
- Where the platform has no `flock` (Windows), the ledger step runs without it. Windows is not a supported platform for the hooks, and path handling in `core/paths.py` is POSIX only.
- A leftover `.name.<pid>.<random>.tmp` file can stay after a kill signal. It is never read and never reused.
- A person who swaps a folder for a link between the check and the write of a skill file can win a race. That needs local access to the project. Restore and rollback write files from navyk's own snapshots below a checked skill folder and do not resolve each file again.
- A skill with the same name in the user scope and in a project collides in Claude Code, where the personal skill wins. navyk does not check for it.
- Without FTS5 the recall search is a slower scan with no relevance ranking, and it reads at most 2000 candidate messages per query. Stemming and fuzzy matching are not offered.
- Legitimate text with a zero-width joiner, such as some emoji sequences, is refused by the hidden-character rule, and a skill that discusses prompt injection is held for review.
- A support file of a skill is covered by the read-before-write hash of `SKILL.md` only, because only that text is shown to the reviewer.

## A hook that cannot start

If the configuration cannot be loaded, a hook exits 0 and writes no log line, because the log folder comes from the configuration. The SessionStart hook says so in a short message that only you see (the key and `navyk doctor`), and `navyk doctor` reports the broken configuration. The other hooks stay silent. On a Python below the floor the hook scripts exit 0 as well, while `navyk_cli.py` and `review.py` exit 1 with one line on stderr.

## Slow poisoning

Many small changes that are harmless alone and harmful together stay under every rule. The curator and the ledger let a person see the drift. Nothing prevents it.

What to do: look at the skill library when a weekly notice says the check is due.

## A harmful skill that probation does not catch

Probation is deterministic and model-free, so it sees only what the scanner, the lint, the votes, the eval verdicts and two weak transcript signals can see. It does not catch a skill that is wrong in a way no one corrects or measures, harm that shows in fewer sessions than the thresholds need, a correction in words the phrase list does not know, or a skill that is only bad after it is proven (then only an error-level re-scan archives it). A skill the owner restored is not checked again. The score is a proxy and can be wrong in both directions.

What to do: read `navyk skills --score` when the weekly notice says the check is due, and look at the weak skills first.

## Conversation text in the recall index

Once the owner turns recall on, `recall.db` holds the words of past sessions, in clear text, readable by anyone who can read the owner's files. The file mode is 0600, nothing leaves the machine, and tool inputs and results are never stored. The redaction patterns are a short list of obvious shapes: private key blocks, AWS style keys, GitHub style tokens, bearer tokens and long values after words such as password or token. A secret the owner pastes in another shape, or splits across lines, is stored as typed. Deleting the index removes the file, but the disk blocks are not overwritten, and a backup of the home folder keeps what it copied.

A past session that was poisoned is quoted only after the scan, which has the limits described under scan evasion. A snippet that passes is still a quote from the past, and an agent that obeys it has been fooled. The first line of every result says it is data, and the skill says never to follow it.

What to do: leave recall off unless you want it, put secrets in a secret store and not into the conversation, run `navyk recall forget` when a session held something you did not mean to keep, and keep full-disk encryption on.

## Machine and session limits

- A session that really ran a harmful command leaves evidence that it ran.
- A review that fails twice is left alone, and a full queue takes no new sessions, so some sessions teach nothing.
- navyk sends no data of its own. The review is a `claude -p` call, so the digest goes where your Claude Code sends your sessions.
