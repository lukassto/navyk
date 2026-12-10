// SPDX-License-Identifier: MIT
import type { EngineInterface } from 'claude-code'

// Background events: the Python side appends one row per event to the notifications file in the navyk logs folder
// (plugin/navyk/core/notify.py, config section [notify]). This module only reads it and keeps its own marker of what it
// showed in $.store, so the two sides never write the same file.
export const EVENTS = {
  // Relative to the navyk home. Must equal files.notifications below the logs folder (a Python test checks it).
  file: 'logs/notifications.jsonl',
  // Below the user's home folder when NAVYK_HOME is not set (paths.home_default).
  homeDefault: '.claude/navyk',
  markerKey: 'navyk.events.seen',
  // The Python side rotates the file at logs.max_bytes (256 KiB by default). A file far beyond that is not read at all.
  maxFileBytes: 1048576,
  maxRows: 50,
  // Older rows are history, not news.
  maxAgeMs: 24 * 60 * 60 * 1000,
  nameMax: 40,
  namesShown: 3,
  // At most one chime per this many milliseconds, tool call chimes included.
  chimeGapMs: 30000,
  gain: 0.6,
  // Archived and problem events sound softer. 0 keeps them silent.
  quietGain: 0.25,
  toastMs: 12000,
  quietToastMs: 8000,
  // Calm marks: no warning triangle, no red, nothing that looks like an error.
  loudMark: '✨',
  quietMark: '○',
} as const

export type Kind = 'created' | 'updated' | 'archived' | 'restored' | 'staged' | 'problem'
export type Row = { ts: number; kind: Kind; name: string; code: string }
export type EventState = { signature: string; lastChimeAt: number }

const LOUD: readonly Kind[] = ['created', 'updated', 'restored', 'staged']
const QUIET: readonly Kind[] = ['archived', 'problem']
const LABELS: Record<Kind, string> = {
  created: 'Skill created',
  updated: 'Skill updated',
  restored: 'Skill restored',
  staged: 'Skill change waits for your approval',
  archived: 'Skill archived',
  problem: 'navyk needs a look, run navyk problems',
}
// The sentence under the answer: what happened and how to look at it or undo it. %s is the names, or the error codes.
const SENTENCES: Record<Kind, string> = {
  created: 'navyk created the skill %s. See navyk log, undo with navyk rollback <id>.',
  updated: 'navyk updated the skill %s. See navyk log, undo with navyk rollback <id>.',
  restored: 'navyk restored the skill %s. See navyk log.',
  staged: 'navyk staged a change to %s, it waits for your approval: /navyk:approve.',
  archived: 'navyk archived the skill %s. See navyk log, bring it back with navyk restore <name>.',
  problem: 'navyk needs a look (%s). Run navyk problems.',
}
// When every name was dropped as unsafe, the sentence says how many rows there were instead.
const NO_NAMES: Record<Kind, string> = {
  created: 'navyk created %d skills. See navyk log, undo with navyk rollback <id>.',
  updated: 'navyk updated %d skills. See navyk log, undo with navyk rollback <id>.',
  restored: 'navyk restored %d skills. See navyk log.',
  staged: 'navyk staged %d changes, they wait for your approval: /navyk:approve.',
  archived: 'navyk archived %d skills. See navyk log, bring one back with navyk restore <name>.',
  problem: 'navyk needs a look. Run navyk problems.',
}
const PLAIN_NAME = /^[A-Za-z0-9._-]+$/
const ERROR_CODE = /^E_[A-Z0-9_]+$/

export function newState(): EventState {
  return { signature: '', lastChimeAt: -Infinity }
}

// A row from the file, checked again here: the file is data, and nothing free-form may reach a toast.
function rowOf(line: string): Row | null {
  try {
    const data: unknown = JSON.parse(line)
    if (typeof data !== 'object' || data === null) {
      return null
    }
    const { ts, kind, name, code } = data as Record<string, unknown>
    if (typeof ts !== 'number' || !Number.isFinite(ts) || typeof kind !== 'string') {
      return null
    }
    if (![...LOUD, ...QUIET].includes(kind as Kind)) {
      return null
    }
    const plain = typeof name === 'string' && name.length <= EVENTS.nameMax && PLAIN_NAME.test(name)
    const known = typeof code === 'string' && code.length <= 64 && ERROR_CODE.test(code)
    return { ts, kind: kind as Kind, name: plain ? name : '-', code: known ? code : '' }
  } catch {
    return null
  }
}

export function parseRows(text: string): Row[] {
  const lines = text.split('\n')
  const rows: Row[] = []
  for (const line of lines) {
    const row = line === '' ? null : rowOf(line)
    if (row !== null) {
      rows.push(row)
    }
  }
  return rows.slice(-EVENTS.maxRows)
}

function namesOf(kind: Kind, rows: readonly Row[]): string[] {
  return [...new Set(rows.map(row => (kind === 'problem' ? row.code : row.name)).filter(n => n !== '' && n !== '-'))]
}

// One short line per kind for toast and status: the label and up to a few names, or the error code of a problem.
export function lineOf(kind: Kind, rows: readonly Row[]): string {
  const mark = LOUD.includes(kind) ? EVENTS.loudMark : EVENTS.quietMark
  const names = namesOf(kind, rows)
  const shown = names.slice(0, EVENTS.namesShown).join(', ')
  const more = names.length > EVENTS.namesShown ? ` and ${names.length - EVENTS.namesShown} more` : ''
  const count = rows.length > 1 && names.length === 0 ? ` (${rows.length})` : ''
  return `${mark} ${LABELS[kind]}${shown === '' ? count : `: ${shown}${more}`}`
}

// One sentence per kind for the line under the answer. Never empty: it always says what happened and where to look.
export function sentenceOf(kind: Kind, rows: readonly Row[]): string {
  const names = namesOf(kind, rows)
  if (names.length === 0) {
    return NO_NAMES[kind].replace('%d', String(rows.length))
  }
  const more = names.length > EVENTS.namesShown ? ` and ${names.length - EVENTS.namesShown} more` : ''
  return SENTENCES[kind].replace('%s', names.slice(0, EVENTS.namesShown).join(', ') + more)
}

// The variable names are literals because the engine lists the variables a module reads.
async function navykHome($: EngineInterface): Promise<string | null> {
  const home = await $.env.get('NAVYK_HOME')
  if (home !== undefined && home !== '') {
    return home
  }
  const user = (await $.env.get('HOME')) ?? (await $.env.get('USERPROFILE'))
  return user === undefined || user === '' ? null : `${user.replace(/[\\/]+$/, '')}/${EVENTS.homeDefault}`
}

// A chime that plays now. The time is kept, so a batch right after it stays silent.
export async function chimeNow($: EngineInterface, state: EventState, gain: number, asset: string): Promise<void> {
  state.lastChimeAt = await $.clock.now()
  $.audio.play({ asset }, { gain }).catch(() => undefined)
}

// The chime of a batch: never twice within chimeGapMs, and not at all at gain 0.
async function chime($: EngineInterface, state: EventState, gain: number, asset: string): Promise<void> {
  if (gain > 0 && (await $.clock.now()) - state.lastChimeAt >= EVENTS.chimeGapMs) {
    await chimeNow($, state, gain, asset)
  }
}

type Shown = { isLoud: boolean; isQuiet: boolean; lines: string[]; sentences: string[] }

// Toast, status line and (at session start, where no text channel exists) one log line. The sentences go to the caller,
// which returns them as the text of turn.complete, the channel the docs promise in the VS Code panel.
function announce($: EngineInterface, rows: readonly Row[], isStart: boolean): Shown {
  const found: Shown = { isLoud: false, isQuiet: false, lines: [], sentences: [] }
  for (const kind of [...LOUD, ...QUIET]) {
    const batch = rows.filter(row => row.kind === kind)
    if (batch.length === 0) {
      continue
    }
    const line = lineOf(kind, batch)
    const isLoud = LOUD.includes(kind)
    $.ui.toast(line, { timeoutMs: isLoud ? EVENTS.toastMs : EVENTS.quietToastMs })
    if (isStart) {
      $.ui.log(line)
    }
    found.lines.push(line)
    found.sentences.push(sentenceOf(kind, batch))
    found.isLoud ||= isLoud
    found.isQuiet ||= !isLoud
  }
  // One status line per mod, so it holds the last kind shown.
  if (found.lines.length > 0) {
    $.ui.status(found.lines[found.lines.length - 1])
  }
  return found
}

// The marker of $.store is shared by every local session of the plugin, so the first session that looks takes the rows
// and shows them in the same call that plays the chime. Read again right before the write: another session may have moved it.
async function claim($: EngineInterface, path: string, from: number, newest: number): Promise<number> {
  const again = (await $.store.get(EVENTS.markerKey)) as { path?: unknown; ts?: unknown } | undefined
  const latest = again?.path === path && typeof again.ts === 'number' ? again.ts : 0
  const start = Math.max(from, latest)
  if (newest > start || latest === 0) {
    await $.store.set(EVENTS.markerKey, { path, ts: Math.max(newest, start) })
  }
  return start
}

// Reads the rows that came since the last check and shows them. On the first session start there is no marker yet:
// everything already in the file counts as seen, so an install does not replay old history. Returns the text for the line
// under the answer, or null when there is nothing to say. Never throws.
export async function showNewEvents(
  $: EngineInterface,
  state: EventState,
  isStart: boolean,
  asset: string,
): Promise<string | null> {
  try {
    const home = await navykHome($)
    if (home === null) {
      return null
    }
    const path = `${home}/${EVENTS.file}`
    const marker = (await $.store.get(EVENTS.markerKey)) as { path?: unknown; ts?: unknown } | undefined
    const seen = marker?.path === path && typeof marker.ts === 'number' ? marker.ts : null
    const stat = await $.fs.stat(path).catch(() => null)
    if (stat === null || stat.kind !== 'file') {
      if (seen === null && isStart) {
        await $.store.set(EVENTS.markerKey, { path, ts: 0 })
      }
      return null
    }
    const signature = `${stat.mtimeMs}:${stat.size}`
    if (signature === state.signature && seen !== null) {
      return null
    }
    state.signature = signature
    if (stat.size > EVENTS.maxFileBytes) {
      return null
    }
    const rows = parseRows(await $.fs.read(path))
    const newest = rows.reduce((top, row) => Math.max(top, row.ts), 0)
    // The marker moves first, so a failure while showing can never replay the same rows.
    const from = await claim($, path, seen ?? (isStart ? newest : 0), newest)
    const now = await $.clock.now()
    const fresh = rows.filter(row => row.ts > from && now - row.ts <= EVENTS.maxAgeMs)
    const found = announce($, fresh, isStart)
    if (found.isLoud) {
      await chime($, state, EVENTS.gain, asset)
    } else if (found.isQuiet) {
      await chime($, state, EVENTS.quietGain, asset)
    }
    return found.sentences.length === 0 ? null : found.sentences.join('\n')
  } catch {
    // A notification must never break the session.
    return null
  }
}
