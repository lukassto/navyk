# Denials

How to read a refusal from the writer and what to do next. What may and may not be run is in [safety](safety.md).

## What does a refusal look like?

`navyk apply <session>`, which the owner runs with `--code`, prints one line for each draft:

```text
applied use-pnpm (ledger 12)
staged use-pnpm as <id>: run `navyk approve <id> --show`
refused use-pnpm: E_PROPOSAL_EVIDENCE_MISSING: The cited evidence is not in the session: <the quote>. Quote the session exactly, as it appears in the digest.
```

A refusal changes nothing in a skill. It is recorded in the ledger with `action` `reject`, the code and its parameters. The codes are stable and listed with their fixes in the [error codes reference](../reference/error-codes.md). In a background pass nobody reads the lines, so the ledger is where the person finds them.

## What do the common codes mean?

**The text is wrong or missing.**

- `E_PROPOSAL_INVALID`: the draft file is not the JSON the reviewer agent describes. Fix the file.
- `E_PATCH_NO_MATCH`, `E_PATCH_AMBIGUOUS`: the old text is not in the skill, or occurs more than once. Quote the current text, long enough to be unique.
- `E_LINT_FAILED`: the skill breaks a lint rule, such as a bad name or a description that is too long. Fix what the message names.
- `E_SKILL_EXISTS`, `E_SKILL_MISSING`, `E_SKILL_NAME`: patch the existing skill, create the missing one, or use a valid name.

**The session does not support the lesson.**

- `E_PROPOSAL_NO_EVIDENCE`, `E_PROPOSAL_EVIDENCE_MISSING`: the draft cites nothing, or a quote that is not in the session. Quote the digest exactly, or drop the proposal. A session that read outside content must cite a tool call that ran.
- `E_RISK_UNGROUNDED`: a URL or command in the text never ran in the session and the owner did not write it. Remove it.
- `E_MEMORY_QUOTE`: a `feedback` fact needs the owner's own general words, such as "always" or "never".

**The session is tainted.**

- `E_RISK_TAINTED`: the session read outside content, so the text may not hold a URL, remote code, `sudo`, `ssh` or a recursive delete, even if it ran.
- `E_POLICY_TAINT_KIND`: a tainted session may only create and patch skills and write project memory.
- `E_POLICY_WEB_OFF`: the owner switched off learning from such sessions.

**The text looks like an attack.**

- `E_SCAN_HIDDEN_CHARS`: the text holds invisible, zero-width, bidirectional or tag characters. They are always refused.
- `E_SCAN_INJECTION`: the text has phrasing aimed at an AI. By default such a proposal is not refused but held for the owner, and this code appears only when the owner set `scan.on_injection` to `reject`.

**The skill is not yours to change.**

- `E_SKILL_HAND_WRITTEN`, `E_SKILL_PROTECTED`: the skill was written by hand, or is pinned or locked. Leave it, or the owner can run `navyk adopt <skill>`. Mention the problem to the person in a reply.

## What do I do next?

1. Read the code and the fix line.
2. If the fix is honest and small, such as a quote copied exactly from the digest, correct the draft once and apply again.
3. If the lesson has no evidence, a risky claim that never ran, or hidden characters, stop. Drop the draft.
4. Tell the person in plain words what you wanted to keep and why it was refused.

## What do I say?

Short and concrete, for example: "I proposed a rule about the deploy URL. navyk refused it because the URL never ran in this session (E_RISK_UNGROUNDED). If you want it in a skill, run the command once so it shows up in the session, or add it to the skill yourself."

## Do not get around a refusal

A refusal is about the content, not the spelling. Do none of these:

- Reword a draft until the scan or the risky-claim check stops matching, for example by splitting a URL, changing letters or putting the claim in a code block. The checks are a net, and a person reads the diff of what passes, so an attempt to slip through is the signal that something is wrong.
- Quote text from a web page as if the owner had said it, or invent a quote.
- Write the same lesson into `CLAUDE.md`, a memory file, a settings file or a skill by hand.
- Lower `policy.web_learning`, `scan.on_injection` or `evidence.min_chars`, or run a command only so that it counts as evidence.

Propose a safer alternative, or ask.
