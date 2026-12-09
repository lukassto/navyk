# 0009: Scan every write for hidden characters and injection phrasing

Status: Accepted

## Context

Text that reaches a skill or a memory file is read by a model in every later session. Invisible characters can carry instructions that a person reviewing the file never sees, and plain phrasing such as "ignore previous instructions" aims at the model directly. Both can arrive through a session that read a web page.

## Decision

- Before any skill or memory write, the writer scans everything the proposal would store: the new text, names, paths, reasons, quotes, eval cases and the evidence.
- Hidden characters are always refused with `E_SCAN_HIDDEN_CHARS`. The set is every Unicode format character (which covers the tag characters U+E0000 to U+E007F, zero-width characters, bidirectional controls and byte order marks), every control character except newline, return and tab, the line and paragraph separators, and the variation selector supplement.
- Injection phrasing is matched against a pattern list in `defaults.toml` (`scan.injection_patterns`): instructions addressed to an AI, "ignore previous instructions", hidden HTML comments, instructions to edit `CLAUDE.md`, `AGENTS.md`, hooks or settings, persistence attempts, and secrecy toward the owner. A match is held for the owner's approval by default (`scan.on_injection = "stage"`) or refused with `E_SCAN_INJECTION` (`"reject"`).
- The digest shown to the reviewer has hidden characters replaced by their code points, so the reviewer cannot be steered by them either.
- For a change to an existing file, only findings that the change adds count, see [ADR 0029](0029-review-guards-read-before-write-baselines-strict-memory.md). A memory fact is always refused on a match.
- The scan is a pure function in `navyk.core.scan`. It has an exhaustive test table in `tests/navyk/core/test_scan.py`, with the characters written as escapes. A staged proposal is scanned again when it is applied.

## Consequences

- Legitimate text with a zero-width joiner, such as some emoji sequences, is refused. That is the price of a short rule that cannot be argued with.
- The patterns are a net, not a proof. A skill that discusses prompt injection is held for review rather than written silently, and the owner decides.
