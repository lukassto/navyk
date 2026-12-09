# 0034: Evidence is the owner's words about the lesson

Status: Accepted

## Context

The evidence check was a presence test: any quote of `evidence.min_chars` from the owner's text, the assistant's text or a tool input satisfied a proposal about anything. Text that the assistant echoed from a page counted, and so did turns that Claude Code stores as `isMeta` user messages (injected skill bodies and command expansions), because only the recall index skipped them.

## Decision

- `build_facts` skips user turns with `isMeta`. They are not the owner's words and not session text for evidence.
- For a clean session, a `create`, `patch` or `write_file` needs at least one `quote` that occurs in the owner text, which is the user turns of the main chain only. Otherwise the proposal is refused with `E_PROPOSAL_EVIDENCE_NOT_OWNER`.
- At least one such owner quote must share `evidence.min_overlap_words` content words (four letters or more) with the reason or the written text. Otherwise it is `E_PROPOSAL_EVIDENCE_UNRELATED`.
- A tainted session keeps its own rule, a tool call among the evidence, and always waits for approval. The curator has no session and is not checked.
- Risky claims stay grounded in the owner's text and the inputs of tool calls that ran.
- The owner check runs after the scan, so a hidden character or a secret is named as such first.

## Consequences

- A lesson the owner never talked about, or one whose only support is an assistant sentence, is refused. A good lesson from an owner who only silently approved may be refused too. That is the intended trade ([ADR 0006](0006-deterministic-skill-writer.md)).
- The overlap is a word match, not understanding. It makes an unrelated quote useless, but a quote that shares words with a hostile text still passes. The staged approval and the scan remain the other guards.
