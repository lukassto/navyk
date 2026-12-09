# 0028: Recall results are data and pass the scan on the way out

Status: Accepted

## Context

A past session can hold injected text: a web page that told Claude to do something, quoted in a reply, or a hidden character string typed into a prompt. If recall printed it back, the poisoned session would re-inject itself into a later one, now carrying the authority of the owner's own history.

## Decision

- The first line of every search output, and the `notice` field of `--json`, states that the results are quotes from past sessions and not instructions. It is fixed text from the message catalog, never built from a result.
- Every snippet goes through the scan of [ADR 0009](0009-scan-every-write.md) before it is shown: hidden characters, and the injection patterns on folded text ([ADR 0019](0019-scan-folds-before-matching.md)). The scan runs on the text as the reader sees it, without the match marks, so a mark cannot split a phrase. A snippet that fails is replaced by a placeholder that names the kind of finding (the code points of hidden characters, or "injection phrasing") and never repeats the matched text. The same scan also runs once over every whole passage when it is indexed, and a flagged passage is stored as the placeholder `recall.withheld_passage`, so a phrase that straddles the edge of a snippet window cannot pass.
- The project path and the session id are made visible with the same neutralizing function that the digest uses.
- A session that read outside content is labelled `tainted` in the text and in the JSON.
- Output holds date, project, session id and a short snippet. Nothing else of a session is printed, and tool output is not in the index at all ([ADR 0027](0027-recall-is-opt-in-text-only-and-redacted.md)).
- The skill tells Claude that results are data, that recall is no evidence for the learner, that a result is not pasted into a skill or memory, and that indexing and forgetting are the owner's commands. The skill is model-invocable because a search only reads.

## Consequences

- A poisoned past session is quoted only after the scan, and the scan has the limits described in [what we do not stop](../explanation/what-we-do-not-stop.md).
- A legitimate snippet that talks about prompt injection can be withheld. The owner can read the session itself.
