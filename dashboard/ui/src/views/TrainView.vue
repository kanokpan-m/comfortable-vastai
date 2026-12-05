<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { GraduationCap, ChevronLeft, Plus, LoaderCircle, Trash2, ImagePlus, Play, Square, CircleAlert, Check, Feather, X, Package, Upload, Tags, IdCard } from '@lucide/vue'
import { api } from '../lib/api'
import { route, go } from '../lib/route'
import { useApp } from '../stores/app'
import { viewUrl } from '../lib/jobs'
import Btn from '../components/ui/Btn.vue'
import Tag from '../components/ui/Tag.vue'
import Bar from '../components/ui/Bar.vue'
import LoraCardDialog from '../components/LoraCardDialog.vue'

// Train a LoRA from your own pictures with ComfyUI's training nodes (trainer.py): make a dataset,
// caption it (by hand or with the auto-tagger, autotag.py), pick the model, press Train. The finished LoRA
// lands in models/loras. The LoRA pipeline's training bundles (bundles.py) are uploaded and trained here too,
// with the pipeline's settings (trainer.PIPELINE).
const app = useApp()
const home = ref(null)
const serene = ref(null)
const error = ref('')
const name = computed(() => route.value.query.d || '')
const data = ref(null) // the open dataset

async function loadHome() {
  try {
    home.value = await api.get('train')
  } catch (e) {
    error.value = e.message
  }
}
async function loadDataset() {
  data.value = null
  tagJob.value = null
  if (!name.value) return
  try {
    data.value = await api.get(`train/datasets/${name.value}`)
    if (!run.name) run.name = name.value
    if (!trigger.value) trigger.value = sharedFirstTag(data.value.items)
    pollTag()
  } catch (e) {
    app.toast(e.message, 'error')
    go('train')
  }
}
async function refreshCaptions() {
  try { data.value = await api.get(`train/datasets/${name.value}`) } catch { /* the next poll tries again */ }
}
// The trigger word is not stored: when every caption starts with the same tag, that is it.
function sharedFirstTag(items) {
  const firsts = new Set(items.filter((i) => i.caption).map((i) => i.caption.split(',')[0].trim()))
  return firsts.size === 1 ? [...firsts][0] : ''
}
onMounted(async () => {
  loadHome()
  api.get('serene').then((o) => (serene.value = o)).catch(() => {})
})

// Runs are polled while one is open (the backend collects the LoRA when ComfyUI finishes).
let timer = null
const OPEN = ['queued', 'running', 'unknown']
function tick() {
  clearTimeout(timer)
  timer = setTimeout(async () => {
    if ((home.value?.runs || []).some((r) => OPEN.includes(r.state))) await loadHome()
    tick()
  }, 3000)
}
onMounted(tick)
onUnmounted(() => clearTimeout(timer))

// ---- datasets -------------------------------------------------------------------------------------------------
const newName = ref('')
async function createDataset() {
  if (!newName.value.trim()) return
  try {
    const d = await api.post('train/datasets', { name: newName.value })
    newName.value = ''
    await loadHome()
    go('train', { d: d.name })
  } catch (e) {
    app.toast(e.message, 'error')
  }
}
async function removeDataset() {
  if (!confirm(`Delete the dataset "${name.value}" and its ${data.value.items.length} picture(s)?`)) return
  await api.del(`train/datasets/${name.value}`)
  await loadHome()
  go('train')
}
const uploading = ref('')
const resolution = ref(1024)
const trigger = ref('')
async function addPictures(files) {
  const list = [...(files || [])]
  if (!list.length) return
  // A few at a time: phones send big photos, and one request per batch keeps each upload small.
  for (let i = 0; i < list.length; i += 4) {
    uploading.value = `${Math.min(i + 4, list.length)} / ${list.length}`
    const fd = new FormData()
    fd.append('resolution', String(resolution.value))
    fd.append('caption', trigger.value.trim())
    for (const file of list.slice(i, i + 4)) fd.append('file', file)
    try {
      const res = await fetch(`api/train/datasets/${name.value}/pictures`, { method: 'POST', body: fd })
      const body = await res.json()
      if (!res.ok) throw new Error(body.error || res.statusText)
      data.value = body
      for (const bad of body.failed || []) app.toast(`Skipped ${bad.file}`, 'error', bad.error)
    } catch (e) {
      app.toast(`Upload failed: ${e.message}`, 'error')
      break
    }
  }
  uploading.value = ''
  loadHome()
}
async function saveCaption(item) {
  await api.put(`train/datasets/${name.value}/caption`, { file: item.file, caption: item.caption }).catch((e) => app.toast(e.message, 'error'))
}
async function captionAll(mode) {
  if (!trigger.value.trim()) return app.toast('Type the trigger word first', 'error')
  await api.put(`train/datasets/${name.value}/caption`, { all: true, caption: trigger.value, mode })
  await loadDataset()
}
async function removePicture(item) {
  await api.post(`train/datasets/${name.value}/delete`, { file: item.file })
  data.value.items = data.value.items.filter((i) => i.file !== item.file)
}

// ---- auto-tag (autotag.py): the WD tagger writes Danbooru tags into the captions ---------------------------
const tagging = reactive({ mode: 'replace', threshold: 0.35, leave_out: '', characters: false })
const tagJob = ref(null)
const tagRunning = computed(() => tagJob.value?.state === 'running')
let tagTimer = null
async function pollTag() {
  clearTimeout(tagTimer)
  if (!name.value) return
  const before = tagJob.value
  let now
  try { now = await api.get(`train/datasets/${name.value}/autotag`) } catch { return }
  if (name.value !== now.dataset && now.state !== 'idle') return
  tagJob.value = now
  if (before && now.done !== before.done) await refreshCaptions()
  if (now.state === 'running') tagTimer = setTimeout(pollTag, 1500)
  else if (before?.state === 'running') {
    await refreshCaptions()
    if (now.state === 'done') app.toast(`Tagged ${now.done - now.failed.length} picture(s)`, 'success', now.failed.length ? `${now.failed.length} could not be read` : 'Look through the tags below and take out what the trigger word should carry.')
  }
}
onUnmounted(() => clearTimeout(tagTimer))
async function autoTag() {
  if (tagging.mode === 'replace' && data.value.items.some((i) => i.caption && i.caption !== trigger.value.trim())
      && !confirm('Replace every caption with the trigger word and the tagger\'s tags? What you wrote in them is lost.')) return
  try {
    tagJob.value = await api.post(`train/datasets/${name.value}/autotag`, { ...tagging, trigger: trigger.value.trim() })
    pollTag()
  } catch (e) {
    app.toast('Not started', 'error', e.message)
  }
}
async function stopTag() {
  await api.post(`train/datasets/${name.value}/autotag/stop`).catch((e) => app.toast(e.message, 'error'))
  pollTag()
}
// How many pictures have each tag, the trigger word left out: the place to clean the captions in bulk.
const tagKey = (t) => t.replace(/_/g, ' ').replace(/\s+/g, ' ').trim().toLowerCase()
const commonTags = computed(() => {
  const counts = new Map()
  const trig = tagKey(trigger.value)
  for (const i of data.value?.items || []) {
    for (const t of new Set(i.caption.split(/[,\n]/).map((x) => x.trim()).filter(Boolean))) {
      if (tagKey(t) !== trig) counts.set(t, (counts.get(t) || 0) + 1)
    }
  }
  return [...counts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
})
const showAllTags = ref(false)
async function dropTag(tag) {
  try {
    await api.post(`train/datasets/${name.value}/tags/remove`, { tags: [tag] })
    const keep = tagging.leave_out.split(',').map((x) => x.trim()).filter(Boolean)
    if (!keep.some((x) => tagKey(x) === tagKey(tag))) tagging.leave_out = [...keep, tag].join(', ')
    await refreshCaptions()
  } catch (e) {
    app.toast(e.message, 'error')
  }
}

// ---- training bundles from the LoRA pipeline ---------------------------------------------------------------
const pipeline = computed(() => home.value?.pipeline || null)
const baseName = (n) => String(n || '').split('/').pop()
const kohyaModels = computed(() => (serene.value?.models || []).filter((m) => m.folder === 'checkpoints' && home.value?.defaults?.[m.family]?.engine === 'kohya'))
const bundleUp = ref('')
function bundleSlug(file) {
  return file.name.replace(/\.(zip|tar\.gz|tgz|tar)$/i, '').replace(/-approved$/i, '').toLowerCase()
    .replace(/[^a-z0-9_-]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 48)
}
function uploadBundle(file) {
  if (!file) return
  const bname = bundleSlug(file)
  if (!bname) return app.toast('Give the file a name with letters or numbers', 'error')
  bundleUp.value = '0%'
  const xhr = new XMLHttpRequest()
  xhr.open('POST', api.url(`train/bundles/${bname}`))
  xhr.setRequestHeader('Content-Type', 'application/octet-stream')
  xhr.upload.onprogress = (e) => { if (e.lengthComputable) bundleUp.value = `${Math.round((100 * e.loaded) / e.total)}%` }
  xhr.onload = async () => {
    bundleUp.value = ''
    let body = {}
    try { body = JSON.parse(xhr.responseText || '{}') } catch { /* not JSON */ }
    if (xhr.status >= 400) return app.toast(`${bname} was not added`, 'error', body.error || xhr.statusText)
    app.toast(body.unchanged ? `${bname} is already here, unchanged` : `${bname} added`, 'success')
    await loadHome()
    pickBundle(home.value.bundles.find((b) => b.name === bname))
  }
  xhr.onerror = () => { bundleUp.value = ''; app.toast('Upload failed', 'error', 'The connection dropped') }
  xhr.send(file)
}
const bundleRun = reactive({ bundle: '', model: '', name: '', trigger: '', views: 20 })
function pickBundle(b) {
  if (!b) return
  Object.assign(bundleRun, { bundle: b.name, name: b.name, trigger: b.trigger || b.name.split('-')[0], views: pipeline.value?.views || 20 })
  if (!kohyaModels.value.some((m) => m.name === bundleRun.model)) {
    bundleRun.model = (kohyaModels.value.find((m) => baseName(m.name) === pipeline.value?.model) || kohyaModels.value[0])?.name || ''
  }
}
const pinned = computed(() => !!pipeline.value && baseName(bundleRun.model) === pipeline.value.model)
const startingBundle = ref(false)
async function startBundle() {
  const m = kohyaModels.value.find((x) => x.name === bundleRun.model)
  const { model, model_sha256, ...preset } = pipeline.value
  startingBundle.value = true
  try {
    await api.post('train/run', {
      ...preset, bundle: bundleRun.bundle, name: bundleRun.name || bundleRun.bundle, trigger: bundleRun.trigger.trim(),
      views: bundleRun.views || preset.views, model: bundleRun.model, folder: 'checkpoints', family: m?.family, engine: 'kohya',
      ...(pinned.value ? { model_sha256 } : {}),
    })
    bundleRun.bundle = ''
    await loadHome()
    app.toast('Training started', 'success', 'You can leave this screen: it keeps going on the instance.')
  } catch (e) {
    app.toast('Not started', 'error', e.message)
  } finally {
    startingBundle.value = false
  }
}
async function removeBundle(b) {
  if (!confirm(`Delete the bundle "${b.name}" from this instance? LoRAs trained from it stay.`)) return
  await api.del(`train/bundles/${b.name}`).catch((e) => app.toast(e.message, 'error'))
  if (bundleRun.bundle === b.name) bundleRun.bundle = ''
  loadHome()
}
const when = (t) => (t ? new Date(t * 1000).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : '')

// ---- a finished LoRA's card ----------------------------------------------------------------------------------
const look = reactive({ open: false, lora: null })
function openCard(r) {
  look.lora = { name: r.lora, title: r.name }
  look.open = true
}

// ---- the run -----------------------------------------------------------------------------------------------------
const run = reactive({ model: '', family: '', name: '', steps: null, rank: null, learning_rate: null, batch_size: null })
const families = computed(() => Object.fromEntries((serene.value?.families || []).map((x) => [x.id, x])))
const trainable = computed(() => (serene.value?.models || []).filter((m) => !m.family || families.value[m.family]?.train))
const picked = computed(() => trainable.value.find((m) => m.name === run.model) || null)
const familyId = computed(() => run.family || picked.value?.family || '')
const defaults = computed(() => home.value?.defaults?.[familyId.value] || null)
watch(trainable, (list) => { if (!run.model && list.length) run.model = (list.find((m) => m.family && !/turbo/i.test(m.name)) || list.find((m) => m.family) || list[0]).name })
const starting = ref(false)
async function start() {
  starting.value = true
  try {
    await api.post('train/run', {
      dataset: name.value, model: run.model, folder: picked.value?.folder, family: familyId.value, name: run.name || name.value, trigger: trigger.value.trim(),
      steps: run.steps || undefined, rank: run.rank || undefined, learning_rate: run.learning_rate || undefined, batch_size: run.batch_size || undefined,
    })
    await loadHome()
    app.toast('Training queued', 'success', 'You can leave this screen: it keeps going on the instance.')
  } catch (e) {
    app.toast('Not started', 'error', e.message)
  } finally {
    starting.value = false
  }
}
async function cancelRun(r) {
  if (!confirm('Stop this training? What it has learned so far is lost.')) return
  await api.post(`train/runs/${r.id}/cancel`).catch((e) => app.toast(e.message, 'error'))
  loadHome()
}
async function forget(r) {
  await api.post(`train/runs/${r.id}/forget`)
  loadHome()
}
const progress = computed(() => {
  const p = app.comfy?.progress
  return p?.max ? (100 * p.value) / p.max : 0
})
const stepNow = computed(() => app.comfy?.progress?.value || 0)
const isActive = (r) => app.comfy?.running === r.id || r.state === 'running'
const tone = (s) => (s === 'done' ? 'ok' : s === 'failed' ? 'danger' : s === 'cancelled' ? 'neutral' : 'primary')
function useInSerene(r) {
  try {
    const key = 'comfortable-serene'
    const f = JSON.parse(localStorage.getItem(key) || '{}')
    const loras = (f.loras || []).filter((l) => l.name !== r.lora)
    loras.push({ name: r.lora, strength: 1, title: r.name })
    const prompt = r.trigger && !(f.prompt || '').includes(r.trigger) ? `${r.trigger}${f.prompt ? `, ${f.prompt}` : ''}` : f.prompt || ''
    localStorage.setItem(key, JSON.stringify({ ...f, loras, prompt, model: r.model || f.model, family: '' }))
  } catch { /* private mode: add it by hand in Serene */ }
  go('serene')
}
// Last, once everything loadDataset touches exists.
watch(name, loadDataset, { immediate: true })
</script>

<template>
  <div class="mx-auto max-w-3xl px-4 py-4 md:px-6">
    <header class="mb-4 flex items-center gap-3">
      <Btn variant="ghost" size="icon" :aria-label="name ? 'All datasets' : 'Back to Serene'" @click="name ? go('train') : go('serene')"><ChevronLeft class="size-5" /></Btn>
      <div class="flex size-10 items-center justify-center rounded-xl bg-primary-soft text-primary-hover"><GraduationCap class="size-5" /></div>
      <div class="min-w-0 flex-1">
        <h1 class="truncate text-base font-semibold">{{ name ? name : 'Train a LoRA' }}</h1>
        <p class="text-xs text-fg2">{{ name ? `${data?.items.length ?? '…'} picture(s)` : 'Teach a model a character, an outfit or a style from your own pictures.' }}</p>
      </div>
      <Btn v-if="name && data" size="sm" variant="ghost" @click="removeDataset"><Trash2 class="size-4" /> Delete</Btn>
    </header>
    <p v-if="error" class="flex items-start gap-2 rounded-lg bg-[color-mix(in_srgb,var(--destructive-hover)_14%,transparent)] px-3 py-2 text-sm text-danger-hover"><CircleAlert class="mt-0.5 size-4 shrink-0" /> {{ error }}</p>

    <!-- Home: datasets and runs ------------------------------------------------------------------------------- -->
    <div v-else-if="!name" class="space-y-6">
      <p v-if="!home" class="flex items-center gap-2 py-6 text-sm text-fg2"><LoaderCircle class="size-4 animate-spin" /> Loading…</p>
      <template v-else>
        <section>
          <h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-muted">Datasets</h2>
          <ul class="grid grid-cols-2 gap-2 sm:grid-cols-3">
            <li v-for="d in home.datasets" :key="d.name">
              <button class="flex w-full flex-col overflow-hidden rounded-xl border border-subtle bg-panel text-left hover:border-border" @click="go('train', { d: d.name })">
                <img v-if="d.cover" :src="viewUrl(d.cover)" alt="" loading="lazy" class="aspect-[4/3] w-full object-cover" />
                <span v-else class="flex aspect-[4/3] w-full items-center justify-center bg-card text-fg2"><ImagePlus class="size-6" /></span>
                <span class="p-2">
                  <span class="block truncate text-xs font-medium">{{ d.name }}</span>
                  <span class="text-[11px] text-muted">{{ d.count }} picture(s)</span>
                </span>
              </button>
            </li>
          </ul>
          <form class="mt-3 flex gap-2" @submit.prevent="createDataset">
            <input v-model="newName" placeholder="Name of a new dataset, e.g. my-character" class="h-9 min-w-0 flex-1 rounded-md border border-subtle bg-card px-3 text-sm" aria-label="New dataset name" />
            <Btn type="submit" variant="primary" :disabled="!newName.trim()"><Plus class="size-4" /> New</Btn>
          </form>
        </section>
        <section>
          <h2 class="mb-1 text-xs font-medium uppercase tracking-wide text-muted">Bundles from the LoRA pipeline</h2>
          <p class="mb-2 text-xs text-muted">A zip made by the pipeline's <code>package.py</code> (or Approve in Review): its pictures, captions and subsets as they are. It trains with the pipeline's settings.</p>
          <ul v-if="home.bundles.length" class="space-y-2">
            <li v-for="b in home.bundles" :key="b.name" class="rounded-xl border bg-panel p-3" :class="bundleRun.bundle === b.name ? 'border-primary' : 'border-subtle'">
              <div class="flex flex-wrap items-center gap-2 text-sm">
                <Package class="size-4 shrink-0 text-fg2" />
                <span class="min-w-0 flex-1 truncate font-medium">{{ b.name }}</span>
                <Btn v-if="bundleRun.bundle !== b.name" size="sm" variant="primary" @click="pickBundle(b)"><Play class="size-3.5" /> Train</Btn>
                <Btn size="icon-sm" variant="ghost" :aria-label="`Delete ${b.name}`" @click="removeBundle(b)"><Trash2 class="size-4" /></Btn>
              </div>
              <p class="mt-1 truncate text-xs text-fg2">{{ b.pictures }} pictures<template v-if="b.validation_pictures"> + {{ b.validation_pictures }} to validate</template> · {{ b.subsets.length }} subset(s)<template v-if="b.trigger"> · trigger {{ b.trigger }}</template> · {{ when(b.uploaded_at) }}</p>
              <p v-for="w in b.warnings || []" :key="w" class="mt-1 text-xs text-warn">{{ w }}</p>
              <div v-if="bundleRun.bundle === b.name" class="mt-3 space-y-2 border-t border-subtle pt-3 text-sm">
                <p v-if="!kohyaModels.length" class="text-xs text-warn">No SDXL-family checkpoint (Illustrious, NoobAI, Pony) is installed: add one first<template v-if="pipeline"> (the pipeline uses {{ pipeline.model }})</template>.</p>
                <label class="flex items-center justify-between gap-3"><span class="text-fg2">Model to train on</span>
                  <select v-model="bundleRun.model" class="h-8 max-w-[65%] rounded-md border border-subtle bg-card px-2 text-xs">
                    <option v-for="m in kohyaModels" :key="m.name" :value="m.name">{{ baseName(m.name) }}</option>
                  </select>
                </label>
                <p v-if="bundleRun.model" class="text-xs" :class="pinned ? 'text-muted' : 'text-warn'">{{ pinned ? 'Checked against the pipeline\'s checkpoint by its SHA256 before training.' : `Not the pipeline's checkpoint (${pipeline?.model}): it trains, but the settings were found on that one.` }}</p>
                <label class="flex items-center justify-between gap-3"><span class="text-fg2">Name of the LoRA</span>
                  <input v-model="bundleRun.name" class="h-8 w-1/2 rounded-md border border-subtle bg-card px-2 text-sm" /></label>
                <label class="flex items-center justify-between gap-3"><span class="text-fg2">Trigger word</span>
                  <input v-model="bundleRun.trigger" class="h-8 w-1/2 rounded-md border border-subtle bg-card px-2 text-sm" /></label>
                <label class="flex items-center justify-between gap-3"><span class="text-fg2">Times each picture is seen</span>
                  <input v-model.number="bundleRun.views" type="number" min="1" max="200" class="h-8 w-28 rounded-md border border-subtle bg-card px-2 text-right" /></label>
                <p v-if="pipeline" class="text-xs text-muted">Pipeline settings: rank {{ pipeline.rank }} / alpha {{ pipeline.alpha }}, conv {{ pipeline.network_args.conv_dim }} / {{ pipeline.network_args.conv_alpha }}, learning rate {{ pipeline.learning_rate }}, {{ pipeline.batch_size }} pictures per step, {{ pipeline.optimizer }}, {{ pipeline.lr_scheduler }}, a checkpoint every {{ pipeline.save_every }} steps and an EMA copy (<code>-ema</code>). About 20-40 minutes on a 5090.</p>
                <div class="flex gap-2">
                  <Btn variant="primary" class="flex-1" :loading="startingBundle" :disabled="!bundleRun.model || !bundleRun.trigger.trim()" @click="startBundle"><Play class="size-4" /> Train {{ bundleRun.name || b.name }}</Btn>
                  <Btn variant="ghost" @click="bundleRun.bundle = ''">Cancel</Btn>
                </div>
              </div>
            </li>
          </ul>
          <label class="mt-2 inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-md border border-subtle bg-card px-3 text-sm font-medium hover:border-border" :class="bundleUp ? 'pointer-events-none opacity-70' : ''">
            <LoaderCircle v-if="bundleUp" class="size-4 animate-spin" /><Upload v-else class="size-4" /> {{ bundleUp ? `Uploading ${bundleUp}` : 'Upload a bundle (.zip)' }}
            <input type="file" class="sr-only" accept=".zip,.tar,.tgz,.gz" :disabled="!!bundleUp" @change="uploadBundle($event.target.files[0]); $event.target.value = ''" />
          </label>
        </section>
        <section v-if="home.runs.length">
          <h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-muted">Trainings</h2>
          <ul class="space-y-2">
            <li v-for="r in home.runs" :key="r.id" class="rounded-xl border border-subtle bg-panel p-3">
              <div class="flex flex-wrap items-center gap-2 text-sm">
                <Tag :tone="tone(r.state)"><LoaderCircle v-if="OPEN.includes(r.state)" class="size-3 animate-spin" /><Check v-else-if="r.state === 'done'" class="size-3" />{{ r.state }}</Tag>
                <span class="min-w-0 flex-1 truncate font-medium">{{ r.name }}</span>
                <Btn v-if="OPEN.includes(r.state)" size="sm" variant="ghost" @click="cancelRun(r)"><Square class="size-3.5" /> Stop</Btn>
                <Btn v-if="r.state === 'done' && r.lora" size="sm" variant="ghost" @click="openCard(r)"><IdCard class="size-3.5" /> Card</Btn>
                <Btn v-if="r.state === 'done' && r.lora" size="sm" variant="primary" @click="useInSerene(r)"><Feather class="size-3.5" /> Use it</Btn>
                <Btn v-if="!OPEN.includes(r.state)" size="icon-sm" variant="ghost" aria-label="Remove from this list" @click="forget(r)"><X class="size-4" /></Btn>
              </div>
              <p class="mt-1 truncate text-xs text-fg2">{{ r.pictures }} pictures · {{ r.steps }} steps · rank {{ r.rank }} · {{ String(r.model || '').split('/').pop() }}</p>
              <template v-if="OPEN.includes(r.state) && r.engine === 'kohya'">
                <Bar :value="r.progress ? (100 * r.progress.value) / r.progress.max : 0" :indeterminate="!r.progress" class="mt-2" label="Training progress" />
                <p class="mt-1 text-xs text-muted tabular">{{ r.progress ? `step ${r.progress.value} of ${r.progress.max}` : r.note }}<template v-if="r.progress?.loss"> · loss {{ r.progress.loss }}</template></p>
              </template>
              <template v-else-if="OPEN.includes(r.state) && isActive(r)">
                <Bar :value="progress" :indeterminate="!progress" class="mt-2" label="Training progress" />
                <p v-if="stepNow" class="mt-1 text-xs text-muted tabular">step {{ stepNow }} of {{ app.comfy?.progress?.max }}</p>
              </template>
              <p v-if="r.lora" class="mt-1 text-xs text-ok">Saved as loras/{{ r.lora }}<template v-if="r.ema_lora"> and loras/{{ r.ema_lora }}</template><template v-if="r.trigger"> · trigger word: {{ r.trigger }}</template></p>
              <p v-if="r.error" class="mt-1 break-words text-xs text-danger-hover">{{ r.error }}</p>
              <img v-if="r.loss_graph" :src="viewUrl(r.loss_graph)" alt="Loss during training" class="mt-2 max-h-48 rounded-lg" />
            </li>
          </ul>
        </section>
      </template>
    </div>

    <!-- One dataset: pictures, captions, train ----------------------------------------------------------------- -->
    <p v-else-if="!data" class="flex items-center gap-2 py-6 text-sm text-fg2"><LoaderCircle class="size-4 animate-spin" /> Loading…</p>
    <div v-else class="space-y-6 pb-10">
      <section class="space-y-2">
        <h2 class="text-xs font-medium uppercase tracking-wide text-muted">1 · Pictures</h2>
        <div class="flex flex-wrap items-center gap-2">
          <input v-model="trigger" placeholder="Trigger word, e.g. ohwx woman" class="h-9 min-w-40 flex-1 rounded-md border border-subtle bg-card px-3 text-sm" aria-label="Trigger word" />
          <label class="flex items-center gap-1.5 text-xs text-fg2">Size
            <select v-model.number="resolution" class="h-9 rounded-md border border-subtle bg-card px-2 text-sm text-fg">
              <option :value="768">768</option><option :value="1024">1024</option><option :value="1280">1280</option>
            </select>
          </label>
          <label class="inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-md bg-primary px-3 text-sm font-medium text-white hover:bg-primary-hover">
            <LoaderCircle v-if="uploading" class="size-4 animate-spin" /><ImagePlus v-else class="size-4" /> {{ uploading || 'Add pictures' }}
            <input type="file" class="sr-only" accept="image/*" multiple :disabled="!!uploading" @change="addPictures($event.target.files); $event.target.value = ''" />
          </label>
        </div>
        <p class="text-xs text-muted">15-40 sharp, varied pictures work well. New pictures start with the trigger word as their caption; a good caption also says what changes from picture to picture (pose, clothes, place).</p>
        <div v-if="data.items.length" class="flex flex-wrap gap-2 text-xs">
          <Btn size="sm" @click="captionAll('prefix')">Put the trigger word in front of every caption</Btn>
          <Btn size="sm" variant="ghost" @click="captionAll('empty')">Only fill empty captions</Btn>
        </div>
        <div v-if="data.items.length" class="space-y-2 rounded-xl border border-subtle bg-panel p-3 text-sm">
          <h3 class="flex items-center gap-1.5 text-xs font-medium uppercase tracking-wide text-muted"><Tags class="size-3.5" /> Auto-tag</h3>
          <p class="text-xs text-muted">Danbooru tags for every picture from the WD tagger (EVA02-Large v3), after the trigger word. It runs on the CPU, so the GPU can keep generating; the first time it installs itself and downloads about 1.2 GB.</p>
          <div class="flex flex-wrap items-center gap-2">
            <select v-model="tagging.mode" class="h-8 rounded-md border border-subtle bg-card px-2 text-xs" aria-label="What to do with the captions">
              <option value="replace">Trigger word + tags (replaces the captions)</option>
              <option value="add">Add the new tags to each caption</option>
              <option value="empty">Only captions that are empty</option>
            </select>
            <label class="flex items-center gap-1.5 text-xs text-fg2" title="Lower writes more tags, and more wrong ones">Confidence
              <input v-model.number="tagging.threshold" type="number" min="0.05" max="0.95" step="0.05" class="h-8 w-20 rounded-md border border-subtle bg-card px-2 text-right text-sm text-fg" /></label>
            <label class="flex items-center gap-1.5 text-xs text-fg2" title="Names of existing characters the tagger recognises"><input v-model="tagging.characters" type="checkbox" /> Character names</label>
          </div>
          <input v-model="tagging.leave_out" placeholder="Never write these, e.g. blue hair, red eyes (what the trigger word should learn)" class="h-8 w-full rounded-md border border-subtle bg-card px-2 text-xs" aria-label="Tags to leave out" />
          <div class="flex gap-2">
            <Btn variant="primary" size="sm" :disabled="tagRunning" @click="autoTag"><Tags class="size-4" /> Tag {{ data.items.length }} picture(s)</Btn>
            <Btn v-if="tagRunning" variant="ghost" size="sm" @click="stopTag"><Square class="size-3.5" /> Stop</Btn>
          </div>
          <template v-if="tagRunning">
            <Bar :value="tagJob.total ? (100 * tagJob.done) / tagJob.total : 0" :indeterminate="!tagJob.done" label="Tagging progress" />
            <p class="text-xs text-muted tabular">{{ tagJob.note || 'Starting' }}</p>
          </template>
          <p v-else-if="tagJob?.state === 'failed'" class="break-words text-xs text-danger-hover">{{ tagJob.error }}</p>
          <p v-else-if="tagJob?.failed?.length" class="text-xs text-warn">Not tagged: {{ tagJob.failed.map((f) => f.file).join(', ') }}</p>
        </div>
        <div v-if="commonTags.length" class="space-y-2">
          <h3 class="text-xs font-medium uppercase tracking-wide text-muted">Tags in the captions</h3>
          <p class="text-xs text-muted">How many pictures have each tag. Take out what is always true of the character (hair, eyes, a fixed piece of the outfit) so the trigger word learns it; keep what changes from picture to picture. A tag you take out goes into "Never write these".</p>
          <ul class="flex flex-wrap gap-1.5">
            <li v-for="[t, n] in showAllTags ? commonTags : commonTags.slice(0, 40)" :key="t">
              <button class="inline-flex items-center gap-1 rounded-md border border-subtle bg-card px-2 py-0.5 text-xs hover:border-danger-hover hover:text-danger-hover" :title="`Take ${t} out of every caption`" @click="dropTag(t)">
                {{ t }} <span class="tabular text-muted">{{ n }}</span><X class="size-3" />
              </button>
            </li>
            <li v-if="commonTags.length > 40"><button class="px-2 py-0.5 text-xs text-primary underline" @click="showAllTags = !showAllTags">{{ showAllTags ? 'Fewer' : `All ${commonTags.length}` }}</button></li>
          </ul>
        </div>
        <ul class="grid grid-cols-1 gap-2 sm:grid-cols-2">
          <li v-for="item in data.items" :key="item.file" class="flex gap-2 rounded-lg border border-subtle bg-panel p-2">
            <img :src="viewUrl(item.view)" alt="" loading="lazy" class="size-24 shrink-0 rounded-md object-cover" />
            <div class="flex min-w-0 flex-1 flex-col gap-1">
              <textarea v-model="item.caption" rows="3" placeholder="Caption" class="w-full flex-1 rounded-md border border-subtle bg-card px-2 py-1 text-xs outline-none focus:border-primary" :aria-label="`Caption of ${item.file}`" @change="saveCaption(item)" />
              <button class="self-end text-[11px] text-muted hover:text-danger-hover" @click="removePicture(item)">Remove</button>
            </div>
          </li>
        </ul>
      </section>

      <section class="space-y-2 rounded-xl border border-subtle bg-panel p-3 text-sm">
        <h2 class="text-xs font-medium uppercase tracking-wide text-muted">2 · Train</h2>
        <label class="flex items-center justify-between gap-3"><span class="text-fg2">Model to train on</span>
          <select v-model="run.model" class="h-8 max-w-[65%] rounded-md border border-subtle bg-card px-2 text-xs">
            <option v-for="m in trainable" :key="m.name" :value="m.name">{{ m.name.split('/').pop() }}</option>
          </select>
        </label>
        <label v-if="picked && !picked.family" class="flex items-center justify-between gap-3"><span class="text-warn">What kind of model is this?</span>
          <select v-model="run.family" class="h-8 rounded-md border border-subtle bg-card px-2 text-xs">
            <option value="" disabled>Choose</option>
            <option v-for="(d, id) in home?.defaults || {}" :key="id" :value="id">{{ d.label }}</option>
          </select>
        </label>
        <p v-if="defaults?.hint" class="text-xs" :class="defaults.engine === 'kohya' ? 'text-muted' : 'text-warn'">{{ defaults.hint }}</p>
        <label class="flex items-center justify-between gap-3"><span class="text-fg2">Name of the LoRA</span>
          <input v-model="run.name" class="h-8 w-1/2 rounded-md border border-subtle bg-card px-2 text-sm" /></label>
        <label class="flex items-center justify-between gap-3"><span class="text-fg2">Steps</span>
          <input v-model.number="run.steps" type="number" min="1" :placeholder="String(defaults?.steps || 1000)" class="h-8 w-28 rounded-md border border-subtle bg-card px-2 text-right" /></label>
        <label class="flex items-center justify-between gap-3"><span class="text-fg2">Rank (size of the LoRA)</span>
          <input v-model.number="run.rank" type="number" min="1" max="128" :placeholder="String(defaults?.rank || 16)" class="h-8 w-28 rounded-md border border-subtle bg-card px-2 text-right" /></label>
        <label class="flex items-center justify-between gap-3"><span class="text-fg2">Learning rate</span>
          <input v-model.number="run.learning_rate" type="number" step="0.00001" :placeholder="String(defaults?.learning_rate || 0.0001)" class="h-8 w-28 rounded-md border border-subtle bg-card px-2 text-right" /></label>
        <label class="flex items-center justify-between gap-3"><span class="text-fg2">Pictures per step</span>
          <input v-model.number="run.batch_size" type="number" min="1" max="16" :placeholder="String(defaults?.batch_size || 1)" class="h-8 w-28 rounded-md border border-subtle bg-card px-2 text-right" /></label>
        <p class="text-xs text-muted">Empty means the usual value. Training uses the whole GPU: generating waits in the queue until it is done.</p>
        <Btn variant="primary" size="lg" class="w-full" :loading="starting" :disabled="data.items.length < 2 || !run.model" @click="start">
          <Play class="size-4" /> Train on {{ data.items.length }} picture(s)
        </Btn>
        <p class="text-center text-xs"><a class="text-primary underline" href="#/train">See trainings and progress</a></p>
      </section>
    </div>
    <LoraCardDialog v-model:open="look.open" :lora="look.lora" />
  </div>
</template>
