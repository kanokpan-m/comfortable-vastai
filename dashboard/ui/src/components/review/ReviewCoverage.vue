<script setup>
import { computed, ref } from 'vue'
import { coverage } from '../../lib/review'
import Modal from '../ui/Modal.vue'

// Pictures per camera angle x framing (and look), counting only what would be trained on. Empty and thin
// cells are where the LoRA will guess.
const open = defineModel('open', { type: Boolean, default: false })
const props = defineProps({ items: Array, training: Array })
const emit = defineEmits(['pick'])
const look = ref('')
const scope = ref('training')
const thin = ref(3)
const looks = computed(() => [...new Set(props.items.map((i) => i.look).filter(Boolean))].sort())
const cov = computed(() => coverage(props.items, { look: look.value, training: scope.value === 'training' ? props.training : null }))
const tone = (n) => (!n ? 'bg-[color-mix(in_srgb,var(--destructive-hover)_22%,transparent)] text-danger-hover'
  : n < thin.value ? 'bg-[color-mix(in_srgb,var(--warning)_18%,transparent)] text-warn' : 'bg-hover text-fg')
const flagged = computed(() => {
  let e = 0; let t = 0
  for (const a of cov.value.angles) for (const f of cov.value.framings) {
    const n = cov.value.cells[`${a}|${f}`] || 0
    if (!n) e++; else if (n < thin.value) t++
  }
  return { empty: e, thin: t }
})
const lookSplit = (a, f) => Object.entries(cov.value.looks[`${a}|${f}`] || {}).map(([k, n]) => `${k} ${n}`).join(', ')
const ELEV = ['below', 'level', 'above']
</script>

<template>
  <Modal v-model:open="open" title="Coverage" description="Kept pictures (rejected ones left out) by camera angle and framing. Tap a cell to see its pictures." wide>
    <div class="mb-3 flex flex-wrap items-end gap-3 text-xs">
      <label>Look
        <select v-model="look" class="ml-1 h-7 rounded-md border border-subtle bg-card px-2">
          <option value="">all</option><option v-for="l in looks" :key="l" :value="l">{{ l }}</option>
        </select>
      </label>
      <label>Pictures
        <select v-model="scope" class="ml-1 h-7 rounded-md border border-subtle bg-card px-2">
          <option value="training">training subsets</option><option value="all">with validation</option>
        </select>
      </label>
      <label>Thin below
        <input v-model.number="thin" type="number" min="1" max="20" class="ml-1 h-7 w-14 rounded-md border border-subtle bg-card px-2" />
      </label>
      <span class="ml-auto text-fg2">{{ cov.total }} pictures · <span class="text-danger-hover">{{ flagged.empty }} empty</span> · <span class="text-warn">{{ flagged.thin }} thin</span></span>
    </div>
    <div class="overflow-x-auto">
      <table class="w-full border-separate border-spacing-0.5 text-center text-xs">
        <thead>
          <tr><th class="text-left font-normal text-muted">angle \ framing</th><th v-for="fr in cov.framings" :key="fr" class="font-medium">{{ fr }}</th><th class="font-normal text-muted">all</th></tr>
        </thead>
        <tbody>
          <tr v-for="a in cov.angles" :key="a">
            <th class="whitespace-nowrap pr-2 text-left font-medium">{{ a }}</th>
            <td v-for="fr in cov.framings" :key="fr" class="p-0">
              <button class="h-9 w-full min-w-12 rounded tabular" :class="tone(cov.cells[`${a}|${fr}`])" :title="lookSplit(a, fr) || 'none'"
                      @click="emit('pick', { angle: a, framing: fr, look })">{{ cov.cells[`${a}|${fr}`] || 0 }}</button>
            </td>
            <td class="tabular text-fg2">{{ cov.framings.reduce((s, fr) => s + (cov.cells[`${a}|${fr}`] || 0), 0) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <h3 class="mb-1 mt-4 text-sm font-semibold">Angle x elevation</h3>
    <div class="overflow-x-auto">
      <table class="w-full border-separate border-spacing-0.5 text-center text-xs">
        <thead><tr><th class="text-left font-normal text-muted">elevation \ angle</th><th v-for="a in cov.angles" :key="a" class="font-medium">{{ a }}</th></tr></thead>
        <tbody>
          <tr v-for="e in ELEV" :key="e">
            <th class="pr-2 text-left font-medium">{{ e }}</th>
            <td v-for="a in cov.angles" :key="a"><span class="block rounded py-1.5 tabular" :class="tone(cov.elevation[`${a}|${e}`])">{{ cov.elevation[`${a}|${e}`] || 0 }}</span></td>
          </tr>
        </tbody>
      </table>
    </div>
    <p class="mt-3 text-[11px] text-muted">Angle is the camera's azimuth in 45° sectors (0° = in front of the character, the sign as the renderer records it). Below −10° / above +10° elevation counts as below / above. Close-ups from the closeups subset are framed by the piece they show.</p>
  </Modal>
</template>
