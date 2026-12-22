<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { DialogRoot, DialogPortal, DialogOverlay, DialogContent, DialogTitle } from 'reka-ui'
import { Brush, Undo2, Redo2, Eraser, Hand, Lasso, Minus, Plus, X, Download, Scan, Layers, ImagePlus, Eye, Shield, Blend, Sparkles } from '@lucide/vue'
import { MaskDocument, generationMask, fromMask } from '../lib/maskStudio'
import { canvas, loadImage, readImage, renderPixels, grayCanvas, png, saveFile, localLayers } from '../lib/maskFiles'

const props = defineProps({
  source: { type: String, required: true }, mask: String, maskKey: String,
  candidates: { type: Array, default: () => [] }, startMix: Boolean,
  apply: Function, useComposite: Function,
})
const emit = defineEmits(['close'])
const area = ref(), surface = ref(), outline = ref(), ring = ref()
const size = ref(32), opacity = ref(100), hard = ref(85), blendLevel = ref(50)
const mode = ref(props.startMix ? 'mix' : 'mask')
const tool = ref('brush'), field = ref('generate'), paint = ref('original')
const view = ref(props.startMix ? 'live' : 'overlay'), override = ref('')
const tint = ref(60), strength = ref(100), grow = ref(0), feather = ref(0)
const w = ref(0), h = ref(0), error = ref(''), note = ref(''), waiting = ref(true)
const dirty = ref(false), past = ref(false), future = ref(false), loaded = ref(false)
const selected = ref(0), fileName = ref(''), hasResult = ref(false)
const camera = reactive({ x: 0, y: 0, z: 1 })
const space = ref(false), holding = ref(false)
const targets = [
  ['generate', 'Generate', Sparkles, '#ff607c'], ['protect', 'Protect', Shield, '#36d996'], ['blend', 'Blend', Blend, '#ffbf4d'],
]
const tools = [['brush','Brush',Brush,'B'],['erase','Erase',Eraser,'E'],['lasso','Lasso',Lasso,'L'],['pan','Pan',Hand,'H']]
const views = computed(() => mode.value === 'mask'
  ? [['overlay','Overlay'],['output','Effective mask'],['original','Original']]
  : [['live','Composite'],['matte','Matte'],['original','Original'],['generated','Generated']])
const move = computed(() => tool.value === 'pan' || space.value)
const locked = computed(() => mode.value === 'mask' && field.value === 'protect')
const penColor = computed(() => mode.value === 'mask' ? targets.find(t => t[0] === field.value)[3] : '#fff')
const dimensions = computed(() => w.value + ' × ' + h.value)
let doc, original, result, ctx, drag, observer, frame, pending, savedTimer, changedMix = false
let alive = true

function notice(message) {
  clearTimeout(savedTimer)
  note.value = message
  savedTimer = setTimeout(() => { note.value = '' }, 5000)
}
function redraw(rect) {
  if (!doc || !original) return
  if (view.value === 'output' || !rect) pending = null
  else if (pending === undefined) pending = rect
  else if (pending) {
    pending.l = Math.min(pending.l, rect.l); pending.t = Math.min(pending.t, rect.t)
    pending.r = Math.max(pending.r, rect.r); pending.bot = Math.max(pending.bot, rect.bot)
  }
  if (!frame) frame = requestAnimationFrame(() => {
    frame = 0
    renderPixels(ctx, doc, original, result, {
      mode: mode.value, view: override.value || view.value, tint: tint.value, strength: strength.value,
      grow: grow.value, feather: feather.value,
    }, pending)
    pending = undefined
  })
}
watch([mode, view, override, tint, strength, grow, feather], () => redraw())
function fit() {
  if (!w.value || !area.value) return
  const { clientWidth: W, clientHeight: H } = area.value
  camera.z = Math.max(.01, Math.min((W - 34) / w.value, (H - 34) / h.value))
  camera.x = (W - w.value * camera.z) / 2
  camera.y = (H - h.value * camera.z) / 2
}
function zoom(target, x = area.value.clientWidth / 2, y = area.value.clientHeight / 2) {
  const z = Math.max(.01, Math.min(40, target))
  camera.x = x - (x - camera.x) * z / camera.z
  camera.y = y - (y - camera.y) * z / camera.z
  camera.z = z
}
function wheel(e) {
  if (drag) return
  const b = area.value.getBoundingClientRect()
  zoom(camera.z * Math.exp(-Math.max(-300, Math.min(300, e.deltaY)) * .002), e.clientX - b.left, e.clientY - b.top)
}
function switchMode(next) {
  if (next === mode.value || drag) return
  mode.value = next
  view.value = next === 'mask' ? 'overlay' : 'live'
  tool.value = 'brush'
  if (next === 'mix' && !changedMix) doc.mix.set(fromMask(doc, dirty.value ? 0 : 255))
}
function updateHistory() {
  past.value = !!doc.undo.length
  future.value = !!doc.redo.length
}
function commit() {
  if (!doc.commit()) return
  if (mode.value === 'mix') changedMix = true
  dirty.value = true
  updateHistory()
}
function undo(redo = false) {
  if (!doc || drag || waiting.value) return
  doc.step(redo); dirty.value = true
  if (mode.value === 'mix' && !changedMix) doc.mix.set(fromMask(doc))
  updateHistory(); redraw()
}
function fill(value) {
  doc.replace(mode.value === 'mask' ? field.value : 'mix', value === 'mask' ? fromMask(doc) : value)
  if (mode.value === 'mix') { strength.value = 100; view.value = 'live' }
  commit(); redraw()
}
function choose(key) {
  if (tool.value === 'erase' || tool.value === 'pan') tool.value = 'brush'
  if (mode.value === 'mix') { paint.value = key; view.value = 'live' }
  else { field.value = key; view.value = 'overlay' }
}
function brush() {
  const mix = mode.value === 'mix'
  let add = mix ? paint.value === 'generated' : true
  if (tool.value === 'erase') add = !add
  return {
    key: mix ? 'mix' : field.value,
    target: add ? (!mix && field.value === 'blend' ? Math.round(255 * blendLevel.value / 100) : 255) : 0,
    size: size.value, hardness: locked.value ? 100 : hard.value, opacity: opacity.value,
  }
}
function point(e) {
  const b = area.value.getBoundingClientRect(), sx = e.clientX - b.left, sy = e.clientY - b.top
  ring.value.style.left = sx + 'px'
  ring.value.style.top = sy + 'px'
  return { x: (sx - camera.x) / camera.z, y: (sy - camera.y) / camera.z, sx, sy }
}
function down(e) {
  if (waiting.value || drag || !doc || override.value) return
  const p = point(e)
  const pan = move.value || e.button === 1 || e.button === 2
  if (!pan && mode.value === 'mix' && !result) return notice('Choose a generated picture first.')
  area.value.setPointerCapture(e.pointerId)
  drag = { id: e.pointerId, pan, last: p, path: [], pen: brush() }
  holding.value = pan
  if (pan) return
  if (['original','generated'].includes(view.value)) view.value = mode.value === 'mix' ? 'live' : 'overlay'
  if (tool.value === 'lasso') drag.path.push(p)
  else redraw(doc.stroke(p, p, drag.pen))
}
function motion(e) {
  const p = point(e)
  if (!drag || drag.id !== e.pointerId) return
  if (drag.pan) {
    camera.x += p.sx - drag.last.sx; camera.y += p.sy - drag.last.sy
  } else if (drag.path.length) {
    drag.path.push(p)
    outline.value.setAttribute('points', drag.path.map(q => q.sx + ',' + q.sy).join(' '))
  } else redraw(doc.stroke(drag.last, p, drag.pen))
  drag.last = p
}
function end(e) {
  if (!drag || e.pointerId !== drag.id) return
  if (e.type === 'pointerup') motion(e)
  const { path, pen } = drag
  if (path.length > 2 && e.type === 'pointerup') {
    let l = w.value, t = h.value, r = 0, bot = 0
    for (const p of path) {
      l = Math.min(l, Math.floor(p.x)); t = Math.min(t, Math.floor(p.y))
      r = Math.max(r, Math.ceil(p.x)); bot = Math.max(bot, Math.ceil(p.y))
    }
    l = Math.max(0,l); t = Math.max(0,t); r = Math.min(w.value,r); bot = Math.min(h.value,bot)
    if (l < r && t < bot) {
      const g = canvas(r - l, bot - t).getContext('2d')
      g.beginPath()
      for (const p of path) g.lineTo(p.x - l, p.y - t)
      g.fill()
      redraw(doc.stroke(path[0], path[0], pen, { l,t,r,bot, alpha:g.getImageData(0,0,r-l,bot-t).data }))
    }
  }
  outline.value.setAttribute('points','')
  drag = null; holding.value = false; commit()
}
function release() { space.value = false; override.value = '' }
function keys(e) {
  const k = e.key.toLowerCase()
  if (e.type === 'keyup') {
    if (k === ' ') space.value = false
    if (k === 'c') override.value = ''
    return
  }
  if (!doc || waiting.value || drag || e.target?.matches?.('input[type="number"],select')) return
  if (e.ctrlKey || e.metaKey) {
    if (k === 'z' || k === 'y') { e.preventDefault(); undo(k === 'y' || e.shiftKey) }
    return
  }
  if (k === ' ') { e.preventDefault(); space.value = true }
  if (k === 'c') override.value = 'original'
  if (k === '0') fit()
  if (k === '1') zoom(1)
  if (k === '[' || k === ']') size.value = Math.max(1, Math.min(500, size.value + (k === '[' ? -1 : 1) * (size.value > 20 ? 5 : 1)))
  const match = tools.find(a => a[3].toLowerCase() === k)
  if (match) tool.value = match[0]
  if (k === 'x' && mode.value === 'mix') choose(paint.value === 'original' ? 'generated' : 'original')
}
function close() {
  if (waiting.value && loaded.value) return
  if (!dirty.value || window.confirm('Close the editor and discard unsaved strokes?')) emit('close')
}
async function run(fn) {
  waiting.value = true; error.value = ''
  try { await fn() } catch (e) { error.value = e.message || 'Unable to load this picture.' }
  finally { waiting.value = false }
}
function maskBytes(img) {
  const data = readImage(img,w.value,h.value).data
  return new Uint8Array(w.value*h.value).map((_,i) => Math.round(data[i*4]*data[i*4+3]/255))
}
async function candidate(index, file) {
  await run(async () => {
    const im = await loadImage(file || props.candidates[index].url)
    result = readImage(im, w.value, h.value, original)
    hasResult.value = true
    selected.value = file ? -1 : index
    fileName.value = file?.name || ''
    if (Math.abs(im.width / im.height - w.value / h.value) > .005)
      notice('Aspect ratios differ. The result is centered and the original margins stay visible.')
    redraw()
  })
}
async function importMask(file) {
  if (!file) return
  await run(async () => {
    const img = await loadImage(file)
    if (Math.abs((img.width / img.height) / (w.value / h.value) - 1) > .01) throw Error('Choose a black-and-white mask with the same aspect ratio.')
    const isMix = mode.value === 'mix'
    doc.replace(isMix ? 'mix' : field.value, maskBytes(img))
    if (isMix) { view.value = 'live'; strength.value = 100 }
    commit(); redraw()
  })
}
function buildMask() { return generationMask(doc, grow.value, feather.value) }
function makeComposite() {
  const c = canvas(doc.w,doc.h)
  renderPixels(c.getContext('2d'),doc,original,result,{ mode:'mix',view:'live',strength:strength.value })
  return c
}
function exportFile(kind) {
  run(async () => {
    if (kind === 'composite') saveFile(await png(makeComposite()),'serene-composite.png')
    else {
      const data = kind === 'mask' ? buildMask() : doc.mix.map((v,i) => doc.protect[i] ? 0 : Math.round(v * strength.value / 100))
      saveFile(await png(grayCanvas(data,doc.w,doc.h)),'serene-'+kind+'.png')
    }
    if (kind === 'composite') dirty.value = false
  })
}
function applyMask() {
  run(async () => {
    const a = buildMask()
    if (!a.some(Boolean)) throw Error('Paint an area to generate or blend before applying.')
    const key = await props.apply(await png(grayCanvas(a,doc.w,doc.h)))
    const { w,h,generate,protect,blend } = doc
    try { await localLayers(key, { w,h,generate,protect,blend,grow:grow.value,feather:feather.value }) }
    catch { notice('Browser storage unavailable. Only the final mask was saved.'); dirty.value = false; return }
    emit('close')
  })
}
function useResult() {
  run(async () => {
    await props.useComposite(await png(makeComposite()))
    emit('close')
  })
}
async function start() {
  await run(async () => {
    const img = await loadImage(props.source)
    if (!alive) return
    if (img.width * img.height > 33554432) throw Error('This editor supports pictures up to 32 megapixels.')
    w.value = surface.value.width = img.width
    h.value = surface.value.height = img.height
    original = readImage(img,img.width,img.height)
    ctx = surface.value.getContext('2d')
    doc = new MaskDocument(img.width,img.height)
    if (props.mask) {
      const stored = props.maskKey && await localLayers(props.maskKey).catch(() => null)
      if (stored && stored.w === doc.w && stored.h === doc.h) {
        for (const key of ['generate','protect','blend']) doc[key].set(stored[key])
        grow.value = stored.grow; feather.value = stored.feather
      } else {
        try { doc.generate.set(maskBytes(await loadImage(props.mask))) }
        catch { error.value = 'The existing mask could not be loaded. Import it or repaint it here.' }
      }
    }
    if (!alive) return
    doc.mix.set(fromMask(doc, 255))
    loaded.value = true; fit(); redraw()
    if (props.candidates.length) await candidate(0)
  })
}
watch(area, el => {
  if (!el) return
  observer = new ResizeObserver(fit)
  observer.observe(el)
  start()
}, { flush: 'post' })
onMounted(() => {
  window.addEventListener('keydown', keys)
  window.addEventListener('keyup', keys)
  window.addEventListener('blur', release)
})
onUnmounted(() => {
  alive = false
  observer?.disconnect(); clearTimeout(savedTimer); cancelAnimationFrame(frame)
  window.removeEventListener('keydown', keys)
  window.removeEventListener('keyup', keys)
  window.removeEventListener('blur', release)
})
</script>

<template>
  <DialogRoot :open="true" @update:open="v => { if (!v) close() }">
    <DialogPortal>
      <DialogOverlay class="fixed inset-0 z-50 bg-black/80" />
      <DialogContent class="studio" aria-describedby="" @escape-key-down.prevent="close">
        <header>
          <DialogTitle class="brand"><Layers /> Mask studio</DialogTitle>
          <div class="tabs">
            <button v-for="m in ['mask','mix']" :key="m" :disabled="!loaded || waiting" :aria-pressed="mode === m" @click="switchMode(m)">
              {{ m === 'mask' ? 'Inpaint mask' : 'Composite' }}
            </button>
          </div>
          <div class="spacer" />
          <button title="Undo (Ctrl Z)" aria-label="Undo" :disabled="!past || waiting" @click="undo()"><Undo2 /></button>
          <button title="Redo (Ctrl Shift Z)" aria-label="Redo" :disabled="!future || waiting" @click="undo(true)"><Redo2 /></button>
          <button aria-label="Close studio" title="Close" @click="close"><X /></button>
        </header>
        <div class="work">
          <div class="stage">
            <div class="topline">
              <div class="tabs">
                <button v-for="[key,label] in views" :key="key" :aria-pressed="view === key"
                        :disabled="!hasResult && key === 'generated'" @click="view = key">{{ label }}</button>
              </div>
              <button class="compare" title="Hold to see original (C)" :aria-pressed="!!override"
                      @pointerdown="e => { e.currentTarget.setPointerCapture(e.pointerId); override = 'original' }"
                      @lostpointercapture="override = ''"><Eye /> Hold to compare</button>
            </div>
            <div ref="area" class="area" :class="{ moving: move || holding, selecting: tool === 'lasso' }"
                 @contextmenu.prevent @wheel.prevent="wheel" @pointerdown.prevent="down"
                 @pointermove="motion" @pointerup="end" @pointercancel="end" @lostpointercapture="end">
              <canvas ref="surface" :style="{ width:w+'px', height:h+'px', transform:'translate('+camera.x+'px,'+camera.y+'px) scale('+camera.z+')', imageRendering: camera.z > 4 ? 'pixelated' : 'auto' }" />
              <svg class="trace" width="100%" height="100%"><polygon ref="outline" fill="#168beb35" stroke="white" stroke-width="1.5" stroke-dasharray="5 3" /></svg>
              <span ref="ring" class="ring" :style="{width:Math.max(3,size*camera.z)+'px',height:Math.max(3,size*camera.z)+'px',borderColor:penColor}" />
              <div v-if="waiting" class="notice">Working…</div>
              <div v-else-if="error || note" class="notice" :class="{ problem:error }" role="status">{{ error || note }}</div>
            </div>
            <footer>
              <span>{{ dimensions }}</span><span class="spacer" /><span class="help">Scroll to zoom · Space to pan</span>
              <button aria-label="Zoom out" @click="zoom(camera.z / 1.25)"><Minus /></button>
              <button title="Actual size (1)" class="percent" @click="zoom(1)">{{ Math.round(camera.z*100) }}%</button>
              <button aria-label="Zoom in" @click="zoom(camera.z * 1.25)"><Plus /></button>
              <button @click="fit"><Scan /> Fit</button>
            </footer>
          </div>
          <fieldset :disabled="!loaded || waiting">
            <div class="controls">
              <section v-if="mode === 'mix'">
                <h3>Generated picture</h3>
                <div class="row">
                  <select v-if="candidates.length" aria-label="Choose result" :value="selected" @change="candidate(Number($event.target.value))">
                    <option v-if="fileName" value="-1" disabled>{{ fileName }}</option>
                    <option v-for="(c,i) of candidates" :key="i" :value="i">{{ c.label }}</option>
                  </select>
                  <label class="file" title="Load a generated picture from this device">
                    <ImagePlus /> {{ candidates.length ? 'File' : 'Load generated image' }}
                    <input type="file" class="sr-only" accept="image/*" aria-label="Load generated image"
                           @change="e => { if (e.target.files[0]) candidate(-1,e.target.files[0]); e.target.value='' }" />
                  </label>
                </div>
                <p v-if="!candidates.length">{{ fileName || 'Choose an aligned result. Painting happens locally.' }}</p>
                <h3>Paint from <small>X to swap</small></h3>
                <div class="row tools">
                  <button v-for="k in ['original','generated']" :key="k" :aria-label="'Paint from '+k" :aria-pressed="paint === k" @click="choose(k)">{{ k === 'original' ? 'Original' : 'Generated' }}</button>
                </div>
                <label>Generated strength <output>{{ strength }}%</output>
                  <input v-model.number="strength" type="range" min="0" max="100" />
                </label>
                <h3>Fill matte</h3>
                <div class="row tools">
                  <button @click="fill(0)">All original</button><button @click="fill('mask')">From mask</button><button @click="fill(255)">All result</button>
                </div>
                <p>Protected pixels always use the original. Fill changes only the composite.</p>
                <label class="file"><ImagePlus /> Load saved matte
                  <input type="file" accept="image/png" class="sr-only" aria-label="Load saved matte" @change="e => { importMask(e.target.files[0]); e.target.value='' }" />
                </label>
              </section>
              <section v-else>
                <h3>Mask layers</h3>
                <button v-for="[key,label,icon,color] of targets" :key="key" class="layer" :aria-pressed="field===key" :style="{'--ink':color}" @click="choose(key)">
                  <component :is="icon" /> {{ label }} <span class="spacer" />
                  <small>{{ key==='protect' ? 'Keep original' : key==='blend' ? 'Partial change' : 'Redraw' }}</small>
                </button>
                <label v-if="field === 'blend'">Blend value <output>{{ blendLevel }}%</output>
                  <input v-model.number="blendLevel" type="range" min="1" max="99" />
                </label>
                <p>{{ locked ? 'Protection overrides all other layers. Erase to unlock.' : field === 'blend' ? 'Blend overrides Generate. Use it for softer edges and partial changes.' : 'Red marks the area to redraw. Paint Protect to lock small details.' }}</p>
                <div class="row tools">
                  <label class="file" title="Load a grayscale mask into the active layer"><ImagePlus /> Import mask
                    <input type="file" class="sr-only" accept="image/*" aria-label="Import mask" @change="e => { importMask(e.target.files[0]); e.target.value='' }" />
                  </label>
                  <button @click="fill(0)">Clear layer</button>
                </div>
              </section>
              <section>
                <h3>Tools <small>[ ] change size</small></h3>
                <div class="row tools">
                  <button v-for="[id,label,icon,k] of tools" :key="id" :title="label+' ('+k+')'" :aria-pressed="tool===id" class="tool" @click="tool=id">
                    <component :is="icon" />{{ label }}
                  </button>
                </div>
                <label>Size <output>{{ size }} px</output><input v-model.number="size" type="range" min="1" max="500" /></label>
                <template v-if="!locked">
                  <label>Hardness <output>{{ hard }}%</output><input v-model.number="hard" type="range" min="0" max="100" /></label>
                  <label>Opacity <output>{{ opacity }}%</output><input v-model.number="opacity" type="range" min="1" max="100" /></label>
                </template>
              </section>
              <section v-if="mode === 'mask'">
                <h3>Generation boundary</h3>
                <label>Grow / shrink <output>{{ grow }} px</output><input v-model.number="grow" type="range" min="-40" max="40" /></label>
                <label>Feather <output>{{ feather }} px</output><input v-model.number="feather" type="range" min="0" max="40" /></label>
                <label>Overlay opacity <output>{{ tint }}%</output><input v-model.number="tint" type="range" min="0" max="100" /></label>
                <p>Effective mask shows the PNG sent to Serene. Grow and feather leave the composite matte alone.</p>
              </section>
            </div>
            <div v-if="mode === 'mask'" class="actions">
              <button :class="{primary: !apply}" @click="exportFile('mask')"><Download /> Mask PNG</button>
              <button v-if="apply" class="primary" @click="applyMask">Use this mask</button>
            </div>
            <div v-else class="actions">
              <button :disabled="!hasResult" @click="exportFile('matte')"><Download /> Matte</button>
              <button :disabled="!hasResult" class="primary" @click="exportFile('composite')"><Download /> Save PNG</button>
              <button v-if="useComposite" class="wide" :disabled="!hasResult" @click="useResult">Use in a new Serene tab</button>
            </div>
          </fieldset>
        </div>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>

<style scoped>
.studio {position:fixed;inset:0;z-index:80;display:flex;flex-direction:column;outline:none;background:var(--base-background);color:var(--text-primary);user-select:none;font:13px/1.5 'Inter Variable',sans-serif}
header,footer,.brand,.topline,.row,.tabs,.actions,h3,button,.file {display:flex;align-items:center;gap:7px}
header {padding:11px 18px;border-bottom:1px solid var(--stroke)}
.brand {font-weight:650;font-size:16px;margin-right:26px}
.brand :deep(svg) {color:var(--primary-hover);width:21px;height:21px}
.studio :deep(svg:not(.trace)) {width:16px;height:16px;flex:none}
.spacer {flex:1}
button,.file,select {cursor:pointer;background:var(--secondary-background);min-height:32px;justify-content:center;padding:5px 10px;border:1px solid var(--border-subtle);border-radius:7px;white-space:nowrap;font-weight:500;font-size:12px}
button:hover:not(:disabled),.file:hover {background:var(--secondary-hover)}
button:disabled {opacity:.45;cursor:default}
button[aria-pressed=true] {background:var(--primary-soft);border-color:var(--primary-hover);color:var(--text-primary)}
button.primary,button.primary:hover:not(:disabled) {background:var(--primary);color:white;border-color:transparent}
button.primary:hover:not(:disabled) {filter:brightness(1.1)}
header>button,footer button,.compare {background:none;border-color:transparent;color:var(--text-secondary);padding:6px 8px}
.tabs {border-radius:9px;background:var(--secondary-background);padding:3px;gap:2px}
.tabs button {border:0;min-height:27px;padding:4px 11px;color:var(--text-secondary);background:none;border-radius:6px}
.tabs button[aria-pressed=true] {color:var(--text-primary);background:var(--secondary-selected)}
.work {display:grid;grid-template-columns:minmax(0,1fr) 305px;min-height:0;flex:1}
.stage {display:flex;flex-direction:column;min-height:0;min-width:0}
.area {position:relative;overflow:hidden;flex:1;touch-action:none;cursor:none;background:radial-gradient(var(--border-subtle) .8px,transparent 1px) 0 0/16px 16px,var(--canvas)}
.area canvas {position:absolute;inset:0;max-width:none;transform-origin:0 0;box-shadow:0 6px 32px #0002;background:repeating-conic-gradient(#b8bbc2 0 25%,#d9dce0 0 50%) 50%/16px 16px}
.trace {position:absolute;inset:0;pointer-events:none}
.ring {position:absolute;pointer-events:none;transform:translate(-50%,-50%);border-radius:50%;border:1.5px solid;box-shadow:0 0 0 1px #18191b,0 0 0 2px #fff9;display:none}
.area:hover:not(.moving):not(.selecting) .ring {display:block}
.area.selecting {cursor:crosshair}
.area.moving {cursor:grab}
.area.moving:active {cursor:grabbing}
.topline,footer {padding:9px 16px;justify-content:space-between;flex-wrap:wrap}
footer {font-size:12px;color:var(--text-secondary);padding-block:5px}
.percent {min-width:54px;font-variant-numeric:tabular-nums}
fieldset {min-height:0;min-width:0;display:flex;flex-direction:column;border-left:1px solid var(--stroke)}
.controls {min-height:0;flex:1;overflow:auto;scrollbar-width:thin}
section {padding:16px 18px;border-bottom:1px solid var(--stroke)}
h3 {font-weight:600;margin:0 0 10px;font-size:13px;justify-content:space-between}
section h3:not(:first-child) {margin-top:13px}
small,p {font-size:11px;font-weight:400;color:var(--text-secondary)}
p {margin:9px 0}
.layer {width:100%;margin-bottom:6px;text-align:left;min-height:35px}
.layer[aria-pressed=true] {border-color:var(--ink);background:color-mix(in srgb,var(--ink) 13%,var(--base-background))}
.layer :deep(svg) {color:var(--ink)}
select {width:0;flex:1}
.tools {gap:5px}
.tool {flex-direction:column;gap:3px;font-size:11px;min-height:51px}
.tools>* ,.actions button {flex:1;padding-inline:5px}
label:not(.file) {display:block;margin-top:11px;font-size:12px}
output {float:right;color:var(--text-secondary);font-variant-numeric:tabular-nums}
input[type=range] {width:100%;display:block;accent-color:var(--primary);height:13px;margin-top:6px;cursor:pointer}
.actions {flex-wrap:wrap;border-top:1px solid var(--stroke);padding:13px 16px}
.actions .wide {flex-basis:100%}
.notice {position:absolute;bottom:15px;left:50%;transform:translateX(-50%);max-width:90%;background:var(--base-background);color:var(--text-primary);border:1px solid var(--border-default);padding:9px 14px;pointer-events:none;border-radius:9px}
.problem {color:var(--warning)}
@media(max-width:920px){.work{grid-template-columns:minmax(0,1fr) 274px}.compare,.help{display:none}.topline{padding:6px}section{padding:12px}.tabs button{font-size:11px;padding-inline:7px}.brand{margin-right:4px}}
@media(max-width:720px){.work{grid-template-columns:100%;grid-template-rows:53% 47%}.brand{display:none}header{padding:6px;gap:2px}.tabs{gap:0}.topline{justify-content:center}fieldset{border-left:0;border-top:1px solid var(--stroke)}footer{font-size:11px;gap:3px;padding:0 6px}.actions{padding:7px}.actions .wide{flex-basis:auto;font-size:11px}.controls{overscroll-behavior:contain}.controls section{padding:10px 14px}.controls h3{margin-bottom:6px}.layer{min-height:30px}.tool{min-height:40px}}
</style>
