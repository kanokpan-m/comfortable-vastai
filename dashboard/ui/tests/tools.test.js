// Install here on Serene (src/lib/tools.js): the row an option becomes, and what happens next. Run with: npm test.
import test from 'node:test'
import assert from 'node:assert/strict'
import { nextStep, toolRow, toolRows } from '../src/lib/tools.js'

const ACTIVE = new Set(['queued', 'starting', 'downloading', 'verifying'])
const GB = 1024 ** 3
const file = (filename, installed = false, size = 100) => ({ name: filename, category: 'controlnet', filename, size, installed, downloading: false })
const option = (o = {}) => {
  const files = o.files || [file('a.safetensors')]
  return { id: 'kit', title: 'The kit', note: 'What it does', files, nodes: [],
    bytes: files.filter((f) => !f.installed).reduce((s, f) => s + f.size, 0), downloading: false, installed: false, restart: false, ...o }
}
const nodes = (installed) => [{ id: 'impact', title: 'Impact Pack', installed }, { id: 'subpack', title: 'Subpack', installed }]

test('not installed: an Install button with its size', () => {
  const r = toolRow(option(), {}, ACTIVE, { free: 50 * GB })
  assert.deepEqual([r.state, r.can, r.size, r.why], ['idle', true, '100 B', ''])
})

test('no room on the disk, or ComfyUI not answering for its node packs: Install is off and says why', () => {
  const big = toolRow(option({ files: [file('a.safetensors', false, 3 * GB)] }), {}, ACTIVE, { free: 3.5 * GB })
  assert.equal(big.can, false)
  assert.match(big.why, /Not enough disk space/)
  const down = toolRow(option({ nodes: nodes(null) }), {}, ACTIVE, {})
  assert.equal(down.can, false)
  assert.match(down.why, /isn't answering/)
})

test('a download of its file shows as progress, whatever folder the file is saved in', () => {
  const downloads = { t1: { id: 't1', filename: 'sub/A.safetensors', status: 'downloading', done: 25, size: 100, created_at: 2 } }
  const r = toolRow(option(), downloads, ACTIVE, { asked: true })
  assert.deepEqual([r.state, r.percent, r.status], ['downloading', 25, '25 B of 100 B'])
  // started on another screen: the server says so before the task is known here
  assert.equal(toolRow(option({ downloading: true }), {}, ACTIVE).state, 'downloading')
})

test('a failed download is an error with Install to try again; an older failure is not, once a new one runs', () => {
  const failed = { t1: { id: 't1', filename: 'a.safetensors', status: 'failed', error: 'HTTP 403', created_at: 1 } }
  const r = toolRow(option(), failed, ACTIVE, { asked: true })
  assert.deepEqual([r.state, r.error], ['idle', 'a.safetensors: HTTP 403'])
  assert.equal(toolRow(option(), failed, ACTIVE, {}).error, '') // not installed from here: nothing to report
  const again = { ...failed, t2: { id: 't2', filename: 'a.safetensors', status: 'queued', done: 0, size: 100, created_at: 5 } }
  assert.deepEqual([toolRow(option(), again, ACTIVE, { asked: true }).state, toolRow(option(), again, ACTIVE, { asked: true }).error], ['downloading', ''])
})

test('node packs: installing, then a restart, then ready', () => {
  const filesIn = [file('a.safetensors', true)]
  const installing = option({ files: filesIn, nodes: nodes(false) })
  assert.equal(toolRow(installing, {}, ACTIVE, { asked: true }).state, 'nodes')
  assert.equal(toolRow(installing, {}, ACTIVE, { nodesBusy: true }).state, 'nodes')
  assert.equal(toolRow(installing, {}, ACTIVE, {}).state, 'idle') // nobody is installing them: Install is offered
  const waiting = option({ files: filesIn, nodes: nodes(true), installed: true, restart: true })
  assert.deepEqual([toolRow(waiting, {}, ACTIVE, { asked: true }).state, toolRow(waiting, {}, ACTIVE, { asked: true }).asked], ['restart', true])
  assert.deepEqual([toolRow(waiting, {}, ACTIVE, {}).state, toolRow(waiting, {}, ACTIVE, {}).asked], ['restart', false]) // installed elsewhere: a button
  const restarting = option({ files: filesIn, nodes: nodes(null) })
  assert.equal(toolRow(restarting, {}, ACTIVE, { restarting: true }).state, 'starting')
  assert.equal(toolRow(restarting, {}, ACTIVE, {}).state, 'starting') // files in, ComfyUI silent: wait, don't offer Install
  assert.equal(toolRow(option({ files: filesIn, nodes: nodes(true), installed: true }), {}, ACTIVE, {}).state, 'ready')
})

test('a tool lists what is left to install, or everything when asked', () => {
  const tools = { tools: { 'control:sdxl': { options: [option({ id: 'a' }), option({ id: 'b', installed: true, files: [file('b.safetensors', true)] })] } }, disk_free: 9 * GB }
  assert.deepEqual(toolRows(tools, 'control:sdxl', {}, ACTIVE).map((r) => r.id), ['a'])
  assert.deepEqual(toolRows(tools, 'control:sdxl', {}, ACTIVE, {}, true).map((r) => [r.id, r.state]), [['a', 'idle'], ['b', 'ready']])
  assert.deepEqual(toolRows(tools, 'control:anima', {}, ACTIVE), [])
  assert.deepEqual(toolRows(null, 'detail', {}, ACTIVE), [])
  assert.equal(toolRows(tools, 'control:sdxl', {}, ACTIVE, { errors: { 'control:sdxl/a': 'refused' } })[0].error, 'refused')
})

test('what is done next for the options installed from here', () => {
  const filesIn = [file('a.safetensors', true)]
  const tools = (o) => ({ tools: { 'control:sdxl': { options: [o] } }, nodes_busy: false, disk_free: 9 * GB })
  const asked = { 'control:sdxl/kit': true }
  const running = { t1: { filename: 'a.safetensors', status: 'downloading', done: 1, size: 100 } }
  assert.deepEqual(nextStep(tools(option()), asked, running, ACTIVE), { done: [], restart: [], nodes: [], pending: true })
  assert.deepEqual(nextStep(tools(option({ files: filesIn, installed: true })), asked, {}, ACTIVE), { done: ['control:sdxl/kit'], restart: [], nodes: [], pending: false })
  const waiting = option({ files: filesIn, nodes: nodes(true), installed: true, restart: true })
  assert.deepEqual(nextStep(tools(waiting), asked, {}, ACTIVE), { done: [], restart: ['control:sdxl/kit'], nodes: [], pending: true })
  // one restart didn't load them: it is left to the button, and nothing is asked again
  assert.deepEqual(nextStep(tools(waiting), asked, {}, ACTIVE, { tried: { 'control:sdxl/kit': true } }), { done: [], restart: ['control:sdxl/kit'], nodes: [], pending: false })
  const installing = option({ files: filesIn, nodes: nodes(false) })
  assert.deepEqual(nextStep(tools(installing), asked, {}, ACTIVE), { done: [], restart: [], nodes: ['control:sdxl/kit'], pending: true })
  assert.equal(nextStep(tools(installing), asked, {}, ACTIVE, { errors: { 'control:sdxl/kit': 'gave up' } }).pending, false)
  // a failed download stops the asking
  const failed = { t1: { filename: 'a.safetensors', status: 'failed', error: 'x' } }
  assert.equal(nextStep(tools(option()), asked, failed, ACTIVE).pending, false)
  assert.deepEqual(nextStep(tools(option()), {}, running, ACTIVE), { done: [], restart: [], nodes: [], pending: false })
})
