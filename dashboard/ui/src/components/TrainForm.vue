<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { Play, RotateCcw, CircleAlert } from '@lucide/vue'
import { api } from '../lib/api'
import { useApp } from '../stores/app'
import Btn from './ui/Btn.vue'

// The "Train" part of a dataset: what to learn (a preset), the model, how long, and every other sd-scripts
// option in groups under "More options" (kohya.train_options and kohya.dataset_options on the backend). The
// flow models (Z-Image, Krea 2) train with ComfyUI's nodes and only take steps, rank, learning rate and batch.
// The form is remembered per dataset; "Train again" on a finished run puts that run's settings here.
const props = defineProps({
  dataset: { type: Object, required: true }, // {name, items}
  trigger: { type: String, default: '' },
  home: { type: Object, default: null }, // GET train: defaults, options (presets ...)
  serene: { type: Object, default: null }, // GET serene: models, families, loras
})
const emit = defineEmits(['started'])
const app = useApp()

const BLANK = {
  preset: 'character', model: '', family: '', name: '', length: 'views', views: null, steps: null, batch_size: null,
  network: 'lora', rank: null, alpha: null, conv_dim: null, conv_alpha: null, factor: null,
  optimizer: 'AdamW8bit', learning_rate: null, text_encoder: false, text_encoder_lr: null,
  lr_scheduler: 'cosine', lr_warmup: null, lr_restarts: null, loss: 'min_snr', min_snr_gamma: null,
  noise_offset: null, network_dropout: null, scale_weight_norms: null,
  shuffle_caption: false, keep_tokens: null, caption_tag_dropout_rate: null, caption_dropout_rate: null, flip_aug: false,
  num_repeats: null, max_token_length: 225, resolution: null,
  checkpoints: 10, ema: false, sample_prompts: '', sample_every: null, sample_first: false,
  network_weights: '', seed: null, prediction: '',
}
const f = reactive({ ...BLANK })
const storeKey = computed(() => `comfortable-train:${props.dataset.name}`)
const options = computed(() => props.home?.options || {})
const presets = computed(() => options.value.presets || {})

// A preset (or a run's remembered settings) as form values.
function fromSettings(s) {
  const out = { ...s }
  const args = s.network_args || {}
  out.conv_dim = args.conv_dim ?? null
  out.conv_alpha = args.conv_alpha ?? null
  out.factor = args.factor ?? null
  delete out.network_args
  if (s.steps && !s.views) out.length = 'steps'
  if (s.save_every && s.checkpoints === undefined) out.checkpoints = null
  if (s.ema && typeof s.ema === 'object') out.ema = true
  return Object.fromEntries(Object.entries(out).filter(([k]) => k in BLANK))
}
function applyPreset(key) {
  const p = presets.value[key]
  if (!p) return
  const keep = { model: f.model, family: f.family, name: f.name, sample_prompts: f.sample_prompts }
  Object.assign(f, { ...BLANK, ...fromSettings(p.settings), ...keep, preset: key })
}

// ---- remembered per dataset --------------------------------------------------------------------------------
let loaded = false
let needsPreset = false // nothing saved for this dataset: the preset goes in once the server has sent the presets
function load() {
  loaded = false
  Object.assign(f, { ...BLANK, name: props.dataset.name })
  let saved = null
  try { saved = JSON.parse(localStorage.getItem(storeKey.value) || 'null') } catch { /* private mode */ }
  if (saved) Object.assign(f, saved)
  needsPreset = !saved
  if (needsPreset && presets.value.character) {
    applyPreset('character')
    needsPreset = false
  }
  if (!f.name) f.name = props.dataset.name
  loaded = true
}
watch(storeKey, load, { immediate: true })
watch(presets, (p) => {
  if (needsPreset && p.character) {
    applyPreset(f.preset || 'character')
    needsPreset = false
  }
})
watch(f, () => {
  if (!loaded) return
  try { localStorage.setItem(storeKey.value, JSON.stringify(f)) } catch { /* private mode */ }
}, { deep: true })
// Prodigy's rate is a multiplier around 1.0, every other optimizer's about 0.0001: a rate typed for one is
// wrong for the other, so switching between them clears it (empty = the optimizer's usual).
watch(() => f.optimizer, (o) => {
  const lr = Number(f.learning_rate)
  if (lr && ((o === 'Prodigy' && lr < 0.1) || (o !== 'Prodigy' && lr > 0.01))) f.learning_rate = null
})
function reset() {
  localStorage.removeItem(storeKey.value)
  load()
  applyPreset(f.preset || 'character')
}

// ---- the model and its engine ------------------------------------------------------------------------------
const families = computed(() => Object.fromEntries((props.serene?.families || []).map((x) => [x.id, x])))
const trainable = computed(() => (props.serene?.models || []).filter((m) => !m.family || families.value[m.family]?.train))
const picked = computed(() => trainable.value.find((m) => m.name === f.model) || null)
const familyId = computed(() => f.family || picked.value?.family || '')
const defaults = computed(() => props.home?.defaults?.[familyId.value] || null)
const kohya = computed(() => defaults.value?.engine === 'kohya')
watch(trainable, (list) => {
  if ((!f.model || !list.some((m) => m.name === f.model)) && list.length) {
    f.model = (list.find((m) => m.family && !/turbo/i.test(m.name)) || list.find((m) => m.family) || list[0]).name
  }
}, { immediate: true })
const loras = computed(() => props.serene?.loras || [])

// ---- what it adds up to ------------------------------------------------------------------------------------
const pictures = computed(() => props.dataset.items.length)
const repeats = computed(() => Math.max(1, Number(f.num_repeats) || 1))
const batch = computed(() => Math.max(1, Number(f.batch_size) || defaults.value?.batch_size || 2))
const steps = computed(() => {
  if (!kohya.value || f.length === 'steps') return Number(f.steps) || defaults.value?.steps || 1000
  const views = Number(f.views) || 40
  return Math.max(1, Math.ceil((views * pictures.value * repeats.value) / batch.value))
})
const epochs = computed(() => Math.round((steps.value * batch.value) / Math.max(1, pictures.value * repeats.value)))
const rankMax = computed(() => options.value.networks?.[f.network]?.max_rank || 128)
const lrDefault = computed(() => options.value.optimizer_lr?.[f.optimizer] ?? defaults.value?.learning_rate ?? 0.0001)
const conv = computed(() => ['lora', 'lokr', 'loha', 'lycoris'].includes(f.network))
const saveEvery = computed(() => (Number(f.checkpoints) ? Math.ceil(steps.value / Number(f.checkpoints)) : 0))
const summary = computed(() => {
  if (!kohya.value) return `${steps.value} steps · rank ${f.rank || defaults.value?.rank || 16}`
  const parts = [`${steps.value} steps (${epochs.value} rounds through ${pictures.value} pictures)`,
    `${f.network === 'lora' ? 'LoRA' : f.network} rank ${f.rank || 16}`, `${f.optimizer} ${f.learning_rate || lrDefault.value}`]
  if (f.text_encoder) parts.push('text encoders too')
  if (saveEvery.value) parts.push(`a checkpoint every ${saveEvery.value} steps${f.ema ? ' + EMA' : ''}`)
  if (f.sample_prompts.trim()) parts.push(`samples${f.sample_every ? ` every ${f.sample_every} steps` : ' on request'}`)
  return parts.join(' · ')
})

// Shuffling with "keep the first tag" only protects the trigger word when the captions start with it.
const warnings = computed(() => {
  const out = []
  const items = props.dataset.items
  const trig = props.trigger.trim().toLowerCase()
  const empty = items.filter((i) => !i.caption.trim()).length
  if (empty) out.push(`${empty} picture(s) have no caption: sd-scripts stops on an empty caption file.`)
  if (kohya.value && f.shuffle_caption && Number(f.keep_tokens) > 0 && trig) {
    const off = items.filter((i) => i.caption && i.caption.split(',')[0].trim().toLowerCase() !== trig).length
    if (off) out.push(`${off} caption(s) don't start with "${props.trigger.trim()}": shuffling moves their first tag around instead of keeping the trigger word in front.`)
  }
  if (kohya.value && f.shuffle_caption && !Number(f.keep_tokens)) out.push('Shuffling with no tag kept in place moves the trigger word around too: set "Keep the first tags" to 1.')
  if (pictures.value < 8) out.push('Fewer than 8 pictures: expect a LoRA that copies them. 15-40 varied pictures work much better.')
  if (kohya.value && f.optimizer === 'Prodigy' && Number(f.learning_rate) && Number(f.learning_rate) < 0.1) out.push('Prodigy takes learning rate 1.0.')
  if (kohya.value && f.network_weights && f.network !== 'lora') out.push('Starting from a LoRA works when the network type and rank match the one it was trained with.')
  return out
})

// ---- the request -------------------------------------------------------------------------------------------
const num = (v) => (v === null || v === '' || Number.isNaN(Number(v)) ? undefined : Number(v))
function request() {
  const base = {
    dataset: props.dataset.name, model: f.model, folder: picked.value?.folder, family: familyId.value,
    name: f.name || props.dataset.name, trigger: props.trigger.trim(), batch_size: num(f.batch_size),
    rank: num(f.rank), learning_rate: num(f.learning_rate),
  }
  if (!kohya.value) return { ...base, steps: num(f.steps) }
  const args = {}
  if (conv.value && num(f.conv_dim)) Object.assign(args, { conv_dim: num(f.conv_dim), conv_alpha: num(f.conv_alpha) ?? Math.max(1, Math.floor(num(f.conv_dim) / 2)) })
  if (['lokr', 'lycoris'].includes(f.network) && num(f.factor)) args.factor = num(f.factor)
  const req = {
    ...base, engine: 'kohya', network: f.network, alpha: num(f.alpha), network_args: Object.keys(args).length ? args : undefined,
    optimizer: f.optimizer, lr_scheduler: f.lr_scheduler, lr_warmup: num(f.lr_warmup),
    lr_restarts: f.lr_scheduler === 'cosine_with_restarts' ? num(f.lr_restarts) : undefined,
    loss: f.loss, min_snr_gamma: f.loss === 'min_snr' ? num(f.min_snr_gamma) : undefined,
    text_encoder: f.text_encoder || undefined, text_encoder_lr: f.text_encoder ? num(f.text_encoder_lr) : undefined,
    noise_offset: num(f.noise_offset), network_dropout: num(f.network_dropout), scale_weight_norms: num(f.scale_weight_norms),
    shuffle_caption: f.shuffle_caption || undefined, keep_tokens: f.shuffle_caption ? num(f.keep_tokens) : undefined,
    caption_tag_dropout_rate: num(f.caption_tag_dropout_rate), caption_dropout_rate: num(f.caption_dropout_rate),
    flip_aug: f.flip_aug || undefined, num_repeats: num(f.num_repeats), max_token_length: num(f.max_token_length),
    resolution: num(f.resolution), checkpoints: num(f.checkpoints) ?? 0, ema: f.ema && !!saveEvery.value,
    sample_prompts: f.sample_prompts.trim() || undefined, sample_every: f.sample_prompts.trim() ? num(f.sample_every) : undefined,
    sample_first: (f.sample_prompts.trim() && f.sample_first) || undefined,
    network_weights: f.network_weights || undefined, seed: num(f.seed), prediction: f.prediction || undefined,
  }
  if (f.length === 'steps') req.steps = num(f.steps)
  else req.views = num(f.views) ?? 40
  return Object.fromEntries(Object.entries(req).filter(([, v]) => v !== undefined))
}
const starting = ref(false)
async function start() {
  starting.value = true
  try {
    const run = await api.post('train/run', request())
    app.toast(kohya.value ? 'Training started' : 'Training queued', 'success', 'You can leave this screen: it keeps going on the instance.')
    emit('started', run)
  } catch (e) {
    app.toast('Not started', 'error', e.message)
  } finally {
    starting.value = false
  }
}
// "Train again": a run's remembered settings, put into the form.
function useSettings(s) {
  Object.assign(f, { ...BLANK, ...fromSettings(s), preset: '' })
  if (!f.name) f.name = props.dataset.name
}
defineExpose({ useSettings })

const label = 'flex items-center justify-between gap-3'
const input = 'h-8 w-28 rounded-md border border-subtle bg-card px-2 text-right text-sm'
const select = 'h-8 max-w-[60%] rounded-md border border-subtle bg-card px-2 text-xs'
</script>

<template>
  <section class="space-y-3 rounded-xl border border-subtle bg-panel p-3 text-sm">
    <div class="flex items-center gap-2">
      <h2 class="flex-1 text-xs font-medium uppercase tracking-wide text-muted">2 · Train</h2>
      <Btn size="sm" variant="ghost" title="Back to the preset's settings" @click="reset"><RotateCcw class="size-3.5" /> Reset</Btn>
    </div>

    <label :class="label"><span class="text-fg2">Model to train on</span>
      <select v-model="f.model" :class="select">
        <option v-for="m in trainable" :key="m.name" :value="m.name">{{ m.name.split('/').pop() }}</option>
      </select>
    </label>
    <label v-if="picked && !picked.family" :class="label"><span class="text-warn">What kind of model is this?</span>
      <select v-model="f.family" class="h-8 rounded-md border border-subtle bg-card px-2 text-xs">
        <option value="" disabled>Choose</option>
        <option v-for="(d, id) in home?.defaults || {}" :key="id" :value="id">{{ d.label }}</option>
      </select>
    </label>
    <p v-if="defaults?.hint" class="text-xs" :class="kohya ? 'text-muted' : 'text-warn'">{{ defaults.hint }}</p>

    <!-- What it learns: the presets ------------------------------------------------------------------------ -->
    <div v-if="kohya" class="space-y-1.5">
      <span class="text-xs text-fg2">What should it learn?</span>
      <div class="flex flex-wrap gap-1.5" role="radiogroup" aria-label="Preset">
        <button v-for="(p, key) in presets" :key="key" role="radio" :aria-checked="f.preset === key"
                class="rounded-md border px-2.5 py-1 text-xs" :class="f.preset === key ? 'border-primary bg-primary-soft text-primary-hover' : 'border-subtle bg-card hover:border-border'"
                @click="applyPreset(key)">{{ p.label }}</button>
      </div>
      <p v-if="presets[f.preset]" class="text-xs text-muted">{{ presets[f.preset].hint }}</p>
      <p v-else class="text-xs text-muted">Your own settings (changed from a preset, or from an earlier run).</p>
    </div>

    <label :class="label"><span class="text-fg2">Name of the LoRA</span>
      <input v-model="f.name" class="h-8 w-1/2 rounded-md border border-subtle bg-card px-2 text-sm" /></label>

    <template v-if="kohya">
      <div :class="label">
        <span class="text-fg2">
          <select v-model="f.length" class="h-7 rounded-md border border-subtle bg-card px-1.5 text-xs" aria-label="How to give the length">
            <option value="views">Times each picture is seen</option>
            <option value="steps">Steps</option>
          </select>
        </span>
        <input v-if="f.length === 'views'" v-model.number="f.views" type="number" min="1" max="1000" placeholder="40" :class="input" aria-label="Times each picture is seen" />
        <input v-else v-model.number="f.steps" type="number" min="1" placeholder="1000" :class="input" aria-label="Steps" />
      </div>
      <label :class="label"><span class="text-fg2">Pictures per step <span class="text-muted">(more needs more VRAM)</span></span>
        <input v-model.number="f.batch_size" type="number" min="1" max="16" placeholder="2" :class="input" /></label>
    </template>
    <template v-else>
      <label :class="label"><span class="text-fg2">Steps</span>
        <input v-model.number="f.steps" type="number" min="1" :placeholder="String(defaults?.steps || 1000)" :class="input" /></label>
      <label :class="label"><span class="text-fg2">Rank (size of the LoRA)</span>
        <input v-model.number="f.rank" type="number" min="1" max="128" :placeholder="String(defaults?.rank || 16)" :class="input" /></label>
      <label :class="label"><span class="text-fg2">Learning rate</span>
        <input v-model.number="f.learning_rate" type="number" step="0.00001" :placeholder="String(defaults?.learning_rate || 0.0001)" :class="input" /></label>
      <label :class="label"><span class="text-fg2">Pictures per step</span>
        <input v-model.number="f.batch_size" type="number" min="1" max="16" placeholder="1" :class="input" /></label>
    </template>

    <!-- Everything else, sd-scripts only -------------------------------------------------------------------- -->
    <div v-if="kohya" class="space-y-2">
      <details class="rounded-lg border border-subtle bg-card/40 px-3 py-2">
        <summary class="cursor-pointer text-xs font-medium text-fg2">Network: type and size</summary>
        <div class="mt-2 space-y-2">
          <label :class="label"><span class="text-fg2">Type</span>
            <select v-model="f.network" :class="select">
              <option value="lora">LoRA (the usual)</option>
              <option value="lokr">LoKr (small files; styles)</option>
              <option value="loha">LoHa</option>
              <option value="lycoris">LyCORIS (LoKr, LoCon or LoHa)</option>
            </select>
          </label>
          <label :class="label"><span class="text-fg2">Rank <span class="text-muted">(detail it can hold; file size)</span></span>
            <input v-model.number="f.rank" type="number" min="1" :max="rankMax" placeholder="16" :class="input" /></label>
          <label :class="label"><span class="text-fg2">Alpha <span class="text-muted">(empty: half the rank)</span></span>
            <input v-model.number="f.alpha" type="number" min="0.0001" step="any" :placeholder="String(Math.max(1, Math.floor((f.rank || 16) / 2)))" :class="input" /></label>
          <label v-if="conv" :class="label"><span class="text-fg2">Conv rank <span class="text-muted">(LoCon: textures and small shapes; empty = off)</span></span>
            <input v-model.number="f.conv_dim" type="number" min="0" max="128" placeholder="off" :class="input" /></label>
          <label v-if="conv && f.conv_dim" :class="label"><span class="text-fg2">Conv alpha</span>
            <input v-model.number="f.conv_alpha" type="number" min="0.0001" step="any" :placeholder="String(Math.max(1, Math.floor(f.conv_dim / 2)))" :class="input" /></label>
          <label v-if="['lokr', 'lycoris'].includes(f.network)" :class="label"><span class="text-fg2">LoKr factor <span class="text-muted">(-1: automatic)</span></span>
            <input v-model.number="f.factor" type="number" min="-1" max="64" placeholder="-1" :class="input" /></label>
          <label :class="label"><span class="text-fg2">Start from a LoRA <span class="text-muted">(keep training it)</span></span>
            <select v-model="f.network_weights" :class="select">
              <option value="">No: start fresh</option>
              <option v-for="l in loras" :key="l" :value="l">{{ l.split('/').pop() }}</option>
            </select>
          </label>
        </div>
      </details>

      <details class="rounded-lg border border-subtle bg-card/40 px-3 py-2">
        <summary class="cursor-pointer text-xs font-medium text-fg2">Learning: optimizer, rate, schedule</summary>
        <div class="mt-2 space-y-2">
          <label :class="label"><span class="text-fg2">Optimizer</span>
            <select v-model="f.optimizer" :class="select">
              <option value="AdamW8bit">AdamW 8-bit (less VRAM)</option>
              <option value="AdamW">AdamW</option>
              <option value="Prodigy">Prodigy (finds the rate itself)</option>
              <option value="Adafactor">Adafactor (least VRAM)</option>
              <option value="Lion">Lion</option>
            </select>
          </label>
          <label :class="label"><span class="text-fg2">Learning rate</span>
            <input v-model.number="f.learning_rate" type="number" step="any" :placeholder="String(lrDefault)" :class="input" /></label>
          <label class="flex items-center gap-2 text-fg2"><input v-model="f.text_encoder" type="checkbox" /> Train the text encoders too <span class="text-xs text-muted">(stronger trigger word; easier to overdo)</span></label>
          <label v-if="f.text_encoder && f.optimizer !== 'Prodigy'" :class="label"><span class="text-fg2">Text encoder rate</span>
            <input v-model.number="f.text_encoder_lr" type="number" step="any" placeholder="0.00002" :class="input" /></label>
          <label :class="label"><span class="text-fg2">Schedule</span>
            <select v-model="f.lr_scheduler" :class="select">
              <option value="cosine">Cosine (slows down towards the end)</option>
              <option value="constant">Constant</option>
              <option value="constant_with_warmup">Constant after a warm-up</option>
              <option value="linear">Linear down</option>
              <option value="cosine_with_restarts">Cosine with restarts</option>
            </select>
          </label>
          <label v-if="f.lr_scheduler === 'cosine_with_restarts'" :class="label"><span class="text-fg2">Restarts</span>
            <input v-model.number="f.lr_restarts" type="number" min="1" max="20" placeholder="3" :class="input" /></label>
          <label :class="label"><span class="text-fg2">Warm-up <span class="text-muted">(steps, or below 1 a share)</span></span>
            <input v-model.number="f.lr_warmup" type="number" min="0" step="any" :placeholder="String(Math.min(100, Math.floor(steps / 20)))" :class="input" /></label>
          <label :class="label"><span class="text-fg2">Loss weighting</span>
            <select v-model="f.loss" :class="select">
              <option value="min_snr">Min-SNR (the usual)</option>
              <option value="debiased">Debiased estimation</option>
              <option value="none">None</option>
            </select>
          </label>
          <label v-if="f.loss === 'min_snr'" :class="label"><span class="text-fg2">Min-SNR gamma</span>
            <input v-model.number="f.min_snr_gamma" type="number" min="0.1" max="20" step="any" placeholder="5" :class="input" /></label>
          <label :class="label"><span class="text-fg2">Noise offset <span class="text-muted">(darker darks, brighter lights; 0.03-0.1)</span></span>
            <input v-model.number="f.noise_offset" type="number" min="0" max="0.2" step="0.01" placeholder="off" :class="input" /></label>
          <label v-if="f.network === 'lora'" :class="label"><span class="text-fg2">Dropout <span class="text-muted">(against copying the pictures; 0.1)</span></span>
            <input v-model.number="f.network_dropout" type="number" min="0" max="0.5" step="0.05" placeholder="off" :class="input" /></label>
          <label v-if="f.network === 'lora'" :class="label"><span class="text-fg2">Weight norm cap <span class="text-muted">(keeps it from burning; 1)</span></span>
            <input v-model.number="f.scale_weight_norms" type="number" min="0" max="10" step="0.5" placeholder="off" :class="input" /></label>
        </div>
      </details>

      <details class="rounded-lg border border-subtle bg-card/40 px-3 py-2">
        <summary class="cursor-pointer text-xs font-medium text-fg2">Captions and pictures</summary>
        <div class="mt-2 space-y-2">
          <label class="flex items-center gap-2 text-fg2"><input v-model="f.shuffle_caption" type="checkbox" /> Shuffle the tags each time <span class="text-xs text-muted">(no tag sticks to the trigger by position)</span></label>
          <label v-if="f.shuffle_caption" :class="label"><span class="text-fg2">Keep the first tags in place</span>
            <input v-model.number="f.keep_tokens" type="number" min="0" max="10" placeholder="1" :class="input" /></label>
          <label :class="label"><span class="text-fg2">Drop each tag <span class="text-muted">(share of the time)</span></span>
            <input v-model.number="f.caption_tag_dropout_rate" type="number" min="0" max="1" step="0.05" placeholder="0" :class="input" /></label>
          <label :class="label"><span class="text-fg2">Drop the whole caption <span class="text-muted">(learns it without the trigger)</span></span>
            <input v-model.number="f.caption_dropout_rate" type="number" min="0" max="1" step="0.05" placeholder="0" :class="input" /></label>
          <label :class="label"><span class="text-fg2">Longest caption read</span>
            <select v-model.number="f.max_token_length" class="h-8 rounded-md border border-subtle bg-card px-2 text-xs">
              <option :value="75">75 tokens (about 30 tags)</option>
              <option :value="150">150 tokens</option>
              <option :value="225">225 tokens (about 90 tags)</option>
            </select>
          </label>
          <label class="flex items-center gap-2 text-fg2"><input v-model="f.flip_aug" type="checkbox" /> Mirror the pictures <span class="text-xs text-muted">(styles and symmetric things; not a one-sided outfit or parting)</span></label>
          <label :class="label"><span class="text-fg2">Repeats <span class="text-muted">(each round shows a picture this often)</span></span>
            <input v-model.number="f.num_repeats" type="number" min="1" max="100" placeholder="1" :class="input" /></label>
          <label :class="label"><span class="text-fg2">Training size <span class="text-muted">(pixels per side)</span></span>
            <select v-model.number="f.resolution" class="h-8 rounded-md border border-subtle bg-card px-2 text-xs">
              <option :value="null">1024 (SDXL's own)</option>
              <option :value="768">768 (faster, less VRAM)</option>
              <option :value="1280">1280</option>
              <option :value="1536">1536</option>
            </select>
          </label>
        </div>
      </details>

      <details class="rounded-lg border border-subtle bg-card/40 px-3 py-2" :open="!!f.sample_prompts">
        <summary class="cursor-pointer text-xs font-medium text-fg2">Checkpoints and sample pictures</summary>
        <div class="mt-2 space-y-2">
          <label :class="label"><span class="text-fg2">Checkpoints to keep <span class="text-muted">(evenly spread; try each)</span></span>
            <input v-model.number="f.checkpoints" type="number" min="0" max="100" placeholder="0" :class="input" /></label>
          <label v-if="saveEvery" class="flex items-center gap-2 text-fg2"><input v-model="f.ema" type="checkbox" /> Also an average of the checkpoints <span class="text-xs text-muted">(-ema: often steadier)</span></label>
          <label class="block space-y-1"><span class="text-fg2">Sample prompts <span class="text-xs text-muted">(one per line; pictures made while it trains)</span></span>
            <textarea v-model="f.sample_prompts" rows="3" :placeholder="`${trigger || 'trigger'}, 1girl, standing, simple background\n${trigger || 'trigger'}, upper body, smiling, outdoors`"
                      class="w-full rounded-md border border-subtle bg-card px-2 py-1 text-xs" /></label>
          <template v-if="f.sample_prompts.trim()">
            <label :class="label"><span class="text-fg2">Samples every <span class="text-muted">(steps; empty: only when you ask)</span></span>
              <input v-model.number="f.sample_every" type="number" min="0" :placeholder="String(saveEvery || 100)" :class="input" /></label>
            <label class="flex items-center gap-2 text-fg2"><input v-model="f.sample_first" type="checkbox" /> One set before training starts <span class="text-xs text-muted">(to compare)</span></label>
          </template>
        </div>
      </details>

      <details class="rounded-lg border border-subtle bg-card/40 px-3 py-2">
        <summary class="cursor-pointer text-xs font-medium text-fg2">Other</summary>
        <div class="mt-2 space-y-2">
          <label :class="label"><span class="text-fg2">Seed <span class="text-muted">(empty: new each run)</span></span>
            <input v-model.number="f.seed" type="number" min="0" placeholder="random" :class="input" /></label>
          <label :class="label"><span class="text-fg2">Prediction type</span>
            <select v-model="f.prediction" :class="select">
              <option value="">Read from the checkpoint</option>
              <option value="epsilon">Epsilon (most SDXL models)</option>
              <option value="v">V-prediction (NoobAI v-pred)</option>
            </select>
          </label>
        </div>
      </details>
    </div>

    <ul v-if="warnings.length" class="space-y-1">
      <li v-for="w in warnings" :key="w" class="flex items-start gap-1.5 text-xs text-warn"><CircleAlert class="mt-0.5 size-3.5 shrink-0" /> {{ w }}</li>
    </ul>
    <p class="text-xs text-muted">{{ summary }}. Training uses the whole GPU: generating waits in the queue until it is done.</p>
    <Btn variant="primary" size="lg" class="w-full" :loading="starting" :disabled="pictures < 2 || !f.model" @click="start">
      <Play class="size-4" /> Train on {{ pictures }} picture(s)
    </Btn>
  </section>
</template>
