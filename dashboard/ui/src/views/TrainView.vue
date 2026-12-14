<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { GraduationCap, ChevronLeft, Plus, LoaderCircle, Trash2, ImagePlus, Play, Square, CircleAlert, X, Package, Upload, Tags, Download, Replace } from '@lucide/vue'
import { api } from '../lib/api'
import { route, go } from '../lib/route'
import { useApp } from '../stores/app'
import { viewUrl } from '../lib/jobs'
import Btn from '../components/ui/Btn.vue'
import Bar from '../components/ui/Bar.vue'
import LoraCardDialog from '../components/LoraCardDialog.vue'
import TrainForm from '../components/TrainForm.vue'
import TrainRun from '../components/TrainRun.vue'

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
    trigger.value = sharedFirstTag(data.value.items) || trigger.value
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
// A zip streams to the instance on its own (it can be bigger than one request may be), with its progress.
function importZip(file) {
  return new Promise((resolve) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', api.url(`train/datasets/${name.value}/import`, { resolution: resolution.value, caption: trigger.value.trim() }))
    xhr.setRequestHeader('Content-Type', 'application/zip')
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) uploading.value = e.loaded < e.total ? `${file.name} ${Math.round((100 * e.loaded) / e.total)}%` : 'Unpacking'
    }
    xhr.onload = () => {
      let body = {}
      try { body = JSON.parse(xhr.responseText || '{}') } catch { /* not JSON */ }
      if (xhr.status >= 400) app.toast(`${file.name} was not added`, 'error', body.error || xhr.statusText)
      else {
        data.value = body
        app.toast(`Added ${body.added.length} picture(s) from ${file.name}`, 'success')
        for (const bad of body.failed || []) app.toast(`Skipped ${bad.file}`, 'error', bad.error)
      }
      resolve()
    }
    xhr.onerror = () => { app.toast('Upload failed', 'error', 'The connection dropped'); resolve() }
    xhr.send(file)
  })
}
async function addPictures(files) {
  const all = [...(files || [])]
  if (!all.length) return
  // A few at a time: phones send big photos, and one request per batch keeps each upload small. A picture's
  // caption file travels in the same batch as the picture.
  const stem = (f) => f.name.replace(/\.[^.]+$/, '')
  const caps = new Map(all.filter((f) => /\.(txt|caption)$/i.test(f.name)).map((f) => [stem(f), f]))
  const zips = all.filter((f) => /\.zip$/i.test(f.name))
  const pics = all.filter((f) => !/\.(txt|caption|zip)$/i.test(f.name))
  if (!pics.length && !zips.length && caps.size) return app.toast('Pick the pictures together with their caption files', 'error')
  for (const z of zips) await importZip(z)
  for (let i = 0; i < pics.length; i += 4) {
    const group = pics.slice(i, i + 4)
    uploading.value = `${Math.min(i + 4, pics.length)} / ${pics.length}`
    const fd = new FormData()
    fd.append('resolution', String(resolution.value))
    fd.append('caption', trigger.value.trim())
    for (const file of [...group, ...group.map((f) => caps.get(stem(f))).filter(Boolean)]) fd.append('file', file)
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
  if (!trigger.value && data.value) trigger.value = sharedFirstTag(data.value.items)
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
// Bulk caption edits (trainer.edit_captions): add tags everywhere, or swap or remove one tag.
const bulk = reactive({ add: '', where: 'end', find: '', replace: '' })
async function editCaptions(kind) {
  const body = kind === 'add' ? { add: bulk.add, where: bulk.where } : { find: bulk.find, replace: bulk.replace }
  try {
    const res = await api.post(`train/datasets/${name.value}/captions/edit`, body)
    app.toast(`${res.changed} caption(s) changed`, 'success')
    if (kind === 'add') bulk.add = ''
    else Object.assign(bulk, { find: '', replace: '' })
    await refreshCaptions()
  } catch (e) {
    app.toast(e.message, 'error')
  }
}
// Checks a training would otherwise find out the hard way.
const small = (i) => i.width && Math.min(i.width, i.height) < 512
const checks = computed(() => {
  const items = data.value?.items || []
  const out = []
  const tiny = items.filter(small).length
  const empty = items.filter((i) => !i.caption.trim()).length
  const trig = trigger.value.trim().toLowerCase()
  const noTrig = trig ? items.filter((i) => i.caption && !i.caption.toLowerCase().split(',').map((t) => t.trim()).includes(trig)).length : 0
  if (empty) out.push(`${empty} without a caption`)
  if (noTrig) out.push(`${noTrig} without the trigger word`)
  if (tiny) out.push(`${tiny} smaller than 512 pixels on a side (blurry in training)`)
  return out
})
function downloadZip() {
  window.location.href = api.url(`train/datasets/${name.value}/zip`)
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

// ---- trainings -----------------------------------------------------------------------------------------------
const form = ref(null)
const datasetRuns = computed(() => (home.value?.runs || []).filter((r) => r.dataset === name.value && !r.bundle))
// "Train again": open the run's dataset and put its settings into the form.
let pendingSettings = null
function trainAgain(r) {
  pendingSettings = r.settings
  if (name.value === r.dataset) applyPending()
  else go('train', { d: r.dataset })
}
function applyPending() {
  if (pendingSettings && form.value) {
    form.value.useSettings(pendingSettings)
    pendingSettings = null
    app.toast('Settings of that run are in the form', 'success', 'Change what you want and press Train.')
  }
}
watch(form, applyPending)
async function started() {
  await loadHome()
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
      <Btn v-if="name && data?.items.length" size="sm" variant="ghost" title="Pictures and captions as one zip: keep it, or upload it on the next instance" @click="downloadZip"><Download class="size-4" /> Zip</Btn>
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
            <TrainRun v-for="r in home.runs" :key="r.id" :run="r" @changed="loadHome" @card="openCard" @again="trainAgain" />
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
            <input type="file" class="sr-only" accept="image/*,.zip,.txt,.caption" multiple :disabled="!!uploading" @change="addPictures($event.target.files); $event.target.value = ''" />
          </label>
        </div>
        <p class="text-xs text-muted">15-40 sharp, varied pictures work well. New pictures start with the trigger word as their caption; a good caption also says what changes from picture to picture (pose, clothes, place). A folder that already has captions (picture.png + picture.txt) can come as one zip, or pick the pictures and their .txt files together.</p>
        <p v-if="checks.length" class="flex items-start gap-1.5 text-xs text-warn"><CircleAlert class="mt-0.5 size-3.5 shrink-0" /> {{ checks.join(' · ') }}</p>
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
        <details v-if="data.items.length" class="rounded-xl border border-subtle bg-panel px-3 py-2 text-sm">
          <summary class="flex cursor-pointer items-center gap-1.5 text-xs font-medium uppercase tracking-wide text-muted"><Replace class="size-3.5" /> Edit every caption</summary>
          <div class="mt-2 space-y-2">
            <form class="flex flex-wrap items-center gap-2" @submit.prevent="editCaptions('add')">
              <input v-model="bulk.add" placeholder="Tags to add, e.g. solo, simple background" class="h-8 min-w-40 flex-1 rounded-md border border-subtle bg-card px-2 text-xs" aria-label="Tags to add" />
              <select v-model="bulk.where" class="h-8 rounded-md border border-subtle bg-card px-2 text-xs" aria-label="Where">
                <option value="end">at the end</option><option value="front">after the trigger word</option>
              </select>
              <Btn size="sm" type="submit" :disabled="!bulk.add.trim()">Add</Btn>
            </form>
            <form class="flex flex-wrap items-center gap-2" @submit.prevent="editCaptions('replace')">
              <input v-model="bulk.find" placeholder="Tag" class="h-8 min-w-28 flex-1 rounded-md border border-subtle bg-card px-2 text-xs" aria-label="Tag to change" />
              <span class="text-xs text-muted">becomes</span>
              <input v-model="bulk.replace" placeholder="another tag (empty: take it out)" class="h-8 min-w-28 flex-1 rounded-md border border-subtle bg-card px-2 text-xs" aria-label="New tag" />
              <Btn size="sm" type="submit" :disabled="!bulk.find.trim()">Change</Btn>
            </form>
          </div>
        </details>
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
              <div class="flex items-center justify-between gap-2 text-[11px]">
                <span class="tabular" :class="small(item) ? 'text-warn' : 'text-muted'" :title="small(item) ? 'Small: it will look blurry to the trainer' : ''">{{ item.width ? `${item.width}×${item.height}` : '' }}</span>
                <button class="text-muted hover:text-danger-hover" @click="removePicture(item)">Remove</button>
              </div>
            </div>
          </li>
        </ul>
      </section>

      <TrainForm ref="form" :dataset="data" :trigger="trigger" :home="home" :serene="serene" @started="started" />
      <section v-if="datasetRuns.length" class="space-y-2">
        <h2 class="text-xs font-medium uppercase tracking-wide text-muted">Trainings of this dataset</h2>
        <ul class="space-y-2">
          <TrainRun v-for="r in datasetRuns" :key="r.id" :run="r" @changed="loadHome" @card="openCard" @again="trainAgain" />
        </ul>
      </section>
    </div>
    <LoraCardDialog v-model:open="look.open" :lora="look.lora" />
  </div>
</template>
