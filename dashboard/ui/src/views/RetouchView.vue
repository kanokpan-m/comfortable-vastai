<script setup>
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, shallowRef, watch } from 'vue'
import { useElementSize, useEventListener } from '@vueuse/core'
import {
  Brush, Check, ChevronDown, CircleAlert, Download, Eraser, Eye, Hand, ImagePlus, Lasso, LoaderCircle, Plus, Redo2, RotateCcw, Save,
  ScanFace, Sparkles, Square, Trash2, Undo2, Wand2, X, ZoomIn,
} from '@lucide/vue'
import { api } from '../lib/api'
import { route } from '../lib/route'
import { useApp } from '../stores/app'
import { OPEN, useJobs, uploadPicture, viewUrl, inputUrl } from '../lib/jobs'
import { CHANGES, TINT, cutOut, drawOp, holdReader, partWords, parts, retouchUrl, spotPrompt, spotsOf } from '../lib/retouch'
import Btn from '../components/ui/Btn.vue'
import Tag from '../components/ui/Tag.vue'
import Bar from '../components/ui/Bar.vue'
import Toggle from '../components/ui/Toggle.vue'
import Picker from '../components/ui/Picker.vue'
import Empty from '../components/ui/Empty.vue'
import ModelPicker from '../components/ModelPicker.vue'

// Retouch: paint over a part of a finished picture and it is redrawn there, cut out and enlarged so it gets the
// model's full size (retouch.py; the rules are in lib/retouch.js). It has a browser tab of its own, works on copies,
// and Save makes a new picture: the one it was opened from is never changed.
const app = useApp()

// ---- the work: one picture, its steps, and the settings; kept for this tab, so a reload brings it back -----------------
const KEY = 'comfortable-retouch'
const LAST = 'comfortable-retouch-last' // the model last used, for pictures that don't say theirs
const blank = () => ({
  name: '', steps: [], cur: 0, notes: [], run: null, find: null,
  setup: { model: '', prompt: '', negative: '', loras: [], fast: false, vae: '', steps: null, cfg: null, sampler: '', scheduler: '', shift: null },
  words: '', keepOut: '', withPrompt: true, change: 0.6, count: 2, context: 0.6, soft: 12, separate: true, opacity: 1,
  hold: { on: false, model: '', strength: 0.5 },
})
const read = (store, key) => { try { return JSON.parse(store.getItem(key) || 'null') } catch { return null } }
const before = read(sessionStorage, KEY)
const work = reactive({ ...blank(), ...(before?.work || {}), find: null })
const ops = shallowRef(before?.ops || []) // what is painted (lib/retouch.js drawOp)
const undone = shallowRef([])
let saving = null
function remember() {
  clearTimeout(saving)
  saving = setTimeout(() => {
    const keep = (o) => { try { sessionStorage.setItem(KEY, JSON.stringify({ work, ops: o })); return true } catch { return false } }
    if (!keep(ops.value)) keep([]) // too much painted to keep, or private mode
  }, 300)
}
watch([work, ops], remember, { deep: true })
const step = computed(() => work.steps[work.cur] || null)
const W = computed(() => step.value?.w || 1)
const H = computed(() => step.value?.h || 1)
const unsaved = computed(() => work.steps.length > 1 && !work.steps[work.steps.length - 1].saved)
useEventListener(window, 'beforeunload', (e) => { if (unsaved.value) e.preventDefault() })
const titleWas = document.title
watch(() => work.name, (n) => { document.title = n ? `Retouch · ${n}` : 'Retouch' }, { immediate: true })
onUnmounted(() => { document.title = titleWas })

// ---- what this instance has --------------------------------------------------------------------------------------------
const opts = ref(null)
const loadError = ref('')
const ready = api.get('serene').then((o) => { opts.value = o }).catch((e) => { loadError.value = e.message })
const families = computed(() => Object.fromEntries((opts.value?.families || []).map((x) => [x.id, x])))
const usable = computed(() => (opts.value?.models || []).filter((m) => families.value[m.family]?.inpaint)) // can redraw a part
const picked = computed(() => usable.value.find((m) => m.name === work.setup.model) || null)
const fam = computed(() => families.value[picked.value?.family] || null)
const short = (n) => String(n || '').split('/').pop().replace(/\.(safetensors|ckpt|gguf|sft|pth|pt)$/, '')
const library = computed(() => Object.fromEntries((app.library || []).map((i) => [String(i.filename || '').split('/').pop().toLowerCase(), i])))
const lib = (name) => library.value[String(name).split('/').pop().toLowerCase()] || null
const titleOf = (name) => lib(name)?.name || short(name)
const card = (name, category, group) => ({ name, title: titleOf(name), sub: lib(name)?.base_model || short(name), category, item: lib(name), group })
const modelItems = computed(() => usable.value.map((m) => card(m.name, m.folder, families.value[m.family].label)))
const loraItems = computed(() => (opts.value?.loras || []).filter((n) => short(n) !== short(fam.value?.fast_lora)).map((n) => card(n, 'loras')))
const pickers = reactive({ model: false, lora: false })
const open = reactive({ setup: false, fine: false })
function pickModel(name) {
  Object.assign(work.setup, { model: name, steps: null, cfg: null, sampler: '', scheduler: '', vae: '', shift: null })
  if (!fam.value?.fast) work.setup.fast = false
}
function toggleLora(l) {
  const i = work.setup.loras.findIndex((x) => x.name === l.name)
  if (i >= 0) work.setup.loras.splice(i, 1)
  else work.setup.loras.push({ name: l.name, strength: 0.8, on: true })
}
const lorasOn = computed(() => work.setup.loras.filter((l) => l.on !== false))

// ---- opening a picture ---------------------------------------------------------------------------------------------------
const loading = ref(false)
/** The settings to redraw with: the picture's own, as far as this instance can; else a model that is here. */
function setupFrom(made, notes) {
  const s = made || {}
  const setup = { ...blank().setup, prompt: s.prompt || '', negative: s.negative || '' }
  const loras = (s.loras || []).map((l) => ({ name: l.name, strength: l.strength ?? 1, on: true }))
  const own = usable.value.find((m) => m.name === s.model)
  if (own) {
    const known = (v, list) => (v && (!list?.length || list.includes(v)) ? v : '')
    return Object.assign(setup, {
      model: own.name, loras, fast: !!s.fast && !!families.value[own.family].fast, vae: s.vae || '', steps: s.steps || null, cfg: s.cfg ?? null,
      shift: s.shift ?? null, sampler: known(s.sampler, opts.value.samplers), scheduler: known(s.scheduler, opts.value.schedulers),
    })
  }
  const tabs = read(localStorage, 'comfortable-serene-tabs')
  const wanted = [read(localStorage, LAST), tabs?.tabs?.find((t) => t.id === tabs.active)?.form?.model]
  const m = wanted.map((n) => usable.value.find((x) => x.name === n)).find(Boolean) || usable.value.find((x) => !families.value[x.family].missing.length)
  if (!m) return setup
  setup.model = m.name
  if (s.prompt || s.model) notes.push(`The model that made it can't be used here, so spots are redrawn with ${titleOf(m.name)}.`)
  if (s.family === m.family) setup.loras = loras
  if (!setup.negative && families.value[m.family].negative === 'text') setup.negative = families.value[m.family].default_negative || ''
  return setup
}
async function start(from) {
  loading.value = true
  try {
    await ready
    const r = await api.post('serene/retouch/start', from)
    if (openJobs.value.length) stop() // the picture before this one's
    const notes = [...(r.notes || [])]
    const kept = Object.fromEntries(['change', 'count', 'context', 'soft', 'separate', 'withPrompt', 'hold'].map((k) => [k, work[k]]))
    Object.assign(work, blank(), kept, {
      name: r.name, notes, setup: setupFrom(r.settings, notes), steps: [{ value: r.value, w: r.width, h: r.height, label: 'Original', saved: '' }],
    })
    tool.value = 'brush'
    await showStep(0)
    await nextTick()
    setOps([])
    fit()
  } catch (e) {
    app.toast('Not opened', 'error', e.message)
  } finally {
    loading.value = false
  }
}
async function openFile(file) {
  if (!file || loading.value) return
  if (unsaved.value && !confirm('Open another picture? What you changed on this one is not saved yet.')) return
  loading.value = true
  try {
    const value = await uploadPicture(file)
    await start({ view: { filename: value.split('/').pop(), subfolder: value.split('/').slice(0, -1).join('/'), type: 'input' } })
  } catch (e) {
    app.toast('Upload failed', 'error', e.message)
  } finally {
    loading.value = false
  }
}
onMounted(async () => {
  const q = route.value.query
  if (q.path || q.filename) {
    history.replaceState(null, '', retouchUrl()) // taken: a reload shows the work, not the picture opened again
    await start(q.path ? { path: q.path } : { view: { filename: q.filename, subfolder: q.subfolder || '', type: q.type || 'output' } })
  } else if (work.steps.length) {
    await Promise.all(ops.value.filter((o) => o.kind === 'image').map((o) => outline(o.url).catch(() => {})))
    await showStep(work.cur)
    fit()
    redraw()
    if (work.run && !working.value && !most.value) work.run = null // its jobs were forgotten
  }
})

// ---- pictures on the stage -------------------------------------------------------------------------------------------------
const pictures = new Map() // url -> a loaded <img>
function picture(url) {
  if (!pictures.has(url)) {
    pictures.set(url, new Promise((done, fail) => {
      const im = new Image()
      im.onload = () => done(im)
      im.onerror = () => { pictures.delete(url); fail(new Error('A picture didn\'t load')) }
      im.src = url
    }))
    while (pictures.size > 60) pictures.delete(pictures.keys().next().value)
  }
  return pictures.get(url)
}
const baseUrl = ref('')
async function showStep(i) {
  const s = work.steps[i]
  if (!s) return
  const url = inputUrl(s.value)
  try { await picture(url) } catch { app.toast('This step is gone', 'error', 'The instance no longer has its file. Open the picture again.') }
  work.cur = i
  baseUrl.value = url
}
function goStep(i) {
  if (i === work.cur || busy.value) return
  drop()
  showStep(i)
}
const peek = ref(false) // Compare held: the picture before what is on show
const originalUrl = computed(() => (work.steps.length ? inputUrl(work.steps[0].value) : ''))

// ---- zoom and pan ------------------------------------------------------------------------------------------------------------
const stage = ref(null)
const { width: stageW, height: stageH } = useElementSize(stage)
const look = reactive({ k: 1, x: 0, y: 0 })
const fitK = computed(() => Math.max(0.02, Math.min((stageW.value - 24) / W.value, (stageH.value - 24) / H.value)))
let fitted = true // until the first zoom or pan the picture follows the window's size
function fit() {
  fitted = true
  const k = fitK.value
  Object.assign(look, { k, x: (stageW.value - W.value * k) / 2, y: (stageH.value - H.value * k) / 2 })
}
watch([stageW, stageH], () => { if (fitted) fit() })
watch([W, H], () => fit())
function zoomAt(cx, cy, factor) {
  fitted = false
  const k = Math.max(fitK.value * 0.5, Math.min(16, look.k * factor))
  Object.assign(look, { x: cx - ((cx - look.x) * k) / look.k, y: cy - ((cy - look.y) * k) / look.k, k })
}
/** Shows a spot up close. */
function zoomTo(box) {
  fitted = false
  const k = Math.min(8, 0.9 * Math.min(stageW.value / box.w, stageH.value / box.h))
  Object.assign(look, { k, x: stageW.value / 2 - (box.x + box.w / 2) * k, y: stageH.value / 2 - (box.y + box.h / 2) * k })
}
const local = (e) => { const r = stage.value.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top] }
function wheel(e) {
  const [x, y] = local(e)
  zoomAt(x, y, Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0015)))
}

// ---- painting ------------------------------------------------------------------------------------------------------------------
const tool = ref('brush') // brush | lasso | erase | pan
const brush = ref(48) // on the screen: zoom in to paint finer
const maskEl = ref(null)
const maskK = computed(() => Math.min(1, 2048 / Math.max(W.value, H.value)))
const images = new Map() // a detector's outlines, as pictures drawOp can draw
const cursor = reactive({ x: 0, y: 0, on: false })
const space = ref(false)
const panning = ref(false)
const lassoPts = ref([])
const pointers = new Map()
let stroke = null
let pan = null
const deciding = computed(() => !!work.run) // versions on show or on their way: nothing is painted meanwhile
const maskCtx = () => maskEl.value?.getContext('2d')
function redraw() {
  const ctx = maskCtx()
  if (!ctx) return
  ctx.globalCompositeOperation = 'source-over'
  ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height)
  for (const op of ops.value) drawOp(ctx, op, maskK.value, { images })
  measure()
}
watch([W, H], () => nextTick(redraw))
function setOps(list, redo = []) {
  ops.value = list
  undone.value = redo
  redraw()
}
const undo = () => { if (ops.value.length && !deciding.value) setOps(ops.value.slice(0, -1), [...undone.value, ops.value[ops.value.length - 1]]) }
const redo = () => { if (undone.value.length && !deciding.value) setOps([...ops.value, undone.value[undone.value.length - 1]], undone.value.slice(0, -1)) }
const clearMask = () => { if (areas.value.length && !deciding.value) setOps([...ops.value, { kind: 'clear' }]) }
const at = (e) => { const [x, y] = local(e); return [(x - look.x) / look.k, (y - look.y) / look.k] }
function down(e) {
  if (!step.value || e.button > 1) return
  document.activeElement?.blur?.() // out of the text box, so the keys are tools again
  stage.value.setPointerCapture(e.pointerId)
  pointers.set(e.pointerId, local(e))
  if (pointers.size === 2) { // two fingers move and zoom; what the first had begun to paint is taken back
    if (stroke) {
      stroke = null
      lassoPts.value = []
      redraw()
    }
    pan = { pinch: true }
    return
  }
  if (pointers.size > 2) return
  if (e.button === 1 || space.value || tool.value === 'pan' || deciding.value || busy.value) {
    pan = { from: local(e), x: look.x, y: look.y }
    panning.value = true
    return
  }
  const p = at(e)
  if (tool.value === 'lasso') {
    stroke = { kind: 'lasso', pts: [p] }
    lassoPts.value = [p]
  } else {
    stroke = { kind: tool.value, size: brush.value / look.k, pts: [p] }
    drawOp(maskCtx(), stroke, maskK.value)
  }
}
const spread = (m) => { const [a, b] = [...m.values()]; return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, Math.hypot(a[0] - b[0], a[1] - b[1])] }
function move(e) {
  const here = local(e)
  Object.assign(cursor, { x: here[0], y: here[1], on: e.pointerType !== 'touch' })
  if (!pointers.has(e.pointerId)) return
  if (pan?.pinch) {
    if (pointers.size !== 2) return
    const [ax, ay, ad] = spread(pointers)
    pointers.set(e.pointerId, here)
    const [bx, by, bd] = spread(pointers)
    look.x += bx - ax
    look.y += by - ay
    fitted = false
    if (ad > 10 && bd > 10) zoomAt(bx, by, bd / ad)
    return
  }
  pointers.set(e.pointerId, here)
  if (pan) {
    fitted = false
    look.x = pan.x + here[0] - pan.from[0]
    look.y = pan.y + here[1] - pan.from[1]
  } else if (stroke) {
    const n = stroke.pts.length
    for (const c of e.getCoalescedEvents?.() || []) stroke.pts.push(at(c))
    if (stroke.pts.length === n) stroke.pts.push(at(e))
    if (stroke.kind === 'lasso') lassoPts.value = [...stroke.pts]
    else drawOp(maskCtx(), stroke, maskK.value, { from: n })
  }
}
function up(e) {
  pointers.delete(e.pointerId)
  if (pointers.size) return
  pan = null
  panning.value = false
  const done = stroke
  stroke = null
  lassoPts.value = []
  if (done && (done.kind !== 'lasso' || done.pts.length > 2)) {
    const r = (n) => Math.round(n * 10) / 10
    setOps([...ops.value, { ...done, pts: done.pts.map(([x, y]) => [r(x), r(y)]) }])
  }
}

// ---- the spots: what will be redrawn, and how large ------------------------------------------------------------------------------
const areas = shallowRef([])
/** A see-through picture made small, its alpha: what spotsOf reads. */
function gridOf(canvas, side = 384) {
  const k = Math.min(1, side / Math.max(canvas.width, canvas.height))
  const c = document.createElement('canvas')
  c.width = Math.max(1, Math.round(canvas.width * k))
  c.height = Math.max(1, Math.round(canvas.height * k))
  const g = c.getContext('2d', { willReadFrequently: true })
  g.drawImage(canvas, 0, 0, c.width, c.height)
  const d = g.getImageData(0, 0, c.width, c.height).data
  const out = new Uint8ClampedArray(c.width * c.height)
  for (let i = 0; i < out.length; i++) out[i] = d[i * 4 + 3]
  return [out, c.width, c.height]
}
function measure() {
  areas.value = maskEl.value && ops.value.length ? spotsOf(...gridOf(maskEl.value), W.value, H.value, { separate: work.separate }) : []
}
watch(() => work.separate, measure)
const plan = computed(() => areas.value.map((area) => ({ area, ...cutOut(area, W.value, H.value, work.context) })))
const times = (n) => (n >= 10 ? Math.round(n) : Math.round(n * 10) / 10)
const tooBig = computed(() => plan.value.some((p) => p.scale < 0.95))
const planText = computed(() => {
  const p = plan.value
  if (!p.length) return 'The dashed frame will show what the model sees: the spot and what is around it.'
  if (p.length > 1) return `${p.length} spots, each redrawn on its own at up to ${times(Math.max(...p.map((x) => x.scale)))}× its size in the picture.`
  return `Redrawn at ${p[0].width} × ${p[0].height}: ${times(p[0].scale)}× its size in the picture.`
})

// ---- find faces and hands ----------------------------------------------------------------------------------------------------------
const detail = computed(() => opts.value?.detail || null)
const canFind = computed(() => !!detail.value && !(detail.value.nodes || []).length && detail.value.detectors.length > 0)
const findable = computed(() => (canFind.value ? parts(detail.value.detectors) : []))
/** A detector's mask picture (white on black) as a tinted see-through one, kept for drawOp. */
async function outline(url) {
  const im = await picture(url)
  const c = document.createElement('canvas')
  const k = Math.min(1, 2048 / Math.max(im.naturalWidth, im.naturalHeight))
  c.width = Math.round(im.naturalWidth * k)
  c.height = Math.round(im.naturalHeight * k)
  const g = c.getContext('2d', { willReadFrequently: true })
  g.drawImage(im, 0, 0, c.width, c.height)
  const d = g.getImageData(0, 0, c.width, c.height)
  const rgb = [1, 3, 5].map((i) => parseInt(TINT.slice(i, i + 2), 16))
  for (let i = 0; i < d.data.length; i += 4) {
    d.data[i + 3] = d.data[i]
    for (let n = 0; n < 3; n++) d.data[i + n] = rgb[n]
  }
  g.putImageData(d, 0, 0)
  images.set(url, c)
  return c
}
async function find(p) {
  if (busy.value || deciding.value) return
  sending.value = 'find'
  try {
    const { prompt_id } = await api.post('serene/retouch/find', { value: step.value.value, detector: p.detector })
    work.find = { id: prompt_id, ...p }
    add(prompt_id, { kind: 'find' })
  } catch (e) {
    app.toast('Not started', 'error', e.message)
  } finally {
    sending.value = ''
  }
}
async function found(job) {
  const p = work.find
  work.find = null
  if (job.state === 'failed') return app.toast(`Finding ${p.kind.toLowerCase()} failed`, 'error', job.error)
  const file = job.state === 'done' && (job.files || [])[0]
  if (!file) return
  try {
    const url = viewUrl(file.view)
    const boxes = spotsOf(...gridOf(await outline(url), 512), W.value, H.value, { gap: 0 })
    if (!boxes.length) return app.toast(`No ${p.kind.toLowerCase()} found`, 'info', 'Paint over them instead.')
    // most detectors give a rectangle: rounded, so what is in a face's corners is left alone
    setOps([...ops.value, p.detector.startsWith('segm/') ? { kind: 'image', url } : { kind: 'ovals', boxes: boxes.map((b) => [b.x, b.y, b.w, b.h]) }])
    const w = partWords(p.kind)
    if (!work.words.trim()) work.words = w.words
    if (!work.keepOut.trim()) work.keepOut = w.keepOut
    app.toast(`${p.kind} painted over`, 'success', 'Rub out any that should stay, then Redraw.')
  } catch (e) { app.toast(e.message, 'error') }
}

// ---- redraw ----------------------------------------------------------------------------------------------------------------------------
const { jobs, add, addMany, cancelMany } = useJobs('comfortable-retouch-jobs', 80)
const jobOf = (id) => jobs.value.find((j) => j.id === id)
const sending = ref('') // run | use | save | find, while the server is asked
const problem = computed(() => {
  if (loadError.value) return loadError.value
  if (!opts.value) return 'Looking at what this instance has…'
  if (!usable.value.length) return 'No model here can redraw part of a picture. Install an SDXL, Anima, Z-Image or Krea 2 model from Suggested.'
  if (!picked.value) return 'Pick a model, under Redraw with.'
  if (fam.value.missing.length) return `${fam.value.label} also needs ${fam.value.missing.join(' and ')}.`
  return ''
})
// hold the shapes: a ControlNet that reads the cut-out's own lines
const holdModels = computed(() => {
  const list = fam.value?.control === 'controlnet' ? opts.value.controlnets : fam.value?.control ? opts.value.patches : []
  return (list || []).filter((n) => holdReader(n))
})
const holdModel = computed(() => (holdModels.value.includes(work.hold.model) ? work.hold.model : holdModels.value[0] || ''))

function request() {
  const s = work.setup
  return {
    model: s.model, folder: picked.value.folder, family: picked.value.family, denoise: Number(work.change),
    prompt: spotPrompt(work.words, work.withPrompt ? s.prompt : ''),
    negative: [work.keepOut.trim(), s.negative.trim()].filter(Boolean).join(', '),
    loras: lorasOn.value.map((l) => ({ name: l.name, strength: Number(l.strength) || 0 })),
    fast: s.fast && !!fam.value.fast, vae: s.vae || undefined, steps: s.steps || undefined, cfg: s.cfg ?? undefined, shift: s.shift ?? undefined,
    sampler: s.sampler || undefined, scheduler: s.scheduler || undefined,
  }
}
/** The mask as a PNG for the server, white on black. */
function maskPng() {
  const c = document.createElement('canvas')
  c.width = maskEl.value.width
  c.height = maskEl.value.height
  const g = c.getContext('2d')
  g.drawImage(maskEl.value, 0, 0)
  for (const [how, color] of [['source-in', '#fff'], ['destination-over', '#000']]) {
    g.globalCompositeOperation = how
    g.fillStyle = color
    g.fillRect(0, 0, c.width, c.height)
  }
  return c.toDataURL('image/png')
}
/** What a step is called: the first of its words, or the kind of change. */
const nearest = computed(() => CHANGES.reduce((best, c) => (Math.abs(c.change - work.change) < Math.abs(best.change - work.change) ? c : best)))
const label = () => (work.words.split(',')[0].trim() || nearest.value.label).slice(0, 32)
async function redrawSpots() {
  if (busy.value || !step.value) return
  if (problem.value) return app.toast(problem.value, 'error')
  if (!plan.value.length) return app.toast('Paint over what to redraw first', 'info')
  sending.value = 'run'
  const asked = plan.value
  try {
    const r = await api.post('serene/retouch/run', {
      value: step.value.value, mask: maskPng(), spots: asked.map(({ area, box, width, height }) => ({ area, box, width, height })),
      request: request(), count: Number(work.count), soft: Number(work.soft),
      hold: work.hold.on && holdModel.value ? { model: holdModel.value, preprocessor: holdReader(holdModel.value), strength: Number(work.hold.strength) } : undefined,
    })
    try { localStorage.setItem(LAST, JSON.stringify(work.setup.model)) } catch { /* private mode */ }
    const rounds = r.spots.map((s) => ({ id: s.prompt_id, mask: s.mask, box: s.box }))
    addMany(rounds.map((x, n) => ({ id: x.id, n, kind: 'retouch' })))
    if (work.run && work.run.spots.length === rounds.length) { // More: the versions there are stay to choose from
      work.run.spots.forEach((s, i) => { s.rounds.push(rounds[i]); s.pick = null })
    } else work.run = { label: label(), spots: rounds.map((x) => ({ rounds: [x], pick: null })) }
    if (rounds.length < asked.length) app.toast(`Only ${rounds.length} of ${asked.length} spots were queued`, 'error')
  } catch (e) {
    app.toast('Not started', 'error', e.message)
  } finally {
    sending.value = ''
  }
}

// ---- versions: one picked for each spot -----------------------------------------------------------------------------------------------
const isImage = (f) => /\.(png|jpe?g|webp)$/i.test(f.filename)
const spots = computed(() => (work.run?.spots || []).map((s) => {
  const states = s.rounds.map((r) => jobOf(r.id))
  const versions = s.rounds.flatMap((r, round) => (states[round]?.files || []).filter(isImage)
    .map((f) => ({ round, url: viewUrl(f.view), view: f.view, mask: r.mask, box: r.box })))
  const newest = versions.length ? versions.findIndex((v) => v.round === versions[versions.length - 1].round) : -1
  const pick = s.pick == null ? newest : s.pick // -1: as it was
  return { s, versions, pick, chosen: versions[pick] || null, open: states.some((j) => j && OPEN.includes(j.state)),
    error: states.find((j) => j?.state === 'failed')?.error || '' }
}))
const openJobs = computed(() => jobs.value.filter((j) => OPEN.includes(j.state)))
const working = computed(() => spots.value.some((x) => x.open))
const busy = computed(() => !!sending.value || working.value || !!work.find)
const chosen = computed(() => spots.value.map((x) => x.chosen).filter(Boolean))
const most = computed(() => Math.max(0, ...spots.value.map((x) => x.versions.length)))
const pickAll = (i) => { for (const x of spots.value) if (i < x.versions.length) x.s.pick = i }
watch(() => work.find && jobOf(work.find.id)?.state, (state) => { if (state && !OPEN.includes(state)) found(jobOf(work.find.id)) })
// every job is over and nothing was made (stopped or failed): back to painting, with the mask as it was
watch(working, (on, was) => {
  if (on || !was || !work.run || most.value) return
  const error = spots.value.find((x) => x.error)?.error
  if (error) app.toast('Redrawing failed', 'error', error)
  work.run = null
})
async function stop() { try { await cancelMany(openJobs.value) } catch (e) { app.toast(e.message, 'error') } }

// the picked versions drawn over the picture, each through its spot's mask, as the server will blend them
const resultEl = ref(null)
const resultK = computed(() => Math.min(1, Math.sqrt(16e6 / (W.value * H.value))))
let drawing = 0
async function drawResult() {
  const turn = ++drawing
  const list = chosen.value
  try {
    const loaded = await Promise.all(list.map((v) => Promise.all([picture(v.url), picture(inputUrl(v.mask))])))
    await nextTick()
    const ctx = resultEl.value?.getContext('2d')
    if (turn !== drawing || !ctx) return
    const k = resultK.value
    ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height)
    list.forEach((v, i) => {
      const c = document.createElement('canvas')
      c.width = Math.max(1, Math.round(v.box.w * k))
      c.height = Math.max(1, Math.round(v.box.h * k))
      const g = c.getContext('2d')
      g.imageSmoothingQuality = 'high'
      g.drawImage(loaded[i][0], 0, 0, c.width, c.height)
      g.globalCompositeOperation = 'destination-in'
      g.drawImage(loaded[i][1], 0, 0, c.width, c.height)
      ctx.drawImage(c, v.box.x * k, v.box.y * k, v.box.w * k, v.box.h * k)
    })
  } catch (e) { app.toast(e.message, 'error') }
}
watch([() => chosen.value.map((v) => v.url).join('|'), W, H], drawResult, { flush: 'post' })
onMounted(drawResult)

async function useVersions() {
  if (busy.value || !chosen.value.length) return
  sending.value = 'use'
  try {
    const r = await api.post('serene/retouch/apply', { value: step.value.value, name: work.name, opacity: Number(work.opacity),
      patches: chosen.value.map(({ view, mask, box }) => ({ view, mask, box })) })
    work.steps.push({ value: r.value, w: r.width, h: r.height, label: work.run.label, saved: '' })
    await showStep(work.steps.length - 1)
    work.run = null
    work.opacity = 1
    setOps([])
  } catch (e) {
    app.toast('Not used', 'error', e.message)
  } finally {
    sending.value = ''
  }
}
/** Drops the versions: the picture is as it was, and so is what was painted. */
function drop() {
  if (working.value) stop()
  work.run = null
  work.opacity = 1
}

// ---- save: a new picture in the gallery ---------------------------------------------------------------------------------------------------
async function save() {
  if (busy.value || !step.value || !work.cur || step.value.saved) return
  if (deciding.value) return app.toast('Use a version or drop them first', 'info')
  sending.value = 'save'
  try {
    const s = step.value
    const r = await api.post('serene/retouch/save', { value: s.value, name: work.name })
    s.saved = r.path
    app.toast('Saved as a new picture', 'success', `${r.path}, in the Gallery. The original is as it was.`)
  } catch (e) {
    app.toast('Not saved', 'error', e.message)
  } finally {
    sending.value = ''
  }
}

// ---- the sampler's live picture, shown where it goes -----------------------------------------------------------------------------------------
const live = shallowRef(null)
const liveUrls = []
let liveBusy = false
const running = computed(() => {
  const id = app.comfy?.running
  const n = id ? spots.value.findIndex((x) => x.open && x.s.rounds.some((r) => r.id === id)) : -1
  return n < 0 ? null : { n, id, box: spots.value[n].s.rounds.find((r) => r.id === id).box }
})
async function loadPreview() {
  const p = app.preview
  if (liveBusy || !p?.prompt_id || !work.run?.spots.some((s) => s.rounds.some((r) => r.id === p.prompt_id))) return
  liveBusy = true
  try {
    const res = await fetch(api.url('serene/preview', { prompt_id: p.prompt_id, t: p.at }))
    if (!res.ok) return
    const g = (res.headers.get('X-Preview-Grid') || '').split(',').map(Number)
    const url = URL.createObjectURL(await res.blob())
    liveUrls.push(url)
    while (liveUrls.length > 3) URL.revokeObjectURL(liveUrls.shift())
    live.value = { url, prompt: p.prompt_id, cols: g[1] || 1, rows: g[2] || 1 }
  } catch { /* the next one will do */ } finally {
    liveBusy = false
    if (app.preview?.at !== p.at) loadPreview()
  }
}
watch(() => app.preview?.at, loadPreview)
onUnmounted(() => liveUrls.forEach((u) => URL.revokeObjectURL(u)))
const livePart = computed(() => {
  const l = live.value
  const b = running.value?.box
  if (!l || !b || l.prompt !== running.value.id || peek.value) return null
  return { left: `${b.x}px`, top: `${b.y}px`, width: `${b.w}px`, height: `${b.h}px`, backgroundImage: `url("${l.url}")`, backgroundSize: `${l.cols * 100}% ${l.rows * 100}%` }
})
const progress = computed(() => { const p = app.comfy?.progress; return p?.max ? (100 * p.value) / p.max : 0 })
const doing = computed(() => {
  if (work.find || sending.value === 'find') return `Finding ${work.find?.kind.toLowerCase() || 'them'}`
  if (sending.value) return { use: 'Blending it in', save: 'Saving', run: 'Cutting out what you painted' }[sending.value]
  if (!running.value) return 'Waiting for the GPU'
  return spots.value.length > 1 ? `Redrawing spot ${running.value.n + 1} of ${spots.value.length}` : 'Redrawing'
})

// ---- keys ---------------------------------------------------------------------------------------------------------------------------------------
const typing = (el) => el?.tagName === 'TEXTAREA' || el?.tagName === 'SELECT' || (el?.tagName === 'INPUT' && !['range', 'checkbox'].includes(el.type))
useEventListener(window, 'keydown', (e) => {
  if (!step.value || pickers.model || pickers.lora || app.paletteOpen) return
  const mod = e.ctrlKey || e.metaKey
  const key = e.key.toLowerCase()
  const take = (fn) => { e.preventDefault(); fn() }
  if (mod && key === 'enter') return take(redrawSpots)
  if (mod && key === 's') return take(save)
  if (typing(e.target)) return
  if (mod && key === 'z') return take(e.shiftKey ? redo : undo)
  if (mod && key === 'y') return take(redo)
  if (mod || e.altKey) return
  const onButton = !!e.target?.closest?.('button, a, label') // there, Space and Enter press it
  if (key === ' ' && !onButton) take(() => { space.value = true })
  else if (key === 'b') tool.value = 'brush'
  else if (key === 'l') tool.value = 'lasso'
  else if (key === 'e') tool.value = 'erase'
  else if (key === 'h') tool.value = 'pan'
  else if (key === '0') fit()
  else if (key === '[') brush.value = Math.max(4, Math.round(brush.value / 1.2))
  else if (key === ']') brush.value = Math.min(240, Math.round(brush.value * 1.2) + 1)
  else if (key === 'c') peek.value = true
  else if (deciding.value && /^[1-9]$/.test(key)) pickAll(Number(key) - 1)
  else if (deciding.value && key === 'enter' && !onButton) take(useVersions)
  else if (deciding.value && key === 'escape') drop()
})
useEventListener(window, 'keyup', (e) => {
  if (e.key === ' ') space.value = false
  if (e.key.toLowerCase() === 'c') peek.value = false
})
useEventListener(window, 'blur', () => { space.value = peek.value = false })
const TOOLS = [
  { id: 'brush', icon: Brush, label: 'Paint (B)' }, { id: 'lasso', icon: Lasso, label: 'Draw around it (L)' },
  { id: 'erase', icon: Eraser, label: 'Rub out (E)' }, { id: 'pan', icon: Hand, label: 'Move (H, or hold Space)' },
]
const cursorStyle = computed(() => {
  if (!step.value) return 'default'
  if (panning.value) return 'grabbing'
  if (deciding.value || busy.value || space.value || tool.value === 'pan') return 'grab'
  return tool.value === 'lasso' || !cursor.on ? 'crosshair' : 'none' // none: the brush's ring is drawn instead
})
</script>

<template>
  <div class="flex flex-col lg:h-full lg:min-h-0 lg:flex-row" @dragover.prevent @drop.prevent="openFile($event.dataTransfer.files[0])">
    <!-- The picture =========================================================================================== -->
    <section class="flex h-[62dvh] min-w-0 flex-col lg:order-2 lg:h-auto lg:flex-1" aria-label="Picture">
      <div class="flex flex-wrap items-center gap-x-2 gap-y-1.5 border-b border-stroke bg-panel px-3 py-2">
        <div class="flex rounded-md border border-subtle bg-card p-0.5" role="group" aria-label="Tools">
          <button v-for="t in TOOLS" :key="t.id" class="flex size-7 items-center justify-center rounded disabled:opacity-40" :class="tool === t.id ? 'bg-selected text-fg' : 'text-fg2 hover:text-fg'"
                  :aria-label="t.label" :title="t.label" :aria-pressed="tool === t.id" :disabled="!step || deciding" @click="tool = t.id"><component :is="t.icon" class="size-4" /></button>
        </div>
        <label class="flex items-center gap-2 text-xs text-fg2" title="Brush size ([ and ]). It is the size on the screen: zoom in to paint finer.">Brush
          <input v-model.number="brush" type="range" min="4" max="240" class="w-20 accent-[var(--primary)] sm:w-28" />
        </label>
        <div class="flex">
          <Btn size="icon-sm" variant="ghost" aria-label="Undo" title="Undo (Ctrl+Z)" :disabled="!ops.length || deciding" @click="undo"><Undo2 class="size-4" /></Btn>
          <Btn size="icon-sm" variant="ghost" aria-label="Redo" title="Redo (Ctrl+Shift+Z)" :disabled="!undone.length || deciding" @click="redo"><Redo2 class="size-4" /></Btn>
          <Btn size="icon-sm" variant="ghost" aria-label="Clear what is painted" title="Clear what is painted" :disabled="!areas.length || deciding" @click="clearMask"><Trash2 class="size-4" /></Btn>
        </div>
        <button class="rounded px-1.5 py-1 text-xs tabular text-fg2 hover:bg-hover hover:text-fg" title="Show the whole picture (0). Scroll or pinch to zoom." @click="fit">{{ Math.round(look.k * 100) }}%</button>
        <span class="flex-1" />
        <Btn size="sm" variant="ghost" :disabled="!step || (!most && !work.cur)" title="Hold to see it before (C)"
             @pointerdown="peek = true" @pointerup="peek = false" @pointerleave="peek = false" @pointercancel="peek = false" @contextmenu.prevent><Eye class="size-3.5" /> Compare</Btn>
        <Btn size="sm" variant="primary" :loading="sending === 'save'" :disabled="!work.cur || deciding || busy || !!step?.saved" title="Save as a new picture in the Gallery (Ctrl+S). The original stays." @click="save">
          <component :is="step?.saved ? Check : Save" class="size-3.5" /> {{ step?.saved ? 'Saved' : 'Save a copy' }}
        </Btn>
        <Btn v-if="step" size="icon-sm" variant="ghost" as="a" :href="inputUrl(step.value)" :download="`${work.name}${work.cur ? '-retouched' : ''}.png`" aria-label="Download what is on show" title="Download to this device"><Download class="size-4" /></Btn>
      </div>

      <div ref="stage" class="relative min-h-0 flex-1 touch-none select-none overflow-hidden bg-canvas" :style="{ cursor: cursorStyle }"
           @pointerdown="down" @pointermove="move" @pointerup="up" @pointercancel="up" @pointerleave="cursor.on = false" @wheel.prevent="wheel" @mousedown.middle.prevent>
        <div v-if="step" class="absolute left-0 top-0 origin-top-left" :style="{ width: `${W}px`, height: `${H}px`, transform: `translate(${look.x}px, ${look.y}px) scale(${look.k})` }">
          <img v-if="baseUrl" :src="baseUrl" :alt="work.name" class="absolute inset-0 size-full max-w-none" draggable="false" />
          <canvas v-show="deciding && !peek" ref="resultEl" :width="Math.round(W * resultK)" :height="Math.round(H * resultK)" class="absolute inset-0 size-full" :style="{ opacity: work.opacity }" />
          <div v-if="livePart" class="absolute bg-no-repeat opacity-90" :style="livePart" role="img" aria-label="Preview" />
          <canvas v-show="!peek && !most" ref="maskEl" :width="Math.round(W * maskK)" :height="Math.round(H * maskK)" class="absolute inset-0 size-full" :class="working ? 'opacity-20' : 'opacity-50'" />
          <img v-if="peek && !deciding" :src="originalUrl" alt="The original" class="absolute inset-0 size-full max-w-none" draggable="false" />
          <svg v-if="!peek && !most" class="pointer-events-none absolute inset-0 size-full overflow-visible" :viewBox="`0 0 ${W} ${H}`" aria-hidden="true">
            <rect v-for="(p, i) in plan" :key="i" :x="p.box.x" :y="p.box.y" :width="p.box.w" :height="p.box.h" fill="none" stroke="white" stroke-opacity=".75" stroke-width="1.5" stroke-dasharray="6 5" vector-effect="non-scaling-stroke" />
            <polyline v-if="lassoPts.length" :points="lassoPts.map((p) => p.join(',')).join(' ')" :fill="TINT" fill-opacity=".3" :stroke="TINT" stroke-width="2" vector-effect="non-scaling-stroke" />
          </svg>
        </div>
        <span v-if="cursorStyle === 'none'" class="pointer-events-none absolute rounded-full border border-white mix-blend-difference"
              :style="{ width: `${brush}px`, height: `${brush}px`, left: `${cursor.x - brush / 2}px`, top: `${cursor.y - brush / 2}px` }" />
        <span v-if="peek" class="pointer-events-none absolute left-3 top-3 rounded-md bg-black/70 px-2 py-1 text-xs text-white">{{ deciding ? 'Before' : 'Original' }}</span>

        <div v-if="!step || loading" class="absolute inset-0 flex items-center justify-center p-6" :class="step && 'bg-overlay'">
          <LoaderCircle v-if="loading" class="size-6 animate-spin" aria-label="Opening" />
          <div v-else class="max-w-sm text-center">
            <Empty :icon="Wand2" title="Open a picture to retouch" text="Drop one here or choose a file. In Serene and the Gallery, a picture's Retouch button opens it here with the settings it was made with." />
            <label class="inline-flex h-9 cursor-pointer items-center gap-2 rounded-md bg-primary px-4 text-sm font-medium text-white hover:bg-primary-hover">
              <ImagePlus class="size-4" /> Choose a picture
              <input type="file" class="sr-only" accept="image/png,image/jpeg,image/webp" @change="openFile($event.target.files[0]); $event.target.value = ''" />
            </label>
          </div>
        </div>
        <div v-if="busy" class="pointer-events-none absolute inset-x-0 bottom-0 p-3" role="status">
          <div class="mx-auto flex w-fit items-center gap-2 rounded-lg bg-black/75 px-3 py-2 text-xs text-white">
            <LoaderCircle class="size-4 animate-spin" /> {{ doing }}
            <Bar v-if="running" class="w-28" :value="progress" :indeterminate="!progress" label="Progress" />
          </div>
        </div>
      </div>

      <!-- Steps: none is lost, and any can be gone back to -->
      <ol v-if="work.steps.length > 1" class="flex gap-2 overflow-x-auto border-t border-stroke bg-panel px-3 py-2" aria-label="Steps">
        <li v-for="(s, i) in work.steps" :key="s.value">
          <button class="w-20 rounded-lg border p-1 text-left disabled:opacity-50" :class="i === work.cur ? 'border-primary bg-selected' : 'border-subtle hover:border-border'"
                  :aria-current="i === work.cur" :disabled="busy" :title="s.saved ? `${s.label} · saved as ${s.saved}` : s.label" @click="goStep(i)">
            <img :src="inputUrl(s.value)" alt="" loading="lazy" class="h-12 w-full rounded object-cover" />
            <span class="mt-0.5 flex items-center gap-1 text-[11px]"><span class="min-w-0 flex-1 truncate">{{ s.label }}</span><Check v-if="s.saved" class="size-3 shrink-0 text-ok" /></span>
          </button>
        </li>
      </ol>
    </section>

    <!-- What to do with it ===================================================================================== -->
    <aside class="flex flex-col lg:order-1 lg:w-[360px] lg:shrink-0 lg:border-r lg:border-stroke lg:bg-panel">
      <div class="min-h-0 flex-1 space-y-5 px-4 pb-6 pt-4 lg:overflow-y-auto">
        <header class="flex items-center gap-3">
          <div class="flex size-9 items-center justify-center rounded-lg bg-primary-soft text-primary-hover"><Wand2 class="size-[18px]" /></div>
          <div class="min-w-0 flex-1">
            <h1 class="text-[15px] font-semibold leading-tight">Retouch</h1>
            <p class="truncate text-xs text-fg2" :title="work.name">{{ step ? `${work.name} · ${W} × ${H}` : 'Redraw parts of a picture' }}</p>
          </div>
          <label v-if="step" class="inline-flex h-7 cursor-pointer items-center gap-1.5 rounded-md px-2 text-xs font-medium text-fg2 hover:bg-hover hover:text-fg" title="Open another picture">
            <ImagePlus class="size-4" /> Open
            <input type="file" class="sr-only" accept="image/png,image/jpeg,image/webp" @change="openFile($event.target.files[0]); $event.target.value = ''" />
          </label>
        </header>
        <div v-if="work.notes.length" class="flex gap-2 rounded-lg bg-[color-mix(in_srgb,var(--warning)_14%,transparent)] px-3 py-2 text-xs text-warn" role="status">
          <CircleAlert class="mt-0.5 size-3.5 shrink-0" />
          <div class="min-w-0 flex-1"><p v-for="n in work.notes" :key="n">{{ n }}</p></div>
          <button aria-label="Close" class="self-start" @click="work.notes = []"><X class="size-3.5" /></button>
        </div>

        <!-- Versions to choose from -->
        <section v-if="deciding" aria-label="Versions">
          <p class="text-sm font-medium">{{ most ? 'Pick a version' : 'Redrawing' }}</p>
          <p class="mb-3 text-xs text-fg2">{{ most ? 'The one picked shows in the picture. Hold Compare to see it before.' : 'Versions show here as they are done.' }}</p>
          <div v-if="spots.length > 1 && most > 1" class="mb-3 flex flex-wrap items-center gap-1 text-xs text-fg2">All spots:
            <button v-for="i in most" :key="i" class="size-6 rounded border border-subtle bg-card tabular hover:bg-hover hover:text-fg" :title="`Version ${i} for every spot (${i})`" @click="pickAll(i - 1)">{{ i }}</button>
          </div>
          <div v-for="(x, n) in spots" :key="n" class="mb-3">
            <div v-if="spots.length > 1" class="mb-1 flex items-center text-xs text-fg2">
              <span class="flex-1">Spot {{ n + 1 }}</span>
              <button class="flex items-center gap-1 hover:text-fg" :aria-label="`Zoom to spot ${n + 1}`" @click="zoomTo(x.s.rounds[0].box)"><ZoomIn class="size-3.5" /> Zoom</button>
            </div>
            <div class="grid grid-cols-3 gap-1.5">
              <button v-for="(v, i) in x.versions" :key="v.url" class="relative aspect-square overflow-hidden rounded-lg border-2 bg-card" :class="x.pick === i ? 'border-primary' : 'border-transparent hover:border-border'"
                      :aria-pressed="x.pick === i" :aria-label="`Spot ${n + 1}, version ${i + 1}`" @click="x.s.pick = i">
                <img :src="v.url" alt="" class="size-full object-cover" />
                <span class="absolute left-1 top-1 rounded bg-black/65 px-1.5 text-[11px] text-white tabular">{{ i + 1 }}</span>
              </button>
              <span v-if="x.open" class="flex aspect-square items-center justify-center rounded-lg bg-card"><LoaderCircle class="size-5 animate-spin text-fg2" aria-label="Making versions" /></span>
              <button v-if="spots.length > 1 && x.versions.length" class="aspect-square rounded-lg border-2 bg-card text-xs" :class="x.pick === -1 ? 'border-primary text-fg' : 'border-transparent text-fg2 hover:border-border'"
                      :aria-pressed="x.pick === -1" @click="x.s.pick = -1">As it was</button>
            </div>
            <p v-if="x.error" class="mt-1 break-words text-xs text-danger-hover">{{ x.error }}</p>
          </div>
          <label v-if="chosen.length" class="mb-3 flex items-center gap-2 text-xs text-fg2" title="Lower lets the picture as it was show through">Blend
            <input v-model.number="work.opacity" type="range" min="0.1" max="1" step="0.05" class="min-w-0 flex-1 accent-[var(--primary)]" />
            <span class="w-9 text-right tabular">{{ Math.round(work.opacity * 100) }}%</span>
          </label>
          <div class="flex flex-wrap gap-2">
            <Btn v-if="working" class="flex-1" @click="stop"><Square class="size-3.5" /> Stop</Btn>
            <template v-else>
              <Btn variant="primary" class="flex-1" :loading="sending === 'use'" :disabled="!chosen.length" title="Enter" @click="useVersions"><Check class="size-4" /> Use {{ chosen.length > 1 ? 'these' : 'this' }}</Btn>
              <Btn :loading="sending === 'run'" title="More versions of the same spots, with the settings as they are now (Ctrl+Enter). These stay to choose from." @click="redrawSpots"><RotateCcw class="size-4" /> More</Btn>
              <Btn variant="ghost" title="Back to how it was (Esc)" @click="drop"><X class="size-4" /> Drop</Btn>
            </template>
          </div>
        </section>

        <section v-else aria-label="What to redraw">
          <p class="text-sm font-medium">1. Paint over what to redraw</p>
          <p class="mt-0.5 text-xs text-fg2">{{ planText }}</p>
          <p v-if="tooBig" class="mt-1 text-xs text-warn">That is a larger area than the model draws at once, so it would lose detail. Paint smaller parts.</p>
          <div v-if="findable.length" class="mt-2 flex flex-wrap items-center gap-1.5">
            <Btn v-for="p in findable" :key="p.kind" size="sm" :disabled="!step || busy" :title="`Paints over every one found (${p.detector})`" @click="find(p)"><ScanFace class="size-3.5" /> Find {{ p.kind.toLowerCase() }}</Btn>
          </div>
          <p v-else-if="detail?.nodes" class="mt-2 text-xs text-muted">To have faces and hands found for you, <a class="underline" :href="`#/suggested?pack=${detail.pack}`">install the face detailer</a>.</p>
        </section>

        <section aria-label="Words">
          <label class="block">
            <span class="text-sm font-medium">{{ deciding ? 'What goes there' : '2. Say what goes there' }}</span>
            <textarea v-model="work.words" rows="2" placeholder="detailed hand holding a cup" class="mt-1.5 w-full rounded-md border border-subtle bg-card px-2.5 py-2 text-sm placeholder:text-muted hover:border-border focus:border-primary focus:outline-none" />
          </label>
          <label class="mt-1.5 block">
            <span class="text-xs text-fg2">Keep out</span>
            <input v-model="work.keepOut" placeholder="extra fingers" class="mt-1 h-8 w-full rounded-md border border-subtle bg-card px-2.5 text-sm placeholder:text-muted hover:border-border focus:border-primary focus:outline-none" />
          </label>
          <p v-if="fam?.negative === 'zero'" class="mt-1 text-[11px] text-muted">{{ fam.label }} doesn't use a negative prompt, so Keep out does nothing here.</p>
          <Toggle v-model="work.withPrompt" class="mt-2" label="Add the picture's prompt" hint="After your words, without the tags they replace. Switch it off when other things from the prompt turn up in the spot." />
        </section>

        <section aria-label="How much changes">
          <p class="text-sm font-medium">{{ deciding ? 'How much changes' : '3. How much changes' }}</p>
          <div class="mt-1.5 grid grid-cols-3 gap-1 rounded-md border border-subtle bg-card p-0.5" role="group" aria-label="Kind of change">
            <button v-for="c in CHANGES" :key="c.id" class="h-7 rounded text-xs font-medium" :class="nearest.id === c.id ? 'bg-selected text-fg' : 'text-fg2 hover:text-fg'" :aria-pressed="nearest.id === c.id" :title="c.hint" @click="work.change = c.change">{{ c.label }}</button>
          </div>
          <label class="mt-2 flex items-center gap-2 text-xs text-fg2">Change
            <input v-model.number="work.change" type="range" min="0.1" max="1" step="0.05" class="min-w-0 flex-1 accent-[var(--primary)]" />
            <span class="w-9 text-right tabular">{{ Math.round(work.change * 100) }}%</span>
          </label>
          <p class="mt-1 text-[11px] text-muted">{{ nearest.hint }}</p>
          <div class="mt-2 flex items-center gap-2 text-xs text-fg2">
            <span class="flex-1">Versions of each spot</span>
            <div class="flex rounded-md border border-subtle bg-card p-0.5" role="group" aria-label="Versions of each spot">
              <button v-for="n in 4" :key="n" class="h-6 w-8 rounded text-xs tabular" :class="work.count === n ? 'bg-selected text-fg' : 'hover:text-fg'" :aria-pressed="work.count === n" @click="work.count = n">{{ n }}</button>
            </div>
          </div>
        </section>

        <section class="rounded-xl border border-subtle bg-card">
          <button class="flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm font-medium" :aria-expanded="open.setup" @click="open.setup = !open.setup">
            <span class="shrink-0">Redraw with</span>
            <span class="min-w-0 flex-1 truncate text-right text-xs font-normal text-fg2">{{ picked ? titleOf(picked.name) : 'no model' }}<template v-if="lorasOn.length"> · {{ lorasOn.length }} LoRA{{ lorasOn.length > 1 ? 's' : '' }}</template></span>
            <ChevronDown class="size-4 shrink-0 transition-transform" :class="open.setup && 'rotate-180'" />
          </button>
          <div v-if="open.setup" class="space-y-3 border-t border-stroke px-3 py-3 text-xs">
            <p class="text-muted">Filled in from the picture, so a spot matches what is around it.</p>
            <Btn size="sm" class="w-full" @click="pickers.model = true"><span class="truncate">{{ picked ? titleOf(picked.name) : 'Pick a model' }}</span></Btn>
            <div v-for="(l, i) in work.setup.loras" :key="l.name" class="flex items-center gap-2">
              <input v-model="l.on" type="checkbox" class="size-3.5 accent-[var(--primary)]" :aria-label="`Use ${titleOf(l.name)}`" />
              <span class="min-w-0 flex-1 truncate" :title="l.name">{{ titleOf(l.name) }}</span>
              <input v-model.number="l.strength" type="number" step="0.05" min="-4" max="4" class="h-7 w-16 rounded border border-subtle bg-panel px-1.5 text-right tabular" :aria-label="`Strength of ${titleOf(l.name)}`" />
              <button class="text-fg2 hover:text-fg" :aria-label="`Remove ${titleOf(l.name)}`" @click="work.setup.loras.splice(i, 1)"><X class="size-3.5" /></button>
            </div>
            <Btn size="sm" variant="ghost" @click="pickers.lora = true"><Plus class="size-3.5" /> Add a LoRA</Btn>
            <Toggle v-if="fam?.fast" v-model="work.setup.fast" label="Fast" hint="The speed LoRA: a few steps instead of many" @update:model-value="Object.assign(work.setup, { steps: null, cfg: null, sampler: '', scheduler: '' })" />
            <div class="grid grid-cols-2 gap-2">
              <label class="text-fg2">Steps
                <input v-model.number="work.setup.steps" type="number" min="1" max="200" :placeholder="work.setup.fast ? 'fast' : String(fam?.steps ?? '')" class="mt-1 h-8 w-full rounded border border-subtle bg-panel px-2 text-fg tabular" />
              </label>
              <label class="text-fg2">CFG
                <input :value="work.setup.cfg" type="number" min="0" max="30" step="0.5" :placeholder="work.setup.fast ? 'fast' : String(fam?.cfg ?? '')" class="mt-1 h-8 w-full rounded border border-subtle bg-panel px-2 text-fg tabular"
                       @change="work.setup.cfg = $event.target.value === '' ? null : Number($event.target.value)" />
              </label>
            </div>
            <label class="block text-fg2">The picture's prompt
              <textarea v-model="work.setup.prompt" rows="4" class="mt-1 w-full rounded border border-subtle bg-panel px-2 py-1.5 text-fg" />
            </label>
            <label v-if="fam?.negative !== 'zero'" class="block text-fg2">Its negative
              <textarea v-model="work.setup.negative" rows="2" class="mt-1 w-full rounded border border-subtle bg-panel px-2 py-1.5 text-fg" />
            </label>
          </div>
        </section>

        <section class="rounded-xl border border-subtle bg-card">
          <button class="flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm font-medium" :aria-expanded="open.fine" @click="open.fine = !open.fine">
            <span class="flex-1">Fine tuning</span>
            <Tag v-if="work.hold.on && holdModel" tone="primary">holds shapes</Tag>
            <ChevronDown class="size-4 transition-transform" :class="open.fine && 'rotate-180'" />
          </button>
          <div v-if="open.fine" class="space-y-3 border-t border-stroke px-3 py-3 text-xs text-fg2">
            <label class="block" title="How much around the spot the model sees. More: it fits in better. Less: the spot is drawn larger.">Surroundings
              <span class="flex items-center gap-2"><input v-model.number="work.context" type="range" min="0.1" max="2" step="0.1" class="min-w-0 flex-1 accent-[var(--primary)]" /><span class="w-9 text-right tabular">{{ Math.round(work.context * 100) }}%</span></span>
            </label>
            <label class="block" title="How far the change fades out around what you painted">Soft edge
              <span class="flex items-center gap-2"><input v-model.number="work.soft" type="range" min="0" max="48" step="2" class="min-w-0 flex-1 accent-[var(--primary)]" /><span class="w-9 text-right tabular">{{ work.soft }}</span></span>
            </label>
            <Toggle v-if="!deciding" v-model="work.separate" label="Each spot on its own" hint="Off: everything painted is redrawn as one piece, so parts that belong together match." />
            <template v-if="holdModels.length">
              <Toggle v-model="work.hold.on" label="Hold the shapes" hint="A ControlNet follows the lines that are there, so a lot can change without losing the pose." />
              <template v-if="work.hold.on">
                <Picker :model-value="holdModel" :options="holdModels.map((n) => ({ value: n, label: short(n) }))" small label="ControlNet" @update:model-value="(v) => (work.hold.model = v)" />
                <label class="flex items-center gap-2">Strength
                  <input v-model.number="work.hold.strength" type="range" min="0.1" max="1.2" step="0.05" class="min-w-0 flex-1 accent-[var(--primary)]" /><span class="w-9 text-right tabular">{{ work.hold.strength }}</span>
                </label>
              </template>
            </template>
          </div>
        </section>
      </div>

      <div v-if="!deciding" class="sticky bottom-14 border-t border-stroke bg-panel px-4 py-3 md:bottom-0 lg:static">
        <p v-if="problem && step" class="mb-2 text-xs text-warn">{{ problem }}</p>
        <Btn v-if="work.find" class="w-full" size="lg" @click="stop"><Square class="size-4" /> Stop</Btn>
        <Btn v-else variant="primary" size="lg" class="w-full" :loading="sending === 'run'" :disabled="!step || !plan.length || !!problem || busy" title="Ctrl+Enter" @click="redrawSpots">
          <Sparkles class="size-4" /> Redraw{{ plan.length > 1 ? ` ${plan.length} spots` : '' }}
        </Btn>
      </div>
    </aside>

    <ModelPicker v-model:open="pickers.model" title="Redraw with" description="The models on this instance that can redraw part of a picture." :items="modelItems" :selected="picked ? [picked.name] : []"
                 empty="No model here can do it." @pick="(i) => pickModel(i.name)" />
    <ModelPicker v-model:open="pickers.lora" title="LoRAs" description="Tap to add or remove." :items="loraItems" :selected="work.setup.loras.map((l) => l.name)" multiple
                 empty="No LoRA installed on this instance." @toggle="toggleLora" />
  </div>
</template>
