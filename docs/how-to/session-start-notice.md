# The notice at session start

When you start a session, navyk can tell you what its background passes did since your last start in that project. This page lists what the notice can say, where you see it and what to do about each line.

## Where do I see it?

In a terminal session the hook shows it as one message at the top, in the form `Skills: <part> · <part>`. It appears on a fresh start only, not on a resume, `/clear` or a compaction. The message goes to you and does not enter the conversation, so Claude does not read it.

The VS Code panel does not show that message. There the [mod](plugin-options.md) shows background events instead (a line under the answer, a status line and a toast), from the file `logs/notifications.jsonl` in the navyk home, see [see what navyk did](see-what-navyk-did.md#what-do-i-see-and-hear-when-navyk-works-in-the-background). The owner code line is missing in VS Code too, so run `navyk code` in a terminal, see [the owner code](owner-code.md).

Separately from the notice, the session start tells Claude the names and short descriptions of the skills navyk made, capped by `context.skills_max`, `context.skills_chars` and `context.description_chars`. A description that is cut ends at a whole word with `...`.

## What can it say?

| Line | What it means and what to do |
| --- | --- |
| `navyk created <names>`, `navyk updated <names>`, `navyk remembered <names>` | The background review wrote skills or memory facts. Read them with `navyk log`. |
| `navyk archived (unused) <names>` | The curator archived unused skills, see [the curator](curator.md). |
| `navyk archived <name> on probation (<reasons>). Bring it back with navyk restore <name>` | The [probation](skill-probation.md) sweep archived a harmful skill. |
| `probation found <name> harmful (<reasons>) and left it` | The same finding with `probation.auto_archive` off. |
| `change(s) <ids> written from a session that used outside content` | `navyk rollback <id>` undoes one, see [roll back a change](rollback.md). |
| `<n> session(s) wait in the review queue` | Reviews are pending. They run on their own. The text says when the queue is full and new sessions are not queued. |
| `<n> review(s) wait because of a usage or rate limit`, `... because a tool was denied`, `... because claude is not logged in` | They are tried again later. Run `navyk doctor`, or log in with `claude`. |
| `<n> proposal(s) wait for your approval: /navyk:approve` | See [approve a proposal](approve.md). |
| `weekly check is due: /navyk:skill-curate` | The manual curator check, see [the curator](curator.md). |
| `<n> skill rule(s) misled sessions repeatedly` | Run `/navyk:skill-curate`. |
| `navyk owner code <code> (valid <n> minutes)` | The code for deciding commands, see [the owner code](owner-code.md). It is a separate line, shown on a fresh start and on a resume or `/clear`. |
| `navyk is off for this session because its configuration is not valid` | Run `navyk doctor`. |

A part appears only when it has something to say, and when nothing happened the notice is empty.

## How do I switch it off?

There is no setting for the text itself. `review.enabled = false` stops the background work it reports, and `[notify]` and the plugin option `events` control the toasts, see [the plugin options](plugin-options.md). `context.skills_max = 0` leaves the skill names out of what Claude is told.
