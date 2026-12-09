---
name: setup
description: Creates the navyk configuration file with every default commented out and explains the main switches. Use when installing navyk or when the owner asks how to configure it.
disable-model-invocation: true
---

# Set up navyk

1. Run `python3 -I "${CLAUDE_SKILL_DIR}/../../bin/navyk_cli.py" setup`. It creates `~/.claude/navyk/config.toml` (or `$NAVYK_HOME/config.toml`) with every setting commented out. An existing file is never overwritten.
2. Run the same command with `doctor` and show the owner its output. It lists the version, the Python version, the state folder, whether the config is valid, the queue, the last review and pending approvals.
3. Explain the main switches in a few lines, from the output of step 1:
   - `review.enabled`: the background review after long sessions.
   - `policy.approval`: `on` holds every proposal until the owner applies it with `/navyk:approve`. Proposals from sessions that used outside content always wait.
   - `policy.web_learning`: how strictly URLs and commands must have run in the session.
   - `policy.evals`: whether new skills are tested with and without the skill.
   - `memory.enabled`: whether facts about the owner and project are written to auto memory.
4. Tell the owner that `navyk problems` lists what went wrong in a background pass and `navyk retry <session-id>` tries a stuck session again, `navyk explain <session-id>` shows in numbers why a session taught nothing, and `navyk log` shows one timeline of what navyk did today and why it did nothing. `doctor` also created the project's `.claude/skills` folder if it was missing, and says so once.
5. Tell the owner that `docs/reference/config.md` in the navyk repository lists every key, and that the file can be edited by hand at any time.

Do not edit the config file yourself unless the owner asks for a specific change.
