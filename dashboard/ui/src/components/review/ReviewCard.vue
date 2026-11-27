<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { X, Check, CircleHelp, ChevronLeft, ChevronRight, Lock, LockOpen, Plus, Pencil, RotateCcw, LoaderCircle, Layers } from '@lucide/vue'
import { reviewApi, pictureUrl } from '../../lib/review'
import { useApp } from '../../stores/app'
import Btn from '../ui/Btn.vue'
import Tag from '../ui/Tag.vue'

// One picture: big, with the render's passes over it, its caption as chips (the fixed parts locked), the
// renderer's record and what each piece showed.
const props = defineProps({ d: String, item: Object, index: Number, total: Number, edit: Boolean, allTags: Array, nextName: String })
const emit = defineEmits(['close', 'step', 'decide', 'changed'])
const app = useApp()

const card = ref(null)
const error = ref('')
async function load() {
  error.value = ''
  try {
    card.value = await reviewApi.card(props.d, props.item.name)
    reset()
  } catch (e) {
    error.value = e.message
  }
}
watch(() => props.item.name, () => { card.value = null; editing.value = false; piece.value = null; load(); prefetch() })
onMounted(() => { load(); prefetch(); if (props.edit) editing.value = true })

function prefetch() {
  // the next picture, so J feels instant
  if (props.nextName) new Image().src = pictureUrl(props.d, props.nextName, 'picture')
}

// ---- passes over the picture ------------------------------------------------------------------------------
const PASSES = { ids: 'Piece IDs', openpose_picture: 'OpenPose', picture: 'Raw render' }
const pass = ref('')
const opacity = ref(0.6)
const passes = computed(() => (card.value?.raw?.passes || []).filter((p) => PASSES[p]))
function cyclePass() {
  const list = ['', ...passes.value]
  pass.value = list[(list.indexOf(pass.value) + 1) % list.length]
}
const piece = ref(null)
const size = computed(() => card.value?.raw?.size || null)
const box = computed(() => {
  const b = piece.value?.box
  const s = size.value
  if (!b || !s) return null
  return { left: `${(b[0] / s[0]) * 100}%`, top: `${(b[1] / s[1]) * 100}%`, width: `${((b[2] - b[0]) / s[0]) * 100}%`, height: `${((b[3] - b[1]) / s[1]) * 100}%` }
})
const showAllPieces = ref(false)
const pieces = computed(() => {
  const all = card.value?.raw?.pieces || []
  return showAllPieces.value ? all : all.filter((p) => p.pixels).slice(0, 24)
})

// ---- caption chips ------------------------------------------------------------------------------------------
const PARTS = [
  { key: 'fixed_a', label: 'Fixed', hint: 'never shuffled or dropped' },
  { key: 'droppable', label: 'Droppable', hint: 'shuffled, dropped at the subset rate' },
  { key: 'fixed_b', label: 'Fixed', hint: 'never shuffled or dropped' },
]
const editing = ref(false)
const unlock = ref(false)
const draft = ref({ fixed_a: [], droppable: [], fixed_b: [] })
const adding = ref({ fixed_a: '', droppable: '', fixed_b: '' })
const saving = ref(false)
function reset() {
  const p = card.value?.parts || props.item.parts
  draft.value = { fixed_a: [...p.fixed_a], droppable: [...p.droppable], fixed_b: [...p.fixed_b] }
  adding.value = { fixed_a: '', droppable: '', fixed_b: '' }
  unlock.value = false
}
const dirty = computed(() => {
  const p = card.value?.parts
  return !!p && ['fixed_a', 'droppable', 'fixed_b'].some((k) => draft.value[k].join('\u0000') !== p[k].join('\u0000'))
})
const editable = (key) => editing.value && (key === 'droppable' || unlock.value)
function remove(key, i) { draft.value[key].splice(i, 1) }
function add(key) {
  const tags = adding.value[key].split(',').map((t) => t.trim().replace(/\s+/g, ' ')).filter(Boolean)
  const have = new Set(Object.values(draft.value).flat())
  for (const t of tags) if (!have.has(t)) { draft.value[key].push(t); have.add(t) }
  adding.value[key] = ''
}
function move(key, i, delta) {
  const list = draft.value[key]
  const j = i + delta
  if (j < 0 || j >= list.length) return
  ;[list[i], list[j]] = [list[j], list[i]]
}
async function save(parts = draft.value) {
  for (const k of Object.keys(adding.value)) if (adding.value[k].trim()) add(k)
  saving.value = true
  try {
    await reviewApi.caption(props.d, props.item.name, parts, unlock.value || parts === card.value.original_parts)
    await load()
    emit('changed', { name: props.item.name, caption_now: card.value.caption_now, parts: card.value.parts, edited: card.value.caption_now !== card.value.caption })
    editing.value = false
    app.toast('Caption saved', 'success')
  } catch (e) {
    app.toast(e.message, 'error')
  } finally {
    saving.value = false
  }
}
function revertToOriginal() {
  if (confirm('Put back the caption the pipeline wrote?')) save(card.value.original_parts)
}

// ---- facts ------------------------------------------------------------------------------------------------
const num = (v, digits = 1) => (v === null || v === undefined ? '—' : Number(v).toFixed(digits))
const facts = computed(() => {
  const c = card.value
  if (!c) return []
  const cam = c.raw?.camera || {}
  const pose = c.raw?.pose || {}
  const label = (p) => (p ? [p.piece, p.part, p.joint].filter(Boolean).join(' · ') : '—')
  return [
    ['Subset / block', `${c.subset} / ${c.block}`],
    ['Camera', `azimuth ${num(c.azimuth ?? cam.azimuth)}°, elevation ${num(c.elevation ?? cam.elevation)}°`],
    ['Lens', cam.lens_mm ? `${num(cam.lens_mm)} mm (vertical field ${num(cam.fov_y)}°)` : '—'],
    ['Framing', [c.framing, c.raw?.framing_tag].filter(Boolean).join(' · ') || '—'],
    ['Look', c.look || '—'],
    ['Clip', c.clip ? `${c.clip} at ${num(c.time ?? pose.time, 2)} s` : pose.pose_file || 'rest pose'],
    ['Hidden pieces', c.raw?.hidden?.length ? c.raw.hidden.map(label).join('; ') : (c.hide || []).join(', ') || 'none'],
    ['Focus piece', c.raw?.focus ? label(c.raw.focus) : c.focus || '—'],
    ['Concepts seen', (c.concepts || []).join(', ') || '—'],
    ...(c.eyes ? [['Eyes (measured)', c.eyes]] : []),
    ...(c.skin ? [['Skin', c.skin]] : []),
    ...(c.hero ? [['Hero', c.hero]] : []),
    ['Picture size', c.raw?.size ? c.raw.size.join(' × ') : '—'],
    ['Render', c.raw?.name || 'no raw record'],
  ]
})
const shortPart = (p) => (p || '').replace(/^\d+_/, '')

// ---- keys ------------------------------------------------------------------------------------------------
function decide(state) {
  emit('decide', state)
  if (state !== 'undecided') emit('step', 1)
}
function onKey(e) {
  const typing = e.target.closest?.('input, textarea, select, [contenteditable]')
  if (e.key === 'Escape') {
    if (editing.value) { editing.value = false; reset() } else emit('close')
    e.preventDefault()
    return
  }
  if (typing || e.ctrlKey || e.metaKey || e.altKey) return
  const k = e.key.toLowerCase()
  if (k === 'j' || e.key === 'ArrowRight') emit('step', 1)
  else if (k === 'k' || e.key === 'ArrowLeft') emit('step', -1)
  else if (k === 'a') decide('accept')
  else if (k === 'x') decide('reject')
  else if (k === 'u') decide('undecided')
  else if (k === 't') { editing.value = !editing.value; if (!editing.value) reset() }
  else if (k === 'm') cyclePass()
  else return
  e.preventDefault()
}
onMounted(() => window.addEventListener('keydown', onKey))
onUnmounted(() => window.removeEventListener('keydown', onKey))
const stateTone = { accept: 'ok', reject: 'danger', undecided: 'neutral' }
</script>

<template>
  <div class="fixed inset-0 z-40 flex flex-col bg-canvas md:flex-row" role="dialog" aria-modal="true" :aria-label="`Picture ${item.name}`">
    <!-- the picture -->
    <div class="relative flex min-h-0 flex-1 flex-col">
      <div class="flex items-center gap-2 border-b border-stroke bg-panel px-3 py-2">
        <Btn size="icon-sm" variant="ghost" aria-label="Close (Esc)" title="Close (Esc)" @click="emit('close')"><X class="size-4" /></Btn>
        <span class="font-mono text-sm">{{ item.name }}</span>
        <span class="text-xs text-muted tabular">{{ index + 1 }} / {{ total }}</span>
        <Tag :tone="stateTone[item.state]">{{ item.state }}</Tag>
        <div class="ml-auto flex items-center gap-1">
          <Btn size="icon-sm" variant="ghost" :disabled="index <= 0" aria-label="Previous (K)" title="Previous (K)" @click="emit('step', -1)"><ChevronLeft class="size-4" /></Btn>
          <Btn size="icon-sm" variant="ghost" :disabled="index >= total - 1" aria-label="Next (J)" title="Next (J)" @click="emit('step', 1)"><ChevronRight class="size-4" /></Btn>
        </div>
      </div>
      <div class="flex min-h-0 flex-1 items-center justify-center p-2">
        <div class="checker relative max-h-full" :style="size ? { aspectRatio: `${size[0]} / ${size[1]}` } : {}">
          <img :src="pictureUrl(d, item.name, 'picture')" alt="" class="block max-h-[calc(100dvh-9rem)] w-auto max-w-full object-contain md:max-h-[calc(100dvh-7rem)]" />
          <img v-if="pass" :src="pictureUrl(d, item.name, pass === 'picture' ? 'render' : pass)" alt="" class="pointer-events-none absolute inset-0 size-full object-contain" :style="{ opacity }" />
          <span v-if="box" class="pointer-events-none absolute border-2 border-primary-hover shadow-[0_0_0_9999px_rgb(0_0_0/0.35)]" :style="box" />
        </div>
      </div>
      <div class="flex flex-wrap items-center gap-2 border-t border-stroke bg-panel px-3 py-2 text-xs">
        <Layers class="size-4 text-muted" />
        <button v-for="p in ['', ...passes]" :key="p" class="rounded px-2 py-1" :class="pass === p ? 'bg-primary text-white' : 'bg-hover text-fg2'" @click="pass = p">{{ p ? PASSES[p] : 'Picture' }}</button>
        <input v-if="pass" v-model.number="opacity" type="range" min="0.1" max="1" step="0.05" class="w-24 accent-[var(--primary)]" aria-label="Pass opacity" />
        <span class="ml-auto hidden text-muted md:inline">M passes · the checkerboard is the loss mask (transparent = no loss)</span>
      </div>
      <div class="grid grid-cols-3 gap-2 border-t border-stroke bg-panel p-2 md:hidden">
        <Btn :variant="item.state === 'accept' ? 'primary' : 'secondary'" @click="decide('accept')"><Check class="size-4" /> Keep</Btn>
        <Btn :variant="item.state === 'reject' ? 'danger' : 'secondary'" @click="decide('reject')"><X class="size-4" /> Reject</Btn>
        <Btn @click="decide('undecided')"><CircleHelp class="size-4" /> Undecided</Btn>
      </div>
    </div>

    <!-- caption and record -->
    <aside class="max-h-[45dvh] overflow-y-auto border-t border-stroke bg-panel md:max-h-none md:w-[440px] md:shrink-0 md:border-l md:border-t-0">
      <div class="hidden gap-2 border-b border-stroke p-3 md:flex">
        <Btn class="flex-1" :variant="item.state === 'accept' ? 'primary' : 'secondary'" title="A" @click="decide('accept')"><Check class="size-4" /> Keep <kbd class="opacity-60">A</kbd></Btn>
        <Btn class="flex-1" :variant="item.state === 'reject' ? 'danger' : 'secondary'" title="X" @click="decide('reject')"><X class="size-4" /> Reject <kbd class="opacity-60">X</kbd></Btn>
        <Btn class="flex-1" title="U" @click="decide('undecided')"><CircleHelp class="size-4" /> <kbd class="opacity-60">U</kbd></Btn>
      </div>
      <p v-if="error" class="p-3 text-xs text-danger-hover">{{ error }}</p>
      <p v-else-if="!card" class="flex items-center gap-2 p-3 text-sm text-fg2"><LoaderCircle class="size-4 animate-spin" /> Loading…</p>
      <template v-else>
        <section class="border-b border-stroke p-3">
          <div class="mb-2 flex items-center gap-2">
            <h2 class="text-sm font-semibold">Caption</h2>
            <Tag v-if="card.caption_now !== card.caption" tone="primary">edited</Tag>
            <div class="ml-auto flex gap-1">
              <template v-if="editing">
                <Btn size="sm" variant="ghost" :title="unlock ? 'Lock the fixed parts again' : 'Allow changing the fixed parts'" @click="unlock = !unlock">
                  <LockOpen v-if="unlock" class="size-3.5 text-warn" /><Lock v-else class="size-3.5" /> {{ unlock ? 'Fixed unlocked' : 'Unlock fixed' }}
                </Btn>
                <Btn size="sm" variant="ghost" @click="editing = false; reset()">Cancel</Btn>
                <Btn size="sm" variant="primary" :disabled="!dirty && !Object.values(adding).some((v) => v.trim())" :loading="saving" @click="save()">Save</Btn>
              </template>
              <template v-else>
                <Btn v-if="card.caption_now !== card.caption" size="sm" variant="ghost" title="Back to the pipeline's caption" @click="revertToOriginal"><RotateCcw class="size-3.5" /></Btn>
                <Btn size="sm" @click="editing = true"><Pencil class="size-3.5" /> Edit tags <kbd class="opacity-60">T</kbd></Btn>
              </template>
            </div>
          </div>
          <p v-if="card.parts.form === 'flat'" class="mb-2 text-xs text-warn">This caption has no ||| separators: all of it stays fixed in training.</p>
          <div v-for="(p, pi) in PARTS" :key="p.key" class="mb-2">
            <p class="mb-1 flex items-center gap-1 text-[11px] text-muted">
              <Lock v-if="p.key !== 'droppable'" class="size-3" /> {{ p.label }} <span class="opacity-70">· {{ p.hint }}</span>
            </p>
            <ul class="flex flex-wrap gap-1">
              <li v-for="(t, i) in draft[p.key]" :key="t" class="inline-flex items-center gap-0.5 rounded px-1.5 py-0.5 text-xs"
                  :class="p.key === 'droppable' ? 'bg-primary-soft text-fg' : 'bg-hover text-fg'">
                <button v-if="editable(p.key) && p.key !== 'droppable'" class="text-muted hover:text-fg" :aria-label="`Move ${t} left`" @click="move(p.key, i, -1)">‹</button>
                {{ t }}
                <button v-if="editable(p.key)" class="ml-0.5 text-muted hover:text-danger-hover" :aria-label="`Remove ${t}`" @click="remove(p.key, i)"><X class="size-3" /></button>
              </li>
              <li v-if="editable(p.key)" class="inline-flex">
                <input v-model="adding[p.key]" :list="`tags-${pi}`" class="h-6 w-36 rounded border border-subtle bg-card px-1.5 text-xs focus:border-primary focus:outline-none"
                       placeholder="add tag, Enter" :aria-label="`Add a ${p.label.toLowerCase()} tag`" @keydown.enter.prevent="add(p.key)" />
                <datalist :id="`tags-${pi}`"><option v-for="t in allTags" :key="t" :value="t" /></datalist>
                <Btn size="icon-sm" variant="ghost" :aria-label="`Add`" @click="add(p.key)"><Plus class="size-3.5" /></Btn>
              </li>
            </ul>
          </div>
          <p v-if="card.caption_now !== card.caption" class="mt-2 break-words text-[11px] text-muted">The pipeline wrote: {{ card.caption }}</p>
        </section>

        <section class="border-b border-stroke p-3">
          <h2 class="mb-2 text-sm font-semibold">Record</h2>
          <dl class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs">
            <template v-for="[k, v] in facts" :key="k">
              <dt class="text-muted">{{ k }}</dt><dd class="break-words">{{ v }}</dd>
            </template>
          </dl>
        </section>

        <section v-if="card.raw?.pieces?.length" class="border-b border-stroke p-3">
          <h2 class="mb-1 text-sm font-semibold">Pieces in the picture</h2>
          <p class="mb-2 text-[11px] text-muted">Share of each piece that shows, and its size. Tap one to see its box.</p>
          <table class="w-full text-[11px]">
            <thead class="text-left text-muted"><tr><th class="font-normal">Piece</th><th class="font-normal">Part · joint</th><th class="text-right font-normal">Seen</th><th class="text-right font-normal">px</th></tr></thead>
            <tbody>
              <tr v-for="p in pieces" :key="p.piece" class="cursor-pointer hover:bg-hover" :class="[piece?.piece === p.piece && 'bg-primary-soft', !p.visible && 'text-muted']" @click="piece = piece?.piece === p.piece ? null : p">
                <td class="font-mono">{{ p.piece }}</td>
                <td class="truncate">{{ shortPart(p.part) }}<span class="text-muted"> · {{ p.joint }}</span></td>
                <td class="text-right tabular">{{ p.fraction !== null && p.fraction !== undefined ? Math.round(p.fraction * 100) + '%' : '—' }}</td>
                <td class="text-right tabular">{{ p.px ?? '—' }}</td>
              </tr>
            </tbody>
          </table>
          <Btn v-if="!showAllPieces && card.raw.pieces.length > pieces.length" size="sm" variant="link" class="mt-1" @click="showAllPieces = true">All {{ card.raw.pieces.length }} pieces</Btn>
        </section>

        <section v-if="card.history.length" class="p-3">
          <h2 class="mb-1 text-sm font-semibold">History</h2>
          <ul class="space-y-0.5 text-[11px] text-fg2">
            <li v-for="(h, i) in card.history" :key="i">
              <span class="text-muted">{{ h.t }}</span> ·
              <template v-if="h.kind === 'decide'">{{ h.state }}<template v-if="h.bulk"> (with {{ h.bulk - 1 }} others)</template></template>
              <template v-else>caption edited<template v-if="h.fixed_changed"> (fixed part changed)</template></template>
              <span v-if="h.by" class="text-muted"> · {{ h.by }}</span>
            </li>
          </ul>
        </section>
      </template>
    </aside>
  </div>
</template>

<style scoped>
.checker {
  background-color: var(--secondary-background);
  background-image: linear-gradient(45deg, var(--secondary-hover) 25%, transparent 25%), linear-gradient(-45deg, var(--secondary-hover) 25%, transparent 25%),
    linear-gradient(45deg, transparent 75%, var(--secondary-hover) 75%), linear-gradient(-45deg, transparent 75%, var(--secondary-hover) 75%);
  background-size: 16px 16px;
  background-position: 0 0, 0 8px, 8px -8px, -8px 0;
}
</style>
