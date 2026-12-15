// Install here: the state every install row on Serene shares (rows: components/SereneInstall.vue, their
// logic: lib/tools.js, the server: serene_tools.py). It lives outside the screen, so an install started on
// Serene goes on, and ComfyUI restarts when its nodes are in, while another screen is in view.
import { reactive } from 'vue'
import { api } from './api'
import { ACTIVE, useApp } from '../stores/app'
import { nextStep } from './tools'

export const toolState = reactive({
  tools: null,      // /api/serene/tools: {tools: {key: {options}}, nodes_busy, manager, disk_free}
  asked: {},        // "<tool key>/<option id>" -> true: installed from here, not ready yet
  tried: {},        // ... -> true: ComfyUI was restarted for it once already
  errors: {},       // ... -> why Install didn't work
  busy: {},         // ... -> true while Install is being sent
  restarting: false, // ComfyUI is restarting to load new nodes
  ready: 0,         // bumped when something became ready: the screen reads its options again
})

const POLL = 4000
const RESTART_WAIT = 4 * 60e3 // a ComfyUI that isn't back by then is no longer waited for
const NODES_WAIT = 3 * 60e3   // node packs the Manager isn't working on any more, and that still aren't there
const idleSince = {}          // "<tool key>/<option id>" -> since when its node packs wait with the Manager doing nothing
let timer = null
let restartedAt = 0
let restartSent = false // the restart was asked for and has not answered yet: the old ComfyUI may still be heard

const idle = (app) => !app.comfy?.running && !app.comfy?.queue_remaining

export async function loadTools() {
  clearTimeout(timer)
  const app = useApp()
  try {
    toolState.tools = await api.get('serene/tools')
  } catch { /* the instance is busy or ComfyUI is restarting: asked again below */ }
  const t = toolState.tools
  if (!t) return
  if (toolState.restarting && !restartSent && (t.manager || Date.now() - restartedAt > RESTART_WAIT)) {
    toolState.restarting = false
    toolState.ready++
  }
  const step = nextStep(t, toolState.asked, app.downloads, ACTIVE, toolState)
  for (const id of step.done) {
    delete toolState.asked[id]
    delete toolState.errors[id]
    const [key, option] = [id.slice(0, id.lastIndexOf('/')), id.slice(id.lastIndexOf('/') + 1)]
    app.toast(`${t.tools[key]?.options.find((o) => o.id === option)?.title || 'It'} is installed`, 'success')
    toolState.ready++
  }
  for (const id of Object.keys(idleSince)) if (!step.nodes.includes(id) || t.nodes_busy) delete idleSince[id]
  for (const id of step.nodes) {
    if (t.nodes_busy) continue
    idleSince[id] ||= Date.now()
    if (Date.now() - idleSince[id] > NODES_WAIT) {
      toolState.errors[id] = "ComfyUI-Manager didn't install its node packs. Try again; if it stays, ComfyUI's log says why."
      delete idleSince[id]
    }
  }
  const fresh = step.restart.filter((id) => !toolState.tried[id])
  if (fresh.length && !toolState.restarting && idle(app)) restartComfy(fresh)
  if (step.pending || toolState.restarting) timer = setTimeout(loadTools, POLL)
}

export async function installTool(key, option) {
  const id = `${key}/${option}`
  const app = useApp()
  toolState.busy[id] = true
  delete toolState.errors[id]
  try {
    const r = await api.post('serene/tools/install', { tool: key, option })
    for (const t of r.tasks || []) if (!app.downloads[t.id]) app.downloads[t.id] = t
    if (r.errors?.length) toolState.errors[id] = r.errors.map((e) => `${e.filename}: ${e.error}`).join('; ')
    if (r.tasks?.length || Object.values(r.node_packs || {}).some((v) => v === 'queued' || v === 'installed')) toolState.asked[id] = true
  } catch (e) {
    toolState.errors[id] = e.message
  } finally {
    delete toolState.busy[id]
  }
  await loadTools()
}

/** Restart ComfyUI so the node packs just installed are loaded. `ids`: the options it is for. */
export async function restartComfy(ids = [], said = 'About half a minute. Nothing was running.') {
  const app = useApp()
  for (const id of ids) toolState.tried[id] = true
  toolState.restarting = true
  restartedAt = Date.now()
  restartSent = true
  try {
    await api.post('comfy/restart')
    app.toast('ComfyUI is restarting to load the new nodes', 'info', said)
  } catch (e) {
    toolState.restarting = false
    for (const id of ids) toolState.errors[id] = `ComfyUI didn't restart: ${e.message}`
  }
  restartSent = false
  clearTimeout(timer)
  timer = setTimeout(loadTools, POLL)
}
