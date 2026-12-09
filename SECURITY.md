# Security policy

## Reporting a vulnerability

Please use GitHub private vulnerability reporting: open the Security tab of https://github.com/lukassto/navyk and choose "Report a vulnerability". Do not open a public issue and do not send reports by email.

We aim to acknowledge reports within 3 working days and to give a first assessment within 10.

## What counts

- A way to get text from a web page, an issue or a tool output into a skill or into memory as an instruction, past the evidence rules.
- A change to a skill that bypasses the snapshot, the lint or the ledger, or a deletion where only an archive is allowed.
- A path escape: the writer reading or writing outside the skill and memory folders it is configured for.
- A risky claim (URL, remote code, `sudo`, `ssh`, `rm -rf`) that enters a skill without having run in the session.
- A problem in a release: unexpected files in the plugin, or a compromised release.

Ordinary bugs are not vulnerabilities. Please use the issue forms for those.

## Official channels

navyk is published only in these places:

- Source and releases: https://github.com/lukassto/navyk
- The Claude Code marketplace `navyk` defined in that repository.

We never ask for a token, a password or a private key. If something under a similar name claims to be navyk, do not install it and tell us through private reporting.

## Telemetry

navyk has no telemetry. The plugin sends no data anywhere on its own. The [threat model](docs/explanation/threat-model.md) lists the trust boundaries.

## What we do not claim

The deterministic writer limits what a proposal can change. It does not make the content of a skill true, and it cannot judge whether a quoted session was honest. The threat model lists what is covered.

## Supported versions

Until 1.0, only the latest release is supported.
