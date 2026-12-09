# Audit skills

`navyk audit` scans skills folders that navyk did not write, such as a skill you copied from someone else or one you wrote by hand. It is a heuristic aid and not a security boundary. A clean result does not show that a skill is safe, and the scan can miss what a determined author hides.

## How do I run it?

```sh
navyk audit
navyk audit ~/Downloads/some-skills
navyk audit ./vendor/skills/one-skill --json
```

Without a path it reads the project's `.claude/skills` and the user folder `audit.user_folder` (`~/.claude/skills`). With a path it reads that folder, or one skill if the folder holds a `SKILL.md`. It uses the scanner and the lint that guard every write, over `SKILL.md` and the other files of each skill.

```text
Advisory heuristic scan. It reads skills and changes nothing. A clean result is not a guarantee.
folder: /work/project/.claude/skills
  deploy  ok  1 file(s)
  fetcher  error  3 file(s), hidden characters 1, lint errors 1
      hidden characters: U+202E
      lint errors: frontmatter-key
1 skill(s): 1 with errors, 0 with warnings.
```

## What does it print?

- Per skill: the name, `ok`, `warn` or `error`, the number of files read and the counts by category: hidden characters, injection phrasing, secret-like strings, risky claims (URLs, remote code, `sudo` and the like), lint errors, lint warnings and files that were not scanned.
- Codes only. Hidden characters appear as `U+XXXX`, lint findings as rule names such as `frontmatter-key`. No text of a skill is printed, so the audit cannot carry an injected sentence into your session.
- Skill names and paths with hidden characters or line breaks are shown as `[U+XXXX]`.
- With `--json` the same as `notice`, `folders`, and per skill `verdict`, `files`, `counts` and `codes`.

Injection phrasing is counted as distinct phrases, at most eight per skill.

## What are errors and warnings?

Errors: hidden characters, injection phrasing, secret-like strings, lint errors (including frontmatter keys that Claude Code acts on, such as `allowed-tools` or `hooks`) and a skill folder that is a symbolic link, which is never read. Warnings: risky claims, lint warnings and files that were too large, binary or beyond `audit.max_files`.

The exit status is 1 when any skill has an error and 0 otherwise, so a script can use it. A skill that Claude Code accepts, such as one with `allowed-tools`, still counts as an error: the audit asks you to look, it does not forbid anything.

## Does it change anything?

No. It writes no file, no ledger entry and no problem record. The limits are `audit.max_files` and `audit.max_file_bytes`.
