# Command line reference

Every command of navyk, with its flags and whether it needs the owner code. The list comes from `--help` of each command, so it matches the code.

## What does `navyk <command>` mean?

`navyk <command>` is shorthand for `python3 -I <plugin>/bin/navyk_cli.py <command>`. There is no `navyk` program on your `PATH`. The rule that navyk adds to every session names the real path, and the installed plugin lives in `~/.claude/plugins/cache/navyk/navyk/<version>/`.

To type `navyk` in your own terminal, put this function into `~/.zshrc` or `~/.bashrc`. It picks the newest installed version, so it keeps working after an [update](update.md):

```sh
navyk() {
  local root="$HOME/.claude/plugins/cache/navyk/navyk" latest
  latest=$(ls -1 "$root" 2>/dev/null | sort -V | tail -n 1)
  [ -n "$latest" ] || { echo "navyk: no plugin installed under $root" >&2; return 1; }
  python3 -B -I "$root/$latest/bin/navyk_cli.py" "$@"
}
```

`-I` keeps your environment out of the interpreter, and `-B` keeps it from writing `__pycache__` into the plugin folder. The function was run once in bash and once in zsh with a scratch home that held the versions 0.2.1, 0.9.0 and 0.10.0, and both chose 0.10.0. With no plugin installed it prints one line and returns 1.

## Which commands need the owner code?

These commands decide on staged items or change history, so they stop with `E_OWNER_REQUIRED` without `--code <code>`: `approve`, `reject`, `rollback`, `restore`, `retry`, `requeue`, `apply`, `apply-curator`, `adopt`, `unadopt` and `learn-apply`. Two forms only read and need no code: `approve <id> --show` and `apply-curator --dry-run`. [The owner code](owner-code.md) says what it is and how to get one. The tables below mark the commands that need it.

## Which commands only read?

| Command | What it does |
| --- | --- |
| `doctor` | Prints the version, the Python it runs on, the config, the state folders, the review state, the owner code state, and what waits or went wrong. It creates an empty `.claude/skills` folder in the project when there is none. |
| `queue` | Lists the sessions that wait for a review. |
| `staged` | Lists the proposals that wait for approval. |
| `inventory` | Prints the skill library as the curator sees it, and the drafts folder. |
| `skills [--json] [--score]` | Lists the skills with origin, use and the reason a stale skill is kept. `--score` adds the heuristic score. See [see your skills](see-your-skills.md). |
| `log [--since S] [--session ID] [--kind K] [--limit N] [--json]` | The timeline of what navyk did. `--since` takes `today`, a span like `7d` or a date. `--kind` is one of `review`, `change`, `problem`, `staged`, `requeue`, `rollback`, `eval`. See [see what navyk did](see-what-navyk-did.md). |
| `problems [--session ID] [--limit N] [--json]` | The problem record, newest first. See [see what went wrong](see-what-went-wrong.md). |
| `explain <session> [--json]` | Why a session taught nothing. The argument is a session id or the path of a transcript. See [explain a session](explain-a-session.md). |
| `audit [<path>] [--json]` | An advisory scan of a skills folder. See [audit skills](audit-skills.md). |
| `recall` | Searches the local index of past sessions, see the last section. |
| `approve <id> --show` | Prints the diff of a staged proposal. |
| `apply-curator --dry-run` | Prints what the curator pass would do. |

## Which commands change something without the code?

| Command | What it does |
| --- | --- |
| `setup` | Writes `config.toml` with every default commented out, creates the project's `.claude/skills` folder when missing, and prints the state. An existing file is never overwritten. |
| `digest <session>` | Writes the digest of a queued session, which is what the reviewer reads, and prints its path and the drafts folder. |
| `learn-draft <session>` | Counts the learn requests of a session and prints the drafts folder for `/navyk:learn`. |
| `curated` | Restarts the weekly clock of the manual curator reminder for this project. |
| `code` | Prints a fresh owner code, only when standard input and output are a terminal. Run it yourself. |

## Which commands need the code?

| Command | What it does |
| --- | --- |
| `approve <id> --code C` | Applies a staged proposal. See [approve a proposal](approve.md). |
| `reject <id> --code C` | Drops a staged proposal. |
| `rollback <id> [--force] --code C` | Restores the snapshot of a ledger entry. `--force` overwrites later edits. See [roll back a change](rollback.md). |
| `restore <name> --code C` | Brings an archived skill back. See [restore a skill](restore-a-skill.md). |
| `apply <session> --code C` | Lets the writer decide on the drafts of a session. |
| `apply-curator --code C` | The same for the curator's drafts. See [the curator](curator.md). |
| `retry <session> --code C` | Reviews a session again after a problem. |
| `requeue [--all-since DATE] --code C` | Queues sessions again. `--all-since` takes `YYYY-MM-DD` and means every session reviewed with no proposals since that date. |
| `adopt <skill> --code C`, `unadopt <skill> --code C` | Hands a hand-written skill to navyk and back. See [adopt a skill](adopt-a-skill.md). |
| `learn-apply <session> [--source PATH] --code C` | Lets the writer decide on the draft of `/navyk:learn`. `--source` may be repeated. See [learn a skill](learn-a-skill.md). |

## How does `recall` take its words?

`recall` takes a list of words. A single word `status`, `index` or `forget` runs that subcommand, and `show <session>` shows the passages of one session. Any other words are the query. `--all` belongs to `index` and reads every session again. `--around N` and `--window N` belong to `show`. `--project` limits a search and `forget`, `--since DAY` limits a search, and `--limit` and `--json` shape the output. Recall is off until `recall.enabled` is set, see [search past sessions](search-past-sessions.md).
