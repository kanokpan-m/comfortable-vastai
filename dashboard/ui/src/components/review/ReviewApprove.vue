<script setup>
import { ref, watch } from 'vue'
import { BadgeCheck, CircleAlert, TriangleAlert, LoaderCircle, Copy } from '@lucide/vue'
import { reviewApi } from '../../lib/review'
import { useApp } from '../../stores/app'
import Modal from '../ui/Modal.vue'
import Btn from '../ui/Btn.vue'

// Approve: write the bundle with the review applied and record its hash. A training run pinned to that
// bundle_sha256 trains on exactly this and refuses anything else.
const open = defineModel('open', { type: Boolean, default: false })
const props = defineProps({ d: String })
const emit = defineEmits(['approved'])
const app = useApp()
const status = ref(null)
const error = ref('')
const busy = ref(false)
const result = ref(null)

async function load() {
  status.value = null
  result.value = null
  error.value = ''
  try {
    status.value = await reviewApi.status(props.d)
    emit('approved', status.value)
  } catch (e) {
    error.value = e.message
  }
}
watch(open, (v) => v && load())

async function approve() {
  busy.value = true
  try {
    result.value = await reviewApi.approve(props.d, status.value.bundle_sha256)
    status.value = await reviewApi.status(props.d)
    emit('approved', status.value)
    app.toast('Approved: the bundle is written', 'success')
  } catch (e) {
    if (e.data?.refresh) await load()
    error.value = e.message
  } finally {
    busy.value = false
  }
}
const copy = (t) => navigator.clipboard?.writeText(t).then(() => app.toast('Copied', 'success'))
</script>

<template>
  <Modal v-model:open="open" title="Approve this dataset" description="Writes the training bundle with your decisions applied and records its hash.">
    <p v-if="!status && !error" class="flex items-center gap-2 text-sm text-fg2"><LoaderCircle class="size-4 animate-spin" /> Hashing the dataset…</p>
    <p v-if="error" class="mb-3 flex items-start gap-2 text-sm text-danger-hover"><CircleAlert class="mt-0.5 size-4 shrink-0" /> {{ error }}</p>
    <template v-if="status">
      <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
        <template v-for="(n, sub) in status.counts" :key="sub"><dt class="text-fg2">{{ sub }}</dt><dd class="tabular">{{ n }} pictures</dd></template>
        <dt class="text-fg2">Decisions</dt>
        <dd>{{ status.accepted }} kept · {{ status.rejected }} rejected · {{ status.undecided }} undecided (kept) · {{ status.edited }} captions edited</dd>
      </dl>
      <ul v-if="status.problems.length" class="mt-3 space-y-1 text-xs text-danger-hover">
        <li v-for="p in status.problems" :key="p" class="flex gap-1.5"><CircleAlert class="size-3.5 shrink-0" /> {{ p }}</li>
      </ul>
      <ul v-if="status.warnings.length" class="mt-3 max-h-32 space-y-1 overflow-y-auto text-xs text-warn">
        <li v-for="w in status.warnings" :key="w" class="flex gap-1.5"><TriangleAlert class="size-3.5 shrink-0" /> {{ w }}</li>
      </ul>
      <div class="mt-3 rounded-lg bg-card p-3 text-xs">
        <p class="text-fg2">bundle_sha256 of what would be approved</p>
        <p class="mt-0.5 flex items-center gap-1 break-all font-mono">{{ status.bundle_sha256 }}
          <button class="shrink-0 text-muted hover:text-fg" aria-label="Copy the hash" @click="copy(status.bundle_sha256)"><Copy class="size-3.5" /></button></p>
        <p v-if="status.approved" class="mt-2 flex items-center gap-1 text-ok"><BadgeCheck class="size-4" /> Approved: {{ status.approval.zip }}, {{ status.approval.approved_at }}</p>
        <p v-else-if="status.approval_stale" class="mt-2 text-warn">The last approval ({{ status.approval.approved_at }}) no longer matches: decisions or files changed since. Approve again to write the new bundle.</p>
        <p v-else-if="status.approval && status.zip_ok === false" class="mt-2 text-warn">The approved zip is missing or changed on disk. Approve again to write it.</p>
      </div>
      <div v-if="result || status.approved" class="mt-3 rounded-lg border border-subtle p-3 text-xs">
        <p class="font-medium">Next: train on exactly this</p>
        <p class="mt-1 text-fg2">Upload <span class="font-mono">{{ (result || status.approval).zip }}</span> (in the dataset folder) as bundle
          <span class="font-mono">{{ status.name }}</span>, and start the run with <span class="font-mono">bundle_sha256</span> set to the hash above. The trainer refuses the run if anything differs.</p>
      </div>
    </template>
    <template #footer>
      <Btn variant="ghost" @click="open = false">Close</Btn>
      <Btn v-if="status && !status.approved" variant="primary" :disabled="!!status.problems.length" :loading="busy" @click="approve">
        <BadgeCheck class="size-4" /> Approve and write the bundle
      </Btn>
    </template>
  </Modal>
</template>
