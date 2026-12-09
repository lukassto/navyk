# 0029: Review guards for stale reads, scan baselines and memory

Status: Accepted

## Context

Three gaps were left after [ADR 0009](0009-scan-every-write.md) and [ADR 0014](0014-drafts-and-the-writer.md).

- The reviewer got one line per skill (name and description) and read skill files with its own tools. The writer could not tell whether a patch or an archive was based on the skill's text as it is now. A skill could also change between the digest and the write, for example by an earlier draft of the same pass.
- The scan looked at the new text of a patch alone. A patch that kept a phrase the file already had, in its new text, was held again, and every later change to that skill met the same hold.
- A memory fact is loaded into the prompt of every later session without review, yet it was scanned like a skill and held only for approval.

## Decision

Read before write:

- The digest of a review, and the inventory of a curator pass, show the current text of every agent-made skill that fits `digest.skills_max_chars`. Each line is marked with `| `, so skill text cannot pass for a heading.
- When it builds the digest, navyk stores the SHA-256 of each text shown. A manual review keeps them in `digests/<session>.seen.json` until `navyk apply`.
- A patch, a support file write or an archive of an existing skill is accepted only if the stored hash equals the hash of `SKILL.md` on disk at write time. Otherwise it fails with `E_SKILL_NOT_READ`. A skill that was too large for the digest, was never shown or changed in between cannot be changed by that pass. This includes a second patch of the same skill in one pass: its text is no longer the text the pass saw.
- The check runs after the planner, so a hand-written, missing or protected skill keeps its own code. A new skill has nothing to read. A staged proposal is not checked again: the owner reads its diff, and approval plans it against the current file.
- A support file is covered by the hash of `SKILL.md`, because only that text is shown. This is the limit of the check.

Scan baseline:

- For a patch and for a write to an existing file, the scan compares the findings of the file before and after the change, with the same patterns and the same folds as the plain scan. Findings are counted. Only a rise in a count blocks, so a moved finding is not new and a copied or reworded one is.
- Hidden characters follow the same rule per code point. The other fields of a proposal (names, reason, quote, cases, evidence) are always scanned in full.
- A tainted session gets no baseline. A new file, and a patch that cannot be applied, are scanned in full.
- Approval of a staged proposal applies the same baseline to the hidden character check.

Memory:

- A fact is refused, never only held, when it matches an injection pattern, whatever `scan.on_injection` says. It is matched against `scan.injection_patterns` and the stricter `scan.memory_patterns`: role markers, tags of a prompt format, "you must", orders to run a command or tool, exfiltration, and "whenever the user asks, do X".
- The body may have at most `memory.max_chars` characters (`E_MEMORY_TOO_LONG`).
- The body and the description may contain no URL, host name, IP address, e-mail address, risky scheme, shell line or command (`E_MEMORY_LINK`). Detection runs on the raw text and on both folded views.

## Consequences

- The digest grows by up to `digest.skills_max_chars`. A large library means some skills cannot be patched by a pass, which is the intended trade.
- A pass that proposes two patches to the same skill gets the first applied and the second refused. The owner sees `E_SKILL_NOT_READ` in the ledger and the next review reads the new text.
- Reference facts that are links no longer reach memory. A short statement in words does.
- The checks are in `tests/navyk/core/test_scan_baseline.py`, `test_judge_baseline.py`, `test_memory_strict.py` and `tests/navyk/app/test_read_before_write.py`, including bypass attempts.
