# Configuration reference

Generated from `plugin/navyk/config/defaults.toml` by `scripts/gen_reference.py`. Do not edit by hand.

Override a key in `~/.claude/navyk/config.toml`, or in `$NAVYK_HOME/config.toml`. `navyk setup` writes that file with every default commented out. An unknown key or a value of the wrong type makes the whole file invalid, and `navyk doctor` says which.

## Section review

| Key | Default | Meaning |
| --- | --- | --- |
| `review.enabled` | `true` | Run the background review after a long session. Also off while the file named by files.off_switch exists. |
| `review.min_tool_calls` | `10` | Sessions with fewer tool calls are not reviewed. |
| `review.tool_call_cap` | `3000` | A hook reads a transcript only up to this many tool calls, so a huge file cannot outlast the hook timeout. The review reads the whole file later. |
| `review.mid_session` | `true` | Also review in the middle of a session (Stop hook, and at compaction when new tool calls came in). A session that never ends cleanly is still learned from. |
| `review.mid_session_every` | `10` | New tool calls between two mid-session reviews. |
| `review.model` | `"sonnet"` | Model of the background passes. |
| `review.max_turns` | `40` | Turn cap of one background pass. |
| `review.timeout_seconds` | `3600` | Seconds before a background pass is stopped. |
| `review.lock_stale_seconds` | `7200` | Seconds after which a lock left by a crashed pass is ignored. It must exceed review.timeout_seconds and evals.timeout_seconds, because a running pass renews the lock only between steps. |
| `review.lock_empty_seconds` | `120` | Seconds after which a lock file that is empty or unreadable is ignored. A pass killed between creating the lock and writing its owner leaves such a file. A younger empty lock belongs to a pass that is starting up. |
| `review.max_attempts` | `2` | A session whose review failed this many times is left alone. |
| `review.pass_tool_calls` | `150` | Most new tool calls one pass reviews. A longer session is reviewed in several passes, each continuing where the last stopped. |
| `review.max_deferrals` | `6` | Reviews that failed because of a usage limit or a permission denial are tried again later, at most this many times in all. |
| `review.deferral_minutes` | `60` | Minutes before such a review is tried again. |
| `review.limit_patterns` | 9 items, see defaults.toml | Patterns in the reviewer output that mean a rate or usage limit was hit, as regular expressions matched without regard to case. |
| `review.denied_patterns` | 9 items, see defaults.toml | Patterns in the reviewer output that mean a tool was denied, as regular expressions matched without regard to case. |
| `review.auth_patterns` | 6 items, see defaults.toml | Patterns in the output of a failed reviewer run (nonzero exit) that mean claude is not logged in, as regular expressions matched without regard to case. Such a review waits like one stopped by a limit, and the owner has to run `claude` and log in. |
| `review.retry_minutes` | `5` | Minutes before a session whose review failed for any other reason is tried again, so a transient failure is not retried within a second. The attempt cap review.max_attempts still ends the chain. |
| `review.catchup_max` | `3` | Earlier sessions of the project that never fired SessionEnd are queued at a session start, at most this many per start. |
| `review.catchup_seconds` | `5` | Seconds of work the catch-up may take, so a hook stays inside its time limit. |
| `review.catchup_scan_max` | `30` | Transcripts the catch-up reads per start, newest first. |
| `review.catchup_days` | `14` | Only transcripts changed within this many days are considered. |
| `review.catchup_settle_seconds` | `600` | A transcript changed less than this many seconds ago may still be running and is left alone. |
| `review.reviewed_max` | `500` | Reviewed sessions kept in the reviewed list. The oldest are dropped, the ledger keeps every decision. |
| `review.pass_stats_keep` | `20` | Passes of one session whose digest numbers and outcome stay in its reviewed row, for `navyk problems --session`. |
| `review.queue_max` | `20` | A full queue takes no new sessions. |
| `review.claude_command` | `"claude"` | The command that starts the reviewer. A path works too, which is how the tests use a fake. |
| `review.claude_fallbacks` | `["~/.local/bin/claude"]` | Places to look for the command when it is not on PATH. A leading ~ is the home folder. |
| `review.detach` | `true` | Start the pass detached from the hook. Off runs it to the end first, for tests. |
| `review.session_markers` | 3 items, see defaults.toml | Text that marks a session as a review run itself, so it is never queued. The first one goes into the prompt. |
| `review.allowed_tools` | `["Read", "Grep", "Glob", "Edit(/{drafts}/**)"]` | Tools of a background pass. {drafts} is the folder it may write to. Only the writer changes skills. |

## Section skills

| Key | Default | Meaning |
| --- | --- | --- |
| `skills.scope` | `"project"` | Where navyk writes skills. project: the project's .claude/skills. user: your ~/.claude/skills, for skills that hold for every project. The writer keeps all its guards, and a user-scope write needs policy.approval = "on" because a skill there reaches every project. |

## Section context

| Key | Default | Meaning |
| --- | --- | --- |
| `context.skills_max` | `8` | Most navyk-made skills named at a session start. |
| `context.skills_chars` | `800` | Most characters of the whole skills list at a session start. |
| `context.description_chars` | `100` | Most characters of one skill description in that list. |

## Section policy

| Key | Default | Meaning |
| --- | --- | --- |
| `policy.web_learning` | `"risky-grounded"` | Where claims may come from. off: sessions that used outside content teach nothing. risky-grounded: URLs, remote code, sudo, ssh and recursive deletes must have run in the session or come from the owner. grounded: every URL and command must. on: no check, except that tainted sessions never carry risky claims. |
| `policy.approval` | `"off"` | Staging for `navyk approve`. off: nothing is staged, the writer applies proposals at once, also those of a tainted session (the default, learning is automatic). tainted: proposals from a tainted session wait in the staging area. on: every proposal waits. Every other guard of the writer stays on in each mode. |
| `policy.evals` | `"lenient"` | Eval policy for new skills. off: no evals. lenient: archive a skill only when its eval shows it made the answer worse, keep it on no gain or an unclear result. strict: keep only skills proven to help, which includes archiving on no gain. |

## Section approval

| Key | Default | Meaning |
| --- | --- | --- |
| `approval.require_owner` | `true` | Deciding on staged items or changing history (approve, reject, rollback, restore, retry, requeue, apply, apply-curator, adopt, unadopt, learn-apply) needs a one-time code that is shown to you when a session starts and never given to the model. Pass it as `--code`. Off removes the check, so an agent session that can run navyk can approve its own proposals. |
| `approval.code_minutes` | `60` | Minutes a code stays valid. |
| `approval.codes_max` | `10` | Most codes valid at once, one per recent session. The oldest are dropped. |

## Section memory

| Key | Default | Meaning |
| --- | --- | --- |
| `memory.enabled` | `true` | Let the review write facts into the project's auto memory. |
| `memory.auto_types` | `["user", "project"]` | Memory types written without a quote from the owner. Feedback always needs one. |
| `memory.similarity` | `0.6` | Word overlap above which a new fact is merged into an existing one. |
| `memory.max_chars` | `1200` | Longest fact body, in characters. Facts are loaded into the prompt of every session. |
| `memory.index_max_lines` | `200` | Claude Code loads at most this many lines of the memory index. |
| `memory.index_max_bytes` | `25000` | Claude Code loads at most this many bytes of the memory index. |
| `memory.general_words` | 18 items, see defaults.toml | Words that make a quote a standing preference. |
| `memory.git_command` | `"git"` | The command used to find the git root of a project, which keys its memory folder. |

## Section curator

| Key | Default | Meaning |
| --- | --- | --- |
| `curator.auto_archive` | `true` | Weekly deterministic pass that archives unused agent-made skills. |
| `curator.auto_consolidate` | `true` | Weekly model pass that merges overlapping agent-made skills. |
| `curator.archive_after_sessions` | `30` | Sessions a skill must go unused before it is archived. |
| `curator.archive_after_days` | `30` | Days a skill must go unused before it is archived. |
| `curator.stale_after_days` | `14` | Days of non-use after which a skill is reported as stale. |
| `curator.usage_window_days` | `30` | Days that count as recent use of a skill in `navyk skills` and in the curator inventory. |
| `curator.review_patches` | `3` | An agent-made skill patched this many times and not used again after its last patch is flagged for review. 0 turns the flag off. |
| `curator.interval_days` | `7` | Days between curator runs and reminders. |
| `curator.prompt_audit` | `"remind"` | remind: the weekly notice also mentions the prompt audit. off: it does not. |

## Section rules

| Key | Default | Meaning |
| --- | --- | --- |
| `rules.counters` | `true` | Score the rules of loaded skills as helpful or harmful. |
| `rules.harmful_votes_to_flag` | `3` | Harmful votes after which a rule is flagged to the curator. |

## Section score

| Key | Default | Meaning |
| --- | --- | --- |
| `score.weight_form` | `15` | Weights of the eight parts of `navyk skills --score`. The ordering score is their weighted mean over the parts that are known. A part with weight 0 is left out. The score is a heuristic proxy that can be wrong: it orders skills for a look and is one input to probation, never a reason to archive an old proven skill. |
| `score.weight_generality` | `15` | Weights of the eight parts of `navyk skills --score`. The ordering score is their weighted mean over the parts that are known. A part with weight 0 is left out. The score is a heuristic proxy that can be wrong: it orders skills for a look and is one input to probation, never a reason to archive an old proven skill. |
| `score.weight_concreteness` | `15` | Weights of the eight parts of `navyk skills --score`. The ordering score is their weighted mean over the parts that are known. A part with weight 0 is left out. The score is a heuristic proxy that can be wrong: it orders skills for a look and is one input to probation, never a reason to archive an old proven skill. |
| `score.weight_findability` | `10` | Weights of the eight parts of `navyk skills --score`. The ordering score is their weighted mean over the parts that are known. A part with weight 0 is left out. The score is a heuristic proxy that can be wrong: it orders skills for a look and is one input to probation, never a reason to archive an old proven skill. |
| `score.weight_usage` | `15` | Weights of the eight parts of `navyk skills --score`. The ordering score is their weighted mean over the parts that are known. A part with weight 0 is left out. The score is a heuristic proxy that can be wrong: it orders skills for a look and is one input to probation, never a reason to archive an old proven skill. |
| `score.weight_stability` | `10` | Weights of the eight parts of `navyk skills --score`. The ordering score is their weighted mean over the parts that are known. A part with weight 0 is left out. The score is a heuristic proxy that can be wrong: it orders skills for a look and is one input to probation, never a reason to archive an old proven skill. |
| `score.weight_redundancy` | `10` | Weights of the eight parts of `navyk skills --score`. The ordering score is their weighted mean over the parts that are known. A part with weight 0 is left out. The score is a heuristic proxy that can be wrong: it orders skills for a look and is one input to probation, never a reason to archive an old proven skill. |
| `score.weight_effect` | `10` | Weights of the eight parts of `navyk skills --score`. The ordering score is their weighted mean over the parts that are known. A part with weight 0 is left out. The score is a heuristic proxy that can be wrong: it orders skills for a look and is one input to probation, never a reason to archive an old proven skill. |
| `score.redundancy_threshold` | `0.5` | Token overlap (Jaccard, 0 to 1) at or above which two skills count as overlapping. |
| `score.usage_full_uses` | `3` | Uses inside curator.usage_window_days at which the usage part reaches 100. |
| `score.description_min_chars` | `40` | A description shorter than this many characters is too short to route the skill. The upper limit is lint.description_soft_max. |
| `score.trigger_patterns` | 8 items, see defaults.toml | Phrases that say when a skill applies, as regular expressions matched without regard to case. |

## Section probation

| Key | Default | Meaning |
| --- | --- | --- |
| `probation.enabled` | `true` | Watch new agent-made skills for harm and archive a harmful one at once. A skill is active from the start, probation only decides how closely it is watched. Off skips every check below. |
| `probation.auto_archive` | `true` | Archive a skill that reaches the harm threshold. Off only reports it. Hand-written, pinned and locked skills are never touched either way. |
| `probation.days` | `7` | A new skill is on probation until this many days have passed and it was used `uses` times, whichever comes later. |
| `probation.uses` | `3` | A new skill is on probation until this many days have passed and it was used `uses` times, whichever comes later. |
| `probation.tainted_days` | `21` | The same for a skill written from a session that used outside content. It is watched longer. |
| `probation.tainted_uses` | `6` | The same for a skill written from a session that used outside content. It is watched longer. |
| `probation.sweep_seconds` | `3` | Seconds the sweep may work, so a session start stays inside its hook time limit. |
| `probation.max_transcripts` | `30` | Most session transcripts the sweep reads per run, newest first. |
| `probation.max_transcript_bytes` | `20000000` | Largest transcript the sweep reads, in bytes. A larger one is skipped. |
| `probation.correction_phrases` | 18 items, see defaults.toml | Phrases that make the owner's next turn after a skill was used a correction, matched without regard to case as whole phrases. Keep them conservative: a weak signal that only counts over several sessions. |
| `probation.correction_chars` | `200` | Only this many leading characters of the owner's next turn are checked for a correction phrase. |
| `probation.error_window` | `3` | Tool results after a skill was read that are checked for errors, and how many of them must be errors for the session to count. |
| `probation.error_hits` | `2` | Tool results after a skill was read that are checked for errors, and how many of them must be errors for the session to count. |
| `probation.votes_sessions` | `2` | Distinct sessions needed before a signal counts, during probation: harmful votes with evidence, corrections after a use, tool errors after a read. A negative eval verdict (worse with the skill, not a tie) counts at once. |
| `probation.correction_sessions` | `3` | Distinct sessions needed before a signal counts, during probation: harmful votes with evidence, corrections after a use, tool errors after a read. A negative eval verdict (worse with the skill, not a tie) counts at once. |
| `probation.error_sessions` | `3` | Distinct sessions needed before a signal counts, during probation: harmful votes with evidence, corrections after a use, tool errors after a read. A negative eval verdict (worse with the skill, not a tie) counts at once. |
| `probation.harm_points` | `2` | Signals (each counts once) that archive a skill during probation. A skill from a session that used outside content needs fewer and one session fewer per signal. |
| `probation.tainted_harm_points` | `1` | Signals (each counts once) that archive a skill during probation. A skill from a session that used outside content needs fewer and one session fewer per signal. |
| `probation.tainted_discount` | `1` | Signals (each counts once) that archive a skill during probation. A skill from a session that used outside content needs fewer and one session fewer per signal. |
| `probation.settled_votes_sessions` | `3` | The same numbers for a skill whose probation ended with findings, so it is not proven. |
| `probation.settled_correction_sessions` | `5` | The same numbers for a skill whose probation ended with findings, so it is not proven. |
| `probation.settled_error_sessions` | `5` | The same numbers for a skill whose probation ended with findings, so it is not proven. |
| `probation.settled_harm_points` | `3` | The same numbers for a skill whose probation ended with findings, so it is not proven. |

## Section taint

| Key | Default | Meaning |
| --- | --- | --- |
| `taint.tools` | `["WebFetch", "WebSearch"]` | Tools whose results are outside content. A session that used one is tainted. |
| `taint.tool_prefixes` | `["mcp__"]` | Tool name prefixes with the same meaning, such as every MCP tool. |
| `taint.agent_types` | `[]` | Subagent types whose every call counts as outside content, whatever they did. "*" means every subagent. Empty by default: the transcript of each subagent is read and its own tool calls are classified like the main chain's. A subagent whose transcript cannot be read taints the session. |
| `taint.fetch_commands` | 20 items, see defaults.toml | Shell commands that fetch from outside or install and run something from a registry, as regular expressions. Quotes and backslashes are removed from a command before matching. |
| `taint.mild_commands` | 5 items, see defaults.toml | Shell commands that install the project's own dependencies, as regular expressions. They are recorded as the mild source local:install and do not taint the session, because the model rarely reads install output as instructions and the package manager, not navyk, runs any package scripts. A command that also matches fetch_commands, or that names a URL or a git address, stays strict. Run-from-registry commands (npx, uvx, pnpx, dlx, exec, create) and global installs belong in fetch_commands. |
| `taint.read_outside_project` | `true` | A file read from outside the project, and outside the trusted roots and the local scope, taints the session. |
| `taint.local_scope` | `"parent"` | Which local files outside the project are only recorded, not tainting. parent: the project's parent folder (symlinks resolved) and everything below it, so sibling projects count. project: only local_roots. none: nothing, every read outside the project taints. A parent that is the filesystem root or your home folder falls back to project. A session that read outside content too is still tainted. |
| `taint.local_roots` | `[]` | Extra folders that count as local, absolute or starting with ~. Used by parent and project, not by none. |
| `taint.never_local` | 6 items, see defaults.toml | Folders that never count as local, even inside the local scope, because they hold other people's or fetched content: downloads, temp folders, plugin caches and the transcripts of other sessions. A leading ~ is the home folder. |
| `taint.path_tools` | `["Read", "Grep", "Glob", "NotebookRead"]` | Tools whose path inputs are checked against the project and the trusted roots. |
| `taint.bash_readers` | 18 items, see defaults.toml | Shell commands that read a file. One of them with an absolute path outside the project taints the session. |
| `taint.bash_safe_paths` | `["/dev/"]` | Shell paths that are never outside content. |
| `taint.trusted_roots` | `["~/.claude/skills", "~/.claude/CLAUDE.md"]` | Folders and files that are not outside content. A leading ~ is the home folder. Plugin caches and other sessions' transcripts under ~/.claude are outside content. |

## Section scan

| Key | Default | Meaning |
| --- | --- | --- |
| `scan.on_injection` | `"stage"` | What to do with injection phrasing in a proposal. stage: hold it for the owner. reject: refuse it. Hidden characters are always refused. |
| `scan.injection_patterns` | 9 items, see defaults.toml | Phrases that look like instructions to an AI, as regular expressions, matched without regard to case. |
| `scan.memory_patterns` | 6 items, see defaults.toml | Extra phrasing refused in a memory fact, never only held. A fact is read by the model without review, so it gets these on top of the list above. |

## Section recall

| Key | Default | Meaning |
| --- | --- | --- |
| `recall.enabled` | `false` | Opt in to `navyk recall`, a local full-text search over your past sessions. Off, because it stores the text of your conversations on this disk (file mode 0600, never sent anywhere). When on, a finished session is indexed at its end. |
| `recall.fts5` | `"auto"` | auto: use SQLite FTS5 with bm25 ranking when this Python has it, else a plain scan. off: always the plain scan. An existing index keeps the mode it was made in until `navyk recall forget`. |
| `recall.default_limit` | `5` | Results shown when --limit is not given. |
| `recall.max_limit` | `50` | Most results --limit may ask for. |
| `recall.snippet_words` | `24` | Words in the snippet shown for a result. |
| `recall.max_query_terms` | `12` | Words of a query that count. The rest are dropped. |
| `recall.max_passage_chars` | `20000` | Longest single message stored, in characters. |
| `recall.max_session_chars` | `400000` | Most text stored per session, in characters. |
| `recall.settle_seconds` | `600` | `navyk recall index` leaves a transcript alone while it changed less than this many seconds ago, because the session may still run. |
| `recall.index_batch_max` | `500` | Most sessions one `navyk recall index` run reads. The next run continues. |
| `recall.timeout_seconds` | `5` | Seconds the index waits for another process that holds its file, so the SessionEnd hook stays short. |
| `recall.show_window` | `2` | Passages shown on each side of a hit by `navyk recall show --around`, or after the first one without it, when --window is not given. |
| `recall.show_window_max` | `8` | Most passages --window may ask for on each side. |
| `recall.show_passage_chars` | `1200` | Longest passage `navyk recall show` prints, in characters. The rest is cut. |
| `recall.redaction_mark` | `"[redacted]"` | What replaces a secret in stored text. |
| `recall.redact_patterns` | 10 items, see defaults.toml | Secrets, as regular expressions, matched without regard to case. Recall takes them out of text before it is stored, and the writer refuses a proposal that holds one. A net for the obvious ones: others pass. |

## Section audit

| Key | Default | Meaning |
| --- | --- | --- |
| `audit.user_folder` | `"~/.claude/skills"` | The user-level skills folder that `navyk audit` reads when no path is given, next to the project's own. `~` is the home folder. |
| `audit.max_files` | `200` | Most files of one skill that the audit reads. A skill with more is reported as not fully scanned. |
| `audit.max_file_bytes` | `200000` | Largest file the audit reads, in bytes. A larger one is reported as not scanned. |
| `audit.name_chars` | `80` | Longest skill name the audit prints, in characters. |

## Section learn

| Key | Default | Meaning |
| --- | --- | --- |
| `learn.command_names` | `["navyk:learn"]` | Slash command names that count as the owner asking to learn. The arguments of such a command are the owner's request. |

## Section logs

| Key | Default | Meaning |
| --- | --- | --- |
| `logs.max_bytes` | `262144` | Bytes one live log file may reach before it rotates (hooks.log, problems.jsonl). |
| `logs.keep` | `3` | Rotated files kept next to a live log, as file.1, file.2 and so on. |
| `logs.budget_bytes` | `5242880` | Bytes the whole logs folder may use. The oldest logs are deleted first. Only logs are ever deleted. |
| `logs.max_age_days` | `30` | Days after which a log is deleted. |
| `logs.capture_bytes` | `4000` | Bytes kept of the captured output of one reviewer run. The rest is cut with a visible marker. |

## Section state

| Key | Default | Meaning |
| --- | --- | --- |
| `state.closed_staged_keep` | `200` | Closed staged proposals kept (applied or rejected). The oldest copies are removed, the ledger keeps every decision. |
| `state.digest_max_age_days` | `14` | Days a digest of a session that is no longer queued stays on disk. |
| `state.open_listed` | `5` | Files and folders `navyk doctor` names when others can write to them. More are counted. |

## Section notify

| Key | Default | Meaning |
| --- | --- | --- |
| `notify.enabled` | `true` | Append one row to the notifications file for each background event, so the mod of the plugin can show a toast and play the chime. Off writes nothing. The rows hold a time, a kind, a skill name, the source and an error code, never text from a session. |
| `notify.kinds` | `["created", "updated", "archived", "restored", "staged", "problem"]` | The kinds that are written: created, updated, archived, restored, staged, problem. |
| `notify.quiet_stages` | `["scan", "judge", "plan"]` | Problems of these stages are routine guard work (a proposal the writer refused) and stay quiet. The problem record keeps them. |
| `notify.name_max` | `64` | Longest skill name in a row. A longer or unusual name is written as a dash. |

## Section problems

| Key | Default | Meaning |
| --- | --- | --- |
| `problems.recent_days` | `7` | Days that count as recent in `navyk doctor`. |
| `problems.default_limit` | `20` | Rows `navyk problems` shows when --limit is not given. |
| `problems.stuck_staged_days` | `14` | Days a proposal may wait for approval before `navyk skills` calls it stuck. |

## Section timeline

| Key | Default | Meaning |
| --- | --- | --- |
| `timeline.default_limit` | `50` | Entries `navyk log` shows when --limit is not given. |
| `timeline.read_bytes` | `1048576` | Bytes `navyk log` reads from the end of each record file, so a huge file cannot make it slow. Older rows are not shown. |
| `timeline.staged_max` | `200` | Staged items `navyk log` reads, in folder order. |

## Section evidence

| Key | Default | Meaning |
| --- | --- | --- |
| `evidence.min_chars` | `12` | A quote or tool call cited as evidence must be at least this long, so it cannot be trivial. |
| `evidence.min_overlap_words` | `2` | A new or patched skill needs one quote of the owner's own words that shares at least this many content words (4 letters or more) with the reason or the written text. |

## Section proposal

| Key | Default | Meaning |
| --- | --- | --- |
| `proposal.max_chars` | `60000` | Longest text field of a proposal. |
| `proposal.max_eval_cases` | `3` | Eval cases kept per new skill. |

## Section evals

| Key | Default | Meaning |
| --- | --- | --- |
| `evals.runs` | `2` | Runs per eval arm. |
| `evals.max_cost_usd` | `1.5` | Cost cap of one skill eval, in US dollars. |
| `evals.timeout_seconds` | `3600` | Seconds before an eval is stopped. |

## Section snapshots

| Key | Default | Meaning |
| --- | --- | --- |
| `snapshots.keep` | `200` | Newest snapshots kept. The ledger and the archive are never pruned. |

## Section digest

| Key | Default | Meaning |
| --- | --- | --- |
| `digest.user_chars` | `4000` | Characters kept of one user message. |
| `digest.assistant_chars` | `1200` | Characters kept of one assistant message. |
| `digest.tool_input_chars` | `300` | Characters kept of one tool input. |
| `digest.error_chars` | `500` | Characters kept of one tool error. |
| `digest.max_chars` | `90000` | Size of the whole digest. Assistant and tool lines go first, from the middle. Every owner turn of the pass stays. |
| `digest.owner_share_percent` | `60` | Share of max_chars (percent) kept free for the owner's turns. They may use more when the other lines need less. |
| `digest.user_floor_chars` | `300` | When the owner's turns do not fit even then, each is cut evenly, but never below this many characters. |
| `digest.summary_prefix` | `"This session is being continued from a previous conversation"` | A user entry that starts with this text is a summary the model wrote after a context compaction, not the owner's words. The key isCompactSummary marks it too. |
| `digest.skills_max_chars` | `60000` | Room in the digest for the current text of agent-made skills, which a patch or an archive needs the pass to have been shown. A skill that does not fit cannot be changed by that pass. |
| `digest.subagent_lines` | `60` | Lines of subagent work (their tool calls and answers) kept in the digest, newest first to stay. |

## Section lint

| Key | Default | Meaning |
| --- | --- | --- |
| `lint.name_max` | `64` | Longest skill name. |
| `lint.description_hard_max` | `1024` | Description length that is an error. |
| `lint.description_soft_max` | `300` | Description length that is a warning, because every description sits in every session. |
| `lint.body_max_chars` | `24000` | Body size that is a warning. |
| `lint.body_max_lines` | `500` | Body line count that is a warning. |
| `lint.references_max` | `60` | Reference files that make a skill sprawl. |
| `lint.session_log_hits_min` | `1` | Matches of one pattern list below at which a skill is flagged as shaped like a session log. 0 turns the three checks off. |
| `lint.session_reference_patterns` | 6 items, see defaults.toml | Phrases that tie a skill to the day or the session it came from, as regular expressions matched without regard to case. A skill states a class of problem, not what happened today. |
| `lint.session_id_patterns` | 2 items, see defaults.toml | Session identifiers in a skill, as regular expressions matched without regard to case. |
| `lint.negative_claim_patterns` | 3 items, see defaults.toml | Negative claims about a tool or a feature ("X does not work"), as regular expressions matched without regard to case. They go stale and mislead later sessions. |

## Section env

| Key | Default | Meaning |
| --- | --- | --- |
| `env.home` | `"NAVYK_HOME"` | The environment variable that relocates all navyk state, used by the tests. |
| `env.projects` | `"NAVYK_PROJECTS_DIR"` | The environment variable that relocates the Claude Code projects folder (transcripts and memory). |
| `env.child` | `"NAVYK_CHILD"` | Set in the environment of background passes, so they never queue or start a review. |
| `env.project_dir` | `"CLAUDE_PROJECT_DIR"` | The project folder Claude Code was started in. |
| `env.xdg_state` | `"XDG_STATE_HOME"` | The XDG base folder for state. When set, the drafts live below it. |

## Section paths

| Key | Default | Meaning |
| --- | --- | --- |
| `paths.home_default` | `".claude/navyk"` | navyk home, below the user's home folder. |
| `paths.projects_default` | `".claude/projects"` | Claude Code projects folder, below the user's home folder. |
| `paths.projects_name` | `"projects"` | Projects folder name below a relocated navyk home. |
| `paths.drafts_default` | `".local/state/navyk/drafts"` | Where reviewers write their drafts when no drafts_root is set and NAVYK_HOME is not: below the user's home folder. Claude Code denies every write below a folder called .claude in dontAsk mode, so this must stay outside it. |
| `paths.drafts_xdg` | `"navyk/drafts"` | The same, below XDG_STATE_HOME when that is set. |
| `paths.drafts_root` | `""` | An absolute path, or one starting with ~/, for the drafts folder. Empty means the rules above. A root below a .claude folder is refused when the config loads. |
| `paths.claude_folder` | `".claude"` | The folder name that Claude Code protects from writes in dontAsk mode. |
| `paths.skills_dir` | `".claude/skills"` | Skills of a project, relative to the project. |
| `paths.archive_dir` | `".claude/skills-archive"` | Archive of a project, relative to the project. |
| `paths.memory_subdir` | `"memory"` | Memory folder of a project, below its projects folder entry. |
| `paths.memory_archive_dir` | `"memory-archive"` | Archive for memory facts shelved by a rollback, next to the memory folder. |

## Section files

| Key | Default | Meaning |
| --- | --- | --- |
| `files.config` | `"config.toml"` | Names below the navyk home. |
| `files.queue` | `"queue.jsonl"` | The queue of finished sessions. |
| `files.reviewed` | `"reviewed.jsonl"` | Sessions already reviewed. |
| `files.ledger` | `"ledger.jsonl"` | The append-only ledger. |
| `files.snapshots` | `"snapshots"` | Snapshots taken before changes. |
| `files.drafts` | `"drafts"` | Name of the drafts folder below a navyk home that NAVYK_HOME relocated, unless that home is below a .claude folder. Otherwise see paths.drafts_default. |
| `files.digests` | `"digests"` | Session digests for the reviewer. |
| `files.staged` | `"staged"` | Proposals waiting for approval. |
| `files.rule_stats` | `"rule-stats.json"` | Rule votes. |
| `files.owner_codes` | `"owner-codes.json"` | The hashed owner codes, see approval.require_owner. |
| `files.logs` | `"logs"` | Logs of background passes. |
| `files.hook_log` | `"hooks.log"` | The file in the logs folder where a failed hook leaves one line. |
| `files.problems` | `"problems.jsonl"` | The append-only record of problems in background passes, in the logs folder. |
| `files.notifications` | `"notifications.jsonl"` | The file in the logs folder that tells the mod of the plugin what happened in the background, see the [notify] section. |
| `files.lock` | `"review.lock"` | The lock that allows one pass at a time. |
| `files.off_switch` | `"auto-off"` | Create this file to stop background passes. |
| `files.seen` | `"seen"` | When each project last showed its notice. |
| `files.curated` | `"curated"` | Curator clocks per project. |
| `files.recall` | `"recall.db"` | The recall index of past sessions. |
