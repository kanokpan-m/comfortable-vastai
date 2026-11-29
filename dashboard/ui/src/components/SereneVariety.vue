<script setup>
// Variety across pictures: Serene's batch modifiers (serene.plan on the backend). Each picture of a press
// gets its own random tags from the pools, a seed far from the last one, its step of a sweep, a random shape.
import { computed, ref } from 'vue'
import { Plus, X, Shuffle } from '@lucide/vue'
import Toggle from './ui/Toggle.vue'
import { promptText } from '../lib/prompt'

const mods = defineModel({ type: Object, required: true }) // {on, pools, seedJump, sweep: {param, from, to}, shapes}
const props = defineProps({
  presets: { type: Array, default: () => [] },
  loras: { type: Array, default: () => [] }, // [{title}] in the order they are sent
  aspects: { type: Array, default: () => [] },
  detail: Boolean,
  canDenoise: Boolean,
  fam: { type: Object, default: null },
})

function addPool(list) {
  mods.value.pools.push(list
    ? { label: list.label, tags: list.tags.map(promptText).join(', '), pick: 1, pick_max: 1, on: true }
    : { label: '', tags: '', pick: 1, pick_max: 1, on: true })
  mods.value.on = true
}
defineExpose({ addPool })
const fromList = ref('')
function addFromList() {
  const l = props.presets.find((x) => x.id === fromList.value)
  if (l) addPool(l)
  fromList.value = ''
}
const count = (p) => String(p.tags || '').split(/[,\n]/).filter((t) => t.trim()).length

const sweeps = computed(() => [
  ...(props.fam?.fixed_sampling ? [] : [{ id: 'cfg', label: 'CFG', from: 3, to: 9 }, { id: 'steps', label: 'Steps', from: 12, to: 40 }]),
  ...(props.canDenoise ? [{ id: 'denoise', label: 'Change (start picture)', from: 0.3, to: 0.8 }] : []),
  ...(props.fam?.id === 'zimage' ? [{ id: 'shift', label: 'Shift', from: 1, to: 6 }] : []),
  ...(props.detail ? [{ id: 'detail', label: 'Face detailer strength', from: 0.2, to: 0.6 }] : []),
  ...props.loras.map((l, i) => ({ id: `lora:${i}`, label: `LoRA strength: ${l.title}`, from: 0, to: 1.2 })),
])
function setSweep(id) {
  const s = sweeps.value.find((x) => x.id === id)
  mods.value.sweep = s ? { param: id, from: s.from, to: s.to } : { param: '', from: null, to: null }
  if (s) mods.value.on = true
}
function toggleShape(a) {
  const i = mods.value.shapes.indexOf(a)
  if (i >= 0) mods.value.shapes.splice(i, 1)
  else mods.value.shapes.push(a)
}
</script>

<template>
  <div class="space-y-3 text-sm">
    <Toggle v-model="mods.on" label="Make each picture different" hint="When a press makes several pictures (Generate with more than 1, Ideate, Turbo)." />
    <div :class="!mods.on && 'pointer-events-none opacity-50'" class="space-y-3">
      <!-- random tags -->
      <div>
        <p class="mb-1 flex items-center gap-1.5 text-xs font-medium text-fg2"><Shuffle class="size-3.5" /> Random tags</p>
        <div v-for="(p, i) in mods.pools" :key="i" class="mb-1.5 rounded-lg bg-panel p-2" :class="p.on === false && 'opacity-60'">
          <div class="flex items-center gap-1.5">
            <button role="switch" :aria-checked="p.on !== false" :aria-label="`Pool ${p.label || i + 1} on`" class="relative h-4 w-7 shrink-0 rounded-full transition-colors"
                    :class="p.on === false ? 'bg-selected' : 'bg-primary'" @click="p.on = p.on === false">
              <span class="absolute top-0.5 size-3 rounded-full bg-white shadow transition-[left]" :class="p.on === false ? 'left-0.5' : 'left-[14px]'" />
            </button>
            <input v-model="p.label" class="h-6 min-w-0 flex-1 rounded border border-transparent bg-transparent px-1 text-xs font-medium hover:border-subtle focus:border-subtle" :placeholder="`Pool ${i + 1}`" aria-label="Pool name" />
            <label class="flex items-center gap-1 text-[11px] text-fg2">pick
              <input v-model.number="p.pick" type="number" min="0" :max="count(p)" class="h-6 w-10 rounded border border-subtle bg-card px-1 text-right tabular" aria-label="Fewest tags to pick" />
              to <input v-model.number="p.pick_max" type="number" :min="p.pick" :max="count(p)" class="h-6 w-10 rounded border border-subtle bg-card px-1 text-right tabular" aria-label="Most tags to pick" />
            </label>
            <button class="rounded p-0.5 text-fg2 hover:bg-hover hover:text-fg" :aria-label="`Remove pool ${p.label || i + 1}`" @click="mods.pools.splice(i, 1)"><X class="size-3.5" /></button>
          </div>
          <textarea v-model="p.tags" rows="2" spellcheck="false" class="mt-1 block w-full resize-y rounded-md border border-subtle bg-card px-2 py-1 text-xs leading-relaxed"
                    placeholder="red hair, blonde hair, black hair" :aria-label="`Tags of pool ${p.label || i + 1}`" />
          <p class="mt-0.5 text-[11px] text-muted">{{ count(p) }} tags; each picture gets {{ p.pick === p.pick_max || !p.pick_max ? p.pick : `${p.pick} to ${p.pick_max}` }} of them at random, added to the prompt.</p>
        </div>
        <div class="flex flex-wrap items-center gap-1.5">
          <button class="inline-flex h-7 items-center gap-1 rounded-md border border-subtle bg-panel px-2 text-xs hover:bg-hover" @click="addPool()"><Plus class="size-3.5" /> Empty pool</button>
          <select v-model="fromList" class="h-7 min-w-0 flex-1 rounded-md border border-subtle bg-panel px-1 text-xs" aria-label="Add a pool from a tag list" @change="addFromList">
            <option value="">Add a pool from a tag list…</option>
            <option v-for="l in presets" :key="l.id" :value="l.id">{{ l.group }} · {{ l.label }}{{ l.nsfw ? ' (18+)' : '' }}</option>
          </select>
        </div>
      </div>

      <Toggle v-model="mods.seedJump" label="Extreme seed jumper" hint="Each picture's seed lands billions away from the last one's, instead of one higher." />

      <!-- sweep -->
      <div>
        <p class="mb-1 text-xs font-medium text-fg2">Sweep a setting</p>
        <div class="flex flex-wrap items-center gap-1.5">
          <select :value="mods.sweep.param" class="h-7 min-w-0 flex-1 rounded-md border border-subtle bg-panel px-1 text-xs" aria-label="Setting to sweep" @change="setSweep($event.target.value)">
            <option value="">Off</option>
            <option v-for="s in sweeps" :key="s.id" :value="s.id">{{ s.label }}</option>
          </select>
          <template v-if="mods.sweep.param">
            <label class="flex items-center gap-1 text-[11px] text-fg2">from <input v-model.number="mods.sweep.from" type="number" step="0.05" class="h-7 w-16 rounded border border-subtle bg-card px-1 text-right tabular" aria-label="Sweep from" /></label>
            <label class="flex items-center gap-1 text-[11px] text-fg2">to <input v-model.number="mods.sweep.to" type="number" step="0.05" class="h-7 w-16 rounded border border-subtle bg-card px-1 text-right tabular" aria-label="Sweep to" /></label>
          </template>
        </div>
        <p v-if="mods.sweep.param" class="mt-0.5 text-[11px] text-muted">Spread evenly: the first picture gets “from”, the last “to”. Not used by Turbo.</p>
      </div>

      <!-- random shape -->
      <div>
        <p class="mb-1 text-xs font-medium text-fg2">Random shape</p>
        <div class="grid grid-cols-7 gap-1">
          <button v-for="a in aspects" :key="a" class="h-7 rounded-md border text-[11px]" :aria-pressed="mods.shapes.includes(a)"
                  :class="mods.shapes.includes(a) ? 'border-primary bg-primary-soft text-primary-hover' : 'border-subtle bg-panel text-fg2 hover:text-fg'" @click="toggleShape(a)">{{ a }}</button>
        </div>
        <p class="mt-0.5 text-[11px] text-muted">{{ mods.shapes.length ? 'Each picture gets one of these at random.' : 'Off: every picture has the shape set above.' }}</p>
      </div>

      <p class="text-[11px] text-muted">With any of these, each picture is its own job: a little slower than one batch, and each can be made again exactly (its seed and tags are saved in it). <b class="font-medium text-fg2">{red|blue}</b> in the prompt picks anew for every picture too. Turbo picks pool tags and shapes once per batch.</p>
    </div>
  </div>
</template>
