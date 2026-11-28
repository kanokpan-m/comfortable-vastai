<script setup>
import { nextTick, ref, watch } from 'vue'
import { Eraser, Paintbrush, Trash2 } from '@lucide/vue'
import Modal from './ui/Modal.vue'
import Btn from './ui/Btn.vue'

// Paint over the part of a picture to redraw. Gives back a PNG the size of the picture: white where
// painted, black elsewhere (what ComfyUI reads as a mask).
const open = defineModel('open', { type: Boolean, default: false })
const props = defineProps({ src: String })
const emit = defineEmits(['done'])

const canvas = ref(null)
const size = ref(48)
const erase = ref(false)
const dims = ref({ w: 0, h: 0 })
const painted = ref(false)
let ctx = null
let last = null

watch(open, async (v) => {
  if (!v || !props.src) return
  const img = new Image()
  img.onload = async () => {
    const scale = Math.min(1, 1536 / Math.max(img.naturalWidth, img.naturalHeight))
    dims.value = { w: Math.round(img.naturalWidth * scale), h: Math.round(img.naturalHeight * scale) }
    await nextTick()
    ctx = canvas.value.getContext('2d')
    ctx.clearRect(0, 0, dims.value.w, dims.value.h)
    painted.value = false
  }
  img.src = props.src
})

function point(e) {
  const r = canvas.value.getBoundingClientRect()
  return { x: ((e.clientX - r.left) / r.width) * dims.value.w, y: ((e.clientY - r.top) / r.height) * dims.value.h }
}
function stroke(a, b) {
  const r = canvas.value.getBoundingClientRect()
  ctx.globalCompositeOperation = erase.value ? 'destination-out' : 'source-over'
  ctx.strokeStyle = '#fff'
  ctx.lineCap = ctx.lineJoin = 'round'
  ctx.lineWidth = size.value * (dims.value.w / r.width)
  ctx.beginPath()
  ctx.moveTo(a.x, a.y)
  ctx.lineTo(b.x, b.y)
  ctx.stroke()
  painted.value = true
}
function down(e) {
  canvas.value.setPointerCapture(e.pointerId)
  last = point(e)
  stroke(last, { x: last.x + 0.01, y: last.y })
}
function move(e) {
  if (!last) return
  const p = point(e)
  stroke(last, p)
  last = p
}
const up = () => { last = null }
function clear() {
  ctx.clearRect(0, 0, dims.value.w, dims.value.h)
  painted.value = false
}
function done() {
  const out = document.createElement('canvas')
  out.width = dims.value.w
  out.height = dims.value.h
  const o = out.getContext('2d')
  o.fillStyle = '#000'
  o.fillRect(0, 0, out.width, out.height)
  o.drawImage(canvas.value, 0, 0)
  out.toBlob((blob) => {
    emit('done', { blob, preview: canvas.value.toDataURL('image/png') })
    open.value = false
  }, 'image/png')
}
</script>

<template>
  <Modal v-model:open="open" title="Paint what to redraw" description="Everything you paint over is made again; the rest of the picture stays." wide>
    <div class="relative mx-auto w-fit max-w-full touch-none select-none overflow-hidden rounded-lg bg-card">
      <img :src="src" alt="" class="block max-h-[60dvh] max-w-full" draggable="false" />
      <canvas ref="canvas" :width="dims.w" :height="dims.h" class="absolute inset-0 size-full cursor-crosshair opacity-60"
              @pointerdown.prevent="down" @pointermove.prevent="move" @pointerup="up" @pointercancel="up" />
    </div>
    <div class="mt-3 flex flex-wrap items-center gap-3 text-xs text-fg2">
      <Btn size="sm" :variant="erase ? 'secondary' : 'primary'" @click="erase = false"><Paintbrush class="size-3.5" /> Paint</Btn>
      <Btn size="sm" :variant="erase ? 'primary' : 'secondary'" @click="erase = true"><Eraser class="size-3.5" /> Erase</Btn>
      <label class="flex min-w-40 flex-1 items-center gap-2">Brush
        <input v-model.number="size" type="range" min="8" max="160" class="flex-1" />
      </label>
      <Btn size="sm" variant="ghost" @click="clear"><Trash2 class="size-3.5" /> Clear</Btn>
    </div>
    <template #footer>
      <Btn variant="ghost" @click="open = false">Cancel</Btn>
      <Btn variant="primary" :disabled="!painted" @click="done">Use this mask</Btn>
    </template>
  </Modal>
</template>
