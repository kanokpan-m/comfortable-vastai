<script setup>
import { computed } from 'vue'
import { DialogRoot, DialogPortal, DialogOverlay, DialogContent, DialogTitle } from 'reka-ui'
import { onKeyStroke } from '@vueuse/core'
import { X, ChevronLeft, ChevronRight, Download, Check, Maximize2, ImagePlus, PencilLine, Images, RotateCcw, Copy, Layers, Wand2 } from '@lucide/vue'
import { useApp } from '../stores/app'
import { openRetouch } from '../lib/retouch'
import Btn from './ui/Btn.vue'
import Tag from './ui/Tag.vue'

// A Serene result, full size, with what to do next. items: tiles from SereneView ({ url, job, file }).
const index = defineModel('index', { type: Number, default: -1 })
const props = defineProps({
  items: { type: Array, default: () => [] },
  canUpscale: Boolean,
  canReference: Boolean,
  canEdit: Boolean,
  hasStart: Boolean,
})
const emit = defineEmits(['keep', 'upscale', 'use', 'settings', 'look', 'composite'])
const app = useApp()
const open = computed({ get: () => index.value >= 0, set: (v) => { if (!v) index.value = -1 } })
const it = computed(() => props.items[index.value])
const job = computed(() => it.value?.job || {})
const step = (d) => { if (open.value) index.value = Math.min(props.items.length - 1, Math.max(0, index.value + d)) }
onKeyStroke('ArrowLeft', () => step(-1))
onKeyStroke('ArrowRight', () => step(1))
const short = (n) => String(n || '').split('/').pop().replace(/\.(safetensors|ckpt|gguf|sft)$/, '')
const copy = (text, what) => navigator.clipboard?.writeText(String(text)).then(() => app.toast(`${what} copied`, 'success'))
const KIND = { ideate: 'idea', keep: 'kept', upscale: 'upscaled', generate: '' }
</script>

<template>
  <DialogRoot v-model:open="open">
    <DialogPortal>
      <DialogOverlay class="fixed inset-0 z-40 bg-black/90" />
      <DialogContent class="fixed inset-0 z-50 flex flex-col focus:outline-none lg:flex-row" aria-describedby="">
        <div class="relative flex min-h-0 flex-1 items-center justify-center p-2 sm:p-6" @click.self="open = false">
          <img v-if="it" :key="it.url" :src="it.url" :alt="job.prompt || 'Result'" class="max-h-full max-w-full rounded object-contain" />
          <button v-if="index > 0" class="absolute left-2 top-1/2 -translate-y-1/2 rounded-full bg-black/50 p-2 text-white hover:bg-black/70" aria-label="Previous" @click="step(-1)"><ChevronLeft class="size-5" /></button>
          <button v-if="index < items.length - 1" class="absolute right-2 top-1/2 -translate-y-1/2 rounded-full bg-black/50 p-2 text-white hover:bg-black/70" aria-label="Next" @click="step(1)"><ChevronRight class="size-5" /></button>
          <button class="absolute right-2 top-2 rounded-full bg-black/50 p-2 text-white hover:bg-black/70" aria-label="Close" @click="open = false"><X class="size-5" /></button>
        </div>

        <aside v-if="it" class="max-h-[50dvh] w-full shrink-0 overflow-y-auto border-t border-stroke bg-panel p-4 lg:max-h-none lg:w-[340px] lg:border-l lg:border-t-0">
          <div class="flex flex-wrap items-center gap-1.5">
            <DialogTitle class="text-sm font-medium">Result {{ index + 1 }} of {{ items.length }}</DialogTitle>
            <Tag v-if="job.draft" tone="warn">draft</Tag>
            <Tag v-else-if="KIND[job.kind]" tone="primary">{{ KIND[job.kind] }}</Tag>
          </div>
          <p class="mt-1 text-xs text-fg2 tabular">{{ job.width }} × {{ job.height }}<template v-if="job.seed != null"> · seed {{ job.seed }}</template></p>

          <div class="mt-3 grid grid-cols-2 gap-2">
            <Btn v-if="job.req?.image || hasStart" class="col-span-2" @click="emit('composite', it)"><Layers class="size-4" /> Paint composite</Btn>
            <Btn v-if="job.draft" variant="primary" class="col-span-2" @click="emit('keep', it)"><Check class="size-4" /> Keep: make it full quality</Btn>
            <template v-if="canUpscale && !job.draft">
              <Btn :variant="job.kind === 'upscale' ? 'secondary' : 'primary'" @click="emit('upscale', it, 1.5)"><Maximize2 class="size-4" /> Upscale ×1.5</Btn>
              <Btn @click="emit('upscale', it, 2)"><Maximize2 class="size-4" /> Upscale ×2</Btn>
            </template>
            <Btn v-if="!job.draft" class="col-span-2" title="Fix or redraw parts of it at full detail. This picture stays as it is." @click="openRetouch({ view: it.file.view })"><Wand2 class="size-4" /> Retouch in a new tab</Btn>
            <Btn size="sm" @click="emit('use', it, 'image')"><ImagePlus class="size-3.5" /> Start from this</Btn>
            <Btn v-if="canEdit" size="sm" @click="emit('use', it, 'edit')"><PencilLine class="size-3.5" /> Edit this</Btn>
            <Btn v-if="canReference" size="sm" @click="emit('use', it, 'reference')"><Images class="size-3.5" /> Use as reference</Btn>
            <Btn size="sm" @click="emit('settings', it)"><RotateCcw class="size-3.5" /> Use its settings</Btn>
            <Btn v-for="l in job.req?.loras || []" :key="l.name" size="sm" class="col-span-2" title="Its thumbnail, and the prompt put in when you add it" @click="emit('look', it, l)">
              <Layers class="size-3.5 shrink-0" /> <span class="truncate">Make this {{ short(l.name) }}'s look</span>
            </Btn>
            <Btn size="sm" as="a" :href="it.url" :download="it.file?.filename"><Download class="size-3.5" /> Save</Btn>
          </div>
          <p v-if="job.draft" class="mt-2 text-[11px] text-muted">A draft is decoded quickly and not saved. Keep makes the same picture again, properly decoded, and saves it.</p>

          <dl class="mt-5 space-y-3 text-xs">
            <div v-if="job.prompt">
              <dt class="mb-1 flex items-center justify-between font-medium text-fg2">Prompt
                <button class="flex items-center gap-1 text-primary-hover hover:underline" @click="copy(job.req?.prompt || job.prompt, 'Prompt')"><Copy class="size-3" /> Copy</button>
              </dt>
              <dd class="max-h-40 overflow-y-auto whitespace-pre-wrap rounded-md bg-card p-2.5 leading-relaxed">{{ job.req?.prompt || job.prompt }}</dd>
            </div>
            <div v-if="job.req?.model"><dt class="font-medium text-fg2">Model</dt><dd class="mt-0.5 break-all">{{ short(job.req.model) }}</dd></div>
            <div v-if="job.req?.loras?.length">
              <dt class="font-medium text-fg2">LoRAs</dt>
              <dd v-for="l in job.req.loras" :key="l.name" class="mt-0.5 flex justify-between gap-2"><span class="truncate">{{ short(l.name) }}</span><span class="tabular text-fg2">{{ l.strength }}</span></dd>
            </div>
            <div v-if="job.seed != null" class="flex items-center justify-between">
              <span><span class="font-medium text-fg2">Seed</span> <span class="tabular">{{ job.seed }}</span></span>
              <button class="flex items-center gap-1 text-primary-hover hover:underline" @click="copy(job.seed, 'Seed')"><Copy class="size-3" /> Copy</button>
            </div>
          </dl>
        </aside>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
