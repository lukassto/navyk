// SPDX-License-Identifier: MIT
import type { Register } from 'claude-code'
import { chimeNow, newState, showNewEvents } from './events'

// Everything an operator or contributor may want to change lives here.
const CONFIG = {
  // The accent coral of the navyk project.
  color: '#FF4D5E',
  chime: 'sounds/chime.wav',
  gain: 0.6,
  // <root>/.claude/skills/<name>/SKILL.md, Windows separators normalised first.
  skillFile: /\/\.claude\/skills\/([^/]+)\/SKILL\.md$/,
  // The navyk command line, as the skills of navyk call it, and what it prints on success
  // (plugin/navyk/messages/en.toml, keys cli.approved, cli.applied and cli.restored).
  cliCommand: /navyk_cli\.py"?\s+(approve|apply|restore)\b/,
  applied: /^Applied (\S+) \(ledger /m,
  appliedByReview: /^applied (.+?) \(ledger /m,
  restored: /^Restored (.+?) from the archive of /m,
  labels: { created: 'Skill created', updated: 'Skill updated', applied: 'Skill change applied', restored: 'Skill restored' },
  mark: '✨',
} as const

type Event = { label: string; name: string }

function skillName(input: unknown): string | null {
  if (typeof input !== 'object' || input === null || !('file_path' in input)) {
    return null
  }
  const path = String(input.file_path).replaceAll('\\', '/')
  return CONFIG.skillFile.exec(path)?.[1] ?? null
}

function field(value: unknown, key: string): unknown {
  return typeof value === 'object' && value !== null && key in value ? (value as Record<string, unknown>)[key] : undefined
}

// A skill file written in the session by Edit or Write.
function fileEvent(tool: string, input: unknown, output: unknown): Event | null {
  if (tool !== 'Write' && tool !== 'Edit') {
    return null
  }
  const name = skillName(input)
  if (name === null) {
    return null
  }
  const isNew = tool === 'Write' && field(output, 'type') === 'create'
  return { label: isNew ? CONFIG.labels.created : CONFIG.labels.updated, name }
}

// The result of `navyk approve <id>`, `navyk apply <session>` or `navyk restore <name>`: the command line decides which
// message to look for, the printed text decides whether it worked.
function cliEvent(tool: string, input: unknown, output: unknown): Event | null {
  const command = field(input, 'command')
  const stdout = field(output, 'stdout')
  if (tool !== 'Bash' || typeof command !== 'string' || typeof stdout !== 'string') {
    return null
  }
  const verb = CONFIG.cliCommand.exec(command)?.[1]
  if (verb === 'approve') {
    const id = CONFIG.applied.exec(stdout)?.[1]
    return id === undefined ? null : { label: CONFIG.labels.applied, name: id }
  }
  if (verb === 'apply') {
    const label = CONFIG.appliedByReview.exec(stdout)?.[1]
    return label === undefined ? null : { label: CONFIG.labels.applied, name: label }
  }
  const name = verb === 'restore' ? CONFIG.restored.exec(stdout)?.[1] : undefined
  return name === undefined ? null : { label: CONFIG.labels.restored, name }
}

function eventOf(tool: string, input: unknown, output: unknown): Event | null {
  return fileEvent(tool, input, output) ?? cliEvent(tool, input, output)
}

export const register: Register = (on, options) => {
  // The plugin option `party` (manifest userConfig, default on) switches the whole mod off without touching navyk.
  if (options.party === false) {
    return
  }
  const state = newState()

  // Events of the background review and the probation sweep reach the mod through a file that navyk appends to, see
  // events.ts. They are read when a session starts and when a turn ends. The plugin option `events` switches this part off.
  if (options.events !== false) {
    on('session.start', async ($, e, next) => {
      const result = await next(e)
      await showNewEvents($, state, true, CONFIG.chime)
      return result
    })
    on('turn.complete', async ($, e, next) => {
      const result = await next(e)
      if (e.agentId !== undefined) {
        return result
      }
      // The text is the line under the answer, the channel the docs promise in the VS Code panel. The chime comes from this
      // same call, so the sound and the text cannot part. Text another mod returned stays, ours follows it.
      const text = await showNewEvents($, state, false, CONFIG.chime)
      if (text === null) {
        return result
      }
      const earlier = typeof result?.text === 'string' && result.text !== '' ? `${result.text}\n` : ''
      return { ...result, text: earlier + text }
    })
  }

  // The chime plays once the call ended without an error, for a skill file or a navyk result.
  on('tool.call', { tool: ['Edit', 'Write', 'Bash'] }, async ($, e, next) => {
    const result = await next(e)
    if (result.deny !== undefined || result.isError) {
      return result
    }
    const input = e as unknown
    if (eventOf(e.tool, input, result.result) !== null) {
      await chimeNow($, state, CONFIG.gain, CONFIG.chime)
    }
    return result
  })

  // The row of such a call becomes one coloured line. The expanded view (ctrl+o, --verbose)
  // keeps the original row.
  on('ui.render', { component: 'ToolUse' }, async ($, e, next) => {
    const { tool, input, output, isRunning, isErrored, isInterrupted, isExpanded } = e.props
    if (isRunning || isErrored || isInterrupted || isExpanded) {
      return next(e)
    }
    const event = eventOf(tool, input, output)
    if (event === null) {
      return next(e)
    }
    const { Text } = $.ui.resolve(e)
    return (
      <Text bold color={CONFIG.color}>
        {CONFIG.mark} {event.label}: {event.name}
      </Text>
    )
  })
}
