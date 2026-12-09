# Support navyk

navyk is a small project maintained in spare time. There is no promised response time. This page says where to ask, how to report a problem and what to leave out of a report.

## Where do I ask?

- **A question or an idea:** open a GitHub Discussion, or an issue if Discussions are not enabled. See [SUPPORT.md](../../SUPPORT.md).
- **A bug:** use the bug report issue form.
- **A feature:** use the feature request form and describe the problem first.
- **A security problem:** use private vulnerability reporting, never a public issue. See [SECURITY.md](../../SECURITY.md) for what counts and what to expect.

## What goes into a bug report?

- The navyk version, which is the first line of `navyk doctor`, and your Python version, Claude Code version and operating system.
- What you expected and what happened.
- The command you ran and its output, and the error code if there is one (`E_...`). The [error codes reference](../reference/error-codes.md) says what each means.
- The ledger entry of the change, if the bug is about a change. A refused draft has an entry with `action` `reject`, the code and its parameters.
- Your `config.toml` without anything private, or the output of `doctor`.
- A minimal skill folder that shows the problem, when you can make one.

## What should I never paste?

- **Transcripts or digests with secrets.** A session transcript holds everything the session saw: tokens, keys, internal addresses, customer data. The digest shortens long inputs, but it is not a redaction. Read it first, and cut it to the few lines that show the problem.
- **Skills and memory facts that contain private content,** or the whole ledger. A ledger entry quotes the session as evidence.
- **Tokens, keys and passwords of any kind,** including a `.env` file or a settings file.
- **Text that came from a page you do not trust,** without a note that it is untrusted.

If a secret was in a session that navyk reviewed, rotate it, and check the skills and memory the review wrote for it.

## How do I help?

- Report bugs and rough edges.
- Send a fix, a test or a doc improvement, see [CONTRIBUTING.md](../../CONTRIBUTING.md).
- Tell others who use Claude Code with skills.
