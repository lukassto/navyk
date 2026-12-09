# Threat model

This page lists what navyk protects, from whom, and where the limits are. It supports the [deterministic writer decision](../adr/0006-deterministic-skill-writer.md) and the [security policy](../../SECURITY.md).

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
| Writer to skill or memory | Snapshot first, evidence required, hidden characters and secrets refused, injection phrasing held, risky claims only if they ran, lint, ledger. Nothing is deleted, only archived. |
| Local files to session | A read of a local file outside the project but inside `taint.local_scope` is recorded as `local:<kind>` and does not taint. Downloads, temp folders, plugin caches and other sessions' transcripts (`taint.never_local`), and any symlink that leaves the scope, are strict ([ADR 0037](../adr/0037-learning-is-automatic-by-default-and-taint-has-two-tiers.md)). |
| Package installs to session | An install of the project's own dependencies (`taint.mild_commands`) is recorded as `local:install` and does not taint. A URL or git address in the command, a global install, a run from a registry and any fetch in the same call are strict ([ADR 0042](../adr/0042-installs-of-own-dependencies-are-a-mild-source.md)). |
| Subagent to session | A subagent's transcript is read and its tool calls are classified like the main chain's. One that fetched outside content, or cannot be read, taints the session. Its text is assistant-side and never the owner's words ([ADR 0035](../adr/0035-subagents-teach-without-tainting-every-session.md)). |
| Tainted session to writer | No risky claim at all, a tool call as evidence, create and patch only, the skill marked `tainted`, and every change in the ledger with a rollback. It is staged for the owner only when `policy.approval` is `tainted` or `on`. With the default `off` it is applied without a human seeing it first, see [what we do not stop](what-we-do-not-stop.md) ([ADR 0037](../adr/0037-learning-is-automatic-by-default-and-taint-has-two-tiers.md)). |
| Writer to the file system | Paths are resolved and confined to the configured skill and memory folders. A skill folder, a support folder or a file that links out of the skill is refused ([ADR 0023](../adr/0023-links-at-the-write-boundary.md)). Every file is written through a unique temporary file and renamed, and the pass lock is created exclusively ([ADR 0020](../adr/0020-atomic-writes-and-an-exclusive-lock.md)). |
| Hook to the session | A hook always exits 0, and a failure leaves one line with its code and exception type in `logs/hooks.log`, never session text ([ADR 0021](../adr/0021-a-failed-hook-leaves-a-log-line.md)). |
| Session to recall index | Opt-in, text of the owner and of Claude only, never tool inputs or results. Secrets that match the redaction patterns are replaced before storage. The file is mode 0600 and local ([ADR 0027](../adr/0027-recall-is-opt-in-text-only-and-redacted.md)). |
| Recall index to the reader | Output is quotes and says so on its first line. Every snippet goes through the scan, and one with hidden characters or injection phrasing is replaced by a placeholder. A passage is also scanned whole when it is indexed, so a phrase cut by the edge of a snippet window is caught, and a flagged passage is stored as a placeholder, so a poisoned past session is quoted only after the scan ([ADR 0028](../adr/0028-recall-results-are-data.md)). A session that read outside content is labelled `tainted`. |
| Plugin to the machine | Standard library only, no dependency to compromise, no network access of its own, no telemetry. |

## What does each guard stop?

| Guard | Stops | Tested in |
| --- | --- | --- |
| [Scan of every write](../adr/0009-scan-every-write.md) | Invisible text, hidden comments, instructions aimed at the AI, edits of agent config files, persistence tricks. Phrasing is matched on [folded text](../adr/0019-scan-folds-before-matching.md), so fullwidth letters, fillers and look-alike spaces do not hide it. | `tests/navyk/core/test_scan.py`, `test_scan_folding.py`, `test_properties.py`, `test_judge.py` |
| [Read before write, scan baselines, strict memory](../adr/0029-review-guards-read-before-write-baselines-strict-memory.md) | A patch or archive based on a skill text the pass never saw or that changed since. An old finding that stalls every later change, and links, commands and instruction phrasing in a fact. | `tests/navyk/app/test_read_before_write.py`, `tests/navyk/core/test_judge_baseline.py`, `test_memory_strict.py` |
| [Taint tracking](../adr/0010-taint-tracking.md) | A lesson, URL or command planted through a page or tool result. | `tests/navyk/core/test_judge.py`, `tests/navyk/core/test_transcript.py`, `tests/navyk/test_smoke.py` |
| [Subagent transcripts](../adr/0035-subagents-teach-without-tainting-every-session.md) | A subagent that fetches outside content hiding behind a plain summary, and a subagent that cannot be inspected. | `tests/navyk/app/test_subagents.py`, `tests/navyk/core/test_taint.py` |
| [Owner evidence](../adr/0034-evidence-is-the-owners-words-about-the-lesson.md) | A lesson backed only by assistant text, a subagent, an injected skill body or a quote about something else. | `tests/navyk/core/test_judge_owner.py` |
| [Staged approval](../adr/0011-staged-approval.md), optional | Unattended change from a tainted session (mode `tainted`), from any session (mode `on`), or flagged text (always). | `tests/navyk/app/test_staging.py` |
| [Owner code](../adr/0033-owner-code-for-deciding-commands.md) | A tainted session approving or rolling back through the navyk command line. The code is shown to the person only, in a terminal session at its start or through `navyk code`, which refuses without a terminal. Limits: [what we do not stop](what-we-do-not-stop.md). | `tests/navyk/app/test_owner.py`, `tests/navyk/entry/test_entry.py` |
| [Rollback](../adr/0012-rollback.md) | A bad change that got through. | `tests/navyk/app/test_rollback.py` |
| [Recall output scan](../adr/0028-recall-results-are-data.md) | A poisoned past session that would re-inject itself when it is quoted. | `tests/navyk/app/test_recall_search.py`, `tests/navyk/entry/test_recall_cli.py` |

## What does navyk not protect against?

- A session that really ran a harmful command. Evidence proves that it ran, not that it was wise.
- A person who approves a bad change. The ledger makes the change visible, it does not make the judgement.
- A skill that misleads without any phrasing the scan knows. Probation counts weak signals after the fact and catches only repeated, visible harm.
- A skill that says something false. The writer limits what a skill can do and where it came from, not whether it is true.
- Injection phrasing that the pattern list does not know. The scan is a net, and the tainted-session rules do not depend on it.
- Slow poisoning below the lint rules, which the curator and a human read of the ledger can catch but not prevent.
- A person whose own account is compromised: the config file and the ledger are plain files.

Skills and memory that navyk writes are data derived from sessions. They must never contain instructions that came from web pages or tool output.
