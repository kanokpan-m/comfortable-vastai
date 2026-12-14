<script setup>
// Serene's prompt box: a textarea with the text drawn again behind it, so tags can be coloured without
// changing a character (LoRA tags in their LoRA's colour, struck through when they will be left out;
// group markers and switched-off groups dimmed). Autocomplete from the Danbooru list and the LoRAs' own
// tags while typing; the groups (<name lines) are listed under it, each with a switch.
//
// The text behind is one piece, painted (lib/paint.js), so it wraps where the textarea's does. A browser
// without that API gets it cut into a span per run, which can wrap a long line one word early.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { highlight, paintRanges, groupsOf, suggest, wordAt, shortCount, CATEGORY } from '../lib/prompt'
import { canPaint, painter } from '../lib/paint'

const text = defineModel({ type: String, default: '' })
const off = defineModel('off', { type: Array, default: () => [] })
const props = defineProps({
  placeholder: String,
  rows: { type: Number, default: 5 },
  label: String,
  // [{label, color, on, keys:Set}] - the LoRAs' tags, for colouring
  marks: { type: Array, default: () => [] },
  // the Danbooru list (parseTagList) and the LoRAs' own tags [{name, source}]
  tags: { type: Array, default: () => [] },
  extra: { type: Array, default: () => [] },
})

const area = ref(null)
const back = ref(null)
const ink = ref(null)
const lines = computed(() => (canPaint ? [] : highlight(text.value, { off: off.value, marks: props.marks })))
const groups = computed(() => groupsOf(text.value))
const sync = () => { if (back.value && area.value) back.value.scrollTop = area.value.scrollTop }
// A textarea's own value has "\n" line ends only: text set from elsewhere with "\r\n" would count the caret differently.
watch(text, (v) => { if (v && v.includes('\r')) text.value = v.replace(/\r\n?/g, '\n') }, { immediate: true })

// ---- paint ---------------------------------------------------------------------------------------------------
const INK = 'var(--text-primary)'
const COLOR = /^[#\w\s(),.%-]+$/ // a LoRA's colour, before it goes into a style rule
const ownPaint = canPaint ? painter() : null
function paintCss(r) {
  const m = r.mark >= 0 ? props.marks[r.mark] : null
  const color = r.kind === 'header' ? 'var(--primary-hover)' : r.kind === 'sep' ? 'var(--text-muted)' : INK
  let css = ''
  if (r.off) css += `color:color-mix(in srgb, ${color} 45%, transparent);text-decoration:line-through;`
  else if (color !== INK) css += `color:${color};`
  if (m && COLOR.test(m.color)) {
    css += `background-color:color-mix(in srgb, ${m.color} ${r.off ? 12 : 26}%, transparent);`
    if (!r.off) css += `text-decoration:underline;text-decoration-color:${m.color};text-decoration-thickness:2px;text-underline-offset:3px;`
  }
  return css
}
function repaint() {
  ownPaint?.paint(ink.value?.firstChild, paintRanges(text.value, { off: off.value, marks: props.marks }).map((r) => ({ start: r.start, end: r.end, css: paintCss(r) })))
  sync()
}
// after the text behind is redrawn; the box changing size (its handle, the column's width) moves the text too
watch([text, off, () => props.marks], repaint, { flush: 'post' })
let resized = null
onMounted(() => {
  repaint()
  if (typeof ResizeObserver === 'undefined') return
  resized = new ResizeObserver(sync)
  resized.observe(area.value)
})
onBeforeUnmount(() => {
  ownPaint?.clear()
  resized?.disconnect()
})

function runStyle(r) {
  const m = r.mark >= 0 ? props.marks[r.mark] : null
  const s = {}
  if (m) s.backgroundColor = `color-mix(in srgb, ${m.color} 26%, transparent)`
  if (m) s.boxShadow = `inset 0 -2px 0 ${m.color}`
  return s
}
function runClass(r) {
  return [
    r.kind === 'header' && 'text-primary-hover',
    r.kind === 'sep' && 'text-muted',
    r.off && 'line-through opacity-45',
    r.mark >= 0 && 'rounded-[3px]',
  ]
}

// ---- autocomplete ------------------------------------------------------------------------------------------
const menu = ref([])
const pick = ref(0)
let word = null
function refresh() {
  const el = area.value
  if (!el || el.selectionStart !== el.selectionEnd) return (menu.value = [])
  word = wordAt(text.value, el.selectionStart)
  if (word.header || word.text.trim().length < 1) return (menu.value = [])
  menu.value = suggest(word.text, { list: props.tags, extra: props.extra, limit: 8 })
  pick.value = 0
}
async function accept(i = pick.value) {
  const s = menu.value[i]
  if (!s || !word) return
  const v = text.value
  let after = v.slice(word.end)
  const sep = /^[ \t]*,/.test(after) ? '' : ', '
  if (sep) after = after.replace(/^[ \t]+/, '')
  text.value = v.slice(0, word.start) + s.insert + sep + after
  const caret = word.start + s.insert.length + sep.length
  menu.value = []
  await nextTick()
  area.value.focus()
  area.value.setSelectionRange(caret, caret)
}
function onKey(e) {
  if (!menu.value.length || e.ctrlKey || e.metaKey || e.altKey) return
  if (e.key === 'ArrowDown') { pick.value = (pick.value + 1) % menu.value.length; e.preventDefault() }
  else if (e.key === 'ArrowUp') { pick.value = (pick.value - 1 + menu.value.length) % menu.value.length; e.preventDefault() }
  else if (e.key === 'Enter' || e.key === 'Tab') { accept(); e.preventDefault() }
  else if (e.key === 'Escape') { menu.value = []; e.preventDefault(); e.stopPropagation() }
}
const CAT_COLOR = { 0: 'var(--primary)', 1: '#e5484d', 3: '#a855f7', 4: '#30a46c', 5: '#f5a524' }

// ---- groups ------------------------------------------------------------------------------------------------
const isOn = (name) => !off.value.includes(name)
function setGroup(name, on) {
  off.value = on ? off.value.filter((n) => n !== name) : [...off.value, name]
}
// forget switches for groups that no longer exist
watch(groups, (g) => {
  const names = new Set(g.map((x) => x.name))
  if (off.value.some((n) => !names.has(n))) off.value = off.value.filter((n) => names.has(n))
})
</script>

<template>
  <div>
    <div class="relative rounded-xl border border-subtle bg-card focus-within:border-primary">
      <!-- the same text, drawn behind: must match the textarea's font, padding and wrapping exactly. The <br> ends it
           as a textarea ends its own text: a last line that is empty still takes a row. -->
      <div ref="back" aria-hidden="true"
           class="pointer-events-none absolute inset-0 overflow-hidden whitespace-pre-wrap break-words px-3 py-2 text-sm leading-relaxed text-fg [overflow-wrap:anywhere] [scrollbar-gutter:stable]">
        <template v-if="canPaint"><span ref="ink">{{ text }}</span><br></template>
        <template v-else><template v-for="(runs, i) in lines" :key="i"><span v-for="(r, j) in runs" :key="j" :class="runClass(r)" :style="runStyle(r)">{{ r.text }}</span>{{ i < lines.length - 1 ? '\n' : '​' }}</template></template>
      </div>
      <textarea ref="area" v-model="text" :rows="rows" :placeholder="placeholder" :aria-label="label" spellcheck="false"
                class="relative block w-full resize-y overflow-y-auto whitespace-pre-wrap break-words rounded-xl bg-transparent px-3 py-2 text-sm leading-relaxed text-transparent caret-[var(--text-primary)] outline-none [overflow-wrap:anywhere] [scrollbar-gutter:stable] placeholder:text-muted selection:bg-[color-mix(in_srgb,var(--primary)_30%,transparent)] selection:text-transparent"
                @scroll="sync" @input="refresh" @click="refresh" @keyup.left="refresh" @keyup.right="refresh" @keydown="onKey" @blur="menu = []" />
      <!-- suggestions -->
      <ul v-if="menu.length" class="absolute inset-x-0 top-full z-30 mt-1 max-h-72 overflow-y-auto rounded-lg border border-subtle bg-panel py-1 shadow-lg" role="listbox" :aria-label="`Tags for ${word?.text || ''}`">
        <li v-for="(s, i) in menu" :key="s.name + (s.source || '')" role="option" :aria-selected="i === pick"
            class="flex cursor-pointer items-center gap-2 px-2.5 py-1 text-[13px]" :class="i === pick ? 'bg-selected' : 'hover:bg-hover'"
            @mousedown.prevent="accept(i)" @mouseenter="pick = i">
          <span class="size-2 shrink-0 rounded-full" :style="{ background: s.color || CAT_COLOR[s.cat] || 'var(--text-muted)' }" />
          <span class="min-w-0 flex-1 truncate">{{ s.insert }}<span v-if="s.alias" class="text-muted"> ← {{ s.alias }}</span></span>
          <span class="shrink-0 text-[11px] text-muted tabular">{{ s.source || shortCount(s.count) }}</span>
          <span v-if="!s.source && s.cat" class="shrink-0 text-[10px] text-muted">{{ CATEGORY[s.cat] }}</span>
        </li>
        <li class="px-2.5 pt-1 text-[10px] text-muted">↑↓ choose · Enter or Tab adds · Esc closes</li>
      </ul>
    </div>

    <!-- groups -->
    <ul v-if="groups.length" class="mt-1.5 space-y-1" aria-label="Tag groups">
      <li v-for="g in groups" :key="g.name" class="flex items-center gap-2 rounded-lg border border-subtle bg-card px-2 py-1.5 text-xs" :class="!isOn(g.name) && 'opacity-60'">
        <button role="switch" :aria-checked="isOn(g.name)" :aria-label="`Group ${g.name} on`" :title="isOn(g.name) ? 'On: used. Click to leave this group out.' : 'Off: left out of the prompt. Click to use it.'"
                class="relative h-4 w-7 shrink-0 rounded-full transition-colors" :class="isOn(g.name) ? 'bg-primary' : 'bg-selected'" @click="setGroup(g.name, !isOn(g.name))">
          <span class="absolute top-0.5 size-3 rounded-full bg-white shadow transition-[left]" :class="isOn(g.name) ? 'left-[14px]' : 'left-0.5'" />
        </button>
        <span class="shrink-0 font-medium text-primary-hover">&lt;{{ g.name }}</span>
        <span class="min-w-0 flex-1 truncate text-fg2" :class="!isOn(g.name) && 'line-through'" :title="g.text">{{ g.text || '(empty)' }}</span>
        <span class="shrink-0 text-muted tabular">{{ g.tags }}</span>
      </li>
    </ul>
  </div>
</template>
