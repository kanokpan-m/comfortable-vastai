<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, shallowRef, watch } from 'vue'
import { onKeyStroke } from '@vueuse/core'
import {
  Feather, ImagePlus, X, Plus, ChevronDown, LoaderCircle, Square, Download, Layers, SlidersHorizontal, CircleAlert, Shuffle,
  Brush, Spline, Images, PencilLine, GraduationCap, Gauge, Trash2, Eye, Sparkles, Maximize2, Check, LayoutGrid, ChevronRight, Zap,
} from '@lucide/vue'
import { api } from '../lib/api'
import { go } from '../lib/route'
import { useApp } from '../stores/app'
import { OPEN, useJobs, uploadPicture, viewUrl, inputUrl } from '../lib/jobs'
import Btn from '../components/ui/Btn.vue'
import Tag from '../components/ui/Tag.vue'
import Bar from '../components/ui/Bar.vue'
import Toggle from '../components/ui/Toggle.vue'
import Menu from '../components/ui/Menu.vue'
import MaskPainter from '../components/MaskPainter.vue'
import ModelThumb from '../components/ModelThumb.vue'
import ModelPicker from '../components/ModelPicker.vue'
import SereneViewer from '../components/SereneViewer.vue'
import PromptBox from '../components/PromptBox.vue'
import { effectivePrompt, parseTagList, splitTags, tagKey } from '../lib/prompt'

// One screen for every image model: settings on the left, pictures on the right. Pick a model, type,
// press Generate (or Ideate for quick drafts to choose from), then Keep or Upscale the ones you like.
// LoRAs, a VAE and the tools (start picture, inpaint, ControlNet, reference pictures, edit) are switched
// on as needed; the backend (serene.py) builds the ComfyUI graph for whatever is on.
const app = useApp()
const opts = ref(null)
const loadError = ref('')
async function load() {
  try {
    opts.value = await api.get('serene')
    if (!app.modelsLoaded) app.loadModels().catch(() => {})
    if (!app.library?.length) app.loadLibrary?.().catch(() => {})
  } catch (e) {
    loadError.value = e.message
  }
}
onMounted(load)
watch(() => app.models, () => { if (opts.value) api.get('serene').then((o) => (opts.value = o)).catch(() => {}) })

// ---- the form, remembered between visits -----------------------------------------------------------------
const KEY = 'comfortable-serene'
const blank = () => ({
  model: '', family: '', edit: false, prompt: '', negative: '', aspect: '3:4', width: 0, height: 0, count: 1, fast: false, draft: false,
  loras: [], vae: '', steps: null, cfg: null, sampler: '', scheduler: '', seed: 0, randomSeed: true,
  image: '', mask: '', denoise: 0.6, controls: [], references: [], referenceStrength: 0.8, replace: false,
  ideas: 6, upscaler: '', upscaleDenoise: 0.35, tile: 'm', v: 2, groupsOff: [], negGroupsOff: [],
  turbo: { minutes: 60, max: null, after: 'keep', highvram: true },
})
const saved = (() => { try { return JSON.parse(localStorage.getItem(KEY) || '{}') } catch { return {} } })()
if (saved.v !== 2) saved.replace = false // pressing Generate again now queues more instead of replacing
const f = reactive({ ...blank(), ...saved, v: 2 })
watch(f, () => { try { localStorage.setItem(KEY, JSON.stringify(f)) } catch { /* private mode */ } }, { deep: true })
const open = reactive({ negative: false, tools: !!(f.image || f.controls.length || f.references.length), advanced: false, turbo: false })
const previews = reactive({}) // input name -> object URL of what was just uploaded

const models = computed(() => opts.value?.models || [])
const families = computed(() => Object.fromEntries((opts.value?.families || []).map((x) => [x.id, x])))
const picked = computed(() => models.value.find((m) => m.name === f.model) || null)
const familyId = computed(() => f.family || picked.value?.family || '')
const fam = computed(() => families.value[familyId.value] || null)
// First visit: the first model that is ready to run.
watch(opts, (o) => {
  if (!o || (f.model && models.value.some((m) => m.name === f.model))) return
  const ready = models.value.find((m) => m.family && !families.value[m.family].missing.length) || models.value.find((m) => m.family)
  f.model = ready?.name || ''
})
function pickModel(name) {
  f.model = name
  f.family = ''
  f.steps = f.cfg = null
  f.sampler = f.scheduler = ''
  if (!fam.value?.fast) f.fast = false
  if (!fam.value?.edit) f.edit = false
  if (!sizeFromImage.value) setAspect(f.aspect)
}
function setEdit(on) {
  if (on && !fam.value?.edit) {
    const m = opts.value?.edit_model
    if (!m) return app.toast('No edit model installed', 'error', 'Install Qwen-Image 2.1 (or MOSS-Image) from Suggested, then switch Edit on.')
    pickModel(m.name)
  }
  f.edit = on
}

// ---- model and LoRA cards (the Library's previews) ----------------------------------------------------------
const short = (n) => String(n || '').split('/').pop().replace(/\.(safetensors|ckpt|gguf|sft|pth|pt)$/, '')
const libraryByFile = computed(() => Object.fromEntries((app.library || []).map((i) => [String(i.filename || '').split('/').pop().toLowerCase(), i])))
const lib = (name) => libraryByFile.value[String(name).split('/').pop().toLowerCase()] || null
const famOfBase = (t) => {
  t = String(t || '').toLowerCase()
  if (!t) return null
  if (/anima/.test(t)) return 'anima'
  if (/z[-_ ]?image/.test(t)) return 'zimage'
  if (/krea/.test(t)) return 'krea2'
  if (/moss/.test(t)) return 'moss'
  if (/qwen/.test(t)) return 'qwen21'
  if (/sdxl|illustrious|noob|pony/.test(t)) return 'sdxl'
  return null
}
const modelItems = computed(() => models.value.map((m) => {
  const item = lib(m.name)
  return { name: m.name, title: item?.name || short(m.name), sub: short(m.name), category: m.folder, item,
    group: families.value[m.family]?.label || 'Other models (choose the type after picking)' }
}))
const pickedItem = computed(() => (f.model ? modelItems.value.find((i) => i.name === f.model) : null))
const loraItems = computed(() => (opts.value?.loras || []).filter((n) => n !== fam.value?.fast_lora && !String(n).endsWith(`/${fam.value?.fast_lora}`)).map((name) => {
  const item = lib(name)
  const base = item?.base_model || ''
  const b = famOfBase(base)
  return { name, title: item?.name || short(name), sub: base || short(name), category: 'loras', item, base, words: item?.trigger_words || [],
    fits: b && familyId.value ? b === familyId.value : null }
}))
const pickers = reactive({ model: false, lora: false })
const lorasOn = computed(() => f.loras.filter((l) => l.on !== false).length)
function toggleLora(l) {
  const i = f.loras.findIndex((x) => x.name === l.name)
  if (i >= 0) return f.loras.splice(i, 1)
  f.loras.push({ name: l.name, strength: 0.8, title: l.title, on: true, tags: true })
  const missing = (l.words || []).filter((w) => !f.prompt.includes(w))
  if (missing.length) f.prompt = `${missing.join(', ')}${f.prompt ? `, ${f.prompt}` : ''}`
}

// ---- tags: the Danbooru list for autocomplete, and each LoRA's own tags ---------------------------------------
// A LoRA's own tags are the words it was trained on that Danbooru does not know (its trigger and concept
// tags: veera, veera_wings), from its file and its library trigger words. They are coloured in the prompt,
// offered first while typing, and left out of the prompt when the LoRA or its tags are switched off.
const tagList = shallowRef([])
const danbooru = computed(() => new Set(tagList.value.map((t) => tagKey(t.name))))
onMounted(async () => {
  try {
    const res = await fetch(api.url('serene/tags'))
    if (res.ok) tagList.value = parseTagList(await res.text())
  } catch { /* offline: no autocomplete from Danbooru, the LoRAs' tags still work */ }
})
const loraMeta = reactive({}) // file name -> {tags: [[tag, pictures]]} | {error}
watch(() => f.loras.map((l) => l.name), (names) => {
  for (const n of names) {
    if (loraMeta[n]) continue
    loraMeta[n] = { tags: [] }
    api.get('serene/lora-tags', { name: n }).then((m) => (loraMeta[n] = m)).catch((e) => (loraMeta[n] = { tags: [], error: e.message }))
  }
}, { immediate: true })
const LORA_COLORS = ['#f59e0b', '#22c55e', '#ec4899', '#a855f7', '#06b6d4', '#ef4444', '#84cc16', '#6366f1']
// rating and quality words captions often carry: never a LoRA's own
const NOT_OWN = new Set(['general', 'sensitive', 'questionable', 'explicit', 'safe', 'nsfw', 'sfw', 'masterpiece', 'best quality',
  'amazing quality', 'high quality', 'good quality', 'normal quality', 'low quality', 'worst quality', 'very aesthetic', 'aesthetic', 'newest', 'recent'])
function ownTags(l) {
  const known = danbooru.value
  const seen = new Set()
  const out = []
  const add = (t) => {
    const k = tagKey(t)
    if (!k || seen.has(k) || NOT_OWN.has(k) || known.has(k)) return
    seen.add(k)
    out.push(t.trim())
  }
  for (const w of lib(l.name)?.trigger_words || []) splitTags(w).forEach(add)
  // From the file: tokens written with underscores (veera_wings, yue_arena_of_valor), and a word without
  // one only when it is in a quarter of the pictures or more (the trigger: veera). Captions write ordinary
  // tags with spaces, and the tag list misses some of those (looking away, beige background).
  const tags = loraMeta[l.name]?.tags || []
  const most = Math.max(0, ...tags.map(([, n]) => n))
  for (const [t, n] of tags) if (n >= 2 && (/_/.test(t) || n >= most / 4)) add(t)
  return out
}
const loraTags = computed(() => f.loras.map((l, i) => ({ lora: l, color: LORA_COLORS[i % LORA_COLORS.length], tags: ownTags(l), on: l.on !== false && l.tags !== false })))
const marks = computed(() => loraTags.value.map((x) => ({ label: x.lora.title, color: x.color, on: x.on, keys: new Set(x.tags.map(tagKey)) })))
const extraTags = computed(() => loraTags.value.flatMap((x) => x.tags.map((t) => ({ name: t, source: short(x.lora.title), color: x.color }))))
// tags of LoRAs that are off, unless a LoRA that is on claims them too
const dropped = computed(() => {
  const keep = new Set(marks.value.filter((m) => m.on).flatMap((m) => [...m.keys]))
  return new Set(marks.value.filter((m) => !m.on).flatMap((m) => [...m.keys]).filter((k) => !keep.has(k)))
})
const inPrompt = computed(() => new Set(splitTags(f.prompt.replace(/\n/g, ',')).map(tagKey)))
function addTag(t) {
  const body = f.prompt.replace(/[\s,]+$/, '')
  f.prompt = body ? `${body}, ${t}` : t
}
const sentPrompt = computed(() => effectivePrompt(f.prompt, { off: f.groupsOff, drop: dropped.value }))
const promptChanged = computed(() => sentPrompt.value !== effectivePrompt(f.prompt))

// ---- size -----------------------------------------------------------------------------------------------------
const ASPECTS = { '1:1': 1, '3:4': 3 / 4, '2:3': 2 / 3, '9:16': 9 / 16, '4:3': 4 / 3, '3:2': 3 / 2, '16:9': 16 / 9 }
const sizeFromImage = ref(false)
function sized(ratio) {
  const area = fam.value ? fam.value.size[0] * fam.value.size[1] : 1024 * 1024
  const w = Math.round(Math.sqrt(area * ratio) / 16) * 16
  return [w, Math.round(w / ratio / 16) * 16]
}
function setAspect(a) {
  f.aspect = a
  sizeFromImage.value = false
  ;[f.width, f.height] = sized(ASPECTS[a] || 1)
}
watch(fam, (x) => { if (x && (!f.width || !f.height)) setAspect(f.aspect) }, { immediate: true })

// ---- pictures ---------------------------------------------------------------------------------------------------
const busy = ref('')
const src = (name) => previews[name] || inputUrl(name)
async function send(file, tag) {
  busy.value = tag
  try {
    const name = await uploadPicture(file)
    previews[name] = URL.createObjectURL(file)
    return name
  } catch (e) {
    app.toast(`Upload failed: ${e.message}`, 'error')
    return ''
  } finally {
    busy.value = ''
  }
}
function sizeFrom(url) {
  const img = new Image()
  img.onload = () => {
    ;[f.width, f.height] = sized(img.naturalWidth / img.naturalHeight)
    sizeFromImage.value = true
  }
  img.src = url
}
async function setImage(file) {
  if (!file) return
  const name = await send(file, 'image')
  if (!name) return
  f.image = name
  f.mask = ''
  sizeFrom(previews[name]) // the picture decides the shape: same proportions at the model's size
}
function clearImage() {
  f.image = f.mask = ''
  f.edit = false
  setAspect(f.aspect)
}
const painter = ref(false)
const maskPreview = ref('')
async function maskDone({ blob, preview }) {
  const name = await send(new File([blob], 'mask.png', { type: 'image/png' }), 'mask')
  if (name) { f.mask = name; maskPreview.value = preview }
}
async function addControl(file) {
  if (!file) return
  const name = await send(file, 'control')
  if (!name) return
  const list = fam.value?.control === 'controlnet' ? opts.value.controlnets : opts.value.patches
  f.controls.push({ image: name, model: list.find((n) => /union|control/i.test(n)) || list[0] || '', preprocessor: 'canny', strength: fam.value?.control === 'controlnet' ? 0.85 : 1, end: 1 })
}
const controlModels = computed(() => (fam.value?.control === 'controlnet' ? opts.value?.controlnets : opts.value?.patches) || [])
async function addReference(file) {
  if (!file) return
  const name = await send(file, 'reference')
  if (name) f.references.push(name)
}
const canImage = computed(() => !!fam.value && (fam.value.img2img || fam.value.edit))
const referenceLabel = computed(() => ({ krea2: 'Style reference', qwen21: 'Reference pictures (people, objects, style)', moss: 'Reference pictures', ipadapter: 'Style / character reference (IP-Adapter)' })[fam.value?.reference] || '')

// ---- running ------------------------------------------------------------------------------------------------------
const { jobs, add, cancel, clear } = useJobs('comfortable-serene-jobs', 120)
const running = ref('')
const problems = computed(() => {
  const p = []
  if (!f.model) p.push('Pick a model.')
  else if (!fam.value) p.push('Choose what kind of model this is.')
  else if (fam.value.missing.length) p.push(`${fam.value.label} also needs ${fam.value.missing.join(' and ')}.`)
  if (f.edit && !f.image) p.push('Add the picture to edit.')
  return p
})
function request() {
  const r = {
    model: f.model, folder: picked.value?.folder, family: familyId.value, prompt: sentPrompt.value,
    negative: effectivePrompt(f.negative, { off: f.negGroupsOff }), width: f.width, height: f.height,
    // what was typed (groups, LoRA tags) for "Use its settings"; stays in the browser
    source: { prompt: f.prompt, negative: f.negative, groupsOff: [...f.groupsOff], negGroupsOff: [...f.negGroupsOff] },
    count: f.count, fast: f.fast && !!fam.value?.fast, draft: f.draft && !!fam.value?.draft, replace: f.replace,
    loras: f.loras.filter((l) => l.on !== false).map((l) => ({ name: l.name, strength: Number(l.strength) })), vae: f.vae || undefined,
    steps: f.steps || undefined, cfg: f.cfg ?? undefined, sampler: f.sampler || undefined, scheduler: f.scheduler || undefined,
    seed: f.randomSeed ? undefined : Number(f.seed) || 0, edit: f.edit,
  }
  if (f.image && canImage.value) Object.assign(r, { image: f.image, mask: f.mask || undefined, denoise: Number(f.denoise) })
  if (fam.value?.control && f.controls.length) r.controls = f.controls
  if (fam.value?.reference && f.references.length) Object.assign(r, { references: f.references, reference_strength: Number(f.referenceStrength) })
  return r
}
async function queue(req, kind) {
  const { source, ...body } = req
  const r = await api.post('serene/run', body)
  const keep = { ...req }
  delete keep.runs
  delete keep.replace
  const batch = Date.now()
  r.prompt_ids.forEach((id, i) => add(id, {
    batch, n: i, kind, seed: r.seeds?.[i] ?? r.seed, width: r.width || req.width, height: r.height || req.height, draft: !!r.draft,
    count: req.count || 1, prompt: String(req.prompt || '').slice(0, 120), req: { ...keep, seed: r.seeds?.[i] ?? r.seed },
  }))
  return r
}
async function generate(kind = 'generate') {
  if (problems.value.length) return app.toast(problems.value[0], 'error')
  running.value = kind
  try {
    let req = request()
    if (kind === 'ideate') {
      // Quick drafts to choose from: the speed LoRA and the tiny VAE when installed, one job per seed.
      req = { ...req, count: 1, runs: f.ideas, seed: undefined, fast: !!fam.value?.fast || req.fast, draft: !!fam.value?.draft }
    }
    const r = await queue(req, kind)
    if (!f.randomSeed) f.seed = r.seed
  } catch (e) {
    app.toast('Not started', 'error', e.message)
  } finally {
    running.value = ''
  }
}

// Ctrl+Enter (Cmd+Enter on a Mac) generates, from anywhere on the screen, the prompt box included;
// with Shift it ideates. Not while a picker, the mask painter or the viewer is open.
onKeyStroke('Enter', (e) => {
  if (!(e.ctrlKey || e.metaKey) || e.altKey || e.repeat) return
  if (pickers.model || pickers.lora || painter.value || viewing.value >= 0 || !opts.value || running.value) return
  e.preventDefault()
  generate(e.shiftKey && !f.edit ? 'ideate' : 'generate')
})

// ---- results: one tile per picture, and one per job still running --------------------------------------------
const isImage = (file) => /\.(png|jpe?g|webp|gif)$/i.test(file.filename)
const tiles = computed(() => {
  const out = []
  // Newest run first; within a run, in the order it was queued (left to right).
  const ordered = [...jobs.value].sort((a, b) => (b.batch || b.at) - (a.batch || a.at) || (a.n || 0) - (b.n || 0))
  for (const j of ordered) {
    if (OPEN.includes(j.state)) {
      for (let i = 0; i < Math.min(j.count || 1, 8); i++) out.push({ key: `${j.id}-${i}`, job: j, state: 'open', first: i === 0 })
    } else if (j.state === 'failed') out.push({ key: j.id, job: j, state: 'failed' })
    else if (j.state === 'done') {
      for (const file of j.files || []) if (isImage(file)) out.push({ key: `${j.id}-${file.filename}`, job: j, file, state: 'done', url: viewUrl(file.view) })
    }
  }
  return out
})
const doneTiles = computed(() => tiles.value.filter((t) => t.state === 'done'))
const waiting = computed(() => jobs.value.filter((j) => OPEN.includes(j.state)).length)
const progress = computed(() => {
  const p = app.comfy?.progress
  return p?.max ? (100 * p.value) / p.max : 0
})
// ComfyUI's own word on what runs now beats a job state polled a moment ago.
const active = (j) => (app.comfy?.running ? app.comfy.running === j.id : j.state === 'running')
const previewUrl = computed(() => (app.previewTick ? api.url('serene/preview', { t: app.previewTick }) : ''))
const TILE = { s: '150px', m: '220px', l: '320px' }
const resultsEl = ref(null)
const viewing = ref(-1)
const show = (t) => { viewing.value = doneTiles.value.indexOf(t) }
async function cancelAll() {
  for (const j of jobs.value.filter((x) => OPEN.includes(x.state))) await cancel(j).catch(() => {})
}

// ---- what to do with a result -----------------------------------------------------------------------------------
const tileFam = (t) => families.value[t.job.req?.family] || null
const round16 = (n) => Math.round(n / 16) * 16
const bestUpscaler = computed(() => {
  const list = opts.value?.upscalers || []
  return list.find((n) => /ultrasharp|remacri|anime|4x/i.test(n)) || list[0] || ''
})
const upscaler = computed(() => (f.upscaler === 'none' ? '' : f.upscaler || bestUpscaler.value))
async function onServer(file) {
  return (await api.post('serene/reuse', { view: file.view })).value // copied on the instance, no upload from here
}
async function keep(t) {
  viewing.value = -1
  try {
    await queue({ ...t.job.req, draft: false, seed: t.job.seed, runs: 1 }, 'keep')
  } catch (e) { app.toast('Not started', 'error', e.message) }
}
async function upscale(t, scale) {
  viewing.value = -1
  const j = t.job
  if (!j.req || !tileFam(t)?.img2img) return app.toast('This result can\'t be upscaled here', 'error', 'Upscale redraws with the model that made it, which has to take a start picture.')
  try {
    const image = await onServer(t.file)
    const w = round16((j.width || 1024) * scale)
    const h = round16((j.height || 1024) * scale)
    await queue({ ...j.req, image, mask: undefined, edit: false, controls: undefined, width: w, height: h, count: 1, runs: 1, draft: false,
      denoise: Number(f.upscaleDenoise), upscaler: upscaler.value || undefined, upscaled: true, seed: j.seed }, 'upscale')
    app.toast(`Upscaling to ${w} × ${h}`, 'info')
  } catch (e) { app.toast('Not started', 'error', e.message) }
}
async function use(t, as) {
  viewing.value = -1
  try {
    const name = await onServer(t.file)
    previews[name] = t.url
    if (as === 'reference') f.references.push(name)
    else {
      f.image = name
      f.mask = ''
      sizeFrom(t.url)
      if (as === 'edit') setEdit(true)
    }
    open.tools = true
  } catch (e) { app.toast(e.message, 'error') }
}
function useSettings(t) {
  viewing.value = -1
  const r = t.job.req || {}
  const typed = r.source || {}
  if (r.model) pickModel(r.model)
  Object.assign(f, {
    family: r.family && !picked.value?.family ? r.family : f.family,
    prompt: typed.prompt ?? r.prompt ?? f.prompt, negative: typed.negative ?? r.negative ?? f.negative,
    groupsOff: typed.groupsOff || [], negGroupsOff: typed.negGroupsOff || [],
    loras: (r.loras || []).map((l) => ({ ...l, title: lib(l.name)?.name || short(l.name), on: true })), fast: !!r.fast, vae: r.vae || '',
    steps: r.steps || null, cfg: r.cfg ?? null, sampler: r.sampler || '', scheduler: r.scheduler || '', seed: t.job.seed, randomSeed: false,
  })
  if (r.width && r.height && t.job.kind !== 'upscale') { f.width = r.width; f.height = r.height }
  app.toast('Settings and seed loaded', 'success')
}
const tileMenu = (t) => [
  t.job.draft && { label: 'Keep (full quality)', icon: Check, onSelect: () => keep(t) },
  tileFam(t)?.img2img && !t.job.draft && { label: 'Upscale ×1.5', icon: Maximize2, onSelect: () => upscale(t, 1.5) },
  tileFam(t)?.img2img && !t.job.draft && { label: 'Upscale ×2', icon: Maximize2, onSelect: () => upscale(t, 2) },
  { separator: true },
  { label: 'Start from this', icon: ImagePlus, onSelect: () => use(t, 'image') },
  opts.value?.edit_model && { label: 'Edit this', icon: PencilLine, onSelect: () => use(t, 'edit') },
  fam.value?.reference && { label: 'Use as reference', icon: Images, onSelect: () => use(t, 'reference') },
  { label: 'Use its settings and seed', icon: Shuffle, onSelect: () => useSettings(t) },
  { label: 'Save', icon: Download, onSelect: () => Object.assign(document.createElement('a'), { href: t.url, download: t.file.filename }).click() },
].filter(Boolean)

// ---- turbo: nonstop generation on the instance (turbo.py) --------------------------------------------------------
const turbo = ref(null)
const turboBusy = ref(false)
const TURBO_ACTIVE = ['starting', 'tuning', 'running', 'draining', 'waiting_download', 'destroy_ready', 'stopping_instance']
const turboOn = computed(() => TURBO_ACTIVE.includes(turbo.value?.phase))
const TURBO_PHASE = {
  starting: 'Starting', tuning: 'Finding the fastest batch size', running: 'Generating', draining: 'Finishing the last jobs',
  waiting_download: 'Waiting for your PC to copy every picture', destroy_ready: 'Your PC has every picture: the hub destroys the instance',
  stopping_instance: 'Stopping the instance', done: 'Finished', stopped: 'Stopped', failed: 'Failed',
}
async function pollTurbo() { try { turbo.value = await api.get('serene/turbo') } catch { /* dashboard restarting */ } }
let turboTimer = null
onMounted(() => { pollTurbo(); turboTimer = setInterval(pollTurbo, 3000) })
onUnmounted(() => clearInterval(turboTimer))
const clock = (s) => {
  s = Math.max(0, Math.round(s || 0))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}` : `${m}:${String(s % 60).padStart(2, '0')}`
}
const turboProgress = computed(() => {
  const t = turbo.value
  if (!t?.started) return 0
  if (t.max_pictures) return Math.min(100, (100 * t.made) / t.max_pictures)
  return Math.min(100, (100 * t.elapsed) / (t.minutes * 60))
})
async function startTurbo() {
  if (problems.value.length) return app.toast(problems.value[0], 'error')
  const t = f.turbo
  if (t.after === 'destroy' && !confirm(`After ${t.minutes} minutes${t.max ? ` or ${t.max} pictures` : ''}, and once the hub on your PC has copied every picture, this instance is destroyed: its disk (models, outputs) is deleted for good. If the hub doesn't report within 30 minutes, it's only stopped. Start?`)) return
  turboBusy.value = true
  try {
    const { source, ...req } = request()
    turbo.value = await api.post('serene/turbo/start', { req, minutes: Number(t.minutes) || 60, max_pictures: Number(t.max) || 0, after: t.after, highvram: !!t.highvram })
  } catch (e) {
    app.toast('Turbo not started', 'error', e.message)
  } finally {
    turboBusy.value = false
  }
}
async function stopTurbo() {
  turboBusy.value = true
  try { turbo.value = await api.post('serene/turbo/stop') } catch (e) { app.toast(e.message, 'error') } finally { turboBusy.value = false }
}

// ---- instance speed (speedup.py) --------------------------------------------------------------------------------
const speed = ref(null)
const speedBusy = ref(false)
watch(() => open.advanced, (v) => { if (v && !speed.value) api.get('serene/speed').then((s) => (speed.value = s)).catch(() => {}) })
async function setHighvram(on) {
  if (app.comfy?.running && !confirm('A job is running. Restarting ComfyUI now stops it. Restart anyway?')) return
  speedBusy.value = true
  try {
    speed.value = await api.post('serene/speed', { highvram: on })
    await api.post('comfy/restart')
    app.toast(on ? 'Models now stay on the GPU' : 'Back to ComfyUI\'s own memory handling', 'success', 'ComfyUI is restarting: about half a minute.')
  } catch (e) {
    app.toast(e.message, 'error')
  } finally {
    speedBusy.value = false
  }
}
</script>

<template>
  <div class="lg:flex lg:h-full lg:min-h-0">
    <!-- Settings ============================================================================================ -->
    <aside class="flex flex-col lg:w-[420px] lg:shrink-0 lg:border-r lg:border-stroke lg:bg-panel">
      <div class="min-h-0 flex-1 space-y-5 px-4 pb-6 pt-4 lg:overflow-y-auto">
        <header class="flex items-center gap-3">
          <div class="flex size-9 items-center justify-center rounded-lg bg-primary-soft text-primary-hover"><Feather class="size-[18px]" /></div>
          <div class="min-w-0 flex-1">
            <h1 class="text-[15px] font-semibold leading-tight">Serene</h1>
            <p class="truncate text-xs text-fg2">Any model, any LoRAs, every tool</p>
          </div>
          <Btn size="sm" variant="ghost" title="Train a LoRA" @click="go('train')"><GraduationCap class="size-4" /> Train</Btn>
        </header>

        <p v-if="loadError" class="flex items-start gap-2 rounded-lg bg-[color-mix(in_srgb,var(--destructive-hover)_14%,transparent)] px-3 py-2 text-sm text-danger-hover"><CircleAlert class="mt-0.5 size-4 shrink-0" /> {{ loadError }}</p>
        <p v-else-if="!opts" class="flex items-center gap-2 py-6 text-sm text-fg2"><LoaderCircle class="size-4 animate-spin" /> Loading…</p>
        <div v-else-if="!models.length" class="rounded-xl border border-subtle bg-card p-4 text-sm">
          <p class="font-medium">No image model installed yet</p>
          <p class="mt-1 text-fg2">Install one from Suggested (Illustrious, Anima, Z-Image, Krea 2, MOSS-Image or Qwen-Image 2.1) and it shows up here.</p>
          <Btn class="mt-3" variant="primary" @click="go('suggested')">Open Suggested</Btn>
        </div>

        <template v-else>
          <!-- Mode ---------------------------------------------------------------------------------------------- -->
          <div class="grid grid-cols-2 rounded-lg border border-subtle bg-card p-0.5 text-sm" role="tablist">
            <button role="tab" :aria-selected="!f.edit" class="flex h-8 items-center justify-center gap-1.5 rounded-md" :class="!f.edit ? 'bg-selected font-medium text-fg' : 'text-fg2 hover:text-fg'" @click="setEdit(false)"><Sparkles class="size-3.5" /> Generate</button>
            <button role="tab" :aria-selected="f.edit" class="flex h-8 items-center justify-center gap-1.5 rounded-md" :class="f.edit ? 'bg-selected font-medium text-fg' : 'text-fg2 hover:text-fg'" @click="setEdit(true)"><PencilLine class="size-3.5" /> Edit</button>
          </div>

          <!-- Model ---------------------------------------------------------------------------------------------- -->
          <section>
            <p class="mb-1.5 text-xs font-medium text-fg2">Model</p>
            <button class="group flex w-full items-center gap-3 rounded-xl border border-subtle bg-card p-2 text-left transition-colors hover:border-border" @click="pickers.model = true">
              <ModelThumb v-if="pickedItem" :src="pickedItem.item?.preview" :mature="pickedItem.item?.preview_mature" :category="pickedItem.category" :alt="pickedItem.title"
                          :item="pickedItem.item || { name: pickedItem.title }" :width="160" small class="aspect-[4/5] w-14 shrink-0 overflow-hidden rounded-lg" />
              <span class="min-w-0 flex-1">
                <span class="line-clamp-2 text-sm font-medium leading-snug">{{ pickedItem?.title || 'Pick a model' }}</span>
                <span class="mt-0.5 block truncate text-[11px] text-muted">{{ fam?.label || (picked ? 'Type unknown' : '') }}</span>
              </span>
              <span class="flex items-center gap-0.5 text-xs text-fg2 group-hover:text-fg">Change <ChevronRight class="size-3.5" /></span>
            </button>
            <label v-if="picked && !picked.family" class="mt-2 flex items-center justify-between gap-3 text-sm">
              <span class="text-warn">What kind of model is this?</span>
              <select v-model="f.family" class="h-8 rounded-md border border-subtle bg-card px-2 text-sm">
                <option value="" disabled>Choose</option>
                <option v-for="x in opts.families" :key="x.id" :value="x.id">{{ x.label }}</option>
              </select>
            </label>
            <p v-if="fam?.missing.length" class="mt-2 flex items-start gap-2 rounded-lg bg-[color-mix(in_srgb,var(--warning)_14%,transparent)] px-3 py-2 text-xs text-warn">
              <CircleAlert class="mt-0.5 size-4 shrink-0" />
              <span>{{ fam.label }} also needs {{ fam.missing.join(' and ') }}. <a class="underline" href="#/suggested">Install its core pack in Suggested</a></span>
            </p>
          </section>

          <!-- The picture being edited ------------------------------------------------------------------------- -->
          <section v-if="f.edit">
            <p class="mb-1.5 text-xs font-medium text-fg2">Picture to edit</p>
            <label class="relative flex min-h-28 cursor-pointer items-center justify-center overflow-hidden rounded-xl border border-dashed border-subtle bg-card hover:border-border">
              <img v-if="f.image" :src="src(f.image)" alt="" class="max-h-56 w-full object-contain" />
              <span v-else class="flex flex-col items-center gap-1 py-6 text-xs text-fg2"><ImagePlus class="size-6" /> Choose the picture to edit</span>
              <span v-if="busy === 'image'" class="absolute inset-0 flex items-center justify-center bg-overlay"><LoaderCircle class="size-6 animate-spin" /></span>
              <input type="file" class="sr-only" accept="image/*" @change="setImage($event.target.files[0])" />
            </label>
          </section>

          <!-- Prompt --------------------------------------------------------------------------------------------- -->
          <section>
            <p class="mb-1.5 text-xs font-medium text-fg2">{{ f.edit ? 'What to change' : 'Prompt' }}</p>
            <PromptBox v-model="f.prompt" v-model:off="f.groupsOff" :rows="5" label="Prompt" :marks="marks" :tags="tagList" :extra="extraTags"
                       :placeholder="f.edit ? 'make it night · change the dress to red, keep everything else' : 'What to make. Tags complete as you type; a line starting with <name begins a group you can switch off.'" />
            <details v-if="promptChanged" class="mt-1 text-xs">
              <summary class="cursor-pointer text-fg2 hover:text-fg">What the model gets</summary>
              <p class="mt-1 break-words rounded-lg bg-panel px-2.5 py-1.5 text-fg2">{{ sentPrompt || '(empty)' }}</p>
            </details>
            <template v-if="fam && fam.negative !== 'zero'">
              <button class="mt-1 flex items-center gap-1 text-xs text-fg2 hover:text-fg" :aria-expanded="open.negative" @click="open.negative = !open.negative">
                <ChevronRight class="size-3.5 transition-transform" :class="open.negative && 'rotate-90'" /> Negative prompt<span v-if="f.negative && !open.negative" class="text-muted">· set</span>
              </button>
              <div v-if="open.negative" class="mt-1.5">
                <PromptBox v-model="f.negative" v-model:off="f.negGroupsOff" :rows="2" label="Negative prompt" :tags="tagList" :placeholder="fam.default_negative" />
                <Btn v-if="fam.default_negative && !f.negative" size="sm" variant="ghost" @click="f.negative = fam.default_negative">Use the usual one</Btn>
              </div>
            </template>
          </section>

          <!-- Size and speed ------------------------------------------------------------------------------------- -->
          <section v-if="!f.edit" class="space-y-2">
            <div class="flex items-center justify-between"><p class="text-xs font-medium text-fg2">Shape</p>
              <span class="text-xs text-muted tabular">{{ f.width }} × {{ f.height }}<template v-if="sizeFromImage"> · from the picture</template></span></div>
            <div class="grid grid-cols-7 gap-1">
              <button v-for="(_, a) in ASPECTS" :key="a" class="h-8 rounded-md border text-[11px]" :disabled="sizeFromImage"
                      :class="f.aspect === a && !sizeFromImage ? 'border-primary bg-primary-soft text-primary-hover' : 'border-subtle bg-card text-fg2 hover:text-fg disabled:opacity-40'" @click="setAspect(a)">{{ a }}</button>
            </div>
          </section>
          <section v-if="fam?.fast || fam?.draft" class="space-y-2 rounded-xl border border-subtle bg-card px-3 py-2.5">
            <Toggle v-if="fam?.fast" v-model="f.fast" label="Fast" hint="The speed LoRA: 8 steps instead of 25. Slightly less detail." />
            <Toggle v-if="fam?.draft" v-model="f.draft" label="Draft" hint="Decoded with the tiny VAE and not saved: Keep the ones you like." />
          </section>

          <!-- LoRAs ---------------------------------------------------------------------------------------------- -->
          <section>
            <div class="mb-1.5 flex items-center justify-between">
              <p class="text-xs font-medium text-fg2">LoRAs <span v-if="f.loras.length" class="text-muted">· {{ lorasOn === f.loras.length ? f.loras.length : `${lorasOn} of ${f.loras.length} on` }}</span></p>
              <Btn size="sm" variant="ghost" @click="pickers.lora = true"><Plus class="size-3.5" /> Add</Btn>
            </div>
            <ul v-if="f.loras.length" class="space-y-1.5">
              <li v-for="(l, i) in f.loras" :key="l.name" class="flex gap-2.5 rounded-xl border border-subtle bg-card p-1.5 transition-opacity">
                <ModelThumb :src="lib(l.name)?.preview" :mature="lib(l.name)?.preview_mature" category="loras" :alt="l.title" :item="lib(l.name) || { name: l.title }"
                            :width="120" small class="aspect-[4/5] w-11 shrink-0 overflow-hidden rounded-lg transition" :class="l.on === false && 'opacity-40 grayscale'" />
                <div class="min-w-0 flex-1">
                  <div class="flex items-start gap-1.5">
                    <span class="mt-[7px] size-2 shrink-0 rounded-full" :style="{ background: loraTags[i]?.color }" title="Its tags are marked in this colour in the prompt" />
                    <p class="min-w-0 flex-1 truncate pt-0.5 text-[13px] font-medium" :class="l.on === false && 'text-muted line-through decoration-1'" :title="l.name">{{ l.title }}</p>
                    <button role="switch" :aria-checked="l.on !== false" :aria-label="`${l.title} on`" :title="l.on === false ? 'Off: not used. Click to switch on.' : 'On. Click to switch off without removing it.'"
                            class="relative mt-0.5 h-4 w-7 shrink-0 rounded-full transition-colors" :class="l.on === false ? 'bg-selected' : 'bg-primary'" @click="l.on = l.on === false">
                      <span class="absolute top-0.5 size-3 rounded-full bg-white shadow transition-[left]" :class="l.on === false ? 'left-0.5' : 'left-[14px]'" />
                    </button>
                    <button class="rounded p-0.5 text-fg2 hover:bg-hover hover:text-fg" :aria-label="`Remove ${l.title}`" @click="f.loras.splice(i, 1)"><X class="size-3.5" /></button>
                  </div>
                  <label class="mt-1 flex items-center gap-2 text-[11px] text-fg2" :class="l.on === false && 'opacity-50'">
                    <input v-model.number="l.strength" type="range" min="-1" max="2" step="0.05" class="min-w-0 flex-1 accent-[var(--primary)]" :aria-label="`${l.title} strength`" />
                    <input v-model.number="l.strength" type="number" step="0.05" class="h-6 w-14 rounded border border-subtle bg-panel px-1 text-right tabular" aria-label="Strength" />
                  </label>
                  <div v-if="loraTags[i]?.tags.length" class="mt-1.5 flex flex-wrap items-center gap-1">
                    <button role="switch" :aria-checked="loraTags[i].on" :aria-label="`${l.title} tags in the prompt`" :disabled="l.on === false"
                            :title="l.on === false ? 'The LoRA is off, so its tags are left out too.' : l.tags === false ? 'Tags off: left out of the prompt. Click to use them.' : 'Tags on. Click to leave them out of the prompt.'"
                            class="flex h-5 items-center gap-1 rounded-md px-1.5 text-[11px] font-medium disabled:opacity-60"
                            :class="loraTags[i].on ? 'bg-primary-soft text-primary-hover' : 'bg-selected text-muted line-through'" @click="l.tags = l.tags === false">
                      Tags {{ loraTags[i].on ? 'on' : 'off' }}
                    </button>
                    <button v-for="t in loraTags[i].tags.slice(0, l.showAll ? 60 : 8)" :key="t"
                            class="h-5 max-w-full truncate rounded-md border px-1.5 text-[11px]"
                            :class="inPrompt.has(tagKey(t)) ? 'border-transparent text-fg' : 'border-dashed border-subtle text-fg2 hover:text-fg'"
                            :style="inPrompt.has(tagKey(t)) ? { background: `color-mix(in srgb, ${loraTags[i].color} 26%, transparent)` } : {}"
                            :title="inPrompt.has(tagKey(t)) ? 'In the prompt' : 'Add to the prompt'" :disabled="inPrompt.has(tagKey(t))" @click="addTag(t)">{{ t }}</button>
                    <button v-if="loraTags[i].tags.length > 8" class="h-5 px-1 text-[11px] text-fg2 hover:text-fg" @click="l.showAll = !l.showAll">{{ l.showAll ? 'fewer' : `+${loraTags[i].tags.length - 8}` }}</button>
                  </div>
                </div>
              </li>
            </ul>
            <button v-else class="flex w-full items-center justify-center gap-1.5 rounded-xl border border-dashed border-subtle py-3 text-xs text-fg2 hover:border-border hover:text-fg" @click="pickers.lora = true">
              <Layers class="size-4" /> Add LoRAs: as many as you like
            </button>
          </section>

          <!-- Pictures and tools ---------------------------------------------------------------------------------- -->
          <section class="rounded-xl border border-subtle bg-card">
            <button class="flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm font-medium" :aria-expanded="open.tools" @click="open.tools = !open.tools">
              <Brush class="size-4 text-fg2" /> <span class="flex-1">Pictures and tools</span>
              <Tag v-if="f.image && !f.edit" tone="primary">{{ f.mask ? 'inpaint' : 'start picture' }}</Tag>
              <Tag v-if="f.controls.length && fam?.control" tone="primary">{{ f.controls.length }} control</Tag>
              <Tag v-if="f.references.length && fam?.reference" tone="primary">{{ f.references.length }} ref</Tag>
              <ChevronDown class="size-4 transition-transform" :class="open.tools && 'rotate-180'" />
            </button>
            <div v-if="open.tools" class="space-y-5 border-t border-stroke px-3 py-3">
              <div v-if="!f.edit">
                <p class="mb-1 flex items-center gap-1.5 text-xs font-medium text-fg2"><ImagePlus class="size-3.5" /> Start picture and inpainting</p>
                <p v-if="!fam?.img2img" class="text-xs text-muted">{{ fam?.label || 'This model' }} changes pictures by instruction: switch to Edit.</p>
                <div v-else class="flex gap-3">
                  <label class="relative flex size-24 shrink-0 cursor-pointer items-center justify-center overflow-hidden rounded-lg border border-dashed border-subtle bg-panel hover:border-border">
                    <img v-if="f.image" :src="src(f.image)" alt="" class="size-full object-cover" />
                    <img v-if="f.image && f.mask && maskPreview" :src="maskPreview" alt="" class="absolute inset-0 size-full object-cover opacity-60 mix-blend-screen" />
                    <ImagePlus v-if="!f.image" class="size-6 text-fg2" />
                    <span v-if="busy === 'image' || busy === 'mask'" class="absolute inset-0 flex items-center justify-center bg-overlay"><LoaderCircle class="size-5 animate-spin" /></span>
                    <input type="file" class="sr-only" accept="image/*" @change="setImage($event.target.files[0])" />
                  </label>
                  <div v-if="f.image" class="min-w-0 flex-1 space-y-2">
                    <label class="flex items-center gap-2 text-xs text-fg2">Change
                      <input v-model.number="f.denoise" type="range" min="0.05" max="1" step="0.05" class="min-w-0 flex-1 accent-[var(--primary)]" />
                      <span class="w-9 text-right tabular">{{ Math.round(f.denoise * 100) }}%</span>
                    </label>
                    <div class="flex flex-wrap gap-1.5">
                      <Btn size="sm" :variant="f.mask ? 'primary' : 'secondary'" @click="painter = true"><Brush class="size-3.5" /> {{ f.mask ? 'Repaint mask' : 'Paint a mask' }}</Btn>
                      <Btn v-if="f.mask" size="sm" variant="ghost" @click="f.mask = ''">No mask</Btn>
                      <Btn size="sm" variant="ghost" @click="clearImage"><Trash2 class="size-3.5" /> Remove</Btn>
                    </div>
                    <p class="text-[11px] text-muted">{{ f.mask ? 'Only the painted part is made again.' : 'Low: stays close to the picture. High: mostly new.' }}</p>
                  </div>
                  <p v-else class="self-center text-xs text-muted">Start from a picture, or paint over part of it to redraw just that.</p>
                </div>
              </div>

              <div>
                <p class="mb-1 flex items-center gap-1.5 text-xs font-medium text-fg2"><Spline class="size-3.5" /> ControlNet (pose, lines, edges)</p>
                <p v-if="!fam?.control" class="text-xs text-muted">Not available for {{ fam?.label || 'this model' }}. It works with SDXL-family models, Anima and Z-Image.</p>
                <template v-else>
                  <div v-for="(c, i) in f.controls" :key="c.image" class="mb-2 flex gap-3 rounded-lg bg-panel p-2">
                    <img :src="src(c.image)" alt="" class="size-16 shrink-0 rounded-md object-cover" />
                    <div class="min-w-0 flex-1 space-y-1.5 text-xs text-fg2">
                      <div class="flex gap-1">
                        <select v-model="c.model" class="h-7 min-w-0 flex-1 rounded-md border border-subtle bg-card px-1" aria-label="ControlNet model">
                          <option value="" disabled>Choose a ControlNet</option>
                          <option v-for="n in controlModels" :key="n" :value="n">{{ n.split('/').pop() }}</option>
                        </select>
                        <Btn variant="ghost" size="icon-sm" aria-label="Remove this control" @click="f.controls.splice(i, 1)"><X class="size-4" /></Btn>
                      </div>
                      <select v-model="c.preprocessor" class="h-7 w-full rounded-md border border-subtle bg-card px-1" aria-label="What the picture is">
                        <option value="none">Already a control map</option>
                        <option value="canny">A photo: find its edges</option>
                        <option value="lineart">A photo: make line art</option>
                        <option v-if="opts.preprocessors.includes('pose')" value="pose">A photo: take the pose</option>
                      </select>
                      <label class="flex items-center gap-2">Hold
                        <input v-model.number="c.strength" type="range" min="0" max="1.5" step="0.05" class="min-w-0 flex-1 accent-[var(--primary)]" />
                        <span class="w-8 text-right tabular">{{ Number(c.strength).toFixed(2) }}</span>
                      </label>
                    </div>
                  </div>
                  <label class="inline-flex h-7 cursor-pointer items-center gap-1.5 rounded-md border border-subtle bg-panel px-2.5 text-xs font-medium hover:bg-hover">
                    <LoaderCircle v-if="busy === 'control'" class="size-4 animate-spin" /><Plus v-else class="size-4" /> Add a control picture
                    <input type="file" class="sr-only" accept="image/*" @change="addControl($event.target.files[0]); $event.target.value = ''" />
                  </label>
                  <p v-if="!controlModels.length" class="mt-1 text-xs text-warn">No ControlNet for this model is installed. <a class="underline" href="#/suggested">Find one in Suggested</a></p>
                </template>
              </div>

              <div>
                <p class="mb-1 flex items-center gap-1.5 text-xs font-medium text-fg2"><Images class="size-3.5" /> {{ referenceLabel || 'Reference pictures' }}</p>
                <p v-if="!fam?.reference" class="text-xs text-muted">Not available for {{ fam?.label || 'this model' }}. Qwen-Image 2.1 takes up to 10, Krea 2 a style, SDXL models use IP-Adapter.</p>
                <template v-else>
                  <p v-if="!fam.reference_ready" class="mb-2 text-xs text-warn">
                    {{ fam.reference === 'ipadapter' ? 'Needs the IP-Adapter Plus node pack and its models' : 'Needs its reference LoRA' }}. <a class="underline" href="#/suggested">Install it from Suggested</a>
                  </p>
                  <div class="flex flex-wrap gap-2">
                    <div v-for="(r, i) in f.references" :key="r" class="relative size-16 overflow-hidden rounded-lg bg-panel">
                      <img :src="src(r)" alt="" class="size-full object-cover" />
                      <button class="absolute right-0.5 top-0.5 rounded bg-overlay p-0.5" aria-label="Remove this reference" @click="f.references.splice(i, 1)"><X class="size-3.5" /></button>
                    </div>
                    <label v-if="f.references.length < fam.max_references" class="flex size-16 cursor-pointer items-center justify-center rounded-lg border border-dashed border-subtle bg-panel hover:border-border">
                      <LoaderCircle v-if="busy === 'reference'" class="size-5 animate-spin" /><Plus v-else class="size-5 text-fg2" />
                      <input type="file" class="sr-only" accept="image/*" @change="addReference($event.target.files[0]); $event.target.value = ''" />
                    </label>
                  </div>
                  <label v-if="f.references.length && fam.reference !== 'qwen21' && fam.reference !== 'krea2'" class="mt-2 flex items-center gap-2 text-xs text-fg2">Strength
                    <input v-model.number="f.referenceStrength" type="range" min="0" max="1.5" step="0.05" class="min-w-0 flex-1 accent-[var(--primary)]" />
                    <span class="w-8 text-right tabular">{{ Number(f.referenceStrength).toFixed(2) }}</span>
                  </label>
                  <p v-if="fam.reference === 'qwen21' && f.references.length" class="mt-1 text-xs text-muted">Say in the prompt what to take from each: “the woman from picture 1 wearing the jacket from picture 2”.</p>
                </template>
              </div>
            </div>
          </section>

          <!-- Turbo ----------------------------------------------------------------------------------------------- -->
          <section v-if="!f.edit" class="rounded-xl border bg-card" :class="turboOn ? 'border-primary' : 'border-subtle'">
            <button class="flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm font-medium" :aria-expanded="open.turbo || turboOn" @click="open.turbo = !open.turbo">
              <Zap class="size-4" :class="turboOn ? 'text-primary-hover' : 'text-fg2'" /> <span class="flex-1">Turbo: nonstop</span>
              <Tag v-if="turboOn" tone="primary"><LoaderCircle class="size-3 animate-spin" /> {{ turbo.made }} made</Tag>
              <ChevronDown class="size-4 transition-transform" :class="(open.turbo || turboOn) && 'rotate-180'" />
            </button>
            <div v-if="open.turbo || turboOn" class="space-y-3 border-t border-stroke px-3 py-3 text-sm">
              <!-- a run going, or the last one -->
              <div v-if="turbo && turbo.phase !== 'idle'" class="space-y-2">
                <div class="flex items-center gap-2">
                  <span class="min-w-0 flex-1 font-medium" :class="turbo.phase === 'failed' ? 'text-danger-hover' : ''">{{ TURBO_PHASE[turbo.phase] || turbo.phase }}</span>
                  <Btn v-if="turboOn && !['waiting_download', 'destroy_ready', 'stopping_instance'].includes(turbo.phase)" size="sm" variant="secondary" :loading="turboBusy" @click="stopTurbo"><Square class="size-3.5" /> Stop</Btn>
                  <Btn v-else-if="turbo.phase === 'waiting_download'" size="sm" variant="ghost" :loading="turboBusy" title="Cancel the stop/destroy: keep the instance running" @click="stopTurbo">Keep instance</Btn>
                </div>
                <Bar :value="turboProgress" :indeterminate="turbo.phase === 'starting' || turbo.phase === 'tuning'" label="Turbo progress" />
                <div class="grid grid-cols-3 gap-2 text-center">
                  <div class="rounded-lg bg-panel py-1.5"><p class="text-base font-semibold tabular">{{ turbo.made }}</p><p class="text-[11px] text-muted">pictures</p></div>
                  <div class="rounded-lg bg-panel py-1.5"><p class="text-base font-semibold tabular">{{ turbo.steady_per_hour || turbo.per_hour || '–' }}</p><p class="text-[11px] text-muted">per hour</p></div>
                  <div class="rounded-lg bg-panel py-1.5"><p class="text-base font-semibold tabular">{{ turbo.phase === 'running' || turbo.phase === 'tuning' ? clock(turbo.remaining) : clock(turbo.elapsed) }}</p><p class="text-[11px] text-muted">{{ turbo.phase === 'running' || turbo.phase === 'tuning' ? 'left' : 'ran' }}</p></div>
                </div>
                <p class="text-[11px] text-muted">
                  <template v-if="turbo.batch">Batch of {{ turbo.batch }} · {{ turbo.sec_per_picture }} s a picture<template v-if="Object.keys(turbo.tune || {}).length"> (measured: <template v-for="(s, b, i) in turbo.tune" :key="b">{{ i ? ', ' : '' }}{{ b }} → {{ s }} s</template>)</template> · </template>
                  {{ turbo.steps }} steps · no previews<template v-if="turbo.highvram"> · models kept on the GPU</template><template v-if="turbo.failed_jobs"> · {{ turbo.failed_jobs }} failed</template>
                </p>
                <p v-if="turbo.note" class="text-xs text-fg2">{{ turbo.note }}</p>
                <p v-if="turbo.error" class="text-xs text-danger-hover">{{ turbo.error }}</p>
                <p v-if="turbo.after !== 'keep'" class="text-xs" :class="turbo.hub?.watching ? 'text-fg2' : 'text-warn'">
                  Then {{ turbo.after === 'destroy' ? 'destroy' : 'stop' }} the instance.
                  <template v-if="turbo.hub?.watching">The hub on your PC is copying pictures ({{ turbo.hub.copied }} so far) to {{ turbo.hub.dir }}.</template>
                  <template v-else>The hub on your PC hasn't called in: start it and connect it to this instance, or the instance will only be stopped.</template>
                </p>
                <div v-if="turbo.recent?.length" class="grid grid-cols-6 gap-1">
                  <img v-for="r in turbo.recent.slice(0, 6)" :key="r.filename" :src="viewUrl(r.view)" alt="" loading="lazy" class="aspect-square w-full rounded-md object-cover" />
                </div>
              </div>
              <!-- settings for the next run -->
              <template v-if="!turboOn">
                <div class="grid grid-cols-2 gap-2">
                  <label class="text-xs text-fg2">Run for (minutes)<input v-model.number="f.turbo.minutes" type="number" min="1" max="1440" class="mt-1 h-8 w-full rounded-md border border-subtle bg-panel px-2 text-sm text-fg" /></label>
                  <label class="text-xs text-fg2">Or stop after (pictures)<input v-model.number="f.turbo.max" type="number" min="0" placeholder="no limit" class="mt-1 h-8 w-full rounded-md border border-subtle bg-panel px-2 text-sm text-fg" /></label>
                </div>
                <label class="flex items-center justify-between gap-3"><span class="text-fg2">Then</span>
                  <select v-model="f.turbo.after" class="h-8 max-w-[70%] rounded-md border border-subtle bg-panel px-2 text-xs">
                    <option value="keep">Keep the instance running</option>
                    <option value="stop">Stop the instance once my PC has every picture</option>
                    <option value="destroy">Destroy the instance once my PC has every picture</option>
                  </select>
                </label>
                <Toggle v-model="f.turbo.highvram" label="Keep models on the GPU" hint="Faster; restarts ComfyUI once if it's off." />
                <p class="text-[11px] text-muted">Same quality as Generate: the GPU never waits for the next job, the fastest batch size is measured first, no previews. Write {red|blue} dress in the prompt for a random pick each batch. Pictures go to output/turbo/; the hub on your PC copies them as they come.</p>
                <Btn variant="primary" class="w-full" :loading="turboBusy" @click="startTurbo"><Zap class="size-4" /> Start turbo</Btn>
              </template>
            </div>
          </section>

          <!-- Settings ----------------------------------------------------------------------------------------------- -->
          <section class="rounded-xl border border-subtle bg-card">
            <button class="flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm font-medium" :aria-expanded="open.advanced" @click="open.advanced = !open.advanced">
              <SlidersHorizontal class="size-4 text-fg2" /> <span class="flex-1">Settings</span>
              <Tag v-if="f.vae">VAE</Tag><Tag v-if="!f.randomSeed">fixed seed</Tag>
              <ChevronDown class="size-4 transition-transform" :class="open.advanced && 'rotate-180'" />
            </button>
            <div v-if="open.advanced && fam" class="space-y-2.5 border-t border-stroke px-3 py-3 text-sm">
              <label class="flex items-center justify-between gap-3"><span class="text-fg2">VAE</span>
                <select v-model="f.vae" class="h-8 max-w-[65%] rounded-md border border-subtle bg-panel px-2 text-xs">
                  <option value="">{{ fam.vae_baked ? 'The one inside the model' : `The usual one for ${fam.label}` }}</option>
                  <option v-for="v in opts.vaes" :key="v" :value="v">{{ v }}</option>
                </select>
              </label>
              <template v-if="!fam.fixed_sampling">
                <div class="grid grid-cols-2 gap-2">
                  <label class="text-xs text-fg2">Steps<input v-model.number="f.steps" type="number" min="1" max="200" :placeholder="String(fam.steps)" class="mt-1 h-8 w-full rounded-md border border-subtle bg-panel px-2 text-sm text-fg" /></label>
                  <label class="text-xs text-fg2">CFG<input v-model.number="f.cfg" type="number" min="0" max="30" step="0.5" :placeholder="String(fam.cfg)" class="mt-1 h-8 w-full rounded-md border border-subtle bg-panel px-2 text-sm text-fg" /></label>
                  <label class="text-xs text-fg2">Sampler
                    <select v-model="f.sampler" class="mt-1 h-8 w-full rounded-md border border-subtle bg-panel px-1 text-xs text-fg">
                      <option value="">{{ fam.sampler }} (usual)</option><option v-for="s in opts.samplers" :key="s" :value="s">{{ s }}</option>
                    </select></label>
                  <label class="text-xs text-fg2">Scheduler
                    <select v-model="f.scheduler" class="mt-1 h-8 w-full rounded-md border border-subtle bg-panel px-1 text-xs text-fg">
                      <option value="">{{ fam.scheduler }} (usual)</option><option v-for="s in opts.schedulers" :key="s" :value="s">{{ s }}</option>
                    </select></label>
                </div>
                <p class="text-[11px] text-muted">Empty means the usual value for this model{{ f.fast && fam.fast ? ' in Fast mode' : '' }}.</p>
              </template>
              <p v-else class="text-xs text-muted">{{ fam.label }} Turbo runs its own fixed 8 steps.</p>
              <div class="flex flex-wrap items-center gap-3">
                <Toggle v-model="f.randomSeed" label="New seed each run" class="flex-1" />
                <input v-if="!f.randomSeed" v-model.number="f.seed" type="number" class="h-8 w-36 rounded-md border border-subtle bg-panel px-2 text-sm" aria-label="Seed" />
              </div>
              <label class="flex items-center justify-between gap-3"><span class="text-fg2">Ideate makes</span>
                <select v-model.number="f.ideas" class="h-8 rounded-md border border-subtle bg-panel px-2 text-xs">
                  <option v-for="n in [4, 6, 8, 12, 16]" :key="n" :value="n">{{ n }} drafts</option>
                </select>
              </label>
              <div class="space-y-2 border-t border-stroke pt-2.5">
                <p class="text-xs font-medium text-fg2">Upscale</p>
                <label class="flex items-center justify-between gap-3"><span class="text-fg2">Enlarge with</span>
                  <select v-model="f.upscaler" class="h-8 max-w-[60%] rounded-md border border-subtle bg-panel px-2 text-xs">
                    <option value="">{{ bestUpscaler ? `${short(bestUpscaler)} (best installed)` : 'A plain resize (no upscale model installed)' }}</option>
                    <option value="none">A plain resize</option>
                    <option v-for="u in opts.upscalers" :key="u" :value="u">{{ short(u) }}</option>
                  </select>
                </label>
                <label class="flex items-center gap-2 text-xs text-fg2">Redraw
                  <input v-model.number="f.upscaleDenoise" type="range" min="0.1" max="0.7" step="0.05" class="min-w-0 flex-1 accent-[var(--primary)]" />
                  <span class="w-9 text-right tabular">{{ Math.round(f.upscaleDenoise * 100) }}%</span>
                </label>
                <p class="text-[11px] text-muted">Upscale enlarges a result, then redraws it with the same model, LoRAs and seed: small details get many more pixels. Higher redraw adds more detail but changes more.</p>
              </div>
              <Toggle v-model="f.replace" label="Generate replaces what is waiting" hint="Off: each press queues more." />
              <div class="border-t border-stroke pt-2.5">
                <p class="flex items-center gap-1.5 text-xs font-medium text-fg2"><Gauge class="size-3.5" /> Instance speed</p>
                <p v-if="!speed" class="mt-1 flex items-center gap-2 text-xs text-fg2"><LoaderCircle class="size-3.5 animate-spin" /> Checking…</p>
                <template v-else>
                  <div class="mt-1 flex items-start justify-between gap-3">
                    <p class="min-w-0 text-xs text-muted">Keep models on the GPU: about a third faster with a speed LoRA. Switch it off before video models bigger than the GPU's memory. ComfyUI restarts.</p>
                    <Btn size="sm" :variant="speed.highvram ? 'secondary' : 'primary'" :loading="speedBusy" @click="setHighvram(!speed.highvram)">{{ speed.highvram ? 'Switch off' : 'Switch on' }}</Btn>
                  </div>
                  <p class="mt-1 text-[11px]" :class="speed.throttled ? 'text-warn' : 'text-muted'">
                    <template v-if="speed.threads">CPU threads capped at {{ speed.threads }} ({{ speed.cpu_quota || speed.host_cores }} of {{ speed.host_cores }} cores).</template>
                    <template v-else-if="speed.throttled">ComfyUI starts more threads than this container may use: it gets throttled. Switching the setting above caps them.</template>
                    <template v-else>CPU threads need no cap on this host.</template>
                  </p>
                </template>
              </div>
            </div>
          </section>
        </template>
      </div>

      <!-- Generate: pinned under the settings (desktop) or above the tab bar (phone) -->
      <div v-if="opts && models.length"
           class="fixed inset-x-0 bottom-[calc(56px+env(safe-area-inset-bottom))] z-20 border-t border-stroke bg-panel px-4 py-3 md:bottom-0 md:left-[72px] lg:sticky lg:left-0">
        <div class="flex items-center gap-2">
          <!-- phone: the newest picture, a tap away -->
          <button v-if="tiles.length" class="relative size-10 shrink-0 overflow-hidden rounded-md border border-subtle bg-card lg:hidden" :aria-label="`Results: ${doneTiles.length}`"
                  @click="resultsEl?.scrollIntoView({ behavior: 'smooth', block: 'start' })">
            <img v-if="doneTiles[0]" :src="doneTiles[0].url" alt="" class="size-full object-cover" />
            <LoaderCircle v-if="waiting" class="absolute inset-0 m-auto size-4 animate-spin text-white drop-shadow" />
          </button>
          <label class="flex items-center gap-1.5 text-xs text-fg2" title="Pictures per run">
            <LayoutGrid class="size-4" />
            <select v-model.number="f.count" class="h-10 rounded-md border border-subtle bg-card px-1.5 text-sm text-fg" aria-label="Pictures per run">
              <option v-for="n in [1, 2, 3, 4, 6, 8]" :key="n" :value="n">{{ n }}</option>
            </select>
          </label>
          <Btn v-if="!f.edit" size="lg" :loading="running === 'ideate'" :title="`${f.ideas} quick drafts, each with its own seed${fam?.fast ? ', with the speed LoRA' : ''}${fam?.draft ? ' and the tiny VAE' : ''} (Ctrl+Shift+Enter)`" @click="generate('ideate')">
            <Sparkles v-if="running !== 'ideate'" class="size-4" /> Ideate
          </Btn>
          <Btn variant="primary" size="lg" class="flex-1" :loading="running === 'generate'" title="Ctrl+Enter" @click="generate('generate')">
            <template v-if="running !== 'generate'"><Eye v-if="f.draft && fam?.draft" class="size-4" /><PencilLine v-else-if="f.edit" class="size-4" /><Shuffle v-else class="size-4" /></template>
            {{ f.edit ? 'Edit' : f.draft && fam?.draft ? 'Draft' : 'Generate' }}
          </Btn>
        </div>
      </div>
    </aside>

    <!-- Results ============================================================================================== -->
    <section ref="resultsEl" class="min-w-0 flex-1 scroll-mt-2 px-4 pb-40 pt-4 lg:overflow-y-auto lg:px-5 lg:pb-6">
      <div class="mb-3 flex items-center gap-2">
        <h2 class="text-sm font-medium">Results</h2>
        <span v-if="doneTiles.length" class="text-xs text-muted tabular">{{ doneTiles.length }}</span>
        <Tag v-if="waiting" tone="primary"><LoaderCircle class="size-3 animate-spin" /> {{ waiting }} running</Tag>
        <div class="ml-auto flex items-center gap-1">
          <Btn v-if="waiting" size="sm" variant="ghost" @click="cancelAll"><Square class="size-3.5" /> Stop all</Btn>
          <div class="flex rounded-md border border-subtle bg-card p-0.5" role="group" aria-label="Picture size">
            <button v-for="s in ['s', 'm', 'l']" :key="s" class="h-6 w-7 rounded text-[11px] font-medium uppercase" :class="f.tile === s ? 'bg-selected text-fg' : 'text-fg2 hover:text-fg'" :aria-pressed="f.tile === s" @click="f.tile = s">{{ s }}</button>
          </div>
          <Btn v-if="doneTiles.length" size="sm" variant="ghost" @click="clear">Clear</Btn>
        </div>
      </div>

      <div v-if="!tiles.length" class="flex min-h-[50dvh] flex-col items-center justify-center rounded-2xl border border-dashed border-subtle px-6 text-center">
        <div class="flex size-12 items-center justify-center rounded-xl bg-primary-soft text-primary-hover"><Feather class="size-6" /></div>
        <p class="mt-3 font-medium">Your pictures appear here</p>
        <p class="mt-1 max-w-sm text-sm text-fg2"><b class="font-medium text-fg">Generate</b> makes {{ f.count > 1 ? `${f.count} pictures` : 'a picture' }}; press it again to queue more. <b class="font-medium text-fg">Ideate</b> makes {{ f.ideas }} quick drafts to choose from: Keep the ones you like, then Upscale them.</p>
      </div>

      <ul v-else class="grid gap-2" :style="{ gridTemplateColumns: `repeat(auto-fill, minmax(min(${TILE[f.tile] || TILE.m}, 100%), 1fr))` }">
        <li v-for="t in tiles" :key="t.key" class="group relative overflow-hidden rounded-xl border border-subtle bg-card"
            :style="{ aspectRatio: `${t.job.width || 3} / ${t.job.height || 4}` }">
          <!-- running -->
          <template v-if="t.state === 'open'">
            <img v-if="t.first && active(t.job) && previewUrl" :src="previewUrl" alt="Preview" class="absolute inset-0 size-full object-cover" />
            <div class="absolute inset-0 flex flex-col items-center justify-center gap-2 p-3 text-xs text-fg2" :class="t.first && active(t.job) && previewUrl && 'bg-black/20'">
              <LoaderCircle class="size-5 animate-spin" />
              <span>{{ active(t.job) ? 'Making it' : 'Waiting' }}<template v-if="t.job.kind === 'upscale'"> · upscale</template><template v-else-if="t.job.kind === 'keep'"> · keep</template><template v-else-if="t.job.draft"> · draft</template></span>
            </div>
            <Bar v-if="t.first && active(t.job)" :value="progress" :indeterminate="!progress" class="absolute inset-x-2 bottom-2" label="Progress" />
            <button v-if="t.first" class="absolute right-1.5 top-1.5 rounded-md bg-black/50 p-1 text-white opacity-0 transition-opacity hover:bg-black/70 focus:opacity-100 group-hover:opacity-100" aria-label="Cancel" @click="cancel(t.job).catch((e) => app.toast(e.message, 'error'))"><X class="size-3.5" /></button>
          </template>
          <!-- failed -->
          <div v-else-if="t.state === 'failed'" class="absolute inset-0 flex flex-col gap-1 overflow-y-auto p-3 text-xs">
            <span class="flex items-center gap-1 font-medium text-danger-hover"><CircleAlert class="size-3.5" /> Failed</span>
            <span class="break-words text-fg2">{{ t.job.error }}</span>
          </div>
          <!-- done -->
          <template v-else>
            <button class="absolute inset-0" :aria-label="`Open result ${doneTiles.indexOf(t) + 1}`" @click="show(t)">
              <img :src="t.url" :alt="t.job.prompt || 'Result'" loading="lazy" class="size-full object-cover" />
            </button>
            <div class="pointer-events-none absolute inset-x-0 top-0 flex gap-1 p-1.5">
              <Tag v-if="t.job.draft" class="bg-black/60 text-warn backdrop-blur">draft</Tag>
              <Tag v-else-if="t.job.kind === 'upscale'" class="bg-black/60 text-white backdrop-blur">{{ t.job.width }}×{{ t.job.height }}</Tag>
            </div>
            <div class="absolute inset-x-0 bottom-0 flex items-center gap-1 bg-gradient-to-t from-black/70 to-transparent p-1.5 pt-6 opacity-0 transition-opacity focus-within:opacity-100 group-hover:opacity-100 max-lg:opacity-100">
              <button v-if="t.job.draft" class="flex h-7 items-center gap-1 rounded-md bg-primary px-2 text-xs font-medium text-white hover:bg-primary-hover" @click="keep(t)"><Check class="size-3.5" /> Keep</button>
              <button v-else-if="tileFam(t)?.img2img" class="flex h-7 items-center gap-1 rounded-md bg-black/60 px-2 text-xs font-medium text-white backdrop-blur hover:bg-black/80" @click="upscale(t, 1.5)"><Maximize2 class="size-3.5" /> Upscale</button>
              <span class="flex-1" />
              <span class="rounded-md bg-black/60 backdrop-blur [&_button]:text-white [&_button:hover]:bg-black/40"><Menu :items="tileMenu(t)" label="Result actions" /></span>
            </div>
          </template>
        </li>
      </ul>
    </section>

    <ModelPicker v-model:open="pickers.model" title="Pick a model" description="Checkpoints and diffusion models on this instance." :items="modelItems" :selected="f.model ? [f.model] : []"
                 empty="No image model installed." @pick="(i) => pickModel(i.name)" />
    <ModelPicker v-model:open="pickers.lora" title="LoRAs" :description="`Tap to add or remove. ${fam ? `Marked ones were made for another base than ${fam.label}.` : ''}`"
                 :items="loraItems" :selected="f.loras.map((l) => l.name)" multiple empty="No LoRA installed on this instance." @toggle="toggleLora">
      <template #empty><a class="text-primary underline" href="#/suggested">Find some in Suggested</a></template>
    </ModelPicker>
    <MaskPainter v-model:open="painter" :src="f.image ? src(f.image) : ''" @done="maskDone" />
    <SereneViewer v-model:index="viewing" :items="doneTiles" :can-upscale="!!(doneTiles[viewing] && tileFam(doneTiles[viewing])?.img2img)"
                  :can-reference="!!fam?.reference" :can-edit="!!opts?.edit_model" @keep="keep" @upscale="upscale" @use="use" @settings="useSettings" />
  </div>
</template>
