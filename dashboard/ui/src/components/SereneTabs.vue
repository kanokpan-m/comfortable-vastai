<script setup>
import { nextTick, ref, watch } from 'vue'
import { onKeyStroke, useResizeObserver } from '@vueuse/core'
import {
  ContextMenuRoot, ContextMenuTrigger, ContextMenuPortal, ContextMenuContent, ContextMenuItem, ContextMenuSeparator,
  DropdownMenuRoot, DropdownMenuTrigger, DropdownMenuPortal, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator,
} from 'reka-ui'
import {
  ArrowLeft, ArrowRight, ChevronDown, ChevronLeft, ChevronRight, Copy, GripVertical, LoaderCircle, PencilLine,
  Plus, Sparkles, TextCursorInput, X,
} from '@lucide/vue'
import { useTabDrag } from '../lib/useTabDrag'

const props = defineProps({
  tabs: { type: Array, default: () => [] },
  active: { type: String, default: '' },
})
const emit = defineEmits(['pick', 'add', 'copy', 'close', 'closeOthers', 'closeAfter', 'rename', 'move'])
const strip = ref(null), area = ref(null)
const overflow = ref(false), atStart = ref(true), atEnd = ref(true)
const renaming = ref(''), text = ref('')
const { drag, start, update, finish, cancel, offset, wasDragged } = useTabDrag(strip, move)

function edges() {
  const el = strip.value
  if (!el) return
  atStart.value = el.scrollLeft < 1
  atEnd.value = el.scrollLeft + el.clientWidth >= el.scrollWidth - 1
}
function measure() {
  // Compare against the space before reserving room for the scroll arrows.
  if (!strip.value || !area.value || drag.value) return
  overflow.value = strip.value.scrollWidth > area.value.clientWidth + 1
  edges()
}
function reveal(id, focus = false) {
  const index = props.tabs.findIndex((t) => t.id === id)
  const tab = strip.value?.children[index]
  if (!tab) return
  tab.scrollIntoView({ block: 'nearest', inline: 'nearest' })
  if (focus) tab.focus({ preventScroll: true })
}
useResizeObserver([area, strip], () => {
  measure()
  if (!drag.value) reveal(renaming.value || props.active)
})
watch([() => props.active, () => props.tabs.length], async () => {
  cancel()
  await nextTick()
  measure()
  await nextTick()
  reveal(props.active)
}, { immediate: true, flush: 'post' })

function wheel(e) {
  if (!overflow.value || e.ctrlKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return
  const el = strip.value
  const before = el.scrollLeft
  el.scrollLeft += e.deltaY * (e.deltaMode === 1 ? 24 : 1)
  if (before !== el.scrollLeft) e.preventDefault()
}
function scroll(direction) {
  strip.value.scrollBy({ left: direction * strip.value.clientWidth * 0.8, behavior: 'smooth' })
}
function startRename(t) {
  if (!t || drag.value) return
  text.value = t.label
  renaming.value = t.id
  nextTick(() => reveal(t.id))
}
function endRename(keep, focus = false) {
  const id = renaming.value
  if (!id) return
  renaming.value = ''
  if (keep) emit('rename', id, text.value.trim())
  if (focus) nextTick(() => reveal(id, true))
}
function move(id, to) {
  const target = props.tabs[to]
  if (!target || target.id === id) return
  emit('move', id, target.id)
  nextTick(() => reveal(id, true))
}
function keydown(e, t, i) {
  if (e.altKey || e.ctrlKey || e.metaKey) return
  const dir = e.key === 'ArrowLeft' ? -1 : e.key === 'ArrowRight' ? 1 : 0
  if (e.key === 'F2') startRename(t)
  else if (e.key === 'Enter' || e.key === ' ') emit('pick', t.id)
  else if (e.key === 'Delete') { if (!e.repeat) emit('close', t.id) }
  else if (dir && e.shiftKey) move(t.id, i + dir)
  else if (dir || e.key === 'Home' || e.key === 'End') {
    const count = props.tabs.length
    const next = props.tabs[dir ? (i + dir + count) % count : e.key === 'Home' ? 0 : count - 1]
    emit('pick', next.id)
    nextTick(() => reveal(next.id, true))
  } else return
  e.preventDefault()
  e.stopPropagation()
}
onKeyStroke('Escape', () => cancel())
function actions(id) {
  const i = props.tabs.findIndex((t) => t.id === id)
  const right = i < props.tabs.length - 1
  return [
    { label: 'Rename', icon: TextCursorInput, key: 'F2', run: () => nextTick(() => startRename(props.tabs[i])) },
    { label: 'Duplicate', icon: Copy, run: () => emit('copy', id) },
    i > 0 && { label: 'Move left', icon: ArrowLeft, key: 'Shift+←', run: () => move(id, i - 1) },
    right && { label: 'Move right', icon: ArrowRight, key: 'Shift+→', run: () => move(id, i + 1) },
    { label: 'Close', icon: X, run: () => emit('close', id) },
    props.tabs.length > 1 && { label: 'Close other tabs', run: () => emit('closeOthers', id) },
    right && { label: 'Close tabs to the right', run: () => emit('closeAfter', id) },
  ].filter(Boolean)
}
const ITEM = 'flex h-8 cursor-pointer select-none items-center gap-2 rounded px-2 text-sm text-fg outline-none data-[highlighted]:bg-hover'
const KEYS = 'ml-auto pl-3 text-[11px] text-muted tabular'
const TOOL = 'flex size-8 shrink-0 items-center justify-center rounded-md text-fg2 hover:bg-hover hover:text-fg disabled:pointer-events-none disabled:opacity-30'
</script>

<template>
  <div class="flex w-full min-w-0 items-center gap-1 border-b border-stroke bg-panel px-2 py-1.5">
    <div ref="area" class="flex min-w-0 flex-1 items-center">
      <button v-if="overflow" :disabled="atStart" :class="TOOL" aria-label="Scroll tabs left" @click="scroll(-1)"><ChevronLeft class="size-4" /></button>
      <div ref="strip" class="flex min-w-0 flex-1 gap-1 overflow-x-auto overscroll-x-contain [scrollbar-width:none]" role="tablist" aria-label="Setups"
           @wheel="wheel" @scroll="edges" @dragstart.prevent>
        <ContextMenuRoot v-for="(t, i) in tabs" :key="t.id">
          <ContextMenuTrigger as-child>
            <div role="tab" :tabindex="t.id === active ? 0 : -1" :aria-selected="t.id === active" :aria-label="t.label"
                 class="group/tab relative flex h-10 min-w-[min(172px,100%)] flex-1 cursor-grab select-none items-center gap-1 rounded-lg border pl-1.5 pr-1 text-[13px] outline-none focus-visible:border-primary"
                 :class="[t.id === active ? 'border-primary/40 bg-selected font-medium text-fg' : 'border-subtle bg-card text-fg2 hover:bg-hover hover:text-fg',
                          drag?.id === t.id ? 'z-10 cursor-grabbing border-primary bg-primary-soft shadow-md' : drag && 'motion-safe:transition-transform motion-safe:duration-150']"
                 :style="offset(i)" :title="[t.label, t.hint, 'Drag to move', 'Double-click to rename', i < 9 && 'Alt+' + (i + 1)].filter(Boolean).join(' · ')"
                 @pointerdown="!renaming && start($event, t.id, i)" @pointermove="update" @pointerup="finish" @pointercancel="cancel" @lostpointercapture="cancel"
                 @click="!wasDragged() && emit('pick', t.id)" @keydown.self="keydown($event, t, i)" @dblclick="!wasDragged() && startRename(t)"
                 @mousedown.middle.prevent @auxclick="$event.button === 1 && emit('close', t.id)">
              <span data-grip class="relative flex size-7 shrink-0 touch-none items-center justify-center overflow-hidden rounded-md bg-hover"
                    title="Drag to move this tab">
                <img v-if="t.thumb" :src="t.thumb" alt="" loading="lazy" draggable="false" class="size-full object-cover" />
                <component v-else :is="t.edit ? PencilLine : Sparkles" class="size-3.5" :class="t.id === active && 'text-primary-hover'" />
                <span v-if="t.waiting" class="absolute inset-0 flex items-center justify-center bg-black/55"><LoaderCircle class="size-3.5 animate-spin text-white" aria-label="Making pictures" /></span>
                <span v-else class="absolute inset-0 hidden items-center justify-center bg-panel group-hover/tab:flex"><GripVertical class="size-4" /></span>
              </span>
              <input v-if="renaming === t.id" v-model="text" maxlength="40" aria-label="Tab name" placeholder="Auto name"
                     class="h-7 min-w-0 flex-1 rounded border border-primary bg-panel px-1.5 text-[13px] font-normal text-fg outline-none"
                     @vue:mounted="({ el }) => { el.focus(); el.select() }" @click.stop @dblclick.stop @keydown.stop
                     @keydown.enter="!$event.isComposing && endRename(true, true)" @keydown.esc="endRename(false, true)" @blur="endRename(true)" />
              <template v-else>
                <span class="min-w-0 flex-1 truncate">{{ t.label }}</span>
                <span v-if="t.waiting" class="shrink-0 rounded bg-primary-soft px-1 text-[10px] font-medium text-primary-hover tabular" :title="t.waiting + ' still to make'">{{ t.waiting }}</span>
                <button v-if="t.id === active" class="shrink-0 cursor-pointer rounded p-1 text-fg2 hover:bg-hover hover:text-fg"
                        aria-label="Rename tab" title="Rename tab (F2)" @click.stop="startRename(t)" @dblclick.stop>
                  <PencilLine class="size-3.5" />
                </button>
                <button class="shrink-0 cursor-pointer rounded p-1 text-fg2 hover:bg-hover hover:text-fg"
                        :aria-label="'Close ' + t.label" title="Close tab (Alt+W)" @click.stop="emit('close', t.id)" @dblclick.stop>
                  <X class="size-3.5" />
                </button>
              </template>
            </div>
          </ContextMenuTrigger>
          <ContextMenuPortal>
            <ContextMenuContent class="z-[60] min-w-52 rounded-md border border-subtle bg-panel p-1 shadow-xl" @close-auto-focus.prevent>
              <template v-for="a in actions(t.id)" :key="a.label">
                <ContextMenuSeparator v-if="a.label === 'Close'" class="my-1 h-px bg-stroke" />
                <ContextMenuItem :class="ITEM" @select="a.run">
                  <component v-if="a.icon" :is="a.icon" class="size-4 opacity-80" /><span v-else class="size-4" />
                  {{ a.label }} <span v-if="a.key" :class="KEYS">{{ a.key }}</span>
                </ContextMenuItem>
              </template>
            </ContextMenuContent>
          </ContextMenuPortal>
        </ContextMenuRoot>
      </div>
      <button v-if="overflow" :disabled="atEnd" :class="TOOL" aria-label="Scroll tabs right" @click="scroll(1)"><ChevronRight class="size-4" /></button>
    </div>

    <button :class="TOOL" aria-label="New tab" title="New setup (Alt+T)" @click="emit('add')"><Plus class="size-[18px]" /></button>
    <button class="max-sm:hidden" :class="TOOL" aria-label="Duplicate this tab" title="Duplicate this tab" @click="emit('copy', active)"><Copy class="size-4" /></button>
    <DropdownMenuRoot>
      <DropdownMenuTrigger class="flex h-8 shrink-0 items-center gap-1 rounded-md px-1.5 text-xs text-fg2 tabular hover:bg-hover hover:text-fg" aria-label="All tabs" title="All tabs and tab actions">
        {{ tabs.length }} <ChevronDown class="size-3.5" />
      </DropdownMenuTrigger>
      <DropdownMenuPortal>
        <DropdownMenuContent align="end" :side-offset="4" class="z-[60] max-h-[75dvh] w-72 max-w-[95vw] overflow-y-auto rounded-md border border-subtle bg-panel p-1 shadow-xl" @close-auto-focus.prevent>
          <div class="max-h-[35dvh] overflow-y-auto">
            <DropdownMenuItem v-for="(t, i) in tabs" :key="t.id" class="h-10" :class="[ITEM, t.id === active && 'bg-selected font-medium']" @select="emit('pick', t.id); reveal(t.id)">
              <span class="flex size-7 shrink-0 items-center justify-center overflow-hidden rounded-md bg-hover">
                <img v-if="t.thumb" :src="t.thumb" alt="" loading="lazy" class="size-full object-cover" />
                <component v-else :is="t.edit ? PencilLine : Sparkles" class="size-3.5 opacity-70" />
              </span>
              <span class="min-w-0 flex-1">
                <span class="block truncate">{{ t.label }}</span>
                <span v-if="t.hint && t.hint !== t.label" class="block truncate text-[11px] font-normal text-muted">{{ t.hint }}</span>
              </span>
              <LoaderCircle v-if="t.waiting" class="size-3.5 shrink-0 animate-spin text-primary-hover" />
              <span v-if="i < 9" :class="KEYS">Alt+{{ i + 1 }}</span>
            </DropdownMenuItem>
          </div>
          <DropdownMenuSeparator class="my-1 h-px bg-stroke" />
          <DropdownMenuItem :class="ITEM" @select="emit('add')"><Plus class="size-4 opacity-80" /> New tab <span :class="KEYS">Alt+T</span></DropdownMenuItem>
          <template v-for="a in actions(active)" :key="a.label">
            <DropdownMenuSeparator v-if="a.label === 'Close'" class="my-1 h-px bg-stroke" />
            <DropdownMenuItem :class="ITEM" @select="a.run">
              <component v-if="a.icon" :is="a.icon" class="size-4 opacity-80" /><span v-else class="size-4" />
              {{ a.label }} <span v-if="a.key" :class="KEYS">{{ a.key }}</span>
            </DropdownMenuItem>
          </template>
        </DropdownMenuContent>
      </DropdownMenuPortal>
    </DropdownMenuRoot>
  </div>
</template>
