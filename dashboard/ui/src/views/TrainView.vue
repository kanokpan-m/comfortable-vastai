<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { GraduationCap, ChevronLeft, Plus, LoaderCircle, Trash2, ImagePlus, Play, Square, CircleAlert, Check, Feather, X } from '@lucide/vue'
import { api } from '../lib/api'
import { route, go } from '../lib/route'
import { useApp } from '../stores/app'
import { viewUrl } from '../lib/jobs'
import Btn from '../components/ui/Btn.vue'
import Tag from '../components/ui/Tag.vue'
import Bar from '../components/ui/Bar.vue'

// Train a LoRA from your own pictures with ComfyUI's training nodes (trainer.py): make a dataset,
// caption it, pick the model, press Train. The finished LoRA lands in models/loras.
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
  if (!name.value) return
  try {
    data.value = await api.get(`train/datasets/${name.value}`)
    if (!run.name) run.name = name.value
  } catch (e) {
    app.toast(e.message, 'error')
    go('train')
  }
}
onMounted(async () => {
  loadHome()
  api.get('serene').then((o) => (serene.value = o)).catch(() => {})
})
watch(name, loadDataset, { immediate: true })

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
        <section v-if="home.runs.length">
          <h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-muted">Trainings</h2>
          <ul class="space-y-2">
            <li v-for="r in home.runs" :key="r.id" class="rounded-xl border border-subtle bg-panel p-3">
              <div class="flex flex-wrap items-center gap-2 text-sm">
                <Tag :tone="tone(r.state)"><LoaderCircle v-if="OPEN.includes(r.state)" class="size-3 animate-spin" /><Check v-else-if="r.state === 'done'" class="size-3" />{{ r.state }}</Tag>
                <span class="min-w-0 flex-1 truncate font-medium">{{ r.name }}</span>
                <Btn v-if="OPEN.includes(r.state)" size="sm" variant="ghost" @click="cancelRun(r)"><Square class="size-3.5" /> Stop</Btn>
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
              <p v-if="r.lora" class="mt-1 text-xs text-ok">Saved as loras/{{ r.lora }}<template v-if="r.trigger"> · trigger word: {{ r.trigger }}</template></p>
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
  </div>
</template>
