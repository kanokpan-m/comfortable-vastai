// Install here, on Serene (backend: serene_tools.py): what a tool needs is installed where the tool is, with
// no trip to Suggested. This file turns an option's state on the server and the live downloads into the row
// the screen shows (components/SereneInstall.vue; the shared state is lib/sereneTools.js).
import { bytes, pct } from './format.js'

const base = (name) => String(name || '').replace(/\\/g, '/').split('/').pop().toLowerCase()
const GB = 1024 ** 3

/** The option's files still to come, with the newest download of each (by file name). */
function tasksOf(option, downloads) {
  const want = new Set(option.files.filter((f) => !f.installed).map((f) => base(f.filename)))
  const newest = new Map()
  for (const t of Object.values(downloads || {})) {
    const k = base(t.filename)
    if (want.has(k) && (!newest.has(k) || (t.created_at || 0) >= (newest.get(k).created_at || 0))) newest.set(k, t)
  }
  return [...newest.values()]
}

/** One option as a row. state:
 *    ready       everything is installed and loaded
 *    downloading its files are coming (`percent`)
 *    nodes       its node packs are being installed by ComfyUI-Manager
 *    restart     installed, and ComfyUI has to restart to load its nodes (`tried`: one restart didn't do it)
 *    starting    ComfyUI isn't answering (restarting): its node packs can't be seen
 *    idle        not installed: `can` says whether Install may be pressed, `why` why not
 *  `ctx`: {nodesBusy, manager, free, asked, restarting, tried, error} for this option. */
export function toolRow(option, downloads, active, ctx = {}) {
  const tasks = tasksOf(option, downloads)
  const running = tasks.filter((t) => active.has(t.status))
  const failed = ctx.asked ? tasks.find((t) => t.status === 'failed' || t.status === 'cancelled') : null
  const nodesMissing = option.nodes.filter((n) => n.installed === false)
  const nodesUnknown = option.nodes.some((n) => n.installed == null)
  const filesLeft = option.files.some((f) => !f.installed)
  const row = {
    id: option.id, title: option.title, note: option.note || '', state: 'idle', can: true, why: '', percent: 0, status: '',
    error: ctx.error || (failed ? `${base(failed.filename)}: ${failed.error || 'the download was cancelled'}` : ''),
    size: option.bytes ? bytes(option.bytes) : '', nodes: option.nodes.length, tried: !!ctx.tried, asked: !!ctx.asked,
  }
  if (option.installed && !option.restart) return { ...row, state: 'ready', error: '' }
  if (running.length || (option.downloading && !failed)) {
    const done = running.reduce((s, t) => s + (t.done || 0), 0)
    const total = Math.max(option.bytes || 0, running.reduce((s, t) => s + (t.size || 0), 0))
    return { ...row, state: 'downloading', percent: pct(done, total), status: total ? `${bytes(done)} of ${bytes(total)}` : 'Downloading' }
  }
  if (option.restart) return { ...row, state: 'restart', error: ctx.error || '' }
  if (option.nodes.length && (ctx.restarting || (nodesUnknown && !filesLeft) || (nodesUnknown && ctx.asked))) return { ...row, state: 'starting' }
  if (!filesLeft && nodesMissing.length && (ctx.nodesBusy || ctx.asked) && !ctx.error) return { ...row, state: 'nodes' }
  if (ctx.free != null && option.bytes && option.bytes + GB > ctx.free) return { ...row, can: false, why: `Not enough disk space: ${bytes(ctx.free)} free.` }
  if (nodesUnknown) return { ...row, can: false, why: "ComfyUI isn't answering yet: its node packs can't be installed." }
  return row
}

/** A tool's rows, the not-installed ones only unless `all`. `tools` is /api/serene/tools (null while loading). */
export function toolRows(tools, key, downloads, active, state = {}, all = false) {
  const options = tools?.tools?.[key]?.options || []
  return options
    .map((o) => toolRow(o, downloads, active, {
      nodesBusy: tools.nodes_busy, manager: tools.manager, free: tools.disk_free, restarting: !!state.restarting,
      asked: !!state.asked?.[`${key}/${o.id}`], tried: !!state.tried?.[`${key}/${o.id}`], error: state.errors?.[`${key}/${o.id}`] || '',
    }))
    .filter((r) => all || r.state !== 'ready')
}

/** What the shared state does next for the options installed from this screen (`asked`), given the newest
 *  /api/serene/tools: {done: keys now ready, restart: keys waiting for a restart, nodes: keys whose node packs
 *  are being installed, pending: keep asking}. */
export function nextStep(tools, asked, downloads, active, state = {}) {
  const out = { done: [], restart: [], nodes: [], pending: false }
  for (const id of Object.keys(asked || {})) {
    const [key, optionId] = [id.slice(0, id.lastIndexOf('/')), id.slice(id.lastIndexOf('/') + 1)]
    const option = tools?.tools?.[key]?.options.find((o) => o.id === optionId)
    if (!option) continue
    const row = toolRow(option, downloads, active, { nodesBusy: tools.nodes_busy, free: tools.disk_free, asked: true, restarting: !!state.restarting,
      tried: !!state.tried?.[id], error: state.errors?.[id] || '' })
    if (row.state === 'ready') out.done.push(id)
    else if (row.state === 'restart') { out.restart.push(id); out.pending = out.pending || !row.tried }
    else if (row.state !== 'idle') { out.pending = true; if (row.state === 'nodes') out.nodes.push(id) }
  }
  return out
}
