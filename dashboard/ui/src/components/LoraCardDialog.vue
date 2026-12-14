<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { ImageUp, LoaderCircle, Sparkles, Trash2, ClipboardPaste, Layers } from '@lucide/vue'
import { api } from '../lib/api'
import { cardKey, cardOf, cardPicture } from '../lib/loraCards'
import { useApp } from '../stores/app'
import Modal from './ui/Modal.vue'
import Btn from './ui/Btn.vue'
import Toggle from './ui/Toggle.vue'

// A LoRA's thumbnail and default prompt. `lora` is {name, title}; `from` fills the form with something other
// than the saved card: {prompt, negative, strength, picture: a result tile}. `current` is what Serene has now.
const open = defineModel('open', { type: Boolean, default: false })
const props = defineProps({
  lora: { type: Object, default: null },
  from: { type: Object, default: null },
  current: { type: Object, default: null },
  results: { type: Array, default: () => [] }, // result tiles to take the thumbnail from
})
const app = useApp()
const form = reactive({ prompt: '', negative: '', strength: '', mature: false })
const pic = ref(null) // null: as saved; {url, view} a result; {url, file} a file; {} taken off
const saving = ref(false)
const starting = ref(false)
const card = computed(() => (props.lora ? cardOf(app.loraCards, props.lora.name) : null))
const own = computed(() => !!app.loraCards[cardKey(props.lora?.name)])
const shown = computed(() => (pic.value ? pic.value.url || '' : cardPicture(card.value)))

function setPic(v) {
  if (pic.value?.file) URL.revokeObjectURL(pic.value.url)
  pic.value = v
}
watch(open, (v) => {
  if (!v) return setPic(null)
  const c = { ...(card.value || {}), ...(props.from || {}) }
  Object.assign(form, { prompt: c.prompt || '', negative: c.negative || '', strength: c.strength ?? '', mature: !!card.value?.mature })
  setPic(props.from?.picture ? { url: props.from.picture.url, view: props.from.picture.file.view } : null)
})
function pickFile(e) {
  const file = e.target.files?.[0]
  e.target.value = ''
  if (file) setPic({ url: URL.createObjectURL(file), file })
}
function fillCurrent() {
  Object.assign(form, { prompt: props.current.prompt || '', negative: props.current.negative || '', strength: props.current.strength ?? form.strength })
}
async function fillStarter() {
  starting.value = true
  try {
    const r = await api.get('lora-cards/starter', { name: props.lora.name })
    if (r.prompt) form.prompt = r.prompt
    else app.toast('This file doesn\'t say what it was trained on', 'info')
  } catch (e) { app.toast(e.message, 'error') } finally { starting.value = false }
}
async function save() {
  saving.value = true
  try {
    const body = { name: props.lora.name, prompt: form.prompt, negative: form.negative, strength: form.strength, mature: form.mature }
    if (pic.value?.view) body.view = pic.value.view
    else if (pic.value && !pic.value.file) body.picture = ''
    await api.put('lora-cards', body)
    if (pic.value?.file) {
      const fd = new FormData()
      fd.append('file', pic.value.file, pic.value.file.name || 'picture.png')
      const res = await fetch(api.url('lora-cards/picture', { name: props.lora.name }), { method: 'POST', body: fd })
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error || res.statusText)
    }
    await app.loadLoraCards()
    app.toast(`${props.lora.title}: saved`, 'success', 'Used each time you add this LoRA, on every instance.')
    open.value = false
  } catch (e) { app.toast('Not saved', 'error', e.message) } finally { saving.value = false }
}
async function remove() {
  if (!confirm(`Remove the thumbnail and default prompt of ${props.lora.title}? The LoRA itself stays.`)) return
  try {
    await api.del(`lora-cards/${encodeURIComponent(cardKey(props.lora.name))}`)
    await app.loadLoraCards()
    open.value = false
  } catch (e) { app.toast(e.message, 'error') }
}
const area = 'w-full rounded-md border border-subtle bg-card px-3 py-2 text-sm leading-relaxed outline-none focus:border-primary'
</script>

<template>
  <Modal v-model:open="open" :title="lora ? lora.title : 'LoRA'" description="Its thumbnail, and the prompt that is put in when you add it." wide>
    <div class="flex flex-col gap-5 sm:flex-row">
      <div class="w-full shrink-0 sm:w-44">
        <div class="mx-auto aspect-[4/5] w-40 overflow-hidden rounded-xl border border-subtle bg-card sm:w-full">
          <img v-if="shown" :src="shown" :alt="`Thumbnail of ${lora?.title}`" class="size-full object-cover object-top" />
          <div v-else class="flex size-full flex-col items-center justify-center gap-2 text-xs text-muted"><Layers class="size-6" /> No thumbnail</div>
        </div>
        <div class="mt-2 flex justify-center gap-1.5">
          <label class="flex h-7 cursor-pointer items-center gap-1.5 rounded-md border border-subtle bg-card px-2 text-xs hover:border-border">
            <ImageUp class="size-3.5" /> Choose a file
            <input type="file" accept="image/*" class="sr-only" @change="pickFile" />
          </label>
          <Btn v-if="shown" size="sm" variant="ghost" aria-label="Take the thumbnail off" title="Take the thumbnail off" @click="setPic({})"><Trash2 class="size-3.5" /></Btn>
        </div>
        <template v-if="results.length">
          <p class="mb-1 mt-3 text-xs text-fg2">Or one of your results</p>
          <div class="grid max-h-36 grid-cols-4 gap-1 overflow-y-auto">
            <button v-for="t in results.slice(0, 24)" :key="t.key" class="aspect-[4/5] overflow-hidden rounded border" :class="pic?.url === t.url ? 'border-primary' : 'border-transparent hover:border-border'"
                    aria-label="Use this result as the thumbnail" @click="setPic({ url: t.url, view: t.file.view })">
              <img :src="t.url" alt="" loading="lazy" class="size-full object-cover object-top" />
            </button>
          </div>
        </template>
      </div>

      <div class="min-w-0 flex-1 space-y-3">
        <div>
          <div class="mb-1 flex flex-wrap items-center gap-1">
            <label for="card-prompt" class="mr-auto text-xs font-medium text-fg2">Default prompt</label>
            <Btn v-if="current" size="sm" variant="ghost" title="The prompt, negative and strength Serene has now" @click="fillCurrent"><ClipboardPaste class="size-3.5" /> Use what I have now</Btn>
            <Btn size="sm" variant="ghost" :disabled="starting" title="A first draft from the tags it was trained on, to edit" @click="fillStarter">
              <LoaderCircle v-if="starting" class="size-3.5 animate-spin" /><Sparkles v-else class="size-3.5" /> Draft from its tags
            </Btn>
          </div>
          <textarea id="card-prompt" v-model="form.prompt" rows="7" :class="area" placeholder="1girl, solo, its trigger, hair and eye colour, outfit with colours, cowboy shot, looking at viewer" />
          <p class="mt-1 text-[11px] text-muted">Name the colours and end with a framing (full body, cowboy shot, upper body): the LoRA's own tags alone often miss both. Quality tags are added by Serene.</p>
        </div>
        <div>
          <label for="card-negative" class="mb-1 block text-xs font-medium text-fg2">Negative <span class="font-normal text-muted">· used when yours is empty; leave empty for the usual one</span></label>
          <textarea id="card-negative" v-model="form.negative" rows="2" :class="area" />
        </div>
        <label class="flex items-center justify-between gap-3 text-sm"><span>Strength <span class="text-xs text-muted">· empty: 0.8</span></span>
          <input v-model="form.strength" type="number" min="-2" max="2" step="0.05" placeholder="0.8" class="h-8 w-20 rounded-md border border-subtle bg-card px-2 text-right tabular" />
        </label>
        <Toggle v-model="form.mature" label="Mature thumbnail" hint="Blurred unless mature content is shown." />
      </div>
    </div>
    <template #footer>
      <Btn v-if="own" variant="ghost" class="mr-auto" @click="remove"><Trash2 class="size-4" /> Remove</Btn>
      <Btn variant="ghost" @click="open = false">Cancel</Btn>
      <Btn variant="primary" :loading="saving" @click="save">Save</Btn>
    </template>
  </Modal>
</template>
