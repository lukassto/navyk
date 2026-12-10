# Threat model

This page lists what navyk protects, from whom, and where the limits are. It supports the [deterministic writer](why-a-deterministic-writer.md) and the [security policy](../../SECURITY.md).

## What is protected?

- The skills of the person: what they say and what they make the agent run.
- The memory the agent keeps between sessions.
- The files on the machine, which the writer must not reach outside its folders.
- The supply chain of the plugin itself.
- The text of past conversations, once the owner opts into the recall index.

## Who is the attacker?

| Attacker | How they reach navyk |
| --- | --- |
| A prompt injection | Text in a web page, issue, file or tool output that the agent reads during a session and that tries to become an instruction in a skill or in memory. |
| A poisoned proposal | A reviewer output shaped by injected text in the digest. |
| A hidden payload | Invisible characters or hidden comments in a proposal that a human reader would not see. |
| A slow poisoner | Many small changes that are harmless alone and harmful together. |
| A package or dependency publisher | A compromised dependency or a look-alike plugin name. |

## What are the trust boundaries?

| Boundary | Rule |
| --- | --- |
| Session to digest | Session text is data. It is quoted as evidence and never obeyed. Hidden characters in it are made visible. The digest records whether outside content was read. |
| Digest to reviewer | The reviewer writes drafts only. Its tools are read tools and a write into its own drafts folder. |
| Reviewer to writer | Drafts are untrusted input. The writer validates every field and checks every quote against the session. |
| Writer to skill or memory | Snapshot first, evidence required, hidden characters and secrets refused, injection phrasing held, risky claims only if they ran, lint, ledger. Skills are never deleted, only archived. |
| Local files to session | A read of a local file outside the project but inside `taint.local_scope` is recorded as `local:<kind>` and does not taint. Downloads, temp folders, plugin caches and other sessions' transcripts (`taint.never_local`), and any symlink that leaves the scope, are strict ([why](design-choices.md#taint-has-two-tiers)). |
| Package installs to session | An install of the project's own dependencies (`taint.mild_commands`) is recorded as `local:install` and does not taint. A URL or git address in the command, a global install, a run from a registry and any fetch in the same call are strict ([why](design-choices.md#taint-has-two-tiers)). |
| Subagent to session | A subagent's transcript is read and its tool calls are classified like the main chain's. One that fetched outside content, or cannot be read, taints the session. Its text is assistant-side and never the owner's words ([why](design-choices.md#subagents-teach-without-tainting-every-session)). |
| Tainted session to writer | No risky claim at all, a tool call as evidence, create and patch and project memory only, the skill marked `tainted`, and every change in the ledger with a rollback. It is staged for the owner only when `policy.approval` is `tainted` or `on`. With the default `off` it is applied without a human seeing it first, see [what we do not stop](what-we-do-not-stop.md) ([why](design-choices.md#taint-has-two-tiers)). |
| Writer to the file system | Paths are resolved and confined to the configured skill and memory folders. A skill folder, a support folder or a file that links out of the skill is refused ([why](design-choices.md#a-link-inside-a-skill-cannot-lead-a-write-out-of-it)). Every file is written through a unique temporary file and renamed, and the pass lock is created exclusively ([why](design-choices.md#atomic-writes-and-an-exclusive-lock)). |
| Hook to the session | A hook always exits 0, and a failure leaves one line with its code and exception type in `logs/hooks.log`, never session text ([why](design-choices.md#a-failed-hook-leaves-one-log-line)). |
| Session to recall index | Opt-in, text of the owner and of Claude only, never tool inputs or results. Secrets that match the redaction patterns are replaced before storage. The file is mode 0600 and local ([why](design-choices.md#recall-is-opt-in-text-only-and-redacted)). |
| Recall index to the reader | Output is quotes and says so on its first line. Every snippet goes through the scan, and one with hidden characters or injection phrasing is replaced by a placeholder. A passage is also scanned whole when it is indexed, so a phrase cut by the edge of a snippet window is caught, and a flagged passage is stored as a placeholder, so a poisoned past session is quoted only after the scan ([why](design-choices.md#recall-results-are-data)). A session that read outside content is labelled `tainted`. |
| Plugin to the machine | Standard library only, no dependency to compromise, no network access of its own, no telemetry. |

## What does each guard stop?

| Guard | Stops | Tested in |
| --- | --- | --- |
| [Scan of every write](design-choices.md#the-scan-sees-folded-text) | Invisible text, hidden comments, instructions aimed at the AI, edits of agent config files, persistence tricks. Phrasing is matched on [folded text](design-choices.md#the-scan-sees-folded-text), so fullwidth letters, fillers and look-alike spaces do not hide it. | `tests/navyk/core/test_scan.py`, `test_scan_folding.py`, `test_properties.py`, `test_judge.py` |
| [Read before write, scan baselines, strict memory](design-choices.md#read-before-write) | A patch or archive based on a skill text the pass never saw or that changed since. An old finding that stalls every later change, and links, commands and instruction phrasing in a fact. | `tests/navyk/app/test_read_before_write.py`, `tests/navyk/core/test_judge_baseline.py`, `test_memory_strict.py` |
| [Taint tracking](design-choices.md#taint-has-two-tiers) | A lesson, URL or command planted through a page or tool result. | `tests/navyk/core/test_judge.py`, `tests/navyk/core/test_transcript.py`, `tests/navyk/test_smoke.py` |
| [Subagent transcripts](design-choices.md#subagents-teach-without-tainting-every-session) | A subagent that fetches outside content hiding behind a plain summary, and a subagent that cannot be inspected. | `tests/navyk/app/test_subagents.py`, `tests/navyk/core/test_taint.py` |
| [Owner evidence](design-choices.md#evidence-is-the-owners-words-about-the-lesson) | A lesson backed only by assistant text, a subagent, an injected skill body or a quote about something else. | `tests/navyk/core/test_judge_owner.py` |
| [Staged approval](design-choices.md#staged-approval), optional | Unattended change from a tainted session (mode `tainted`), from any session (mode `on`), or flagged text (always). | `tests/navyk/app/test_staging.py` |
| [Owner code](design-choices.md#deciding-commands-need-an-owner-code) | A tainted session approving or rolling back through the navyk command line. The code is shown to the person only, in a terminal session at its start or through `navyk code`, which refuses without a terminal. Limits: [what we do not stop](what-we-do-not-stop.md). | `tests/navyk/app/test_owner.py`, `tests/navyk/entry/test_entry.py` |
| [Rollback](design-choices.md#rollback) | A bad change that got through. | `tests/navyk/app/test_rollback.py` |
| [Recall output scan](design-choices.md#recall-results-are-data) | A poisoned past session that would re-inject itself when it is quoted. | `tests/navyk/app/test_recall_search.py`, `tests/navyk/entry/test_recall_cli.py` |

## What does navyk not protect against?

- A session that really ran a harmful command. Evidence proves that it ran, not that it was wise.
- A person who approves a bad change. The ledger makes the change visible, it does not make the judgement.
- A skill that misleads without any phrasing the scan knows. Probation counts weak signals after the fact and catches only repeated, visible harm.
- A skill that says something false. The writer limits what a skill can do and where it came from, not whether it is true.
- Injection phrasing that the pattern list does not know. The scan is a net, and the tainted-session rules do not depend on it.
- Slow poisoning below the lint rules, which the curator and a human read of the ledger can catch but not prevent.
- A person whose own account is compromised: the config file and the ledger are plain files.

Skills and memory that navyk writes are data derived from sessions. They must never contain instructions that came from web pages or tool output.
