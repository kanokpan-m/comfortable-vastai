<script setup>
import { computed, ref, watch } from 'vue'
import { Search, Check, Plus } from '@lucide/vue'
import Modal from './ui/Modal.vue'
import Btn from './ui/Btn.vue'
import Tag from './ui/Tag.vue'
import ModelThumb from './ModelThumb.vue'

// The model or LoRA picker of Serene: the same preview cards as the Library, with search. `multiple`
// (LoRAs) keeps it open and toggles each card; otherwise a tap picks and closes.
// items: [{ name, title, sub, category, item (library record or null), group?, fits? (true/false/null) }]
const open = defineModel('open', { type: Boolean, default: false })
const props = defineProps({
  title: String,
  description: String,
  items: { type: Array, default: () => [] },
  selected: { type: Array, default: () => [] }, // names
  multiple: Boolean,
  empty: { type: String, default: 'Nothing installed yet.' },
})
const emit = defineEmits(['pick', 'toggle'])
const q = ref('')
watch(open, (v) => { if (v) q.value = '' })
const shown = computed(() => {
  const ql = q.value.trim().toLowerCase()
  const list = props.items.filter((i) => !ql || `${i.title} ${i.sub} ${i.name}`.toLowerCase().includes(ql))
  const groups = {}
  for (const i of list) (groups[i.group || ''] ||= []).push(i)
  for (const g of Object.values(groups)) g.sort((a, b) => (b.fits === true) - (a.fits === true) || a.title.localeCompare(b.title))
  return Object.entries(groups)
})
const isOn = (i) => props.selected.includes(i.name)
function tap(i) {
  if (props.multiple) emit('toggle', i)
  else { emit('pick', i); open.value = false }
}
</script>

<template>
  <Modal v-model:open="open" :title="title" :description="description" wide>
    <div class="sticky -top-4 z-10 -mx-5 -mt-4 mb-3 border-b border-stroke bg-panel px-5 py-3">
      <label class="flex h-9 items-center gap-2 rounded-md border border-subtle bg-card px-3 focus-within:border-primary">
        <Search class="size-4 text-muted" />
        <input v-model="q" placeholder="Search by name, base model or file" class="min-w-0 flex-1 bg-transparent text-sm outline-none" aria-label="Search" />
      </label>
    </div>
    <p v-if="!shown.length" class="py-8 text-center text-sm text-fg2">{{ q ? 'Nothing matches.' : empty }} <slot name="empty" /></p>
    <section v-for="[group, list] in shown" :key="group" class="mb-4">
      <p v-if="group" class="mb-2 text-xs font-medium uppercase tracking-wide text-muted">{{ group }}</p>
      <ul class="grid grid-cols-2 gap-2 sm:grid-cols-[repeat(auto-fill,minmax(140px,1fr))]">
        <li v-for="i in list" :key="i.name">
          <button
            class="group flex w-full flex-col overflow-hidden rounded-xl border bg-panel text-left transition-colors"
            :class="isOn(i) ? 'border-primary ring-1 ring-primary' : 'border-subtle hover:border-border'"
            :aria-pressed="multiple ? isOn(i) : undefined" @click="tap(i)"
          >
            <ModelThumb :src="i.picture || i.item?.preview" :mature="i.picture ? i.mature : i.item?.preview_mature" :category="i.category" :alt="i.title" :item="i.item || { name: i.title }" :width="300" class="aspect-[4/5] w-full">
              <div class="absolute inset-x-0 top-0 flex justify-between p-1.5">
                <Tag v-if="i.fits === false" tone="warn" class="backdrop-blur">other base</Tag><span v-else />
                <span v-if="multiple" class="flex size-6 items-center justify-center rounded-full border backdrop-blur"
                      :class="isOn(i) ? 'border-primary bg-primary text-white' : 'border-white/40 bg-black/50 text-white'">
                  <Check v-if="isOn(i)" class="size-3.5" /><Plus v-else class="size-3.5" />
                </span>
              </div>
            </ModelThumb>
            <span class="px-2 pb-2 pt-1.5">
              <span class="line-clamp-2 text-[13px] font-medium leading-snug" :title="i.title">{{ i.title }}</span>
              <span class="mt-0.5 block truncate text-[11px] text-muted" :title="i.name">{{ i.sub }}</span>
            </span>
          </button>
        </li>
      </ul>
    </section>
    <template v-if="multiple" #footer>
      <span class="mr-auto text-xs text-fg2">{{ selected.length }} selected</span>
      <Btn variant="primary" @click="open = false">Done</Btn>
    </template>
  </Modal>
</template>
