# Hooks reference

Generated from `plugin/hooks/hooks.json` by `scripts/gen_reference.py`. Do not edit by hand.

Every hook runs `python3 -B -I` on a thin entry script in `plugin/bin/`. Every entry script also sets `sys.dont_write_bytecode` before its first navyk import, so no `__pycache__` appears in the installed plugin folder, however the script is started. A hook never fails the session: any error ends in exit code 0, and leaves one line in `logs/hooks.log` with the hook name and the exception type.

| Event | Matcher | Command | Timeout | What it does |
| --- | --- | --- | --- | --- |
| SessionStart | `startup\|resume\|clear\|compact` | `python3 -B -I "${CLAUDE_PLUGIN_ROOT}/bin/session_start.py"` | 10 s | Injects the short navyk rule, shows what the background review did since the last start, runs the probation sweep, drains the review queue, and starts the weekly curator. |
| SessionEnd | all | `python3 -B -I "${CLAUDE_PLUGIN_ROOT}/bin/session_end.py"` | 10 s | Queues the finished session when it had enough tool calls, and starts the background review. When `recall.enabled` is on, it also adds the session to the recall index. |
| Stop | all | `python3 -B -I "${CLAUDE_PLUGIN_ROOT}/bin/checkpoint.py"` | 10 s | Reviews the running session in parts, on by default (`review.mid_session`). |
| PreCompact | all | `python3 -B -I "${CLAUDE_PLUGIN_ROOT}/bin/checkpoint.py"` | 10 s | Reviews the session before a compaction, on by default (`review.mid_session`). |
| UserPromptSubmit | all | `python3 -B -I "${CLAUDE_PLUGIN_ROOT}/bin/prompt_submit.py"` | 10 s | Tells the session about a skill that the background review wrote after the session started, once, as added context for the prompt. Does nothing when there is no new skill. |
