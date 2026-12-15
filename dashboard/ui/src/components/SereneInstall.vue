<script setup>
// Install here: what a Serene tool needs, as rows with an Install button, where the tool is (no trip to
// Suggested). One row per option of the tool; installed ones are left out unless `all`.
// Row logic: lib/tools.js; shared state and the ComfyUI restart: lib/sereneTools.js; server: serene_tools.py.
import { computed } from 'vue'
import { Download, LoaderCircle, RotateCw } from '@lucide/vue'
import { ACTIVE, useApp } from '../stores/app'
import { toolRows } from '../lib/tools'
import { installTool, restartComfy, toolState } from '../lib/sereneTools'
import Btn from './ui/Btn.vue'
import Bar from './ui/Bar.vue'

const props = defineProps({
  tool: { type: String, required: true }, // a key of /api/serene/tools: detail, pose, control:sdxl, ...
  all: Boolean,                            // show installed options too
  only: { type: Array, default: null },    // these option ids only
})
const app = useApp()
const rows = computed(() => toolRows(toolState.tools, props.tool, app.downloads, ACTIVE, toolState, props.all)
  .filter((r) => !props.only || props.only.includes(r.id)))
const id = (r) => `${props.tool}/${r.id}`
const busy = computed(() => !!(app.comfy?.running || app.comfy?.queue_remaining))
// installed from here, never restarted for it, nothing running: the restart comes by itself (lib/sereneTools.js)
const byItself = (r) => r.asked && !r.tried && !busy.value
function restart(r) {
  if (busy.value && !confirm('A job is running or waiting. Restarting ComfyUI now stops it. Restart anyway?')) return
  restartComfy([id(r)], 'About half a minute.')
}
</script>

<template>
  <p v-if="!toolState.tools" class="flex items-center gap-1.5 text-xs text-fg2"><LoaderCircle class="size-3.5 animate-spin" /> Looking up what to install…</p>
  <ul v-else-if="rows.length" class="space-y-1.5">
    <li v-for="r in rows" :key="r.id" class="rounded-lg border border-subtle bg-panel p-2 text-xs">
      <div class="flex items-start gap-2">
        <span class="min-w-0 flex-1">
          <span class="block font-medium text-fg">{{ r.title }}</span>
          <span v-if="r.note" class="line-clamp-2 text-muted" :title="r.note">{{ r.note }}</span>
        </span>
        <span v-if="r.state === 'ready'" class="shrink-0 text-fg2">Installed</span>
        <Btn v-else-if="r.state === 'idle'" size="sm" variant="primary" class="shrink-0" :loading="!!toolState.busy[id(r)]" :disabled="!r.can"
             :aria-label="`Install ${r.title}`" @click="installTool(tool, r.id)">
          <Download v-if="!toolState.busy[id(r)]" class="size-3.5" /> {{ r.error ? 'Try again' : 'Install' }}<span v-if="r.size" class="opacity-80">· {{ r.size }}</span>
        </Btn>
        <Btn v-else-if="r.state === 'restart' && !byItself(r)" size="sm" class="shrink-0" @click="restart(r)"><RotateCw class="size-3.5" /> Restart ComfyUI</Btn>
        <LoaderCircle v-else class="mt-0.5 size-4 shrink-0 animate-spin text-fg2" />
      </div>
      <template v-if="r.state === 'downloading'">
        <Bar class="mt-1.5" :value="r.percent" :label="`Downloading ${r.title}`" />
        <p class="mt-1 text-fg2">{{ r.status }}<template v-if="r.nodes">. Its nodes are installed next, then ComfyUI restarts by itself.</template></p>
      </template>
      <p v-else-if="r.state === 'nodes'" class="mt-1 text-fg2">Installing its nodes into ComfyUI. ComfyUI restarts by itself when they are in.</p>
      <p v-else-if="r.state === 'starting'" class="mt-1 text-fg2">ComfyUI is restarting to load its nodes: about half a minute.</p>
      <p v-else-if="r.state === 'restart'" class="mt-1" :class="r.tried ? 'text-warn' : 'text-fg2'">
        <template v-if="r.tried">Installed, but ComfyUI still doesn't show its nodes after a restart. Try once more; if it stays, its log says why.</template>
        <template v-else-if="byItself(r)">Installed. Restarting ComfyUI to load its nodes…</template>
        <template v-else-if="r.asked">Installed. ComfyUI restarts by itself to load its nodes when the jobs are done, or restart it now.</template>
        <template v-else>Installed. ComfyUI has to restart once to load its nodes: about half a minute.</template>
      </p>
      <p v-else-if="r.state === 'idle' && r.nodes && r.can && !r.error" class="mt-1 text-muted">Also installs {{ r.nodes }} node pack{{ r.nodes > 1 ? 's' : '' }}: ComfyUI restarts once, by itself, when nothing is running.</p>
      <p v-if="r.why" class="mt-1 text-warn">{{ r.why }}</p>
      <p v-if="r.error" class="mt-1 text-danger-hover">{{ r.error }}</p>
    </li>
  </ul>
</template>
