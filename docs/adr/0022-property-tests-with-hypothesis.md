# 0022: Property tests for the pure rules, with Hypothesis in the dev group

Status: Accepted

## Context

Table tests cover the cases someone thought of. The scan, the patching, the frontmatter and the path helpers take arbitrary text from sessions and from a model, so the cases nobody thought of matter most.

## Decision

- `hypothesis` joins the `dev` dependency group only. The plugin still imports the standard library only, and `tests/navyk/test_stdlib_only.py` still passes. No ADR of [0001](0001-python-standard-library-runtime.md) is touched, because that rule is about the runtime.
- All property tests use the profile in `tests/fakes/properties.py`: 150 examples, `derandomize=True`, no deadline and no example database. The same examples run every time, so a failure is a bug and never a flake, and no test is rerun to get a pass.
- Properties: a patch replaces exactly one span or fails with a stable code; the diff is empty exactly when the lines are equal; frontmatter keys round trip and the body is kept; `safe_relative` implies that the joined path stays below its base; the scan never raises, folding is idempotent and every hidden character is found; a JSON Lines file round trips any row.
- The first run found a real bug. `read_rows` split a file with `splitlines`, which also cuts at U+2028, U+0085 and other separators that JSON leaves unescaped inside a string, so a valid row was lost. It now splits at `"\n"` only.

## Consequences

- A property test finds an input once, then the fix gets an explicit example test as well (`test_line_separators_inside_a_value_do_not_split_the_row`).
- Mutation testing and stateful tests were not added, see [ADR 0024](0024-hardening-round-1.md).
