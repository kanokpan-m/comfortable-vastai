<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { ClipboardCheck, LoaderCircle, CircleAlert, Check, X, CircleHelp, Grid3x3, BadgeCheck, Filter, Pencil, SquareMousePointer, ChevronDown } from '@lucide/vue'
import { hub } from '../lib/hub'
import { route, go } from '../lib/route'
import { useApp } from '../stores/app'
import { reviewApi, derive, passes, countBy, tagCounts, pictureUrl, FRAMINGS, ANGLES } from '../lib/review'
import Btn from '../components/ui/Btn.vue'
import Tag from '../components/ui/Tag.vue'
import ReviewCard from '../components/review/ReviewCard.vue'
import ReviewCoverage from '../components/review/ReviewCoverage.vue'
import ReviewApprove from '../components/review/ReviewApprove.vue'

// The one human step of the LoRA pipeline: look at every picture of a dataset with its caption, keep or
// drop it, fix tags, check coverage, approve. Runs on the hub (your PC); no GPU needed.
const app = useApp()
const datasets = ref(null)
const data = ref(null)
const items = ref([])
const error = ref('')
const loading = ref(false)
const status = ref(null)

const d = computed(() => route.value.query.d || '')

async function loadDatasets() {
  try {
    datasets.value = await reviewApi.datasets()
    error.value = ''
    if (!d.value && datasets.value.datasets.length === 1) go('review', { d: datasets.value.datasets[0].id })
  } catch (e) {
    error.value = e.message
  }
}

async function loadItems() {
  if (!d.value) return
  loading.value = true
  try {
    const r = await reviewApi.items(d.value)
    data.value = r
    items.value = r.items.map(derive)
    error.value = ''
    refreshStatus()
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

let statusTimer = null
function refreshStatus(delay = 0) {
  clearTimeout(statusTimer)
  statusTimer = setTimeout(async () => {
    try { status.value = await reviewApi.status(d.value) } catch { /* shown on the next try */ }
  }, delay)
}

onMounted(async () => {
  if (!hub.on) return
  await loadDatasets()
  await loadItems()
})
watch(d, () => { data.value = null; items.value = []; status.value = null; clearSelection(); loadItems() })

// ---- filters -------------------------------------------------------------------------------------------
const blank = () => ({ subset: '', block: '', framing: '', look: '', view: '', background: '', angle: '', state: '', edited: false, text: '', tags: {} })
const f = reactive(blank())
const showFilters = ref(false)
const shown = computed(() => items.value.filter((it) => passes(it, f)))
const active = computed(() => Object.entries(f).filter(([k, v]) => (k === 'tags' ? Object.keys(v).length : v)).length)
const order = (counts, known = []) => [...known.filter((k) => counts[k]), ...Object.keys(counts).filter((k) => !known.includes(k)).sort()]
const options = computed(() => {
  const all = items.value
  const c = (key) => countBy(all, key)
  return [
    { key: 'subset', label: 'Subset', counts: c('subset'), order: data.value?.subsets || [] },
    { key: 'block', label: 'Block', counts: c('block'), order: ['A', 'B', 'G', 'D1', 'REG', 'VAL'] },
    { key: 'framing', label: 'Framing', counts: c('framing'), order: FRAMINGS },
    { key: 'view', label: 'View tag', counts: c('views'), order: [] },
    { key: 'angle', label: 'Camera angle', counts: c('angle'), order: ANGLES },
    { key: 'look', label: 'Look', counts: c('look'), order: ['toon', 'cel', 'soft'] },
    { key: 'background', label: 'Background', counts: c('backgrounds'), order: [] },
    { key: 'state', label: 'Decision', counts: c('state'), order: ['undecided', 'accept', 'reject'] },
  ].map((o) => ({ ...o, values: order(o.counts, o.order) }))
})
const counts = computed(() => tagCounts(shown.value))
const allTagNames = computed(() => tagCounts(items.value).map(([t]) => t))
const tagLimit = ref(40)
function cycleTag(tag) {
  const m = f.tags[tag]
  if (!m) f.tags[tag] = 'in'
  else if (m === 'in') f.tags[tag] = 'out'
  else delete f.tags[tag]
}
function resetFilters() { Object.assign(f, blank()) }
const totals = computed(() => ({
  accept: items.value.filter((i) => i.state === 'accept').length,
  reject: items.value.filter((i) => i.state === 'reject').length,
  undecided: items.value.filter((i) => i.state === 'undecided').length,
  edited: items.value.filter((i) => i.edited).length,
}))

// ---- cursor, selection, decisions -----------------------------------------------------------------------
const cursor = ref(0)
const selected = ref(new Set())
const selecting = ref(false)  // phone: taps select instead of opening
const anchor = ref(null)
const openName = computed(() => route.value.query.p || '')
watch(shown, () => { if (cursor.value >= shown.value.length) cursor.value = Math.max(0, shown.value.length - 1) })
function clearSelection() { selected.value = new Set(); anchor.value = null }
function open(name, edit = false) { go('review', { d: d.value, p: name, ...(edit ? { t: '1' } : {}) }) }
function close() { go('review', { d: d.value }) }

function click(e, i) {
  const name = shown.value[i].name
  cursor.value = i
  if (e.shiftKey && anchor.value !== null) {
    const [a, b] = [Math.min(anchor.value, i), Math.max(anchor.value, i)]
    const s = new Set(selected.value)
    for (let k = a; k <= b; k++) s.add(shown.value[k].name)
    selected.value = s
    return
  }
  if (e.ctrlKey || e.metaKey || selecting.value) {
    const s = new Set(selected.value)
    s.has(name) ? s.delete(name) : s.add(name)
    selected.value = s
    anchor.value = i
    return
  }
  anchor.value = i
  open(name)
}

async function decide(names, state) {
  if (!names.length) return
  const byName = Object.fromEntries(items.value.map((it) => [it.name, it]))
  const before = names.map((n) => [n, byName[n]?.state])
  for (const n of names) if (byName[n]) byName[n].state = state
  try {
    await reviewApi.decide(d.value, names, state)
    if (names.length > 1) app.toast(`${names.length} pictures: ${state}`, 'success')
    refreshStatus(1500)
  } catch (e) {
    for (const [n, s] of before) if (byName[n]) byName[n].state = s
    app.toast(e.message, 'error')
  }
}
function decideSelected(state) {
  decide([...selected.value], state)
  clearSelection()
}
function decideAllShown(state) {
  const names = shown.value.map((it) => it.name)
  if (names.length && confirm(`Mark all ${names.length} shown pictures as ${state}?`)) decide(names, state)
}
function onItemChanged(it) {
  const i = items.value.findIndex((x) => x.name === it.name)
  if (i >= 0) items.value[i] = derive({ ...items.value[i], ...it })
  refreshStatus(1500)
}

const KEYS = { a: 'accept', x: 'reject', u: 'undecided' }
function onKey(e) {
  if (openName.value || coverageOpen.value || approveOpen.value) return
  if (e.target.closest?.('input, textarea, select, [contenteditable]') || e.ctrlKey || e.metaKey || e.altKey) return
  const k = e.key.toLowerCase()
  const n = shown.value.length
  if (!n) return
  if (k === 'j' || e.key === 'ArrowRight') { cursor.value = Math.min(n - 1, cursor.value + 1); scrollToCursor() }
  else if (k === 'k' || e.key === 'ArrowLeft') { cursor.value = Math.max(0, cursor.value - 1); scrollToCursor() }
  else if (e.key === 'Enter') open(shown.value[cursor.value].name)
  else if (k === 't') open(shown.value[cursor.value].name, true)
  else if (e.key === 'Escape') clearSelection()
  else if (KEYS[k]) {
    if (e.shiftKey) decideAllShown(KEYS[k])
    else if (selected.value.size) decideSelected(KEYS[k])
    else { decide([shown.value[cursor.value].name], KEYS[k]); if (k !== 'u') { cursor.value = Math.min(n - 1, cursor.value + 1); scrollToCursor() } }
  } else return
  e.preventDefault()
}
function scrollToCursor() {
  requestAnimationFrame(() => document.querySelector(`[data-cell="${cursor.value}"]`)?.scrollIntoView({ block: 'nearest' }))
}
onMounted(() => window.addEventListener('keydown', onKey))
onUnmounted(() => { window.removeEventListener('keydown', onKey); clearTimeout(statusTimer) })

// Card navigation follows the grid's filtered order.
const openIndex = computed(() => shown.value.findIndex((it) => it.name === openName.value))
const openItem = computed(() => items.value.find((it) => it.name === openName.value) || null)
function step(delta) {
  const i = openIndex.value
  const next = shown.value[i + delta]
  if (next) { cursor.value = i + delta; go('review', { d: d.value, p: next.name }) }
}

const coverageOpen = ref(false)
const approveOpen = ref(false)
function fromCoverage(cell) {
  Object.assign(f, blank(), cell)
  coverageOpen.value = false
}
const approval = computed(() => {
  const s = status.value
  if (!s) return null
  if (s.approved) return { tone: 'ok', label: 'Approved' }
  if (s.approval_stale) return { tone: 'warn', label: 'Changed since approval' }
  return { tone: 'neutral', label: 'Not approved' }
})
const stateIcon = { accept: Check, reject: X, undecided: CircleHelp }
</script>

<template>
  <div class="mx-auto max-w-[1600px] px-3 py-4 md:px-6">
    <p v-if="!hub.on" class="mx-auto mt-10 max-w-md rounded-xl border border-dashed border-subtle px-4 py-8 text-center text-sm text-fg2">
      Dataset review runs on the hub on your PC (<span class="font-mono">tools/comfortable_hub.py</span>), next to the datasets. Open the hub's address to use it.
    </p>
    <template v-else>
      <header class="mb-3 flex flex-wrap items-start gap-3">
        <div class="flex size-10 shrink-0 items-center justify-center rounded-xl bg-primary-soft text-primary-hover"><ClipboardCheck class="size-5" /></div>
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-2">
            <h1 class="text-base font-semibold">Review</h1>
            <select v-if="datasets?.datasets.length > 1 || !d" class="h-7 rounded-md border border-subtle bg-card px-2 text-sm" :value="d" aria-label="Dataset" @change="go('review', { d: $event.target.value })">
              <option value="" disabled>Pick a dataset</option>
              <option v-for="x in datasets?.datasets || []" :key="x.id" :value="x.id">{{ x.name || x.id }} · {{ x.pictures }} pictures</option>
            </select>
            <span v-else-if="data" class="text-sm text-fg2">{{ data.name }}</span>
            <Tag v-if="approval" :tone="approval.tone"><BadgeCheck v-if="approval.tone === 'ok'" class="size-3" />{{ approval.label }}</Tag>
          </div>
          <p v-if="data" class="mt-0.5 text-xs text-muted">
            {{ data.manifest.hero }}<template v-if="data.manifest.skin"> · {{ data.manifest.skin }}</template> ·
            {{ items.length }} pictures · <span class="text-ok">{{ totals.accept }} kept</span> ·
            <span class="text-danger-hover">{{ totals.reject }} rejected</span> · {{ totals.undecided }} undecided ·
            {{ totals.edited }} captions edited
          </p>
        </div>
        <div v-if="data" class="flex w-full flex-wrap gap-2 sm:w-auto">
          <Btn size="sm" @click="coverageOpen = true"><Grid3x3 class="size-4" /> Coverage</Btn>
          <Btn size="sm" variant="primary" @click="approveOpen = true"><BadgeCheck class="size-4" /> Approve…</Btn>
        </div>
      </header>

      <p v-if="error" class="mb-3 flex items-start gap-2 rounded-lg bg-[color-mix(in_srgb,var(--warning)_12%,transparent)] px-3 py-2 text-xs text-warn">
        <CircleAlert class="mt-0.5 size-4 shrink-0" /> {{ error }}
      </p>
      <div v-if="datasets && !datasets.datasets.length" class="rounded-xl border border-dashed border-subtle px-4 py-8 text-center text-sm text-fg2">
        <p>No datasets found{{ datasets.dirs.length ? ` in ${datasets.dirs.join(', ')}` : '' }}.</p>
        <p class="mt-2 text-xs text-muted">A dataset is a folder with <span class="font-mono">dataset/bundle.json</span>. Start the hub with
          <span class="font-mono">--review-dir &lt;folder&gt;</span> to add the folder that holds them.</p>
      </div>
      <p v-if="loading && !data" class="flex items-center gap-2 py-6 text-sm text-fg2"><LoaderCircle class="size-4 animate-spin" /> Loading…</p>

      <div v-if="data" class="flex flex-col gap-4 lg:flex-row lg:items-start">
        <!-- Filters and tag counts -->
        <aside class="lg:sticky lg:top-0 lg:max-h-[calc(100dvh-2rem)] lg:w-64 lg:shrink-0 lg:overflow-y-auto">
          <button class="flex w-full items-center gap-2 rounded-lg border border-subtle bg-card px-3 py-2 text-sm lg:hidden" :aria-expanded="showFilters" @click="showFilters = !showFilters">
            <Filter class="size-4" /> Filters<span v-if="active" class="text-primary-hover">· {{ active }}</span>
            <span class="ml-auto text-xs text-muted">{{ shown.length }} shown</span>
            <ChevronDown class="size-4 transition-transform" :class="showFilters && 'rotate-180'" />
          </button>
          <div class="mt-2 space-y-3 lg:mt-0 lg:block" :class="!showFilters && 'hidden'">
            <div class="flex items-center gap-2">
              <input v-model="f.text" type="search" placeholder="Name or caption text" aria-label="Search" class="h-8 min-w-0 flex-1 rounded-md border border-subtle bg-card px-2.5 text-sm placeholder:text-muted focus:border-primary focus:outline-none" />
              <Btn v-if="active" size="sm" variant="ghost" @click="resetFilters">Clear</Btn>
            </div>
            <div class="grid grid-cols-2 gap-2 lg:grid-cols-1">
              <label v-for="o in options" :key="o.key" class="block text-xs">
                <span class="mb-0.5 block font-medium text-fg2">{{ o.label }}</span>
                <select v-model="f[o.key]" class="h-8 w-full rounded-md border border-subtle bg-card px-2 text-sm" :class="f[o.key] && 'border-primary'">
                  <option value="">All</option>
                  <option v-for="v in o.values" :key="v" :value="v">{{ v }} ({{ o.counts[v] }})</option>
                </select>
              </label>
            </div>
            <label class="flex items-center gap-2 text-xs text-fg2"><input v-model="f.edited" type="checkbox" class="accent-[var(--primary)]" /> Edited captions only</label>
            <div>
              <p class="mb-1 flex items-baseline gap-2 text-xs font-medium text-fg2">Tags in the {{ shown.length }} shown
                <span class="font-normal text-muted">tap: only · again: without</span></p>
              <ul class="flex flex-wrap gap-1">
                <li v-for="[tag, n] in counts.slice(0, tagLimit)" :key="tag">
                  <button class="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[11px]"
                          :class="f.tags[tag] === 'in' ? 'bg-primary text-white' : f.tags[tag] === 'out' ? 'bg-danger text-white line-through' : 'bg-hover text-fg2 hover:text-fg'"
                          :title="f.tags[tag] === 'in' ? 'Only pictures with this tag (tap: without it)' : f.tags[tag] === 'out' ? 'Pictures without this tag (tap: clear)' : 'Only pictures with this tag'"
                          @click="cycleTag(tag)">
                    {{ tag }} <span class="tabular opacity-70">{{ n }}</span>
                  </button>
                </li>
                <li v-for="(mode, tag) in f.tags" v-show="!counts.slice(0, tagLimit).some(([t]) => t === tag)" :key="'f-' + tag">
                  <button class="rounded px-1.5 py-0.5 text-[11px]" :class="mode === 'in' ? 'bg-primary text-white' : 'bg-danger text-white line-through'" @click="cycleTag(tag)">{{ tag }} 0</button>
                </li>
              </ul>
              <Btn v-if="counts.length > tagLimit" size="sm" variant="link" class="mt-1" @click="tagLimit = 1000">All {{ counts.length }} tags</Btn>
            </div>
          </div>
        </aside>

        <!-- Grid -->
        <section class="min-w-0 flex-1">
          <div class="sticky top-0 z-10 -mx-1 mb-2 flex flex-wrap items-center gap-2 bg-canvas/95 px-1 py-1.5 text-xs backdrop-blur">
            <span class="text-fg2">{{ shown.length }} of {{ items.length }}</span>
            <template v-if="selected.size">
              <span class="font-medium">{{ selected.size }} selected</span>
              <Btn size="sm" @click="decideSelected('accept')"><Check class="size-3.5 text-ok" /> Accept</Btn>
              <Btn size="sm" @click="decideSelected('reject')"><X class="size-3.5 text-danger-hover" /> Reject</Btn>
              <Btn size="sm" @click="decideSelected('undecided')">Undecided</Btn>
              <Btn size="sm" variant="ghost" @click="clearSelection">Clear</Btn>
            </template>
            <span class="ml-auto hidden text-muted md:inline">A keep · X reject · U undecided · J/K move · Enter open · T tags · Shift+A/X/U all shown · Shift/Ctrl-click select</span>
            <Btn size="sm" :variant="selecting ? 'primary' : 'secondary'" class="md:hidden" @click="selecting = !selecting; selecting || clearSelection()"><SquareMousePointer class="size-3.5" /> {{ selecting ? 'Done' : 'Select' }}</Btn>
          </div>
          <p v-if="!shown.length" class="rounded-xl border border-dashed border-subtle px-4 py-8 text-center text-sm text-fg2">No picture matches these filters.</p>
          <ul class="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6">
            <li v-for="(it, i) in shown" :key="it.name" :data-cell="i">
              <button
                class="group relative block w-full overflow-hidden rounded-lg border-2 bg-card text-left transition-colors"
                :class="[selected.has(it.name) ? 'border-primary' : i === cursor ? 'border-fg2' : 'border-transparent', it.state === 'reject' && 'opacity-55']"
                :aria-label="`${it.name}, ${it.state}`" @click="click($event, i)"
              >
                <span class="checker relative block aspect-[3/4] w-full">
                  <img :src="pictureUrl(d, it.name, 'thumb')" alt="" loading="lazy" class="size-full object-contain" />
                  <span v-if="it.state !== 'undecided'" class="absolute right-1 top-1 flex size-6 items-center justify-center rounded-full text-white shadow"
                        :class="it.state === 'accept' ? 'bg-ok' : 'bg-danger'">
                    <component :is="stateIcon[it.state]" class="size-4" />
                  </span>
                  <span v-if="it.edited" class="absolute left-1 top-1 flex size-6 items-center justify-center rounded-full bg-primary text-white shadow" title="Caption edited"><Pencil class="size-3.5" /></span>
                  <span class="absolute bottom-1 left-1 rounded bg-black/60 px-1 text-[10px] text-white">{{ it.name }} · {{ it.look }}</span>
                </span>
                <span class="line-clamp-3 px-1.5 py-1 text-[10px] leading-snug text-fg2" :title="it.caption_now">{{ it.parts.droppable.join(', ') || it.caption_now }} · <span class="text-muted">{{ it.parts.fixed_b.slice(0, 2).join(', ') }}</span></span>
              </button>
            </li>
          </ul>
        </section>
      </div>
    </template>

    <ReviewCard v-if="openItem" :d="d" :item="openItem" :index="openIndex" :total="shown.length" :edit="route.query.t === '1'"
                :all-tags="allTagNames" :next-name="shown[openIndex + 1]?.name"
                @close="close" @step="step" @decide="(s) => decide([openItem.name], s)" @changed="onItemChanged" />
    <ReviewCoverage v-if="data" v-model:open="coverageOpen" :items="items" :training="data.training" @pick="fromCoverage" />
    <ReviewApprove v-if="data" v-model:open="approveOpen" :d="d" @approved="(s) => (status = s)" />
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
