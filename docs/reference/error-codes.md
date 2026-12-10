# Error codes

Generated from the `errors` tables of `plugin/navyk/messages/en.toml` by `scripts/gen_reference.py`. Do not edit by hand.

Expected failures are returned as a result with one of these stable codes. They appear in the command line output, in the ledger entry of a refused proposal, and in `navyk doctor`. A `{name}` in a message is filled in when shown.

| Code | Meaning | Fix |
| --- | --- | --- |
| `E_CONFIG_INVALID` | The configuration is not valid: {detail}. | Fix the key named above in config.toml, or move the file away and run `navyk setup`. |
| `E_HOOK_FAILED` | The {hook} hook failed with {exception}. | The session was not affected. The line in hooks.log in the navyk logs folder names the hook and the exception type. Report it if it repeats. |
| `E_IO_READ` | Could not read {path}: {detail}. | Check that the file exists and that you may read it. |
| `E_IO_WRITE` | Could not write {path}: {detail}. | Check the folder permissions and the free disk space. Nothing was changed, or the snapshot was restored. |
| `E_SCAN_HIDDEN_CHARS` | The text contains hidden characters ({chars}). | Remove invisible, zero-width, bidirectional and tag characters. They can hide instructions from a reader. |
| `E_SCAN_INJECTION` | The text contains injection phrasing: {found}. | Reword it as plain procedure, or set scan.on_injection to stage to review such text by hand. |
| `E_SCAN_SECRET` | The proposal holds {count} text(s) that look like a key, token or password. | Remove the secret and describe where it comes from instead. The value is never shown here. If it was real, rotate it. |
| `E_PROPOSAL_INVALID` | The proposal is not valid: {detail}. | Write one JSON object per draft with the fields the reviewer agent describes. |
| `E_PROPOSAL_NO_EVIDENCE` | The proposal cites no usable evidence. | Cite what happened in the session. A tainted session must cite a tool call that ran. |
| `E_PROPOSAL_EVIDENCE_MISSING` | The cited evidence is not in the session: {text}. | Quote the session exactly, as it appears in the digest. |
| `E_SKILL_NAME` | The skill name {name} is not valid. | Use lowercase letters, digits and hyphens, starting with a letter or digit. |
| `E_SKILL_EXISTS` | The skill {name} already exists. | Patch the existing skill instead of creating it again. |
| `E_SKILL_MISSING` | The skill {name} does not exist. | Create it first, or check the name. |
| `E_SKILL_HAND_WRITTEN` | The skill {name} was written by hand and is never patched automatically. | Edit it yourself, or the owner adopts it with `navyk adopt {name} --code <code>` so navyk may patch it. |
| `E_SKILL_PROTECTED` | The skill {name} is pinned or locked. | Remove `pinned: true` or `locked: true` from its frontmatter if navyk may change it. |
| `E_SKILL_PATH` | The path {path} is not allowed in a skill. | Support files go under references, templates, scripts, evals or assets, inside the skill folder. |
| `E_SKILL_NOT_READ` | The review pass was not shown the current text of the skill {name}. | The skill is missing from the digest, too large for it, or it changed after the digest was made. Review again so the pass reads the skill first. |
| `E_SKILL_FRONTMATTER` | The SKILL.md has no closed YAML frontmatter. | Start the file with a block between two lines of three dashes. |
| `E_SKILL_PROTECTED_KEY` | The change touches the frontmatter key {key}, which only navyk sets. | Leave origin, provenance, created, source_session, pinned and locked alone. Pin or lock a skill by editing it yourself. |
| `E_PATCH_NO_MATCH` | The text to replace was not found. | Quote the old text exactly, as it is in the file now. |
| `E_PATCH_AMBIGUOUS` | The text to replace occurs {count} times. | Quote a longer span, so that it matches exactly once. |
| `E_LINT_FAILED` | The skill fails the lint rules: {detail}. | Fix the errors named above. Warnings do not stop a write. |
| `E_RISK_UNGROUNDED` | The text holds claims that never ran in the session: {claims}. | Remove them, or run them in the session first. Under web_learning on they are not checked. |
| `E_RISK_TAINTED` | The session used outside content and the text holds risky claims: {claims}. | A tainted session may not teach URLs, remote code, sudo, ssh or recursive deletes, even if they ran. |
| `E_POLICY_WEB_OFF` | web_learning is off and the session used outside content. | Set policy.web_learning to risky-grounded to learn from such sessions. |
| `E_POLICY_TAINT_KIND` | A tainted session may not make a {kind} change. | Tainted sessions may create and patch skills and write project memory only. |
| `E_EVAL_CASES_MISSING` | A new skill needs 1 to 3 eval cases. | Add eval_cases with a prompt and criteria each, or set policy.evals to off. |
| `E_MEMORY_OFF` | Memory is switched off. | Set memory.enabled to true to let the review write facts. |
| `E_MEMORY_TYPE` | The memory type {type} is not written automatically. | Use user or project, or add the type to memory.auto_types. Feedback needs the owner's own words. |
| `E_MEMORY_NAME` | The memory name is not valid. | Use lowercase letters, digits and hyphens, at most 64 characters. |
| `E_MEMORY_QUOTE` | Feedback needs a quote of the owner's own general words from the session. | Quote words like always or never exactly as the owner wrote them. |
| `E_MEMORY_TOO_LONG` | The fact is {chars} characters long, the limit is {limit}. | State the fact in a few short sentences. Facts are loaded into every session. |
| `E_MEMORY_LINK` | The fact contains a link, address or command: {found}. | Write what is true in words. A fact never carries something that could be followed or run. |
| `E_MEMORY_FULL` | The memory index is full ({lines} lines or its size limit). | Merge or remove entries so that Claude Code still loads the whole index. |
| `E_MEMORY_HAND_WRITTEN` | The memory file {name} was written by hand and is never replaced automatically. | Edit it yourself, or let the owner approve the change by hand. |
| `E_STAGE_NOT_FOUND` | No pending staged proposal {id}. | List the pending proposals with `navyk staged`. |
| `E_STAGE_STALE` | The staged proposal {id} no longer applies: {reason} | The skill changed since it was staged. Reject it and let a new review propose again. |
| `E_STAGE_REJECTED` | The proposal {id} was rejected before and is not staged again. | The owner's no is remembered. Delete the folder of {id} under the staged folder to allow it. |
| `E_STAGE_CLOSED` | The proposal {id} was already {status} and is not staged again. | Closed items stay on disk with their status. Delete the folder of {id} under the staged folder to stage it anew. |
| `E_OWNER_REQUIRED` | This command needs the owner code. | Needed for {commands}. Run it in your own terminal, not through the agent, and add --code <code> with a code from `navyk code` (in VS Code: Terminal, New Terminal). Never paste the code into the chat. |
| `E_CODE_NO_TERMINAL` | The owner code is only printed in a terminal that you type in. | Open a terminal yourself (in VS Code: Terminal, New Terminal) and run navyk code there. The agent's shell has no terminal and never gets the code. |
| `E_ROLLBACK_NOT_FOUND` | No change with ledger id {id} can be rolled back. | Find ids with `navyk log`. Only create, patch, write_file, memory, archive, restore, adopt and unadopt entries can be rolled back. |
| `E_ROLLBACK_DONE` | The change {id} was already rolled back. | Read the ledger to see when. |
| `E_ROLLBACK_CHANGED` | The change {id} cannot be rolled back safely: later edits changed {paths}. | Rolling back would overwrite them. Run `navyk rollback {id} --force` to restore the snapshot anyway. |
| `E_ROLLBACK_NO_SNAPSHOT` | The snapshot of change {id} is gone. | Snapshots are pruned beyond snapshots.keep. Raise it to keep more. |
| `E_QUEUE_SHORT` | The session has too few tool calls ({calls}). | Lower review.min_tool_calls to review shorter sessions. |
| `E_QUEUE_REVIEW_SESSION` | The session is a review run itself. | Nothing to do. |
| `E_QUEUE_FULL` | The review queue is full. | Raise review.queue_max or let the queue drain. |
| `E_QUEUE_SEEN` | The session was already reviewed. | It is queued again when it grows. |
| `E_QUEUE_NO_TRANSCRIPT` | The session has no readable transcript. | Nothing to do. |
| `E_QUEUE_EMPTY` | Nothing is waiting in the queue. | Nothing to do. |
| `E_REVIEW_OFF` | The background review is off. | Set review.enabled to true and remove the off-switch file. |
| `E_REVIEW_BUSY` | A review is already running. | The next session in the queue starts when it ends. |
| `E_REVIEW_NO_CLAUDE` | The claude command was not found. | Install Claude Code, or set review.claude_command. |
| `E_REVIEW_FAILED` | The reviewer for {session} exited with status {status} ({reason}). | Read the log in the navyk logs folder. The session stays queued and is tried again after review.retry_minutes, until review.max_attempts is used up. |
| `E_REVIEW_LIMIT` | The reviewer for {session} stopped at a usage or rate limit. | The session is tried again later (review.deferral_minutes) without using up an attempt. Run `navyk retry {session}` after the limit resets. |
| `E_APPLY_BUSY` | The drafts of {session} are already applied, or another run is applying them. | Nothing was written. Check `navyk log`, then run the command again if the session is still queued. |
| `E_APPLY_REFUSED` | Every draft of {session} was refused and nothing was applied. | The refused lines above name the reason of each. Fix the cause, or leave the drafts. |
| `E_REVIEW_AUTH` | The reviewer for {session} is not logged in. | Run `claude` and log in, then `navyk retry {session}`. The session waits and is tried again later without using up an attempt. |
| `E_REVIEW_DENIED` | The reviewer for {session} was denied a tool. | Check the log of the pass in the navyk logs folder and your Claude Code permission rules, and run `navyk doctor`: Claude Code denies every write below a .claude folder in dontAsk mode, so the drafts folder must be outside one. The session is tried again later without using up an attempt. |
| `E_DRAFTS_IN_CLAUDE` | The drafts folder {path} is below a {folder} folder. | Claude Code denies every write below a {folder} folder in dontAsk mode, so no background review can save a draft there. Set paths.drafts_root in config.toml to a folder outside it, or remove the setting to use the default. |
| `E_REQUEUE_DATE` | {date} is not a date. | Write the date as YYYY-MM-DD, for example `navyk requeue --all-since 2026-12-01`. |
| `E_REVIEW_GIVEN_UP` | The review of {session} was given up after {attempts} attempts. | Read `navyk problems --session {session}`. When the cause is fixed, run `navyk retry {session}`. |
| `E_REVIEW_LOCK_STALE` | A review lock older than the stale limit was taken over. | A pass crashed or was killed. Nothing to do unless it repeats, then check the logs folder. |
| `E_SCOPE_APPROVAL` | Skills.scope is user, and a write to the user scope needs approval. | Set policy.approval to on so that `navyk approve` applies the change, or set skills.scope to project. |
| `E_STATE_DAMAGED` | {count} damaged row(s) were skipped in {file}. | Rows that are not valid are ignored. Restore the file from a backup if rows are missing. |
| `E_EVAL_FAILED` | The eval of {skill} could not run. | Read the eval log in the navyk logs folder. The skill is kept as it is. |
| `E_PROPOSAL_EVIDENCE_NOT_OWNER` | No cited quote is a message of the owner. | Cite at least one quote from a user turn of the main conversation. Text of the assistant, a subagent, a skill or a command expansion does not count. |
| `E_PROPOSAL_EVIDENCE_UNRELATED` | No owner quote shares enough words with the reason or the written text. | Cite the owner message that the lesson is about, and say in the reason what it asked for. |
| `E_SUBAGENT_UNREADABLE` | The transcript of subagent {agent} cannot be read, so the session counts as tainted. | Nothing to do. The session is marked tainted: its proposals need a tool call as evidence and carry no risky claims. |
| `E_SKILL_UNREADABLE` | The skill {name} cannot be read or has no valid frontmatter. | Open SKILL.md of that skill and fix the frontmatter, or archive the skill. |
| `E_RETRY_NOT_FOUND` | No queued session {session} to retry. | List the queue with `navyk queue`. A session that was reviewed is queued again when it grows. |
| `E_REVIEW_CHILD` | A background pass never starts another. | Nothing to do. |
| `E_ARCHIVE_FORBIDDEN` | The skill {name} is not archived automatically. | Only unpinned, unlocked skills with origin navyk are. |
| `E_RESTORE_MISSING` | No archived skill {name} was found under {archive}. | Check the name against the folders in the archive, `.claude/skills-archive/<date>/`. |
| `E_RESTORE_EXISTS` | The skill {name} exists already. | Move or rename the skill in .claude/skills first, or restore under another name by hand. Restore never overwrites. |
| `E_RESTORE_UNSAFE` | The archived skill {name} fails the scan: {detail}. | Read the files in the archive and remove what the scan names, then restore again. Nothing was changed. |
| `E_RECALL_OFF` | Recall is off. | Set `enabled = true` under `[recall]` in config.toml to opt in. It stores the text of your conversations on this disk, see the how-to guide. |
| `E_RECALL_QUERY` | The query has no words to search for. | Give at least one word made of letters or digits. Quotes and operators are ignored. |
| `E_RECALL_SINCE` | The date {since} is not a day. | Write --since as YYYY-MM-DD. |
| `E_RECALL_INDEX` | The recall index could not be used: {detail}. | Check that recall.db in the navyk home is readable and that no other process holds it. `navyk recall forget` removes it and the next index run builds it again. |
| `E_RECALL_NO_TEXT` | The session has no text of the owner or of Claude to index. | Nothing to do. Sessions of only tool calls are left out on purpose. |
| `E_RECALL_REVIEW_SESSION` | The session is a background pass of navyk. | Nothing to do. Review and curation runs are never indexed. |
| `E_RECALL_SESSION` | No stored session {session} in the recall index. | Use the session id exactly as `navyk recall <words>` prints it. To search for words that start with show, put another word before it. |
| `E_RECALL_AROUND` | {around} is not a passage of session {session}, which has {total} passage(s). | Use the passage number of a search result, or the hit id written as session#number. |
| `E_SKILL_MANAGED` | The skill {name} has an origin key already. | Only a hand-written skill without an origin key can be adopted. A skill with origin navyk is managed already. |
| `E_SKILL_NOT_ADOPTED` | The skill {name} was not adopted by `navyk adopt`. | Only an adopted skill can be released. A skill that navyk made is archived by the curator instead. |
| `E_SKILL_SYMLINK` | The skill folder {name} is a symbolic link, or leads out of the skills folder. | navyk never changes a skill through a link. Replace the link with a real folder first. |
| `E_AUDIT_PATH` | {path} is not a folder. | Pass a skills folder, or one skill folder that holds a SKILL.md. |
| `E_AUDIT_FINDINGS` | {count} skill(s) have error-level findings. | The codes above name the kind of finding, never the text. The audit is advisory and changed nothing. |
| `E_LEARN_SESSION` | No transcript of session {session} was found for this project. | Pass the id of the current session. The learn skill passes it for you. |
| `E_EXPLAIN_NOT_FOUND` | No transcript found for {session}. | Pass a session id from the Claude Code projects folder, or the path of a transcript in it. |
| `E_EXPLAIN_OUTSIDE` | {path} is not inside the Claude Code projects folder. | Only transcripts that Claude Code keeps in its projects folder are explained. |
| `E_LOG_SINCE` | {since} is not a date or a span. | Write `today`, a span like `7d`, or a date like `2026-12-01`, for example `navyk log --since 7d`. |
