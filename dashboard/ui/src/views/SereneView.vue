<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, shallowRef, watch } from 'vue'
import { onKeyStroke } from '@vueuse/core'
import {
  Feather, ImagePlus, X, Plus, ChevronDown, LoaderCircle, Square, Download, Layers, SlidersHorizontal, CircleAlert, Shuffle,
  Brush, Spline, Images, PencilLine, GraduationCap, Gauge, Trash2, Eye, Sparkles, Maximize2, Check, LayoutGrid, ChevronRight, Zap,
  ScanFace, ImageUp, Tags, Dices, Undo2, Wand2,
} from '@lucide/vue'
import { api } from '../lib/api'
import { go, route } from '../lib/route'
import { ACTIVE, useApp } from '../stores/app'
import { bytes } from '../lib/format'
import { OPEN, useJobs, uploadPicture, viewUrl, inputUrl } from '../lib/jobs'
import TagPresets from '../components/TagPresets.vue'
import SereneVariety from '../components/SereneVariety.vue'
import Btn from '../components/ui/Btn.vue'
import Tag from '../components/ui/Tag.vue'
import Bar from '../components/ui/Bar.vue'
import Toggle from '../components/ui/Toggle.vue'
import Menu from '../components/ui/Menu.vue'
import MaskStudio from '../components/MaskStudio.vue'
import ModelThumb from '../components/ModelThumb.vue'
import ModelPicker from '../components/ModelPicker.vue'
import SereneTabs from '../components/SereneTabs.vue'
import SereneViewer from '../components/SereneViewer.vue'
import SerenePaste from '../components/SerenePaste.vue'
import PromptBox from '../components/PromptBox.vue'
import LoraCardDialog from '../components/LoraCardDialog.vue'
import SereneInstall from '../components/SereneInstall.vue'
import { loadTools, toolState } from '../lib/sereneTools'
import { cardOf, cardPicture, isIn, putIn, shared, takeOut } from '../lib/loraCards'
import { effectivePrompt, parseTagList, promptText, splitTags, tagKey } from '../lib/prompt'
import { openRetouch } from '../lib/retouch'
import { settingsPart } from '../lib/pictureHead'
import { HANDOVER, pastedPicture, pastedSource, readHandover } from '../lib/handover'
import { fillIn, firstTry, heldInstalls, installRow, installSize, notShown, stillMissing } from '../lib/missing'
import { openTabs, addTab, duplicateTab, closeTab, restoreTab, renameTab, moveTab, tabLabel, tellApart, isEmptyForm } from '../lib/tabs'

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
const readOptions = () => { if (opts.value) api.get('serene').then((o) => (opts.value = o)).catch(() => {}) }
watch(() => app.models, () => { readOptions(); loadTools() })
// Install here (components/SereneInstall.vue): what each tool needs is installed where the tool is.
onMounted(loadTools)
watch(() => toolState.ready, readOptions) // something installed from here is ready (or ComfyUI is back with new nodes)
watch(() => app.comfy?.connected, (on, was) => { if (on && was === false) { readOptions(); loadTools() } })
const toolLeft = (key) => (toolState.tools?.tools?.[key]?.options || []).filter((o) => !o.installed || o.restart)

// ---- the form, remembered between visits: one per tab (lib/tabs.js), `f` being the tab in view ---------------------
const KEY = 'comfortable-serene' // the one form saved before there were tabs: it becomes the first tab
const TABS_KEY = 'comfortable-serene-tabs'
const blank = () => ({
  model: '', family: '', edit: false, prompt: '', negative: '', aspect: '3:4', width: 0, height: 0, customSize: false, count: 1, fast: false, draft: false,
  loras: [], vae: '', steps: null, cfg: null, sampler: '', scheduler: '', seed: 0, randomSeed: true,
  image: '', mask: '', denoise: 0.6, controls: [], references: [], referenceStrength: 0.8, replace: false,
  ideas: 6, upscaler: '', upscaleDenoise: 0.35, tile: 'm', v: 2, groupsOff: [], negGroupsOff: [],
  turbo: { minutes: 60, max: null, after: 'keep', highvram: true },
  // quality tags put before the prompt (the model's own set, or yours), and the usual negative when yours is empty
  quality: { on: true, style: 'auto', custom: '', negative: true },
  detailOn: false, detailers: [{ detector: '', denoise: 0.4, prompt: '', on: true }], // the face detailer's passes
  batch: 8, // pictures per job: a press of more is several jobs
  mods: { on: false, pools: [], seedJump: false, sweep: { param: '', from: null, to: null }, shapes: [] }, // variety across pictures
})
const stored = (key) => { try { return JSON.parse(localStorage.getItem(key) || 'null') } catch { return null } }
const copyOf = (x) => JSON.parse(JSON.stringify(x))
/** A saved form made whole, as its own copy: settings added since it was saved get their defaults. */
function whole(form) {
  const b = blank()
  const out = { ...b, ...copyOf(form || {}), v: 2 }
  if (form?.v !== 2) out.replace = false // pressing Generate again now queues more instead of replacing
  for (const [k, v] of Object.entries(b)) if (v && typeof v === 'object' && !Array.isArray(v)) out[k] = { ...v, ...(out[k] || {}) }
  return out
}
const tabs = reactive(openTabs(stored(TABS_KEY), stored(KEY)))
const tabNow = () => tabs.tabs.find((t) => t.id === tabs.active)
const f = reactive(whole(tabNow().form))
// the tab in view is saved from `f`; the others as they were left
watch([f, tabs], () => {
  try { localStorage.setItem(TABS_KEY, JSON.stringify({ ...tabs, tabs: tabs.tabs.map((t) => (t.id === tabs.active ? { ...t, form: f } : t)) })) } catch { /* private mode */ }
}, { deep: true })
const sections = () => ({ negative: false, tools: !!(f.image || f.controls.length || f.references.length), advanced: false, turbo: false,
  presets: false, variety: f.mods.on })
const open = reactive(sections())
const limits = computed(() => opts.value?.limits || { batch: 8, max_batch: 64, max_count: 10000 })
const previews = reactive({}) // input name -> object URL of what was just uploaded

const models = computed(() => opts.value?.models || [])
const families = computed(() => Object.fromEntries((opts.value?.families || []).map((x) => [x.id, x])))
const picked = computed(() => models.value.find((m) => m.name === f.model) || null)
const familyId = computed(() => f.family || picked.value?.family || '')
const fam = computed(() => families.value[familyId.value] || null)
// First visit, or a tab whose model isn't on this instance: the first model that is ready to run.
function ensureModel() {
  if (!opts.value || (f.model && models.value.some((m) => m.name === f.model))) return
  const ready = models.value.find((m) => m.family && !families.value[m.family].missing.length) || models.value.find((m) => m.family)
  f.model = ready?.name || ''
}
watch(opts, ensureModel)
function pickModel(name) {
  f.model = name
  f.family = ''
  f.steps = f.cfg = null
  f.sampler = f.scheduler = ''
  if (!fam.value?.fast) f.fast = false
  if (!fam.value?.edit) f.edit = false
  if (!sizeFromImage.value && !f.customSize) setAspect(f.aspect)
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
const card = (name) => cardOf(app.loraCards, name) // a LoRA's thumbnail and default prompt
const loraItems = computed(() => (opts.value?.loras || []).filter((n) => n !== fam.value?.fast_lora && !String(n).endsWith(`/${fam.value?.fast_lora}`)).map((name) => {
  const item = lib(name)
  const base = item?.base_model || ''
  const b = famOfBase(base)
  const c = card(name)
  return { name, title: item?.name || short(name), sub: base || short(name), category: 'loras', item, base, picture: cardPicture(c), mature: !!c?.mature, words: item?.trigger_words || [],
    fits: b && familyId.value ? b === familyId.value : null }
}))
const pickers = reactive({ model: false, lora: false })
const lorasOn = computed(() => f.loras.filter((l) => l.on !== false).length)
function toggleLora(l) {
  const i = f.loras.findIndex((x) => x.name === l.name)
  if (i >= 0) return removeLora(i)
  const c = card(l.name)
  f.loras.push({ name: l.name, strength: c?.strength ?? 0.8, title: l.title, on: true, tags: true })
  if (c?.prompt) return useDefault(f.loras[f.loras.length - 1])
  const missing = (l.words || []).filter((w) => !f.prompt.includes(w))
  if (missing.length) f.prompt = `${missing.join(', ')}${f.prompt ? `, ${f.prompt}` : ''}`
}
/** Puts a LoRA's default prompt in (and its negative when yours is empty), and remembers what was put in. */
function useDefault(l) {
  const c = card(l.name)
  if (!c?.prompt) return
  const r = putIn(takeOut(f.prompt, l.added), c.prompt)
  Object.assign(l, { added: r.added })
  f.prompt = r.prompt
  if (c.negative && !f.negative.trim()) {
    f.negative = c.negative
    l.addedNegative = c.negative
  }
}
/** Takes a LoRA off, with the default prompt it brought (text changed by hand stays). */
function removeLora(i) {
  const [l] = f.loras.splice(i, 1)
  const left = takeOut(f.prompt, l.added)
  if (left !== f.prompt) {
    f.prompt = left
    for (const o of f.loras) if (o.added) f.prompt = putIn(f.prompt, shared(l.added, card(o.name)?.prompt)).prompt // 1girl, solo: theirs too
  }
  if (l.addedNegative && f.negative === l.addedNegative) f.negative = ''
}
// the dialog for a LoRA's thumbnail and default prompt: from its row, or from a result to copy its look from
const look = reactive({ open: false, lora: null, from: null })
const editLook = (l) => Object.assign(look, { open: true, lora: { name: l.name, title: l.title }, from: null })
function lookFrom(t, l) {
  viewing.value = -1
  const r = t.job.req || {}
  Object.assign(look, { open: true, lora: { name: l.name, title: lib(l.name)?.name || short(l.name) },
    from: { prompt: r.source?.prompt ?? r.prompt, negative: r.source?.negative ?? '', strength: l.strength, picture: t } })
}
const lookCurrent = computed(() => ({ prompt: f.prompt, negative: f.negative, strength: f.loras.find((l) => l.name === look.lora?.name)?.strength }))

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

// ---- quality tags and preset tag lists (tag_presets.json: Danbooru tags) -----------------------------------
const QUALITY_LABEL = { illustrious: 'Illustrious / NoobAI', pony: 'Pony', anima: 'Anima', custom: 'My own', none: 'None' }
const qualityStyle = computed(() => (f.quality.style === 'auto' ? picked.value?.quality || '' : f.quality.style))
const qualityText = computed(() => {
  const s = qualityStyle.value
  if (!f.quality.on || !s || s === 'none') return ''
  return s === 'custom' ? f.quality.custom.trim() : opts.value?.quality?.[s] || ''
})
/** The quality tags before the prompt, leaving out the ones it already has. */
function withQuality(prompt) {
  const q = qualityText.value
  if (!q) return prompt
  const have = new Set(splitTags(prompt.replace(/\n/g, ',')).map(tagKey))
  const add = splitTags(q).map((t) => t.trim()).filter((t) => t && !have.has(tagKey(t)))
  return add.length ? [add.join(', '), prompt].filter(Boolean).join(', ') : prompt
}
const presets = computed(() => opts.value?.presets || [])
function addPool(list) {
  f.mods.pools.push({ label: list.label, tags: list.tags.map(promptText).join(', '), pick: 1, pick_max: 1, on: true })
  f.mods.on = true
  open.variety = true
  app.toast(`${list.label}: each picture gets one at random`, 'success', 'In Variety across pictures, below.')
}

// Keep an imported prompt byte-for-byte until it is edited. Reformatting commas or line breaks can change the tokens.
const sentPrompt = computed(() => f.prompt === f.literalPrompt && !f.quality.on && !f.groupsOff.length && !dropped.value.size
  ? f.prompt : withQuality(effectivePrompt(f.prompt, { off: f.groupsOff, drop: dropped.value })))
const sentNegative = computed(() => {
  if (f.negative === f.literalNegative && !f.quality.on && !f.negGroupsOff.length) return f.negative
  const n = effectivePrompt(f.negative, { off: f.negGroupsOff })
  return n || (f.quality.on && f.quality.negative && fam.value?.negative === 'text' ? fam.value.default_negative || '' : '')
})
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
  f.customSize = false
  ;[f.width, f.height] = sized(ASPECTS[a] || 1)
}
/** A width or height typed by hand (a multiple of 16, 256 to 4096, as serene.py takes it): kept until a shape is picked. */
function setSize(key, input) {
  const n = Math.round(Number(input.value) / 16) * 16
  if (n) {
    f[key] = Math.max(256, Math.min(4096, n))
    f.customSize = true
    sizeFromImage.value = false
  }
  input.value = f[key] // what was kept, when it was rounded or refused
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
    f.customSize = false
  }
  img.src = url
}
async function setImage(file) {
  if (!file) return ''
  const name = await send(file, 'image')
  if (!name) return ''
  f.image = name
  f.mask = ''
  sizeFrom(previews[name]) // the picture decides the shape: same proportions at the model's size
  return name
}
// ---- pictures from outside: a paste, or the window that opened Serene (lib/handover.js) ----------------------------
/** A picture from outside becomes the start picture of the tab in view (the picture to edit, with Edit on). The rest of
 *  the tab stays, so a prompt and its LoRAs can wait for the picture. Returns why not, or '' when it was taken. */
async function takePicture(file, { denoise } = {}) {
  const no = (why) => { app.toast('Picture not taken', 'error', why); return why }
  if (!fam.value) return no('Choose a model first.')
  if (!canImage.value) return no(`${fam.value.label || 'This model'} can't start from a picture.`)
  if (!fam.value.img2img && !f.edit) f.edit = true // an edit model: the picture is what it edits
  const fresh = !f.image
  if (!(await setImage(file))) return 'The upload failed.'
  if (denoise && fresh && !f.edit) f.denoise = denoise // a tab that already redraws from a picture keeps its own strength
  open.tools = true
  if (f.edit) app.toast('Picture to edit is in', 'success')
  else app.toast('Start picture is in', 'success', `Change is at ${Math.round(f.denoise * 100)}%: how much of it is redrawn.`)
  return ''
}
const paste = shallowRef(null)
const pasteError = ref('')
function dismissPaste() {
  paste.value = null
  pasteError.value = ''
}
function startPastedImage() {
  const file = paste.value.file
  dismissPaste()
  takePicture(file)
}
function onPaste(e) {
  if (e.defaultPrevented || paste.value || painter.value || document.querySelector('[role="dialog"][data-state="open"]')) return
  const file = pastedPicture(e)
  if (!file) return
  e.preventDefault()
  paste.value = { file, source: pastedSource(e.clipboardData.getData('text/html'), document.baseURI) }
}
function onHandover(e) {
  if (!window.opener || e.source !== window.opener) return // only the window that opened this one
  const m = readHandover(e.data)
  if (!m) return
  const answer = (what, why) => e.source.postMessage({ [HANDOVER]: what, why }, '*') // says nothing about this page
  if (m.hello) { if (opts.value) answer('ready') } // not before the models are known: the opener asks again
  else if (m.refused) answer('refused', m.refused)
  else takePicture(m.file, { denoise: m.denoise }).then((why) => answer(why ? 'refused' : 'taken', why || undefined))
}
onMounted(() => { window.addEventListener('paste', onPaste); window.addEventListener('message', onHandover) })
onUnmounted(() => { dismissPaste(); window.removeEventListener('paste', onPaste); window.removeEventListener('message', onHandover) })
function clearImage() {
  f.image = f.mask = ''
  f.edit = false
  if (sizeFromImage.value || !f.customSize) setAspect(f.aspect)
}
const painter = shallowRef(null)
function openStudio(tile = null, mix = false) {
  // A result may belong to a different tab, or the current tab may have changed source.
  const req = tile?.job.req
  const image = req?.image || f.image
  if (!image) return
  const mask = req?.image ? req.mask : f.mask
  const tab = tabs.active
  const matching = doneTiles.value.filter(t => t.job.req?.image === image && t.key !== tile?.key)
  const candidates = (tile ? [tile, ...matching] : matching).map(t => ({ url: t.url, label: t.file.filename }))
  const key = name => JSON.stringify([location.pathname, image, name])
  viewing.value = -1
  painter.value = {
    source: src(image), mask: mask ? src(mask) : '', maskKey: mask ? key(mask) : '',
    candidates, startMix: mix,
    apply: async (blob) => {
      const name = await uploadPicture(blob, 'serene-mask.png')
      // Applying a historical result must never overwrite an unrelated start picture.
      if (tabs.active !== tab || f.image !== image || (tile && (mask || '') !== f.mask)) {
        copyTab().name = 'Inpaint'
        f.image = image
        f.edit = false
        sizeFrom(src(image))
      }
      f.mask = name
      f.maskGrow = 0
      open.tools = true
      app.toast('Mask applied', 'success')
      return key(name)
    },
    useComposite: async (blob) => {
      const name = await uploadPicture(blob, 'serene-composite.png')
      previews[name] = URL.createObjectURL(blob)
      copyTab().name = 'Composite'
      f.image = name
      f.mask = ''
      f.edit = false
      sizeFrom(previews[name])
      open.tools = true
    },
  }
}
async function addControl(file) {
  if (!file) return
  const name = await send(file, 'control')
  if (!name) return
  const list = fam.value?.control === 'controlnet' ? opts.value.controlnets : opts.value.patches
  f.controls.push({ image: name, model: list.find((n) => /union|control/i.test(n)) || list[0] || '', preprocessor: 'canny', strength: fam.value?.control === 'controlnet' ? 0.85 : 1, end: 1 })
}
const controlModels = computed(() => (fam.value?.control === 'controlnet' ? opts.value?.controlnets : opts.value?.patches) || [])
// a control loaded from a picture can come without its picture (it isn't on this instance): not used until it has one
const usedControls = computed(() => f.controls.filter((c) => c.image))
async function setControlPicture(c, file) {
  if (!file) return
  const name = await send(file, 'control')
  if (name) c.image = name
}
async function addReference(file) {
  if (!file) return
  const name = await send(file, 'reference')
  if (name) f.references.push(name)
}
const inputView = (v) => ({ filename: String(v).split('/').pop(), subfolder: String(v).split('/').slice(0, -1).join('/'), type: 'input' })
const canImage = computed(() => !!fam.value && (fam.value.img2img || fam.value.edit))
const referenceLabel = computed(() => ({ krea2: 'Style reference', qwen21: 'Reference pictures (people, objects, style)', moss: 'Reference pictures', ipadapter: 'Style / character reference (IP-Adapter)' })[fam.value?.reference] || '')

// ---- the face detailer (Impact Pack's FaceDetailer, serene.py) -----------------------------------------------------
const detail = computed(() => opts.value?.detail || null)
// ready: its nodes are in this ComfyUI (null: ComfyUI not answering, so not known) and a detector is installed
const detailReady = computed(() => !!detail.value && !(detail.value.nodes || []).length && detail.value.detectors.length > 0)
const canDetail = computed(() => !!fam.value && !fam.value.fixed_sampling && !f.edit)
const detailUsed = computed(() => f.detailOn && canDetail.value && detailReady.value)
function detectorLabel(d) {
  const n = String(d || '').split('/').pop().replace(/\.pt$/, '')
  const kind = /face/i.test(n) ? 'Faces' : /hand/i.test(n) ? 'Hands' : /person/i.test(n) ? 'People' : /breast|nipple|nsfw|pussy|penis|genital/i.test(n) ? 'NSFW parts' : 'Other'
  return `${kind} · ${n}`
}
function addDetailPass() {
  const used = new Set(f.detailers.map((d) => d.detector || detail.value?.default))
  const next = (detail.value?.detectors || []).find((d) => /hand/i.test(d) && !used.has(d)) || (detail.value?.detectors || []).find((d) => !used.has(d)) || ''
  f.detailers.push({ detector: next, denoise: 0.35, prompt: '', on: true })
}

// ---- running ------------------------------------------------------------------------------------------------------
const { jobs, addMany, cancel, cancelMany, save: saveJobs } = useJobs('comfortable-serene-jobs', 120)
for (const j of jobs.value) if (!j.tab) j.tab = tabs.active // queued before there were tabs
const running = ref('')
const problems = computed(() => {
  const p = []
  if (!f.model) p.push('Pick a model.')
  else if (!fam.value) p.push('Choose what kind of model this is.')
  else if (fam.value.missing.length) p.push(`${fam.value.label} also needs ${fam.value.missing.join(' and ')}.`)
  if (f.edit && !f.image) p.push('Add the picture to edit.')
  if (!f.randomSeed && (!/^\d{1,20}$/.test(f.seed) || BigInt(f.seed) > 18446744073709551615n)) {
    p.push('Enter a whole seed between 0 and 18446744073709551615.')
  }
  return p
})
const clampInt = (v, lo, hi, d) => Math.max(lo, Math.min(hi, Math.round(Number(v)) || d))
function modifiers() {
  const m = f.mods
  if (!m.on) return undefined
  const pools = m.pools.filter((p) => p.on !== false && String(p.tags || '').trim())
    .map((p) => ({ tags: p.tags, pick: Number(p.pick) || 0, pick_max: Math.max(Number(p.pick) || 0, Number(p.pick_max) || 0) }))
  const sweep = m.sweep.param && Number.isFinite(Number(m.sweep.from)) && Number.isFinite(Number(m.sweep.to))
    ? { param: m.sweep.param, from: Number(m.sweep.from), to: Number(m.sweep.to) } : undefined
  const shapes = m.shapes.filter((a) => ASPECTS[a]).map((a) => sized(ASPECTS[a]))
  return pools.length || sweep || shapes.length || m.seedJump ? { pools, seed_jump: !!m.seedJump, sweep, shapes } : undefined
}
const varietySummary = computed(() => {
  const m = f.mods
  const parts = []
  const pools = m.pools.filter((p) => p.on !== false && String(p.tags || '').trim()).length
  if (pools) parts.push(`${pools} pool${pools > 1 ? 's' : ''}`)
  if (m.seedJump) parts.push('seed jumps')
  if (m.sweep.param) parts.push('sweep')
  if (m.shapes.length) parts.push('shapes')
  return parts.join(' · ')
})
function request() {
  const r = {
    model: f.model, folder: picked.value?.folder, family: familyId.value, prompt: sentPrompt.value,
    negative: sentNegative.value, width: f.width, height: f.height,
    // what was typed (groups, LoRA tags) for "Use its settings" and Load settings: saved in the picture too
    source: { prompt: f.prompt, negative: f.negative, groupsOff: [...f.groupsOff], negGroupsOff: [...f.negGroupsOff],
      quality: { ...f.quality, custom: f.quality.style === 'custom' ? f.quality.custom : '' } },
    count: clampInt(f.count, 1, limits.value.max_count, 1), batch: clampInt(f.batch, 1, limits.value.max_batch, limits.value.batch),
    fast: f.fast && !!fam.value?.fast, draft: f.draft && !!fam.value?.draft, replace: f.replace,
    loras: f.loras.filter((l) => l.on !== false).map((l) => ({ name: l.name, strength: Number(l.strength), strength_clip: l.strength_clip })), vae: f.vae || undefined,
    steps: f.steps || undefined, cfg: f.cfg ?? undefined, sampler: f.sampler || undefined, scheduler: f.scheduler || undefined,
    seed: f.randomSeed ? undefined : f.seed || 0, edit: f.edit, modifiers: modifiers(), shift: f.shift,
  }
  if (f.image && canImage.value) Object.assign(r, {
    image: f.image, mask: f.mask || undefined, mask_grow: f.mask ? f.maskGrow ?? 0 : undefined, denoise: Number(f.denoise),
  })
  if (r.image && r.image === f.upscaleInput) r.upscaler = f.upscaler
  if (fam.value?.control && usedControls.value.length) r.controls = usedControls.value
  if (fam.value?.reference && f.references.length) Object.assign(r, { references: f.references, reference_strength: Number(f.referenceStrength) })
  if (detailUsed.value) {
    r.detailers = f.detailers.filter((d) => d.on !== false)
      .map((d) => ({ detector: d.detector || detail.value.default, denoise: Number(d.denoise), steps: d.steps, prompt: d.prompt || undefined }))
  }
  return r
}
// Count submissions in their original tab even before ComfyUI returns the job IDs.
const sending = reactive(new Set())
async function queue(req, kind, tab = tabs.active) {
  const pending = { tab, state: 'sent', count: (req.count || 1) * (req.runs || 1) }
  sending.add(pending)
  let r
  try {
    r = await api.post('serene/run', req)
  } finally {
    sending.delete(pending)
  }
  const at = Date.now()
  const list = r.jobs || r.prompt_ids.map((id, i) => ({ prompt_id: id, seed: r.seeds?.[i] ?? r.seed, count: req.count || 1 }))
  addMany(list.map((j, i) => ({
    id: j.prompt_id, tab, batch: at, n: i, kind, seed: j.seed, width: j.width || r.width || req.width, height: j.height || r.height || req.height,
    draft: !!r.draft, count: j.count || 1, prompt: String(j.prompt ?? req.prompt ?? '').slice(0, 120), vary: j.vary || null,
    req: { ...(j.request || req), seed: j.seed },
  })))
  return r
}
async function generate(kind = 'generate') {
  if (problems.value.length) return app.toast(problems.value[0], 'error')
  let req = request()
  if (kind === 'ideate') {
    // Quick drafts to choose from: the speed LoRA and the tiny VAE when installed, one job per seed, no detailer.
    req = { ...req, count: 1, runs: clampInt(f.ideas, 1, limits.value.max_count, 6), seed: undefined, fast: !!fam.value?.fast || req.fast,
      draft: !!fam.value?.draft, quick: true }
  }
  const pictures = (req.count || 1) * (req.runs || 1)
  if (pictures >= 200 && !confirm(`Queue ${pictures} pictures? They wait in ComfyUI's queue; Stop all drops them.`)) return
  running.value = kind
  try {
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
  if (paste.value || pickers.model || pickers.lora || look.open || painter.value || viewing.value >= 0 || !opts.value || running.value) return
  e.preventDefault()
  generate(e.shiftKey && !f.edit ? 'ideate' : 'generate')
})

// ---- results: one tile per picture, and one per job still running --------------------------------------------
const isImage = (file) => /\.(png|jpe?g|webp|gif)$/i.test(file.filename)
// Each job belongs to the tab it was queued from; the results show that tab's, or every tab's.
const seen = (j) => tabs.results === 'all' || j.tab === tabs.active
const seenJobs = computed(() => jobs.value.filter(seen))
const tiles = computed(() => {
  const out = []
  // Newest run first; within a run, in the order it was queued (left to right).
  const ordered = [...seenJobs.value].sort((a, b) => (b.batch || b.at) - (a.batch || a.at) || (a.n || 0) - (b.n || 0))
  for (const j of ordered) {
    if (OPEN.includes(j.state)) {
      for (let i = 0; i < (j.count || 1); i++) out.push({ key: `${j.id}-${i}`, job: j, state: 'open', first: i === 0, i })
    } else if (j.state === 'failed') out.push({ key: j.id, job: j, state: 'failed' })
    else if (j.state === 'done') {
      for (const file of j.files || []) if (isImage(file)) out.push({ key: `${j.id}-${file.filename}`, job: j, file, state: 'done', url: viewUrl(file.view) })
    }
  }
  return out
})
const SHOW_STEP = 240 // tiles drawn at once; a press of thousands draws more on request
const shown = ref(SHOW_STEP)
const shownTiles = computed(() => tiles.value.slice(0, shown.value))
const doneTiles = computed(() => tiles.value.filter((t) => t.state === 'done'))
const waiting = computed(() => seenJobs.value.filter((j) => OPEN.includes(j.state)).length)
const waitingPictures = computed(() => seenJobs.value.reduce((n, j) => n + (OPEN.includes(j.state) ? j.count || 1 : 0), 0))
const waitingElsewhere = computed(() => jobs.value.reduce((n, j) => n + (OPEN.includes(j.state) && !seen(j) ? j.count || 1 : 0), 0))
const progress = computed(() => {
  const p = app.comfy?.progress
  return p?.max ? (100 * p.value) / p.max : 0
})
// ComfyUI's own word on what runs now beats a job state polled a moment ago.
const active = (j) => (app.comfy?.running ? app.comfy.running === j.id : j.state === 'running')
const detailing = computed(() => /^detail/.test(String(app.comfy?.progress?.node || '')))
const TILE = { s: '150px', m: '220px', l: '320px' }
const resultsEl = ref(null)
const viewing = ref(-1)
const show = (t) => { viewing.value = doneTiles.value.indexOf(t) }
async function cancelAll() {
  try { await cancelMany(seenJobs.value.filter((x) => OPEN.includes(x.state))) } catch (e) { app.toast(e.message, 'error') }
}
/** Clears the finished results on show (this tab's, or every tab's); jobs still running stay. */
function clear() {
  jobs.value = jobs.value.filter((j) => OPEN.includes(j.state) || !seen(j))
  saveJobs()
}
function setResults(which) {
  tabs.results = which
  viewing.value = -1
  shown.value = SHOW_STEP
}

// ---- live previews: only a job's own (by prompt id), and every picture of a batch (the extension's grid) ---------------
const live = shallowRef(null) // {url, prompt, grid: {count, cols, rows} | null}
const liveUrls = [] // kept a couple of swaps longer: a tile's background may repaint from the one before
let liveBusy = false
async function loadPreview() {
  const p = app.preview
  if (liveBusy || !p?.prompt_id) return
  if (p.node && !/^sample/.test(p.node)) return // the detailer's face crops: keep showing the sampler's last
  if (!jobs.value.some((j) => j.id === p.prompt_id && OPEN.includes(j.state))) return
  liveBusy = true
  try {
    const res = await fetch(api.url('serene/preview', { prompt_id: p.prompt_id, t: p.at }))
    if (!res.ok) return
    const g = (res.headers.get('X-Preview-Grid') || '').split(',').map(Number)
    const url = URL.createObjectURL(await res.blob())
    liveUrls.push(url)
    while (liveUrls.length > 3) URL.revokeObjectURL(liveUrls.shift())
    live.value = { url, prompt: res.headers.get('X-Preview-Prompt') || p.prompt_id, grid: g.length === 3 && g[0] > 1 ? { count: g[0], cols: g[1], rows: g[2] } : null }
  } catch { /* the next preview will do */ } finally {
    liveBusy = false
    if (app.preview && app.preview.at !== p.at) loadPreview() // a newer one came meanwhile
  }
}
watch(() => app.preview?.at, loadPreview)
onUnmounted(() => liveUrls.forEach((u) => URL.revokeObjectURL(u)))
/** The style that shows a running tile its own live picture: its cell of a batch's grid, or the whole preview. */
function livePart(t) {
  const l = live.value
  if (!l || l.prompt !== t.job.id) return null
  if (l.grid) {
    if (t.i >= l.grid.count) return null
    const col = t.i % l.grid.cols
    const row = Math.floor(t.i / l.grid.cols)
    return { backgroundImage: `url("${l.url}")`, backgroundSize: `${l.grid.cols * 100}% ${l.grid.rows * 100}%`,
      backgroundPosition: `${l.grid.cols > 1 ? (100 * col) / (l.grid.cols - 1) : 0}% ${l.grid.rows > 1 ? (100 * row) / (l.grid.rows - 1) : 0}%` }
  }
  return t.first ? { backgroundImage: `url("${l.url}")`, backgroundSize: 'cover', backgroundPosition: 'center' } : null
}
// the phone's thumbnail: the picture being made now, not the last finished one
const runningLive = computed(() => {
  const t = tiles.value.find((x) => x.state === 'open' && x.first && active(x.job))
  return t ? livePart(t) : null
})
/** What a batch modifier gave this picture, short: "cfg 6.5", "1216×832". */
function varyLabel(j) {
  const v = j.vary || {}
  const parts = []
  for (const [k, x] of Object.entries(v)) {
    if (k === 'tags') continue
    parts.push(k === 'shape' ? x : `${k.replace(/^lora(\d+)$/, (_, i) => `LoRA ${Number(i) + 1}`)} ${x}`)
  }
  return parts.join(' · ')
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
    await queue({ ...t.job.req, draft: false, quick: false, seed: t.job.seed, runs: 1 }, 'keep', t.job.tab)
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
    await queue({ ...j.req, image, mask: undefined, edit: false, controls: undefined, width: w, height: h, count: 1, runs: 1, draft: false, quick: false,
      denoise: Number(f.upscaleDenoise), upscaler: upscaler.value || undefined, upscaled: true, seed: j.seed }, 'upscale', j.tab)
    app.toast(`Upscaling to ${w} × ${h}`, 'info')
  } catch (e) { app.toast('Not started', 'error', e.message) }
}
async function use(t, as, ownTab = false) {
  viewing.value = -1
  try {
    const name = await onServer(t.file)
    if (ownTab && tabForLoading()) app.toast('Opened in a new tab', 'info', 'The tab you were in is as you left it.')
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
// The gallery's hand-overs. "Edit with Serene" (#/serene?edit=<a gallery path>) takes that picture like a result's
// "Edit this"; "Open in Serene" (#/serene?open=<a gallery path>) loads the settings it was made with, to make it again.
const galleryView = (path) => { const parts = String(path).split('/'); return { filename: parts.pop(), subfolder: parts.join('/'), type: 'output' } }
let handedOver = ''
watch([opts, () => route.value.query.edit, () => route.value.query.open], async ([o, edit, opened]) => {
  const path = edit || opened
  if (!o || !path || path === handedOver) return
  handedOver = path
  if (edit) await use({ file: { view: galleryView(path) }, url: viewUrl(galleryView(path)) }, 'edit', true)
  else await loadSettings(null, path)
  // taken: reloading the page doesn't bring it in again
  if (route.value.view === 'serene' && (route.value.query.edit || route.value.query.open)) go('serene')
}, { immediate: true })
/** Puts a request's settings in the form: a result's (Use its settings) or a picture's (Load settings). */
function applySettings(r) {
  const typed = r.source || {}
  const defaults = blank()
  if (r.model) pickModel(r.model)
  const known = (v, list) => (v && (!list?.length || list.includes(v)) ? v : '')
  // A loaded tab starts as a copy. No other tab's inputs, draft mode or random modifiers belong to this job.
  Object.assign(f, {
    family: r.family || f.family, draft: false, replace: false, mods: defaults.mods,
    seed: r.seed ?? 0, randomSeed: r.seed == null, count: r.count || 1, batch: r.count > 1 ? r.count : limits.value.batch,
    edit: !!r.edit, image: r.image || '', mask: r.mask || '', maskGrow: r.mask_grow ?? 0, denoise: r.image ? r.denoise ?? defaults.denoise : defaults.denoise,
    references: [...(r.references || [])], referenceStrength: r.reference_strength ?? defaults.referenceStrength, controls: [],
    upscaler: r.upscaler || '', upscaleInput: r.upscaler ? r.image : '', shift: r.shift,
    detailOn: false, detailers: defaults.detailers, quality: { ...defaults.quality, ...typed.quality },
    prompt: typed.prompt ?? r.prompt ?? '', negative: typed.negative ?? r.negative ?? '', literalPrompt: null, literalNegative: null,
    groupsOff: typed.groupsOff || [], negGroupsOff: typed.negGroupsOff || [],
    loras: (r.loras || []).map((l) => ({ name: l.name, strength: l.strength ?? 1, strength_clip: l.strength_clip, title: lib(l.name)?.name || short(l.name), on: true, tags: true })),
    vae: r.vae || '', steps: r.steps || null, cfg: r.cfg ?? null,
    sampler: known(r.sampler, opts.value?.samplers), scheduler: known(r.scheduler, opts.value?.schedulers),
  })
  f.fast = !!r.fast && !!fam.value?.fast
  sizeFromImage.value = false
  open.variety = false
  open.tools = !!(f.image || f.edit || f.references.length)
  // Keep editable groups only if they still produce exactly the text saved in the picture.
  if (!r.source || sentPrompt.value !== (r.prompt ?? '') || sentNegative.value !== (r.negative ?? '')) {
    f.quality.on = false
    f.groupsOff = []
    f.negGroupsOff = []
    f.prompt = f.literalPrompt = r.prompt ?? ''
    f.negative = f.literalNegative = r.negative ?? ''
  }
  if (!r.quick && Array.isArray(r.detailers)) {
    f.detailOn = r.detailers.length > 0
    if (r.detailers.length) f.detailers = r.detailers.map((d) => ({ detector: d.detector || '', denoise: d.denoise ?? 0.4, steps: d.steps, prompt: d.prompt || '', on: true }))
  }
  if (Array.isArray(r.controls) && r.controls.length) { // its ControlNets: a model or picture that isn't here is chosen again
    f.controls = r.controls.map((c) => ({
      image: c.image || '', model: known(c.model, controlModels.value), preprocessor: known(c.preprocessor, opts.value?.preprocessors) || 'none',
      strength: c.strength ?? (fam.value?.control === 'controlnet' ? 0.85 : 1), start: c.start ?? 0, end: c.end ?? 1,
      ...(c.low != null && { low: c.low }), ...(c.high != null && { high: c.high }),
    }))
    open.tools = true
  }
  if (r.width && r.height) {
    f.width = round16(r.width)
    f.height = round16(r.height)
    const ratio = r.width / r.height
    f.aspect = Object.keys(ASPECTS).reduce((best, a) => (Math.abs(ASPECTS[a] - ratio) < Math.abs(ASPECTS[best] - ratio) ? a : best), '1:1')
    const [w, h] = sized(ASPECTS[f.aspect])
    f.customSize = w !== f.width || h !== f.height // its own size, not the shape's: kept when the model changes
  }
}
function useSettings(t) {
  viewing.value = -1
  applySettings({ ...(t.job.req || {}), seed: t.job.seed })
  app.toast('Settings and seed loaded', 'success')
}

// ---- Load settings: the settings a picture was made with (picture_settings.py) ---------------------------------------
// {name, source, notes, undo, url, and file (from this device) or view (a gallery picture); from: the tab it was
// loaded from, when it went into a tab of its own}
const loaded = ref(null)
const SOURCE = {
  serene: 'Loaded the settings saved by Serene.',
  comfyui: 'Made in ComfyUI: read from the workflow saved in it.',
  a1111: 'Made in A1111, Forge or Civitai: read from its parameters.',
}
async function readSettings(file, path) {
  if (path) return api.post('serene/settings', { path })
  const part = await settingsPart(file)
  try {
    return await uploadSettings(part)
  } catch (e) {
    if (part === file || !/isn't a picture/.test(e.message)) throw e
    return uploadSettings(file) // Older dashboards may require the complete file.
  }
}
async function uploadSettings(file) {
  const fd = new FormData()
  fd.append('file', file, file.name || 'picture.png')
  const res = await fetch(api.url('serene/settings'), { method: 'POST', body: fd })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.error || res.statusText)
  return data
}
/** From a picture on this device (`file`), or one in the gallery (`path`: read on the instance, nothing is sent up). */
async function loadSettings(file, path = '', pending = null) {
  if (!file && !path) return
  busy.value = 'settings'
  try {
    const data = pending?.source && file === pending.file
      ? await api.post('serene/settings', pending.source).catch(() => readSettings(file, path))
      : await readSettings(file, path)
    if (pending && pending !== paste.value) return // dismissed while reading
    const was = tabs.active
    const from = tabForLoading() ? was : '' // a tab of its own, unless this one has nothing in it yet
    const undo = copyOf(f)
    applySettings(data.settings || {})
    if (loaded.value?.url) URL.revokeObjectURL(loaded.value.url)
    const picture = path ? { name: path.split('/').pop(), view: galleryView(path), url: api.url('gallery/thumb', { path }) }
      : { name: file.name || 'the picture', file, url: URL.createObjectURL(file) }
    loaded.value = { ...picture, path, source: data.source, notes: data.notes || [], undo, from, install: null }
    if (pending) dismissPaste()
    if (data.missing?.length) {
      loaded.value.install = { state: 'looking', files: [], error: '', missing: data.missing, first: firstTry(data.settings || {}, f), want: data.settings || {} }
      findMissing(loaded.value)
    }
  } catch (e) {
    if (pending && pending === paste.value) {
      pasteError.value = /carries no settings/i.test(e.message)
        ? 'No generation settings found. Copying an image can remove them. Choose the original file or start from the pasted image.'
        : e.message
    } else if (!pending) app.toast('No settings read', 'error', e.message)
  } finally {
    busy.value = ''
  }
}
function undoLoad() {
  const { undo, from } = loaded.value
  closeLoaded()
  if (!from) return Object.assign(f, undo)
  shutTab(tabs.active, false) // it had a tab of its own: that tab goes, and the one it came from is back in view
  switchTab(from)
}
function closeLoaded() {
  if (loaded.value?.url) URL.revokeObjectURL(loaded.value.url)
  loaded.value = null
}

// ---- Install missing: the files a loaded picture needs and this instance lacks (picture_models.py, lib/missing.js) --
// loaded.install = {state: looking | ready | installing | filling, files: [a file to get, with its task and `on`],
//   missing: what the picture said, first: what could be filled in at once, want: its settings, error, free}
/** Where each can be downloaded. Nothing is downloaded until Install is pressed. */
async function findMissing(rec) {
  const it = rec.install
  Object.assign(it, { state: 'looking', error: '' })
  try {
    const r = await api.post('serene/settings/missing', { missing: it.missing, fast: !!it.want.fast, references: !!it.want.references?.length })
    it.files = r.files.map((x) => ({ ...x, on: x.status === 'found', task: '', error: '' }))
    it.free = r.disk_free
    it.indexing = !!r.still_indexing
  } catch (e) {
    it.error = e.message
  }
  it.state = 'ready'
}
async function installMissing() {
  const it = loaded.value?.install
  const files = it?.files.filter((x) => x.on && x.fix) || []
  if (!files.length) return
  for (const x of files) Object.assign(x, { task: '', error: '' })
  Object.assign(it, { state: 'installing', error: '' })
  const errors = []
  await Promise.all(files.map(async (x) => { // one request each: which download is whose is then certain
    try {
      const r = await api.post('fix/apply', { models: [{ name: x.name, filename: x.name, category: x.category, fix: x.fix }] })
      if (r.errors?.length) throw new Error(r.errors[0].error)
      const t = r.tasks[0]
      if (!app.downloads[t.id]) app.downloads[t.id] = t
      x.task = t.id
    } catch (e) {
      x.error = e.message
      errors.push(e.message)
    }
  }))
  if (errors.length === files.length) Object.assign(it, { state: 'ready', error: errors[0] })
}
/** The downloads are over (done, failed or cancelled): the picture is read again and what was missing is filled in.
 *  What was typed or changed meanwhile stays. */
async function fillMissing(rec) {
  const it = rec.install
  it.state = 'filling'
  for (const x of it.files) {
    const t = x.task && app.downloads[x.task]
    if (t && (t.status === 'failed' || t.status === 'cancelled')) x.error = t.error || 'The download was cancelled.'
  }
  try {
    const [o, data] = await Promise.all([api.get('serene'), readSettings(rec.file, rec.path)])
    if (gone || loaded.value !== rec) return (it.state = 'installing') // another tab or screen came into view: again when this one is back
    opts.value = o
    const model = it.files.find((x) => x.kind === 'model')
    const n = fillIn(f, data.settings || {}, it.first, { models: models.value, families: families.value, family: model?.family, title: (name) => lib(name)?.name || short(name) })
    it.first = firstTry(data.settings || {}, f, it.first)
    rec.notes = data.notes || []
    it.missing = data.missing || []
    it.files = stillMissing(it.files, it.missing)
    if (!it.files.length) {
      rec.install = null
      app.toast('Everything the picture needs is installed', 'success', 'Its settings are filled in.')
    } else {
      it.state = 'ready'
      if (n) app.toast('Filled in what was installed', 'success')
    }
  } catch (e) {
    Object.assign(it, { state: 'ready', error: `Installed, but the picture couldn't be read again: ${e.message}. Load it once more.` })
  }
}
/** Reads the picture again (files may have been installed another way) and looks for what is still missing. */
async function lookAgain(rec) {
  await fillMissing(rec)
  if (rec.install?.state === 'ready' && !rec.install.error) findMissing(rec)
}
const installRows = computed(() => (loaded.value?.install?.files || []).map((x) => installRow(x, app.downloads[x.task], ACTIVE)))
const installPicked = computed(() => installSize(loaded.value?.install?.files || [], loaded.value?.install?.free))
const loadedNotes = computed(() => (loaded.value ? notShown(loaded.value.notes, loaded.value.install) : []))
const installsOver = computed(() => {
  const it = loaded.value?.install
  if (it?.state !== 'installing') return false
  const tasks = it.files.filter((x) => x.task)
  return tasks.length > 0 && it.files.every((x) => !x.on || x.task || x.error) && tasks.every((x) => !ACTIVE.has(app.downloads[x.task]?.status))
})
watch([installsOver, loaded], ([over]) => { if (over) fillMissing(loaded.value) })
async function searchMissing(x) {
  const { q } = await api.get('fix/search-hint', { filename: x.name }).catch(() => ({ q: x.name }))
  go('discover', { q, source: 'civitai' })
}
async function startFromLoaded() {
  const { file, view } = loaded.value || {}
  if (view) return use({ file: { view }, url: viewUrl(view) }, 'image') // a gallery picture: copied on the instance
  if (!file) return
  await setImage(file)
  open.tools = true
}

// ---- tabs: several forms side by side (lib/tabs.js) -----------------------------------------------------------------
const kept = new Map() // tab id -> what a tab shows that isn't saved: {open, sizeFromImage, loaded}
const closed = ref(null) // the tab just closed, for Undo: {tab, index}
// a picture whose files are still missing or downloading is kept while another screen is open (lib/missing.js)
for (const [id, rec] of heldInstalls) {
  if (id === tabs.active) loaded.value = rec
  else if (tabs.tabs.some((t) => t.id === id)) kept.set(id, { open: sections(), sizeFromImage: false, loaded: rec })
}
heldInstalls.clear()
let gone = false
onUnmounted(() => {
  gone = true
  for (const [id, rec] of [[tabs.active, loaded.value], ...[...kept].filter(([k]) => k !== tabs.active).map(([k, v]) => [k, v.loaded])]) {
    if (rec?.install) heldInstalls.set(id, rec)
  }
})
let closedTimer = null
const titleOf = (name) => (name ? lib(name)?.name || short(name) : '')
const labelOf = (t) => {
  const form = t.id === tabs.active ? f : t.form
  return tabLabel({ name: t.name, form }, titleOf(form.model), 40)
}
/** Before the tab in view changes: its form, and what it shows, are put away. */
function putAway() {
  const t = tabNow()
  if (!t) return
  t.form = copyOf(f)
  kept.set(t.id, { open: { ...open }, sizeFromImage: sizeFromImage.value, loaded: loaded.value })
}
/** Shows the tab that is now the one in view. */
function bringIn() {
  const t = tabNow()
  const next = whole(t.form)
  for (const k of Object.keys(f)) if (!(k in next)) delete f[k]
  Object.assign(f, next)
  const k = kept.get(t.id)
  Object.assign(open, k?.open || sections())
  sizeFromImage.value = !!k?.sizeFromImage
  loaded.value = k?.loaded || null
  viewing.value = -1
  shown.value = SHOW_STEP
  ensureModel()
  if (fam.value && (!f.width || !f.height)) setAspect(f.aspect)
}
function switchTab(id) {
  if (id === tabs.active || !tabs.tabs.some((t) => t.id === id)) return
  putAway()
  tabs.active = id
  bringIn()
}
/** An empty tab, on the model in use (and the results' picture size). */
function newTab() {
  putAway()
  addTab(tabs, { model: f.model, family: f.family, tile: f.tile })
  bringIn()
}
/** A copy of the tab in view, next to it: the same setup for another character or another try. */
function copyTab() {
  putAway()
  const from = kept.get(tabs.active)
  const t = duplicateTab(tabs, tabs.active)
  kept.set(t.id, { open: { ...from.open }, sizeFromImage: from.sizeFromImage, loaded: null })
  bringIn()
  return t
}
/** Where something loaded from a picture goes: the tab in view when nothing is in it yet, else a tab of its own
 *  that starts as a copy of it (what the picture doesn't say stays as it was). True when a tab was opened. */
function tabForLoading() {
  if (isEmptyForm(f)) return false
  copyTab().name = '' // named after what is loaded into it
  return true
}
function shutTab(id, undo = true) {
  putAway()
  const lastTab = tabs.tabs.length === 1
  const k = kept.get(id)
  if (k?.loaded?.url) URL.revokeObjectURL(k.loaded.url)
  kept.delete(id)
  const was = tabs.active
  const gone = closeTab(tabs, id)
  if (!gone) return
  if (was === id) {
    const t = tabNow() // the last tab closed leaves an empty one: on the same model
    if (!t.form.model) Object.assign(t.form, { model: gone.tab.form.model, family: gone.tab.form.family, tile: gone.tab.form.tile })
    bringIn()
  }
  clearTimeout(closedTimer)
  closed.value = undo ? { ...gone, label: tabLabel(gone.tab, titleOf(gone.tab.form.model)),
    spare: lastTab ? { id: tabs.active, form: JSON.stringify(f) } : null } : null
  if (closed.value) closedTimer = setTimeout(() => (closed.value = null), 20000)
}
function undoClose() {
  const back = closed.value
  closed.value = null
  clearTimeout(closedTimer)
  if (!back) return
  // Only discard the automatic replacement if the user left it untouched.
  const spare = tabs.active === back.spare?.id && !tabNow().name && JSON.stringify(f) === back.spare.form ? tabs.active : ''
  putAway()
  if (!restoreTab(tabs, back)) return
  if (spare) {
    closeTab(tabs, spare)
    kept.delete(spare)
  }
  bringIn()
}
onUnmounted(() => clearTimeout(closedTimer))
/** Clearing a name switches back to the automatic title. */
function nameTab(id, name) {
  const t = tabs.tabs.find((x) => x.id === id)
  if (t && name !== tabBar.value.find((x) => x.id === id)?.label) renameTab(tabs, id, name)
}
/** A copy of any tab, next to it (the bar's Duplicate). */
function copyTabOf(id) {
  switchTab(id)
  copyTab()
}
/** Closes several tabs at once (the bar's "Close the other tabs", "Close the tabs to the right"). */
function shutMany(ids) {
  if (ids.length > 1 && !confirm(`Close ${ids.length} tabs? Their setups will be removed. Pictures stay in the gallery.`)) return
  for (const id of ids) shutTab(id, ids.length === 1)
}
const shutOthers = (id) => shutMany(tabs.tabs.filter((t) => t.id !== id).map((t) => t.id))
const shutAfter = (id) => shutMany(tabs.tabs.slice(tabs.tabs.findIndex((t) => t.id === id) + 1).map((t) => t.id))
// What the bar shows of each tab: its name (two unnamed tabs on the same thing get a number), the last picture
// made in it, how many pictures it still has to make.
const tabBar = computed(() => {
  const last = Object.create(null)
  const waitingIn = Object.create(null)
  for (const j of [...sending, ...jobs.value]) { // newest first
    if (OPEN.includes(j.state)) waitingIn[j.tab] = (waitingIn[j.tab] || 0) + (j.count || 1)
    else if (j.state === 'done' && !last[j.tab]) {
      const file = (j.files || []).find(isImage)
      if (file) last[j.tab] = file.path ? api.url('gallery/thumb', { path: file.path }) : viewUrl(file.view)
    }
  }
  const labels = tellApart(tabs.tabs.map((t) => ({ label: labelOf(t), named: !!t.name })))
  return tabs.tabs.map((t, i) => {
    const form = t.id === tabs.active ? f : t.form
    return { id: t.id, label: labels[i], thumb: last[t.id] || (form.image ? src(form.image) : ''), waiting: waitingIn[t.id] || 0,
      edit: !!form.edit, hint: titleOf(form.model) }
  })
})
// Alt+1 … Alt+9 show that tab, Alt+T opens a new one, Alt+W closes the one in view (the browser keeps Ctrl+T and Ctrl+W).
onKeyStroke((e) => e.altKey && !e.ctrlKey && !e.metaKey && !e.shiftKey && /^(Digit[1-9]|KeyT|KeyW)$/.test(e.code), (e) => {
  if (paste.value || app.paletteOpen || pickers.model || pickers.lora || look.open || painter.value || viewing.value >= 0 || e.repeat) return
  e.preventDefault()
  if (e.code === 'KeyT') return newTab()
  if (e.code === 'KeyW') return shutTab(tabs.active)
  const t = tabs.tabs[Number(e.code.slice(5)) - 1]
  if (t) switchTab(t.id)
})

// ---- turbo's Download now: the run's pictures as one zip, or the ones since the last download from this browser -------
const DL_KEY = 'comfortable-serene-turbo-downloads'
const turboDownloads = reactive((() => { try { return JSON.parse(localStorage.getItem(DL_KEY) || '{}') } catch { return {} } })())
function downloadTurbo(onlyNew) {
  const t = turbo.value
  if (!t?.run || !t.made) return
  const prev = turboDownloads[t.run]
  const href = api.url('serene/turbo/zip', { run: t.run, since: onlyNew && prev ? prev.since : undefined })
  Object.assign(document.createElement('a'), { href, download: `turbo-${t.run}.zip` }).click()
  turboDownloads[t.run] = { since: t.now, made: t.made }
  try { localStorage.setItem(DL_KEY, JSON.stringify(turboDownloads)) } catch { /* private mode */ }
}
const turboNew = computed(() => {
  const t = turbo.value
  const prev = t?.run && turboDownloads[t.run]
  return prev ? Math.max(0, (t.made || 0) - (prev.made || 0)) : null
})
const tileMenu = (t) => [
  (t.job.req?.image || f.image) && { label: 'Paint composite', icon: Brush, onSelect: () => openStudio(t, true) },
  t.job.draft && { label: 'Keep (full quality)', icon: Check, onSelect: () => keep(t) },
  !t.job.draft && { label: 'Retouch (new tab)', icon: Wand2, onSelect: () => openRetouch({ view: t.file.view }) },
  tileFam(t)?.img2img && !t.job.draft && { label: 'Upscale ×1.5', icon: Maximize2, onSelect: () => upscale(t, 1.5) },
  tileFam(t)?.img2img && !t.job.draft && { label: 'Upscale ×2', icon: Maximize2, onSelect: () => upscale(t, 2) },
  { separator: true },
  { label: 'Start from this', icon: ImagePlus, onSelect: () => use(t, 'image') },
  opts.value?.edit_model && { label: 'Edit this', icon: PencilLine, onSelect: () => use(t, 'edit') },
  fam.value?.reference && { label: 'Use as reference', icon: Images, onSelect: () => use(t, 'reference') },
  { label: 'Use its settings and seed', icon: Shuffle, onSelect: () => useSettings(t) },
  ...(t.job.draft ? [] : t.job.req?.loras || []).map((l) => ({ label: `Make this ${lib(l.name)?.name || short(l.name)}'s look`, icon: Layers, onSelect: () => lookFrom(t, l) })),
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
  <div class="min-w-0 lg:flex lg:h-full lg:min-h-0 lg:flex-col">
    <SereneTabs :tabs="tabBar" :active="tabs.active" class="sticky top-0 z-20 shrink-0" @pick="switchTab" @add="newTab" @copy="copyTabOf" @close="shutTab"
                @close-others="shutOthers" @close-after="shutAfter" @rename="nameTab" @move="(id, onto) => moveTab(tabs, id, onto)" />
    <p v-if="closed" class="flex items-center gap-2 border-b border-stroke bg-panel px-4 py-1 text-xs text-fg2 lg:shrink-0" role="status">
      <span class="min-w-0 truncate">Closed “{{ closed.label }}”</span>
      <Btn size="sm" variant="ghost" @click="undoClose"><Undo2 class="size-3.5" /> Undo</Btn>
    </p>

    <div class="min-w-0 lg:flex lg:min-h-0 lg:flex-1">
    <!-- Settings ============================================================================================ -->
    <aside class="flex flex-col lg:w-[420px] lg:shrink-0 lg:border-r lg:border-stroke lg:bg-panel">
      <div class="min-h-0 flex-1 space-y-5 px-4 pb-6 pt-4 lg:overflow-y-auto">
        <header class="flex items-center gap-1">
          <h1 class="mr-auto text-[15px] font-semibold">Serene</h1>
          <label v-if="opts" class="inline-flex h-8 shrink-0 cursor-pointer items-center gap-1.5 rounded-md px-2 text-xs font-medium text-fg2 hover:bg-hover hover:text-fg"
                 title="Load settings from a Serene, ComfyUI, A1111, Forge or Civitai picture. Drop a picture here or click to choose one."
                 @dragover.prevent @drop.prevent="loadSettings($event.dataTransfer.files[0])">
            <LoaderCircle v-if="busy === 'settings'" class="size-4 animate-spin" /><ImageUp v-else class="size-4" /> Load settings
            <input type="file" class="sr-only" accept="image/png,image/jpeg,image/webp" @change="loadSettings($event.target.files[0]); $event.target.value = ''" />
          </label>
          <Btn size="sm" variant="ghost" title="Retouch a picture in a new browser tab" @click="openRetouch()"><Wand2 class="size-4" /><span class="max-sm:sr-only">Retouch</span></Btn>
          <Btn size="sm" variant="ghost" title="Train a LoRA" @click="go('train')"><GraduationCap class="size-4" /><span class="max-sm:sr-only">Train</span></Btn>
        </header>
        <div v-if="loaded" class="flex gap-3 rounded-xl border border-primary bg-card p-2" role="status">
          <img :src="loaded.url" alt="" class="size-16 shrink-0 rounded-lg object-cover" />
          <div class="min-w-0 flex-1 text-xs">
            <div class="flex items-start gap-1">
              <p class="min-w-0 flex-1 truncate font-medium">Settings from {{ loaded.name }}</p>
              <button class="rounded p-0.5 text-fg2 hover:bg-hover hover:text-fg" aria-label="Close" @click="closeLoaded"><X class="size-3.5" /></button>
            </div>
            <p class="text-fg2">{{ loaded.install && loaded.source === 'serene' ? 'Made in Serene: its settings are back, except the files below.' : SOURCE[loaded.source] || 'Read from the picture.' }}<template v-if="loaded.from"> Opened in a tab of its own.</template></p>
            <p v-for="n in loadedNotes" :key="n" class="mt-0.5 text-warn">{{ n }}</p>
            <div v-if="loaded.install" class="mt-2 rounded-lg border border-subtle bg-panel p-2">
              <p v-if="loaded.install.state === 'looking'" class="flex items-center gap-1.5 text-fg2"><LoaderCircle class="size-3.5 animate-spin" /> Finding downloads for what isn't on this instance ({{ loaded.install.missing.length }})…</p>
              <template v-else>
                <p class="mb-1 font-medium">Not on this instance</p>
                <ul class="space-y-1.5">
                  <li v-for="(r, i) in installRows" :key="r.key">
                    <label class="flex items-start gap-2" :class="r.can && !r.busy && 'cursor-pointer'">
                      <input v-model="loaded.install.files[i].on" type="checkbox" class="mt-0.5 size-3.5 shrink-0 accent-[var(--primary)]"
                             :disabled="!r.can || loaded.install.state !== 'ready'" :aria-label="`Install ${r.name}`" />
                      <span class="min-w-0 flex-1"><span class="block truncate" :title="r.title">{{ r.name }}</span><span class="block text-muted">{{ r.detail }}</span></span>
                      <span class="shrink-0 text-fg2">{{ r.right }}</span>
                    </label>
                    <p v-if="r.note" class="ml-[22px] text-warn">{{ r.note }}
                      <a v-if="r.page" class="underline" :href="r.page" target="_blank" rel="noopener">See its page</a>
                      <button v-else-if="!r.can" class="underline" @click="searchMissing(loaded.install.files[i])">Search in Discover</button></p>
                    <Bar v-if="r.busy" class="ml-[22px] mt-1" :value="r.percent" />
                  </li>
                </ul>
                <p v-if="loaded.install.error" class="mt-1.5 text-danger-hover">{{ loaded.install.error }}</p>
                <p v-if="!installPicked.fits" class="mt-1.5 text-warn">Not enough disk space: {{ bytes(loaded.install.free) }} free.</p>
                <p v-if="loaded.install.state === 'installing'" class="mt-1.5 text-fg2">The settings fill in by themselves when these are done. You can use other screens meanwhile.</p>
                <p v-else-if="loaded.install.state === 'filling'" class="mt-1.5 flex items-center gap-1.5 text-fg2"><LoaderCircle class="size-3.5 animate-spin" /> Filling in the settings…</p>
                <div v-else class="mt-2 flex flex-wrap gap-1.5">
                  <Btn v-if="installPicked.count" size="sm" variant="primary" :disabled="!installPicked.fits" @click="installMissing"><Download class="size-3.5" /> Install {{ installPicked.count }} missing<span v-if="installPicked.bytes" class="opacity-80">· {{ bytes(installPicked.bytes) }}</span></Btn>
                  <Btn v-if="loaded.install.error || installRows.some((r) => !r.can)" size="sm" variant="ghost" @click="lookAgain(loaded)">Look again</Btn>
                </div>
                <p v-if="loaded.install.indexing && installRows.some((r) => !r.can)" class="mt-1.5 text-muted">The list of Hugging Face files is still loading on this new instance: looking again in a minute may find more.</p>
              </template>
            </div>
            <div class="mt-1.5 flex flex-wrap gap-1.5">
              <Btn v-if="canImage" size="sm" @click="startFromLoaded"><ImagePlus class="size-3.5" /> Start from this picture too</Btn>
              <Btn size="sm" variant="ghost" @click="undoLoad"><Undo2 class="size-3.5" /> Undo</Btn>
            </div>
          </div>
        </div>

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
              <span>{{ fam.label }} also needs {{ fam.missing.join(' and ') }}.</span>
            </p>
            <SereneInstall v-if="fam?.missing.length" :tool="`core:${fam.id}`" class="mt-1.5" />
          </section>

          <!-- The picture being edited ------------------------------------------------------------------------- -->
          <section v-if="f.edit">
            <p class="mb-1.5 text-xs font-medium text-fg2">Picture to edit</p>
            <label class="relative flex min-h-28 cursor-pointer items-center justify-center overflow-hidden rounded-xl border border-dashed border-subtle bg-card hover:border-border">
              <img v-if="f.image" :src="src(f.image)" alt="" class="max-h-56 w-full object-contain" />
              <span v-else class="flex flex-col items-center gap-1 py-6 text-xs text-fg2"><ImagePlus class="size-6" /> Choose the picture to edit, or paste it (Ctrl+V)</span>
              <span v-if="busy === 'image'" class="absolute inset-0 flex items-center justify-center bg-overlay"><LoaderCircle class="size-6 animate-spin" /></span>
              <input type="file" class="sr-only" accept="image/*" @change="setImage($event.target.files[0])" />
            </label>
          </section>

          <!-- Prompt --------------------------------------------------------------------------------------------- -->
          <section>
            <div class="mb-1.5 flex items-center justify-between gap-2">
              <p class="text-xs font-medium text-fg2">{{ f.edit ? 'What to change' : 'Prompt' }}</p>
              <button v-if="presets.length && !f.edit" class="flex h-6 items-center gap-1 rounded-md px-1.5 text-xs text-fg2 hover:bg-hover hover:text-fg" :aria-expanded="open.presets"
                      title="Preset Danbooru tag lists: framing, poses, hair, outfits, places, light, styles, NSFW" @click="open.presets = !open.presets">
                <Tags class="size-3.5" /> Tag lists <ChevronDown class="size-3 transition-transform" :class="open.presets && 'rotate-180'" />
              </button>
            </div>
            <PromptBox v-model="f.prompt" v-model:off="f.groupsOff" :rows="5" label="Prompt" :marks="marks" :tags="tagList" :extra="extraTags"
                       :placeholder="f.edit ? 'make it night · change the dress to red, keep everything else' : 'What to make. Tags complete as you type; a line starting with <name begins a group you can switch off.'" />
            <TagPresets v-if="open.presets && !f.edit" v-model="f.prompt" :lists="presets" class="mt-1.5" @pool="addPool" />
            <!-- quality tags -->
            <div v-if="!f.edit" class="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
              <button role="switch" :aria-checked="f.quality.on" aria-label="Quality tags on" class="relative h-4 w-7 shrink-0 rounded-full transition-colors"
                      :class="f.quality.on ? 'bg-primary' : 'bg-selected'" @click="f.quality.on = !f.quality.on">
                <span class="absolute top-0.5 size-3 rounded-full bg-white shadow transition-[left]" :class="f.quality.on ? 'left-[14px]' : 'left-0.5'" />
              </button>
              <span class="text-fg2">Quality tags</span>
              <select v-model="f.quality.style" class="h-6 rounded border border-subtle bg-card px-1 text-[11px]" aria-label="Which quality tags" :disabled="!f.quality.on">
                <option value="auto">Auto: {{ QUALITY_LABEL[picked?.quality] || 'none for this model' }}</option>
                <option v-for="(t, k) in opts.quality" :key="k" :value="k">{{ QUALITY_LABEL[k] || k }}</option>
                <option value="custom">My own</option>
                <option value="none">None</option>
              </select>
              <span v-if="f.quality.on && f.quality.style !== 'custom'" class="min-w-0 flex-1 truncate text-muted" :title="qualityText">{{ qualityText || 'nothing added' }}</span>
              <input v-if="f.quality.on && f.quality.style === 'custom'" v-model="f.quality.custom" class="h-6 min-w-0 flex-1 rounded border border-subtle bg-card px-1.5 text-[11px]"
                     placeholder="masterpiece, best quality" aria-label="My quality tags" />
              <label v-if="f.quality.on && fam?.negative === 'text'" class="flex basis-full items-center gap-1.5 pl-9 text-[11px] text-muted">
                <input v-model="f.quality.negative" type="checkbox" class="accent-[var(--primary)]" /> and the usual negative when mine is empty
              </label>
            </div>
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
              <span class="flex items-center gap-1 text-xs text-muted tabular">
                <template v-if="sizeFromImage">from the picture</template><template v-else-if="f.customSize">your size</template>
                <input :value="f.width" type="number" min="256" max="4096" step="16" aria-label="Width" title="Width in pixels. Type any size: it is rounded to a multiple of 16."
                       class="h-6 w-16 rounded border border-subtle bg-panel px-1 text-right text-fg tabular" @change="setSize('width', $event.target)" />
                ×
                <input :value="f.height" type="number" min="256" max="4096" step="16" aria-label="Height" title="Height in pixels. Type any size: it is rounded to a multiple of 16."
                       class="h-6 w-16 rounded border border-subtle bg-panel px-1 text-right text-fg tabular" @change="setSize('height', $event.target)" />
              </span></div>
            <div class="grid grid-cols-7 gap-1">
              <button v-for="(_, a) in ASPECTS" :key="a" class="h-8 rounded-md border text-[11px]" :disabled="sizeFromImage"
                      :class="f.aspect === a && !sizeFromImage && !f.customSize ? 'border-primary bg-primary-soft text-primary-hover' : 'border-subtle bg-card text-fg2 hover:text-fg disabled:opacity-40'" @click="setAspect(a)">{{ a }}</button>
            </div>
          </section>
          <section v-if="fam?.fast || fam?.draft || (fam && toolLeft(`fast:${fam.id}`).length)" class="space-y-2 rounded-xl border border-subtle bg-card px-3 py-2.5">
            <Toggle v-if="fam?.fast" v-model="f.fast" label="Fast" hint="The speed LoRA: 8 steps instead of 25. Slightly less detail." />
            <Toggle v-if="fam?.draft" v-model="f.draft" label="Draft" hint="Decoded with the tiny VAE and not saved: Keep the ones you like." />
            <div v-if="fam && !fam.fast && toolLeft(`fast:${fam.id}`).length">
              <p class="mb-1 flex items-center gap-1.5 text-xs font-medium text-fg2"><Zap class="size-3.5" /> Fast: fewer steps for each picture</p>
              <SereneInstall :tool="`fast:${fam.id}`" />
            </div>
          </section>

          <!-- Face detailer ------------------------------------------------------------------------------------ -->
          <section v-if="fam && !f.edit" class="rounded-xl border bg-card px-3 py-2.5" :class="detailUsed ? 'border-primary' : 'border-subtle'">
            <div class="flex items-start gap-2">
              <ScanFace class="mt-1.5 size-4 shrink-0" :class="detailUsed ? 'text-primary-hover' : 'text-fg2'" />
              <Toggle v-model="f.detailOn" label="Fix faces" class="flex-1" hint="Each face is found and redrawn at full size after the picture is made (face detailer)." />
            </div>
            <template v-if="f.detailOn">
              <p v-if="!canDetail" class="mt-1 text-xs text-muted">{{ fam.label }} runs its own fixed steps: the face detailer can't redraw with it.</p>
              <div v-else-if="!detailReady" class="mt-1.5 space-y-1.5">
                <p class="text-xs text-fg2">Needs the detector models and two node packs. Install them here; the switch works when they are in.</p>
                <SereneInstall tool="detail" />
                <p v-if="!toolLeft('detail').length && toolState.tools" class="text-xs text-warn">Its files are installed, but ComfyUI doesn't list the detailer. <a class="underline" :href="`#/suggested?pack=${detail?.pack || 'face-detailer-kit'}`">See the kit in Suggested</a></p>
              </div>
              <div v-else class="mt-1.5 space-y-1.5">
                <div v-for="(d, i) in f.detailers" :key="i" class="space-y-1.5 rounded-lg bg-panel p-2" :class="d.on === false && 'opacity-60'">
                  <div class="flex items-center gap-1">
                    <select v-model="d.detector" class="h-7 min-w-0 flex-1 rounded-md border border-subtle bg-card px-1 text-xs" :aria-label="`Pass ${i + 1}: what to find`">
                      <option value="">{{ detectorLabel(detail.default) }} (usual)</option>
                      <option v-for="x in detail.detectors" :key="x" :value="x">{{ detectorLabel(x) }}</option>
                    </select>
                    <Btn v-if="f.detailers.length > 1" variant="ghost" size="icon-sm" :aria-label="`Remove pass ${i + 1}`" @click="f.detailers.splice(i, 1)"><X class="size-4" /></Btn>
                  </div>
                  <label class="flex items-center gap-2 text-xs text-fg2">Redraw
                    <input v-model.number="d.denoise" type="range" min="0.1" max="0.8" step="0.05" class="min-w-0 flex-1 accent-[var(--primary)]" :aria-label="`Pass ${i + 1} strength`" />
                    <span class="w-9 text-right tabular">{{ Math.round(d.denoise * 100) }}%</span>
                  </label>
                  <input v-model="d.prompt" class="h-7 w-full rounded-md border border-subtle bg-card px-2 text-xs" :aria-label="`Pass ${i + 1}: added to the prompt`"
                         placeholder="Added to the prompt for this pass (optional): detailed eyes" />
                </div>
                <div class="flex items-center gap-2">
                  <Btn size="sm" variant="ghost" :disabled="f.detailers.length >= 4" @click="addDetailPass"><Plus class="size-3.5" /> Another pass (hands, …)</Btn>
                  <span class="min-w-0 flex-1 text-right text-[11px] text-muted">Not for drafts and Ideate: Keep and Upscale add it.</span>
                </div>
              </div>
            </template>
          </section>

          <!-- LoRAs ---------------------------------------------------------------------------------------------- -->
          <section>
            <div class="mb-1.5 flex items-center justify-between">
              <p class="text-xs font-medium text-fg2">LoRAs <span v-if="f.loras.length" class="text-muted">· {{ lorasOn === f.loras.length ? f.loras.length : `${lorasOn} of ${f.loras.length} on` }}</span></p>
              <Btn size="sm" variant="ghost" @click="pickers.lora = true"><Plus class="size-3.5" /> Add</Btn>
            </div>
            <ul v-if="f.loras.length" class="space-y-1.5">
              <li v-for="(l, i) in f.loras" :key="l.name" class="flex gap-2.5 rounded-xl border border-subtle bg-card p-1.5 transition-opacity">
                <ModelThumb :src="cardPicture(card(l.name)) || lib(l.name)?.preview" :mature="cardPicture(card(l.name)) ? card(l.name).mature : lib(l.name)?.preview_mature" category="loras" :alt="l.title" :item="lib(l.name) || { name: l.title }"
                            :width="120" small class="aspect-[4/5] w-11 shrink-0 overflow-hidden rounded-lg transition" :class="l.on === false && 'opacity-40 grayscale'" />
                <div class="min-w-0 flex-1">
                  <div class="flex items-start gap-1.5">
                    <span class="mt-[7px] size-2 shrink-0 rounded-full" :style="{ background: loraTags[i]?.color }" title="Its tags are marked in this colour in the prompt" />
                    <p class="min-w-0 flex-1 truncate pt-0.5 text-[13px] font-medium" :class="l.on === false && 'text-muted line-through decoration-1'" :title="l.name">{{ l.title }}</p>
                    <button role="switch" :aria-checked="l.on !== false" :aria-label="`${l.title} on`" :title="l.on === false ? 'Off: not used. Click to switch on.' : 'On. Click to switch off without removing it.'"
                            class="relative mt-0.5 h-4 w-7 shrink-0 rounded-full transition-colors" :class="l.on === false ? 'bg-selected' : 'bg-primary'" @click="l.on = l.on === false">
                      <span class="absolute top-0.5 size-3 rounded-full bg-white shadow transition-[left]" :class="l.on === false ? 'left-0.5' : 'left-[14px]'" />
                    </button>
                    <button class="rounded p-0.5 text-fg2 hover:bg-hover hover:text-fg" :aria-label="`Remove ${l.title}`" @click="removeLora(i)"><X class="size-3.5" /></button>
                  </div>
                  <label class="mt-1 flex items-center gap-2 text-[11px] text-fg2" :class="l.on === false && 'opacity-50'">
                    <input v-model.number="l.strength" type="range" min="-1" max="2" step="0.05" class="min-w-0 flex-1 accent-[var(--primary)]" :aria-label="`${l.title} strength`" />
                    <input v-model.number="l.strength" type="number" step="0.05" class="h-6 w-14 rounded border border-subtle bg-panel px-1 text-right tabular" aria-label="Strength" />
                  </label>
                  <div class="mt-1.5 flex flex-wrap items-center gap-1">
                    <button v-if="card(l.name)?.prompt" class="flex h-5 items-center gap-1 rounded-md bg-primary-soft px-1.5 text-[11px] font-medium text-primary-hover disabled:bg-selected disabled:text-muted"
                            :disabled="isIn(f.prompt, card(l.name).prompt)" :title="card(l.name).prompt" @click="useDefault(l)">
                      <Check v-if="isIn(f.prompt, card(l.name).prompt)" class="size-3" /> {{ isIn(f.prompt, card(l.name).prompt) ? 'Default prompt in' : 'Put default prompt in' }}
                    </button>
                    <button class="flex h-5 items-center gap-1 rounded-md border border-subtle px-1.5 text-[11px] text-fg2 hover:text-fg" @click="editLook(l)">
                      <PencilLine class="size-3" /> {{ card(l.name) ? 'Thumbnail and prompt' : 'Set thumbnail and prompt' }}
                    </button>
                  </div>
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
              <Tag v-if="usedControls.length && fam?.control" tone="primary">{{ usedControls.length }} control</Tag>
              <Tag v-if="f.references.length && fam?.reference" tone="primary">{{ f.references.length }} ref</Tag>
              <ChevronDown class="size-4 transition-transform" :class="open.tools && 'rotate-180'" />
            </button>
            <div v-if="open.tools" class="space-y-5 border-t border-stroke px-3 py-3">
              <div v-if="!f.edit">
                <p class="mb-1 flex items-center gap-1.5 text-xs font-medium text-fg2"><ImagePlus class="size-3.5" /> Start picture and inpainting</p>
                <p v-if="fam?.img2img && !f.image" class="mb-1.5 text-xs text-muted">Choose a picture, or paste one anywhere on this page (Ctrl+V).</p>
                <p v-if="!fam?.img2img" class="text-xs text-muted">{{ fam?.label || 'This model' }} changes pictures by instruction: switch to Edit.</p>
                <div v-else class="flex gap-3">
                  <label class="relative flex size-24 shrink-0 cursor-pointer items-center justify-center overflow-hidden rounded-lg border border-dashed border-subtle bg-panel hover:border-border">
                    <img v-if="f.image" :src="src(f.image)" alt="" class="size-full object-cover" />
                    <img v-if="f.image && f.mask" :src="src(f.mask)" alt="" class="absolute inset-0 size-full object-cover opacity-60 mix-blend-screen" />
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
                      <Btn size="sm" :variant="f.mask ? 'primary' : 'secondary'" @click="openStudio()"><Brush class="size-3.5" /> {{ f.mask ? 'Edit mask' : 'Paint a mask' }}</Btn>
                      <Btn size="sm" @click="openStudio(null,true)"><Layers class="size-3.5" /> Composite</Btn>
                      <Btn v-if="f.mask" size="sm" variant="ghost" @click="f.mask = ''">No mask</Btn>
                      <Btn size="sm" title="Fix parts of it at full detail in a new tab: each part is enlarged, redrawn and blended back" @click="openRetouch({ view: inputView(f.image) })"><Wand2 class="size-3.5" /> Retouch</Btn>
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
                  <div v-for="(c, i) in f.controls" :key="`${i}:${c.image}`" class="mb-2 flex gap-3 rounded-lg bg-panel p-2">
                    <img v-if="c.image" :src="src(c.image)" alt="" class="size-16 shrink-0 rounded-md object-cover" />
                    <label v-else class="flex size-16 shrink-0 cursor-pointer flex-col items-center justify-center gap-0.5 rounded-md border border-dashed border-subtle text-center text-[11px] leading-tight text-fg2 hover:border-border"
                           title="This control's picture isn't on this instance. It is not used until you add one.">
                      <ImagePlus class="size-4" /> Add its picture
                      <input type="file" class="sr-only" accept="image/*" @change="setControlPicture(c, $event.target.files[0]); $event.target.value = ''" />
                    </label>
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
                  <div v-if="!controlModels.length" class="mt-2 space-y-1.5">
                    <p class="text-xs text-warn">No ControlNet for this model is installed. Pick one to install:</p>
                    <SereneInstall :tool="`control:${fam.id}`" />
                  </div>
                  <details v-else-if="toolLeft(`control:${fam.id}`).length" class="mt-2 text-xs">
                    <summary class="cursor-pointer text-fg2 hover:text-fg">More ControlNets to install ({{ toolLeft(`control:${fam.id}`).length }})</summary>
                    <SereneInstall :tool="`control:${fam.id}`" class="mt-1.5" />
                  </details>
                  <div v-if="!opts.preprocessors.includes('pose') && toolLeft('pose').length" class="mt-2 space-y-1.5">
                    <p class="text-xs text-fg2">To take only the pose from a photo (a stick figure, nothing else), install the pose reader:</p>
                    <SereneInstall tool="pose" />
                  </div>
                </template>
              </div>

              <div>
                <p class="mb-1 flex items-center gap-1.5 text-xs font-medium text-fg2"><Images class="size-3.5" /> {{ referenceLabel || 'Reference pictures' }}</p>
                <p v-if="!fam?.reference" class="text-xs text-muted">Not available for {{ fam?.label || 'this model' }}. Qwen-Image 2.1 takes up to 10, Krea 2 a style, SDXL models use IP-Adapter.</p>
                <template v-else>
                  <p v-if="!fam.reference_ready" class="mb-2 text-xs text-warn">
                    {{ fam.reference === 'ipadapter' ? 'Needs the IP-Adapter Plus node pack and its models' : 'Needs its reference LoRA' }}. Install it here:
                  </p>
                  <SereneInstall v-if="!fam.reference_ready" :tool="`reference:${fam.id}`" class="mb-2" />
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

          <!-- Variety across pictures (batch modifiers) ------------------------------------------------------------- -->
          <section v-if="!f.edit" class="rounded-xl border bg-card" :class="f.mods.on ? 'border-primary' : 'border-subtle'">
            <button class="flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm font-medium" :aria-expanded="open.variety" @click="open.variety = !open.variety">
              <Dices class="size-4" :class="f.mods.on ? 'text-primary-hover' : 'text-fg2'" /> <span class="flex-1">Variety across pictures</span>
              <Tag v-if="f.mods.on && varietySummary" tone="primary">{{ varietySummary }}</Tag>
              <ChevronDown class="size-4 transition-transform" :class="open.variety && 'rotate-180'" />
            </button>
            <div v-if="open.variety" class="border-t border-stroke px-3 py-3">
              <SereneVariety v-model="f.mods" :presets="presets" :loras="f.loras.filter((l) => l.on !== false)" :aspects="Object.keys(ASPECTS)"
                             :detail="detailUsed" :can-denoise="!!f.image && !!fam?.img2img" :fam="fam" />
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
                <!-- Download now: to this device, while it runs or after -->
                <div v-if="turbo.run && turbo.made" class="flex flex-wrap items-center gap-1.5">
                  <Btn size="sm" :variant="turboNew ? 'secondary' : 'primary'" title="Every picture of this run made so far, as one zip" @click="downloadTurbo(false)">
                    <Download class="size-3.5" /> Download now ({{ turbo.made }})
                  </Btn>
                  <Btn v-if="turboNew" size="sm" variant="primary" title="Only the pictures made since your last download from this browser" @click="downloadTurbo(true)">
                    <Download class="size-3.5" /> Only the new ones ({{ turboNew }})
                  </Btn>
                  <span class="min-w-0 flex-1 text-[11px] text-muted">To this device, as a zip; the run keeps going.</span>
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
                <p class="text-[11px] text-muted">Same quality as Generate: the GPU never waits for the next job, the fastest batch size is measured first, no previews. Write {red|blue} dress in the prompt for a random pick each batch; Variety's tag pools and shapes are picked each batch too. Pictures go to output/turbo/; the hub on your PC copies them as they come, and Download now gives them to this device.</p>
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
                <input v-if="!f.randomSeed" v-model.trim="f.seed" inputmode="numeric" pattern="[0-9]+" class="h-8 w-48 rounded-md border border-subtle bg-panel px-2 text-sm" aria-label="Seed" />
              </div>
              <label class="flex items-center justify-between gap-3"><span class="text-fg2">Ideate makes</span>
                <select v-model.number="f.ideas" class="h-8 rounded-md border border-subtle bg-panel px-2 text-xs">
                  <option v-for="n in [4, 6, 8, 12, 16, 24, 32, 48, 64, 100]" :key="n" :value="n">{{ n }} drafts</option>
                </select>
              </label>
              <label class="flex items-center justify-between gap-3"><span class="text-fg2">Pictures per job (batch)</span>
                <input v-model.number="f.batch" type="number" min="1" :max="limits.max_batch" class="h-8 w-20 rounded-md border border-subtle bg-panel px-2 text-right text-sm tabular" aria-label="Pictures per job" />
              </label>
              <p class="text-[11px] text-muted">Any number of pictures can be asked for at the bottom; more than this become several jobs of this many. {{ limits.batch }} suits most GPUs; raise it on a big one (up to {{ limits.max_batch }}).</p>
              <div class="space-y-2 border-t border-stroke pt-2.5">
                <p class="text-xs font-medium text-fg2">Upscale</p>
                <label class="flex items-center justify-between gap-3"><span class="text-fg2">Enlarge with</span>
                  <select v-model="f.upscaler" class="h-8 max-w-[60%] rounded-md border border-subtle bg-panel px-2 text-xs">
                    <option value="">{{ bestUpscaler ? `${short(bestUpscaler)} (best installed)` : 'A plain resize (no upscale model installed)' }}</option>
                    <option value="none">A plain resize</option>
                    <option v-for="u in opts.upscalers" :key="u" :value="u">{{ short(u) }}</option>
                  </select>
                </label>
                <div v-if="!opts.upscalers.length && toolLeft('upscale').length" class="space-y-1.5">
                  <p class="text-xs text-fg2">An upscale model keeps edges sharper than a plain resize. Pick one to install:</p>
                  <SereneInstall tool="upscale" />
                </div>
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
            <div v-if="runningLive" class="size-full bg-no-repeat" :style="runningLive" />
            <img v-else-if="doneTiles[0]" :src="doneTiles[0].url" alt="" class="size-full object-cover" />
            <LoaderCircle v-if="waiting" class="absolute inset-0 m-auto size-4 animate-spin text-white drop-shadow" />
          </button>
          <label class="flex items-center gap-1.5 text-xs text-fg2" title="Pictures per press: any number (more than a batch become several jobs)">
            <LayoutGrid class="size-4" />
            <input v-model.number="f.count" type="number" min="1" :max="limits.max_count" list="serene-counts" inputmode="numeric"
                   class="h-10 w-[4.5rem] rounded-md border border-subtle bg-card px-1.5 text-sm text-fg tabular" aria-label="Pictures per press" />
            <datalist id="serene-counts"><option v-for="n in [1, 2, 4, 8, 16, 32, 64, 100]" :key="n" :value="n" /></datalist>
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
        <Tag v-if="waiting" tone="primary"><LoaderCircle class="size-3 animate-spin" /> {{ waitingPictures }} to make</Tag>
        <span v-if="waitingElsewhere" class="text-xs text-muted tabular">{{ waitingElsewhere }} more in other tabs</span>
        <div class="ml-auto flex items-center gap-1">
          <Btn v-if="waiting" size="sm" variant="ghost" :title="tabs.results === 'all' ? 'Stops every job' : 'Stops this tab\'s jobs'" @click="cancelAll"><Square class="size-3.5" /> Stop all</Btn>
          <div v-if="tabs.tabs.length > 1 || tabs.results === 'all'" class="flex rounded-md border border-subtle bg-card p-0.5" role="group" aria-label="Whose results">
            <button v-for="[which, label] in [['tab', 'This tab'], ['all', 'All']]" :key="which" class="h-6 rounded px-2 text-[11px] font-medium"
                    :class="tabs.results === which ? 'bg-selected text-fg' : 'text-fg2 hover:text-fg'" :aria-pressed="tabs.results === which" @click="setResults(which)">{{ label }}</button>
          </div>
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
        <li v-for="t in shownTiles" :key="t.key" class="group relative overflow-hidden rounded-xl border border-subtle bg-card"
            :style="{ aspectRatio: `${t.job.width || 3} / ${t.job.height || 4}` }">
          <!-- running: its own live picture (each picture of a batch its part of the preview grid) -->
          <template v-if="t.state === 'open'">
            <div v-if="livePart(t)" class="absolute inset-0 bg-no-repeat" :style="livePart(t)" role="img" aria-label="Preview" />
            <div class="absolute inset-0 flex flex-col items-center justify-center gap-2 p-3 text-xs" :class="livePart(t) ? 'bg-black/20 text-white' : 'text-fg2'">
              <LoaderCircle class="size-5 animate-spin" />
              <span>{{ active(t.job) ? (detailing ? 'Fixing faces' : 'Making it') : 'Waiting' }}<template v-if="t.job.kind === 'upscale'"> · upscale</template><template v-else-if="t.job.kind === 'keep'"> · keep</template><template v-else-if="t.job.draft"> · draft</template></span>
            </div>
            <Bar v-if="active(t.job) && (t.first || livePart(t))" :value="progress" :indeterminate="!progress" class="absolute inset-x-2 bottom-2" label="Progress" />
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
            <div class="pointer-events-none absolute inset-x-0 top-0 flex flex-wrap gap-1 p-1.5">
              <Tag v-if="t.job.draft" class="bg-black/60 text-warn backdrop-blur">draft</Tag>
              <Tag v-else-if="t.job.kind === 'upscale'" class="bg-black/60 text-white backdrop-blur">{{ t.job.width }}×{{ t.job.height }}</Tag>
              <Tag v-if="varyLabel(t.job)" class="bg-black/60 text-white backdrop-blur">{{ varyLabel(t.job) }}</Tag>
            </div>
            <div class="absolute inset-x-0 bottom-0 flex items-center gap-1 bg-gradient-to-t from-black/70 to-transparent p-1.5 pt-6 opacity-0 transition-opacity focus-within:opacity-100 group-hover:opacity-100 max-lg:opacity-100">
              <button v-if="t.job.draft" class="flex h-7 items-center gap-1 rounded-md bg-primary px-2 text-xs font-medium text-white hover:bg-primary-hover" @click="keep(t)"><Check class="size-3.5" /> Keep</button>
              <button v-else-if="tileFam(t)?.img2img" class="flex h-7 items-center gap-1 rounded-md bg-black/60 px-2 text-xs font-medium text-white backdrop-blur hover:bg-black/80" @click="upscale(t, 1.5)"><Maximize2 class="size-3.5" /> Upscale</button>
              <button v-if="!t.job.draft" class="flex size-7 items-center justify-center rounded-md bg-black/60 text-white backdrop-blur hover:bg-black/80" aria-label="Retouch in a new tab" title="Retouch: fix or redraw parts of it, in a new tab" @click="openRetouch({ view: t.file.view })"><Wand2 class="size-3.5" /></button>
              <span class="flex-1" />
              <span class="rounded-md bg-black/60 backdrop-blur [&_button]:text-white [&_button:hover]:bg-black/40"><Menu :items="tileMenu(t)" label="Result actions" /></span>
            </div>
          </template>
        </li>
      </ul>
      <div v-if="tiles.length > shown" class="mt-3 flex justify-center">
        <Btn variant="secondary" @click="shown += SHOW_STEP">Show {{ Math.min(SHOW_STEP, tiles.length - shown) }} more of {{ tiles.length - shown }}</Btn>
      </div>
    </section>
    </div>

    <ModelPicker v-model:open="pickers.model" title="Pick a model" description="Checkpoints and diffusion models on this instance." :items="modelItems" :selected="f.model ? [f.model] : []"
                 empty="No image model installed." @pick="(i) => pickModel(i.name)" />
    <ModelPicker v-model:open="pickers.lora" title="LoRAs" :description="`Tap to add or remove. ${fam ? `Marked ones were made for another base than ${fam.label}.` : ''}`"
                 :items="loraItems" :selected="f.loras.map((l) => l.name)" multiple empty="No LoRA installed on this instance." @toggle="toggleLora">
      <template #empty><a class="text-primary underline" href="#/suggested">Find some in Suggested</a></template>
    </ModelPicker>
    <LoraCardDialog v-model:open="look.open" :lora="look.lora" :from="look.from" :current="look.from ? null : lookCurrent" :results="doneTiles" />
    <SerenePaste v-if="paste" :file="paste.file" :busy="busy" :error="pasteError" :ready="!!opts" :can-image="!!canImage"
                 @close="dismissPaste" @settings="loadSettings($event, '', paste)" @start="startPastedImage" />
    <MaskStudio v-if="painter" v-bind="painter" @close="painter = null" />
    <SereneViewer v-model:index="viewing" :items="doneTiles" :can-upscale="!!(doneTiles[viewing] && tileFam(doneTiles[viewing])?.img2img)"
                  :can-reference="!!fam?.reference" :can-edit="!!opts?.edit_model" :has-start="!!f.image" @composite="openStudio($event, true)" @keep="keep" @upscale="upscale" @use="use" @settings="useSettings" @look="lookFrom" />
  </div>
</template>
