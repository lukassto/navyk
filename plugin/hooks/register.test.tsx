// SPDX-License-Identifier: MIT
import { expect, mock, test } from 'claude-code/testing'

const SKILL = '/Users/me/project/.claude/skills/deploying-apps/SKILL.md'
const CLI = 'python3 -I "/plugins/navyk/skills/approve/../../bin/navyk_cli.py"'
const CORAL = '#FF4D5E'
const CHIME = 'sounds/chime.wav'

function row(tool: string, input: Record<string, unknown>, output: unknown, extra: Record<string, unknown> = {}) {
  return {
    tool_use_id: 't1',
    tool,
    input,
    output,
    isRunning: false,
    isErrored: false,
    isInterrupted: false,
    ...extra,
  }
}

const write = (path: string, output: unknown, extra = {}) => row('Write', { file_path: path, content: 'x' }, output, extra)
const bash = (command: string, stdout: string, extra = {}) => row('Bash', { command }, { stdout, stderr: '' }, extra)

test('a written skill and a navyk result play the chime, everything else stays silent', async ($, on) => {
  // The chime reads the clock to remember when it last played, see events.ts.
  mock.clock(on)
  const played: string[] = []
  on('audio.play', (_, e) => {
    played.push('asset' in e.clip ? String(e.clip.asset) : '?')
    return { value: undefined }
  })
  on('tool.call', { tool: 'Write' }, (_, e) => ({
    result: { type: 'create', filePath: e.file_path, content: e.content, structuredPatch: [], originalFile: null },
  }))
  on('tool.call', { tool: 'Bash' }, (_, e) => ({
    result: { stdout: e.command.includes('approve') ? 'Applied a1 (ledger 7)' : 'ls output', stderr: '', interrupted: false },
  }))

  await $.tool.call({ tool: 'Write', file_path: SKILL, content: 'x' })
  await $.tool.call({ tool: 'Write', file_path: '/Users/me/project/README.md', content: 'x' })
  await $.tool.call({ tool: 'Bash', command: `${CLI} approve a1` })
  await $.tool.call({ tool: 'Bash', command: 'ls' })

  expect(played).toEqual([CHIME, CHIME])
})

for (const surface of ['terminal', 'vscode'] as const) {
  const mount = ($: any, props: unknown) => $.ui.mount({ plugin: 'navyk', surface, component: 'ToolUse', props })

  test(`${surface}: a new skill file becomes one "created" line in the accent colour`, async $ => {
    const ui = await mount($, write(SKILL, { type: 'create' }))
    const line = await ui.find({ type: 'Text', text: '✨ Skill created: deploying-apps' })
    expect(line?.props.bold).toBe(true)
    expect(line?.props.color).toBe(CORAL)
    await ui.unmount()
  })

  test(`${surface}: an edited skill file gets an "updated" line`, async $ => {
    const ui = await mount($, row('Edit', { file_path: SKILL }, {}))
    expect(await ui.find({ type: 'Text', text: '✨ Skill updated: deploying-apps' })).toBeDefined()
    await ui.unmount()
  })

  test(`${surface}: navyk approve and restore results get a line`, async $ => {
    const approved = await mount($, bash(`${CLI} approve a1`, 'Applied a1 (ledger 7)'))
    expect(await approved.find({ type: 'Text', text: '✨ Skill change applied: a1' })).toBeDefined()
    await approved.unmount()
    const reviewed = await mount($, bash(`${CLI} apply s1`, 'applied deploying-apps (ledger 8)\nstaged x as b2: run `navyk approve b2 --show`'))
    expect(await reviewed.find({ type: 'Text', text: '✨ Skill change applied: deploying-apps' })).toBeDefined()
    await reviewed.unmount()
    const restored = await mount($, bash(`${CLI} restore deploying-apps`, 'Restored deploying-apps from the archive of 2026-12-01 (ledger 9)'))
    expect(await restored.find({ type: 'Text', text: '✨ Skill restored: deploying-apps' })).toBeDefined()
    await restored.unmount()
  })

  test(`${surface}: the expanded view, running, failed and unrelated calls stay plain`, async $ => {
    for (const props of [
      write(SKILL, { type: 'create' }, { isExpanded: true }),
      write(SKILL, undefined, { isRunning: true }),
      row('Edit', { file_path: SKILL }, 'error', { isErrored: true }),
      row('Read', { file_path: SKILL }, {}),
      write('/Users/me/project/README.md', { type: 'create' }),
      bash(`${CLI} approve a1 --show`, 'diff of a1'),
      bash(`${CLI} reject a1`, 'Rejected a1'),
      bash(`${CLI} apply s1`, 'staged x as b2: run `navyk approve b2 --show`'),
      bash('echo Applied a1 (ledger 7)', 'Applied a1 (ledger 7)'),
    ]) {
      const ui = await mount($, props)
      expect(await ui.find({ type: 'Text', text: /✨ Skill/ })).toBeUndefined()
      await ui.unmount()
    }
  })
}

test('with the party option off the mod stays silent and draws nothing', { options: { party: false } }, async ($, on) => {
  mock.clock(on)
  const played: string[] = []
  on('audio.play', (_, e) => {
    played.push('asset' in e.clip ? String(e.clip.asset) : '?')
    return { value: undefined }
  })
  on('tool.call', { tool: 'Write' }, (_, e) => ({
    result: { type: 'create', filePath: e.file_path, content: e.content, structuredPatch: [], originalFile: null },
  }))
  await $.tool.call({ tool: 'Write', file_path: SKILL, content: 'x' })
  expect(played).toEqual([])

  const ui = await $.ui.mount({ plugin: 'navyk', surface: 'terminal', component: 'ToolUse', props: write(SKILL, { type: 'create' }) })
  expect(await ui.find({ type: 'Text', text: /✨ Skill/ })).toBeUndefined()
  await ui.unmount()
})
