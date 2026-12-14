<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import { LoaderCircle, Check, Square, X, IdCard, Feather, ChevronDown, Camera, Save, Pause, PlayCircle, Hand, RotateCcw, Trash2, Plus } from '@lucide/vue'
import { api } from '../lib/api'
import { go } from '../lib/route'
import { useApp } from '../stores/app'
import { viewUrl } from '../lib/jobs'
import Btn from './ui/Btn.vue'
import Tag from './ui/Tag.vue'
import Bar from './ui/Bar.vue'

// One training in the list. An sd-scripts run opens into its live details (GET train/runs/<id>, kohya.details):
// run-control buttons, the loss curve and the pictures it finds hardest, the sample pictures by step, and the
// step checkpoints, each of which can be copied into models/loras to try in Serene while it trains.
const props = defineProps({ run: { type: Object, required: true } })
const emit = defineEmits(['changed', 'card', 'again'])
const app = useApp()
const OPEN = ['queued', 'running', 'unknown']
const r = computed(() => props.run)
const open = computed(() => OPEN.includes(r.value.state))
const kohya = computed(() => r.value.engine === 'kohya')
const tone = (s) => (s === 'done' ? 'ok' : s === 'failed' ? 'danger' : s === 'cancelled' || s === 'stopped' ? 'neutral' : 'primary')

// ComfyUI-node runs show the queue's progress bar.
const comfyActive = computed(() => app.comfy?.running === r.value.id || r.value.state === 'running')
const comfyProgress = computed(() => {
  const p = app.comfy?.progress
  return p?.max ? (100 * p.value) / p.max : 0
})

// ---- details ---------------------------------------------------------------------------------------------------
const expanded = ref(false)
const d = ref(null)
let timer = null
async function loadDetails() {
  clearTimeout(timer)
  try { d.value = await api.get(`train/runs/${r.value.id}`) } catch { /* gone or restarting: keep what we had */ }
  if (expanded.value && OPEN.includes(d.value?.state)) timer = setTimeout(loadDetails, 4000)
}
watch(expanded, (v) => { if (v) loadDetails(); else clearTimeout(timer) })
watch(() => r.value.state, () => { if (expanded.value) loadDetails() })
onUnmounted(() => clearTimeout(timer))
const status = computed(() => d.value?.status || null)
const paused = computed(() => status.value?.state === 'paused')
const fileUrl = (path) => api.url(`train/runs/${r.value.id}/files/${path}`)

// Samples newest step first, each step's pictures in prompt order.
const sampleSteps = computed(() => {
  const by = new Map()
  for (const s of d.value?.samples || []) {
    const key = `${s.epoch ? 'epoch ' : 'step '}${s.step}`
    if (!by.has(key)) by.set(key, [])
    by.get(key).push(s)
  }
  return [...by].reverse()
})
const bigSample = ref(null)

// The loss curve as an SVG path.
const W = 320
const H = 90
const chart = computed(() => {
  const pts = d.value?.loss?.curve || []
  if (pts.length < 2) return null
  const xs = pts.map((p) => p[0])
  const ys = pts.map((p) => p[1])
  const [x0, x1] = [Math.min(...xs), Math.max(...xs)]
  const sorted = [...ys].sort((a, b) => a - b)
  const [y0, y1] = [sorted[0], sorted[Math.floor(sorted.length * 0.98)] || sorted.at(-1)] // the rare spike doesn't flatten the rest
  const sx = (x) => ((x - x0) / Math.max(1, x1 - x0)) * W
  const sy = (y) => H - ((Math.min(y, y1) - y0) / Math.max(1e-9, y1 - y0)) * H
  return { path: pts.map((p, i) => `${i ? 'L' : 'M'}${sx(p[0]).toFixed(1)},${sy(p[1]).toFixed(1)}`).join(' '), y0, y1, x1 }
})

// ---- run control -------------------------------------------------------------------------------------------------
const samplePrompt = ref('')
const busy = ref('')
async function command(name, body = {}) {
  busy.value = name
  try {
    await api.post(`train/runs/${r.value.id}/command`, { command: name, ...body })
    const said = { sample: 'Sample pictures come after the next step', save: 'A checkpoint is saved after the next step', pause: 'Pausing: the GPU memory frees up',
      resume: 'Resuming', stop: 'Stopping: the current weights are saved as the LoRA' }
    app.toast(said[name] || 'Sent', 'success')
    setTimeout(loadDetails, 1500)
  } catch (e) {
    app.toast(e.message, 'error')
  } finally {
    busy.value = ''
  }
}
function sampleNow() {
  const prompts = samplePrompt.value.split('\n').map((s) => s.trim()).filter(Boolean)
  command('sample', prompts.length ? { prompts } : {})
}
async function stopAndKeep() {
  if (!confirm('Stop now and keep what it has learned so far as the LoRA?')) return
  command('stop', { save: true })
}
async function cancel() {
  if (!confirm(kohya.value ? 'Stop now without saving? What it has learned since the last checkpoint is lost. ("Stop and keep" saves it.)' : 'Stop this training? What it has learned so far is lost.')) return
  await api.post(`train/runs/${r.value.id}/cancel`).catch((e) => app.toast(e.message, 'error'))
  emit('changed')
}
async function forget(deleteFiles = false) {
  if (deleteFiles && !confirm('Delete this run\'s folder (checkpoints, samples, log)? LoRAs already in models/loras stay.')) return
  await api.post(`train/runs/${r.value.id}/forget`, deleteFiles ? { delete_files: true } : {}).catch((e) => app.toast(e.message, 'error'))
  emit('changed')
}
const published = ref({})
async function publish(file) {
  busy.value = file
  try {
    const res = await api.post(`train/runs/${r.value.id}/publish`, { file })
    published.value = { ...published.value, [file]: res.lora }
    app.toast(`Added as loras/${res.lora}`, 'success', 'Try it in Serene; the run keeps going.')
  } catch (e) {
    app.toast(e.message, 'error')
  } finally {
    busy.value = ''
  }
}
const stepOf = (file) => Number((file.match(/-step0*(\d+)\.safetensors$/) || [])[1] || 0)

// ---- use a LoRA in Serene ----------------------------------------------------------------------------------------
function useInSerene(lora) {
  try {
    const key = 'comfortable-serene'
    const f = JSON.parse(localStorage.getItem(key) || '{}')
    const loras = (f.loras || []).filter((l) => l.name !== lora)
    loras.push({ name: lora, strength: 1, title: r.value.name })
    const trig = r.value.trigger
    const prompt = trig && !(f.prompt || '').includes(trig) ? `${trig}${f.prompt ? `, ${f.prompt}` : ''}` : f.prompt || ''
    localStorage.setItem(key, JSON.stringify({ ...f, loras, prompt, model: r.value.model || f.model, family: '' }))
  } catch { /* private mode: add it by hand in Serene */ }
  go('serene')
}

const settingsLine = computed(() => {
  const x = r.value
  const parts = [`${x.pictures} pictures`, `${x.steps} steps`]
  if (x.views) parts.push(`${x.views} views`)
  parts.push(`${x.network && x.network !== 'lora' ? x.network : 'rank'} ${x.rank}${x.alpha ? `/${x.alpha}` : ''}`)
  if (x.optimizer) parts.push(`${x.optimizer} ${x.learning_rate}`)
  if (x.batch_size) parts.push(`${x.batch_size} per step`)
  if (x.text_encoder_lr) parts.push('text encoders')
  if (x.network_weights) parts.push(`from ${x.network_weights}`)
  parts.push(String(x.model || '').split('/').pop())
  return parts.join(' · ')
})
const fmtEta = (s) => (s >= 3600 ? `${Math.floor(s / 3600)} h ${Math.round((s % 3600) / 60)} min` : s >= 60 ? `${Math.round(s / 60)} min` : `${s} s`)
</script>

<template>
  <li class="rounded-xl border border-subtle bg-panel p-3">
    <div class="flex flex-wrap items-center gap-2 text-sm">
      <Tag :tone="tone(r.state)"><LoaderCircle v-if="open" class="size-3 animate-spin" /><Check v-else-if="r.state === 'done'" class="size-3" />{{ r.state }}</Tag>
      <button v-if="kohya" class="flex min-w-0 flex-1 items-center gap-1 truncate text-left font-medium hover:text-primary" :aria-expanded="expanded" @click="expanded = !expanded">
        <span class="truncate">{{ r.name }}</span><ChevronDown class="size-4 shrink-0 transition-transform" :class="expanded && 'rotate-180'" />
      </button>
      <span v-else class="min-w-0 flex-1 truncate font-medium">{{ r.name }}</span>
      <Btn v-if="open" size="sm" variant="ghost" @click="cancel"><Square class="size-3.5" /> Stop</Btn>
      <Btn v-if="r.lora" size="sm" variant="ghost" @click="emit('card', r)"><IdCard class="size-3.5" /> Card</Btn>
      <Btn v-if="r.lora" size="sm" variant="primary" @click="useInSerene(r.lora)"><Feather class="size-3.5" /> Use it</Btn>
      <Btn v-if="!open" size="icon-sm" variant="ghost" aria-label="Remove from this list" @click="forget(false)"><X class="size-4" /></Btn>
    </div>
    <p class="mt-1 truncate text-xs text-fg2" :title="settingsLine">{{ settingsLine }}</p>
    <template v-if="open && kohya">
      <Bar :value="r.progress ? (100 * r.progress.value) / r.progress.max : 0" :indeterminate="!r.progress" class="mt-2" label="Training progress" />
      <p class="mt-1 text-xs text-muted tabular">
        <template v-if="r.progress">step {{ r.progress.value }} of {{ r.progress.max }}<template v-if="r.progress.loss"> · loss {{ r.progress.loss }}</template><template v-if="r.progress.eta"> · about {{ fmtEta(r.progress.eta) }} left</template><template v-if="r.note"> · {{ r.note }}</template></template>
        <template v-else>{{ r.note }}</template>
      </p>
    </template>
    <template v-else-if="open && comfyActive">
      <Bar :value="comfyProgress" :indeterminate="!comfyProgress" class="mt-2" label="Training progress" />
      <p v-if="app.comfy?.progress?.value" class="mt-1 text-xs text-muted tabular">step {{ app.comfy.progress.value }} of {{ app.comfy.progress.max }}</p>
    </template>
    <p v-if="r.lora" class="mt-1 text-xs text-ok">Saved as loras/{{ r.lora }}<template v-if="r.ema_lora"> and loras/{{ r.ema_lora }}</template><template v-if="r.trigger"> · trigger word: {{ r.trigger }}</template></p>
    <p v-if="r.state === 'done' && r.ema_lora" class="text-xs text-muted">The <code>-ema</code> file averages the checkpoints: often steadier, try both. <button class="text-primary underline" @click="useInSerene(r.ema_lora)">Use the EMA one</button></p>
    <p v-if="r.error" class="mt-1 break-words text-xs text-danger-hover">{{ r.error }}</p>
    <p v-if="r.note && !open" class="mt-1 text-xs text-warn">{{ r.note }}</p>
    <img v-if="r.loss_graph" :src="viewUrl(r.loss_graph)" alt="Loss during training" class="mt-2 max-h-48 rounded-lg" />

    <!-- sd-scripts details ---------------------------------------------------------------------------------- -->
    <div v-if="kohya && expanded" class="mt-3 space-y-4 border-t border-subtle pt-3">
      <p v-if="!d" class="flex items-center gap-2 text-xs text-fg2"><LoaderCircle class="size-3.5 animate-spin" /> Loading…</p>
      <template v-else>
        <div v-if="open" class="space-y-2">
          <div class="flex flex-wrap gap-1.5">
            <Btn size="sm" :loading="busy === 'save'" :disabled="!status" title="Save a checkpoint now (it appears below)" @click="command('save')"><Save class="size-3.5" /> Save now</Btn>
            <Btn v-if="!paused" size="sm" :loading="busy === 'pause'" :disabled="!status" title="Free the GPU (to generate a few pictures, say) and carry on later" @click="command('pause')"><Pause class="size-3.5" /> Pause</Btn>
            <Btn v-else size="sm" variant="primary" :loading="busy === 'resume'" @click="command('resume')"><PlayCircle class="size-3.5" /> Resume</Btn>
            <Btn size="sm" :loading="busy === 'stop'" :disabled="!status" title="End the training here and keep the current weights as the LoRA" @click="stopAndKeep"><Hand class="size-3.5" /> Stop and keep</Btn>
          </div>
          <div class="flex gap-1.5">
            <input v-model="samplePrompt" :placeholder="`Sample now: a prompt, or empty for the run's own sample prompts`" class="h-8 min-w-0 flex-1 rounded-md border border-subtle bg-card px-2 text-xs" aria-label="Sample prompt" @keydown.enter="sampleNow" />
            <Btn size="sm" :loading="busy === 'sample'" :disabled="!status || (!samplePrompt.trim() && !r.sample_prompts && !r.bundle)" @click="sampleNow"><Camera class="size-3.5" /> Sample</Btn>
          </div>
          <p v-if="!status" class="text-xs text-muted">The buttons work once sd-scripts has loaded the model and started training.</p>
        </div>

        <div v-if="chart" class="space-y-1">
          <h3 class="text-xs font-medium uppercase tracking-wide text-muted">Loss</h3>
          <svg :viewBox="`0 0 ${W} ${H}`" class="h-24 w-full rounded-md bg-card" preserveAspectRatio="none" role="img" :aria-label="`Loss from ${chart.y1.toFixed(3)} down to ${chart.y0.toFixed(3)} over ${chart.x1} steps`">
            <path :d="chart.path" fill="none" stroke="var(--primary)" stroke-width="1.5" vector-effect="non-scaling-stroke" />
          </svg>
          <p class="text-[11px] text-muted tabular">{{ chart.y0.toFixed(4) }} to {{ chart.y1.toFixed(4) }} · steps up to {{ chart.x1 }}. It is noisy by nature; it should drift down, then flatten.</p>
          <details v-if="d.loss?.pictures?.length" class="text-xs">
            <summary class="cursor-pointer text-fg2">Pictures it finds hardest</summary>
            <p class="mt-1 text-muted">Highest average loss (all pictures: {{ d.loss.picture_average }}). One far above the rest is worth a look: a bad crop, a wrong caption, or unlike the others.</p>
            <ul class="mt-1 space-y-0.5 tabular">
              <li v-for="p in d.loss.pictures" :key="p.image" class="flex justify-between gap-3"><span class="truncate">{{ p.image }}</span><span class="text-muted">{{ p.loss }} ({{ p.seen }}×)</span></li>
            </ul>
          </details>
        </div>

        <div v-if="sampleSteps.length" class="space-y-2">
          <h3 class="text-xs font-medium uppercase tracking-wide text-muted">Samples</h3>
          <div v-for="[step, pics] in sampleSteps.slice(0, 12)" :key="step">
            <p class="text-[11px] text-muted">{{ step }}</p>
            <div class="mt-1 flex flex-wrap gap-1.5">
              <button v-for="s in pics" :key="s.path" class="overflow-hidden rounded-md border border-subtle" @click="bigSample = s">
                <img :src="fileUrl(s.path)" :alt="`Sample at ${step}`" loading="lazy" class="size-24 object-cover" />
              </button>
            </div>
          </div>
        </div>
        <div v-if="bigSample" class="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4" role="dialog" aria-label="Sample picture" @click="bigSample = null">
          <img :src="fileUrl(bigSample.path)" alt="" class="max-h-full max-w-full rounded-lg" />
        </div>

        <div v-if="d.checkpoints?.length" class="space-y-1">
          <h3 class="text-xs font-medium uppercase tracking-wide text-muted">Checkpoints</h3>
          <p class="text-xs text-muted">Earlier steps are weaker but bend more easily; later ones hold detail but can copy the pictures. Add one to your LoRAs to try it.</p>
          <ul class="space-y-1">
            <li v-for="c in d.checkpoints" :key="c" class="flex items-center gap-2 text-xs">
              <span class="flex-1 tabular">step {{ stepOf(c) }}</span>
              <template v-if="published[c]">
                <span class="text-ok">loras/{{ published[c] }}</span>
                <Btn size="sm" variant="ghost" @click="useInSerene(published[c])"><Feather class="size-3.5" /> Use</Btn>
              </template>
              <Btn v-else size="sm" :loading="busy === c" @click="publish(c)"><Plus class="size-3.5" /> Add to LoRAs</Btn>
            </li>
          </ul>
        </div>

        <details v-if="d.log?.length" class="text-xs">
          <summary class="cursor-pointer text-fg2">Log</summary>
          <pre class="mt-1 max-h-64 overflow-auto whitespace-pre-wrap rounded-md bg-card p-2 text-[11px] leading-snug">{{ d.log.join('\n') }}</pre>
        </details>

        <div class="flex flex-wrap gap-1.5">
          <Btn v-if="r.settings && r.dataset && !r.bundle" size="sm" @click="emit('again', r)"><RotateCcw class="size-3.5" /> Train again with these settings</Btn>
          <Btn v-if="!open" size="sm" variant="ghost" @click="forget(true)"><Trash2 class="size-3.5" /> Delete its files</Btn>
        </div>
      </template>
    </div>
  </li>
</template>
