# 0027: Recall is off by default and stores redacted text only

Status: Accepted

## Context

Storing the text of conversations is a privacy cost that the review does not carry: the review reads a digest once and keeps nothing of it. A search index keeps the words for good. Sessions also contain what tools returned: file contents, command output and fetched web pages, which is where secrets and injected text live.

## Decision

- `recall.enabled` is `false` by default. Nothing is written, no hook indexes, and `navyk recall index` and a search answer `E_RECALL_OFF`. `navyk recall forget` and `status` work in either state, because deleting stored text must not need an opt-in.
- Only the text blocks of the owner's turns and of Claude's replies are stored. Tool inputs, tool results, thinking blocks, command echoes, system reminders and meta entries are not. Sessions without such text and the review and curation runs of navyk itself are recorded as seen and not stored.
- Before storage every message passes a list of regular expressions from `recall.redact_patterns`: private key blocks (an unclosed block is cut to the end of the message), AWS style key ids, GitHub, GitLab and Slack style tokens, `sk-` keys, bearer tokens, JSON web tokens, and long hex or base64 values after words such as password, secret, token and key. A match is replaced by `recall.redaction_mark`. The list is a net for the obvious shapes and the owner can extend it.
- The two private-use characters that mark matched words in a snippet are removed from stored text, so a session cannot forge a mark.
- The database file is created with mode 0600 and set to 0600 on every open. Nothing is sent anywhere, and the code opens no network connection.
- Each session records whether the transcript code found outside content in it (the taint rules of [ADR 0010](0010-taint-tracking.md)), and a result shows `tainted` for it.
- Tests build their secrets at run time from pieces, so no secret-shaped literal is in the repository and gitleaks stays quiet.

## Consequences

- The default install behaves as before. The cost of the opt-in is one line in `config.toml`.
- A secret in a shape the patterns do not know is stored as typed. This is listed in [what we do not stop](../explanation/what-we-do-not-stop.md).
- The file is plain SQLite and not encrypted. Disk encryption is the owner's protection against someone who reads the files.
