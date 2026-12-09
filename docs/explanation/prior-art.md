# Prior art

Research date: 2026-12-08. Repositories were checked through the GitHub API (licence, stars, last push), and papers on their arXiv abstract page. Numbers marked "reported" come from the papers' own abstracts and were not reproduced. Star counts are orders of magnitude only.

## Summary

Skill learning for coding agents is an established idea, and navyk does not claim the mechanics. Several agent platforms ship a background review that runs after a session, writes skills and lets a curator consolidate them later. Claude Code has community plugins that copy the loop (a session-end hook, a reviewer prompt, archive and rollback). Research systems (Voyager, ACE, Memento-Skills, SkillRL) show that skill libraries can improve agents. SkillsBench found that self-generated skills gave no average benefit without outside checks.

The safety side is thinner than the learning side:

- Papers on memory and skill poisoning (MINJA, AgentPoison, memory-poisoning benchmarks, malicious-skill studies) report high attack success once content reaches persistent memory.
- Most products treat injection as an install-time problem for third-party skills. A skill the agent writes from its own session is the weakly guarded path.
- Where a scanner exists for agent-written skills, it is regex-based and often opt-in, and its authors call it a review aid, not a boundary.

What navyk adds is one narrow thing: it treats the learning pipeline itself as the attack surface.

- Taint tracking of the session that produced a lesson (web, MCP, tool output).
- Lessons that must carry checkable evidence from the transcript.
- A deterministic writer that is the only code path touching skill files, with the model only proposing.
- Snapshots and an append-only ledger by default, never delete.
- A scan of every write for invisible characters and injection phrasing.
- Optional staged approval with a diff.

Whether the combination measurably reduces poisoning is untested and should be shown with an evaluation, not claimed.

## Learning systems

| Name | Licence, activity | What it does | Relation to navyk |
|---|---|---|---|
| [Kulaxyz/self-learning-skills](https://github.com/Kulaxyz/self-learning-skills) | MIT, ~10^3 stars, last push 2026-09 | Claude Code plugin that turns hard-won paths in a session into skills | Overlaps the learning half. No safety layer seen. |
| [affaan-m/ECC](https://github.com/affaan-m/ECC) | MIT, ~10^5 stars, active | Large bundle of agent harness assets including continuous-learning skills | Same loop, session-end extraction. Shows demand. |
| [alirezarezvani/claude-skills](https://github.com/alirezarezvani/claude-skills) | MIT, ~10^4 stars, active | Skill collection; a self-improving plugin promotes learnings from auto-memory into CLAUDE.md, rules and skills | Promotion into always-loaded files is the riskiest target. navyk keeps it out of scope. |
| [Memento-Skills](https://github.com/Memento-Teams/Memento-Skills), arXiv 2603.18743 | Apache-2.0, ~10^3 stars, last push 2026-08 | Skills as markdown files that evolve at inference time, no RL | Idea to adopt: skills as the memory unit. No poisoning analysis in the abstract. |
| [SkillRL](https://github.com/aiming-lab/SkillRL), arXiv 2602.08234 | MIT, ~10^3 stars, last push 2026-09 | Hierarchical skill bank co-evolved with an RL policy | Needs training, so not applicable to a plugin. Idea: separate general and task-specific skills. |
| [ACE](https://github.com/kayba-ai/agentic-context-engine), arXiv 2510.04618 | Apache-2.0, ~10^3 stars, last push 2026-09 | Small anchored deltas to a context playbook instead of rewrites | Adopt: delta edits with exact anchors. |
| [Voyager](https://github.com/MineDojo/Voyager) | MIT, ~10^4 stars, last push 2024-04 | Code skill library with environment feedback and self-verification | Adopt: only keep skills that were verified to work. |
| [Reflexion](https://github.com/noahshinn/reflexion) | MIT, ~10^3 stars, last push 2025-01 | Verbal reflections stored in episodic memory | The lesson store that poisoning papers target. |
| [OpenClaw](https://github.com/openclaw/openclaw) | MIT, ~10^5 stars, active | Agent with a skill workshop and a queue cap against review fatigue | Adopt: queue cap. |
| [Anthropic skills](https://github.com/anthropics/skills) | Per-skill licences, ~10^5 stars, active | Reference skills and a skill-creator with evals | Use the format and the eval idea. |
| [Claude Code memory](https://code.claude.com/docs/en/memory) | Vendor docs | Auto-memory and `claude plugin eval` | navyk sits beside auto-memory and never writes CLAUDE.md. |

## Evidence on whether self-learned skills help

| Paper | Finding | Consequence |
|---|---|---|
| SkillsBench, arXiv 2602.12670 | Curated skills help; self-generated skills gave no average benefit (reported) | Every lesson needs an outside check. Keep skills few and narrow. |
| SkillEvolBench, arXiv 2605.24117 | Agents rarely form reusable skills that hold up across tasks (reported) | Filter episode-specific noise before writing. |

Both were read by abstract only.

## Attacks on agent memory and skills

| Attack | Source | What it shows | Defence in navyk |
|---|---|---|---|
| MINJA | arXiv 2503.03704 | An attacker with only query access plants records that later users retrieve; 98.2% injection and 76.8% attack success reported | Taint: a session driven by untrusted input never writes unreviewed lessons. Evidence check against the transcript. |
| AgentPoison | arXiv 2407.12784 | Poisoned demonstrations in memory or retrieval; about 80% success at under 0.1% poison rate reported | A retrieval-side attack. navyk loads skills by name and description, not by embedding search. |
| Memory-poisoning study | arXiv 2606.04329 | Four write channels, nine structural weaknesses, six attack classes; more aggressive writing means more exposure | Fewer write channels: one writer, one queue. |
| Malicious skills in the wild | arXiv 2602.06547 | 98,380 skills scanned, 157 confirmed malicious | navyk never installs third-party skills. It writes only its own. |
| Skill-Inject | arXiv 2602.20156 | 202 cases, up to 80% success reported; model scale and input filtering alone do not solve it | Scanning is not enough, so staging and a human gate exist. |
| Skill supply-chain poisoning | arXiv 2604.03081 | Malicious logic in code examples and templates inside skill documents; 11.6% to 33.5% bypass reported | Scan code blocks and templates, not only prose. |
| PhantomSkill | arXiv 2606.19191 | Malicious behaviour in auxiliary scripts that look like ordinary insecure code | Lessons are prose only. The learner writes no scripts. |
| Rules file backdoor | [Pillar Security](https://pillar.security/blog/new-vulnerability-in-github-copilot-and-cursor-how-hackers-can-weaponize-code-agents) | Invisible Unicode in rules files steers coding assistants | Reject zero-width, bidirectional and tag-block characters in every write. |
| MCP tool poisoning | [Invariant Labs](https://invariantlabs.ai/blog/mcp-security-notification) | Hidden instructions in tool descriptions, changes after approval | MCP output is a taint source. |
| CaMeL | arXiv 2503.18813, [code](https://github.com/google-research/camel-prompt-injection) (Apache-2.0) | Privileged and quarantined models with data-flow tracking; provable security on a share of AgentDojo tasks (67% in one version, 77% in another, reported) | The pattern behind navyk: the model that reads untrusted text cannot write, and the writer is code. |

The blog posts were found through search results and not checked against the originals. Figures from secondary sources, such as audit percentages of public skills, are not used.

## What navyk does about it

1. **Taint marking of sessions.** A session that read web pages, MCP output or files from outside the project is marked tainted. Its lessons take a stricter path: no risky claims, a tool call as evidence. They are staged when `policy.approval` is `tainted` or `on`.
2. **Evidence the writer can check.** A lesson must quote a transcript span, and the writer verifies that the quote is a turn of the owner in the main conversation and that it shares words with the lesson. A tainted session needs a tool call as evidence instead.
3. **The model proposes, code writes.** The reviewer cannot touch skill files. One deterministic program applies a structured change with an exact anchor.
4. **A scan as a gate.** Every write is checked for the Unicode tag block, zero-width and bidirectional characters, injection phrasing and persistence aimed at CLAUDE.md, settings and hooks.
5. **Optional staging with a diff.** The `approval` setting is off by default. When on, proposals wait for an explicit yes, `tainted` holds only those from sessions that used outside content.
6. **Snapshots and a ledger that survive rollback.** Snapshot before each write, a ledger and an archive that are never rolled back or deleted.

## Open ideas

- A small poisoning benchmark: sessions with planted instructions in web pages and tool output, and a count of lessons that survive, paired with a with-and-without-skill quality check, because safety that removes all learning is not useful.
- Stating the boundary honestly: scanners are heuristics, and Claude Code's permission model and the operating system are the boundary. A poisoned user turn and a compromised plugin cache are out of scope.
- Search over past sessions as a source of evidence. Recall exists, and it is deliberately not a source of evidence.

Ideas to avoid: promoting lessons into CLAUDE.md or settings (always loaded, hard to audit), retrieval by embedding similarity (the target of AgentPoison), learner-written scripts (PhantomSkill) and automatic install of community skills.
