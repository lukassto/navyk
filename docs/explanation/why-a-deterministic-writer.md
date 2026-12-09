# Why a deterministic writer

A model can write a good skill and can also be talked into writing a bad one. If the model writes the file, the only defence is the model's own judgement, and that is the thing an attacker targets.

## What does the split buy?

- **The model proposes, code decides.** Whatever the reviewer says, the writer applies fixed rules: snapshot, evidence, risky-claim check, lint, ledger. The rules do not change with the prompt.
- **Every change can be audited.** The ledger says what changed, why, and from which part of the session. The snapshot says what it was before.
- **Tests need no model.** The writer is plain code. Its tests run offline and never call a model.
- **Failure is safe.** A refused proposal changes nothing, and a crash before the ledger entry leaves the snapshot to restore from.

## What does it cost?

Some good proposals are refused because the session holds no evidence for them. The writer prefers a missed lesson to a poisoned skill. The decision is recorded in [ADR 0006](../adr/0006-deterministic-skill-writer.md).
