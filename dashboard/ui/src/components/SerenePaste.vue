<script setup>
import { useObjectUrl } from '@vueuse/core'
import { ImagePlus, LoaderCircle, SlidersHorizontal } from '@lucide/vue'
import Modal from './ui/Modal.vue'
import Btn from './ui/Btn.vue'

const props = defineProps({ file: File, busy: String, error: String, ready: Boolean, canImage: Boolean })
const emit = defineEmits(['settings', 'start', 'close'])
const preview = useObjectUrl(() => props.file)
</script>

<template>
  <Modal :open="true" title="Use pasted image" @update:open="!$event && emit('close')">
    <div class="space-y-3">
      <img :src="preview" alt="Pasted image" class="h-40 w-full rounded-lg bg-black/20 object-contain" />
      <button class="flex w-full items-center gap-3 rounded-lg border border-stroke p-3 text-left hover:bg-hover disabled:opacity-50"
              :disabled="!!busy || !ready" @click="emit('settings', file)">
        <LoaderCircle v-if="busy === 'settings'" class="size-5 shrink-0 animate-spin text-primary" />
        <SlidersHorizontal v-else class="size-5 shrink-0 text-primary" />
        <span><strong class="block text-sm">Load settings</strong>
          <span class="text-xs text-fg2">Restore the prompt, model, seed and other saved settings.</span></span>
      </button>
      <div v-if="error" role="alert" class="text-xs text-fg2">
        {{ error }}
        <label class="mt-1 block w-fit cursor-pointer text-primary underline">
          Choose original file
          <input class="sr-only" type="file" accept="image/png,image/jpeg,image/webp" :disabled="!!busy"
                 @change="emit('settings', $event.target.files[0]); $event.target.value = ''" />
        </label>
      </div>
      <button class="flex w-full items-center gap-3 rounded-lg border border-stroke p-3 text-left hover:bg-hover disabled:opacity-50"
              :disabled="!!busy || !canImage" @click="emit('start')">
        <ImagePlus class="size-5 shrink-0 text-primary" />
        <span><strong class="block text-sm">Start from this image</strong>
          <span class="text-xs text-fg2">{{ canImage ? 'Keep your prompt and use these pixels as the starting image.' : 'Choose a model that supports image input first.' }}</span></span>
      </button>
    </div>
    <template #footer><Btn variant="ghost" @click="emit('close')">Cancel</Btn></template>
  </Modal>
</template>
