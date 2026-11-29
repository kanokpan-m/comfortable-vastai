<script setup>
// Serene's preset tag lists (tag_presets.json on the backend): Danbooru tags by group, one click adds a tag to
// the prompt (or takes it out again), and a whole list can become a random-tag pool for a batch.
import { computed, ref } from 'vue'
import { Shuffle } from '@lucide/vue'
import { parseLines, promptText, splitTags, tagKey } from '../lib/prompt'

const prompt = defineModel({ type: String, default: '' })
const props = defineProps({
  lists: { type: Array, default: () => [] }, // [{id, label, group, nsfw, tags}]
})
const emit = defineEmits(['pool'])

const groups = computed(() => {
  const out = []
  for (const l of props.lists) {
    let g = out.find((x) => x.name === l.group)
    if (!g) out.push((g = { name: l.group || 'Other', nsfw: !!l.nsfw, lists: [] }))
    g.lists.push(l)
  }
  return out
})
const groupName = ref('')
const listId = ref('')
const group = computed(() => groups.value.find((g) => g.name === groupName.value) || groups.value[0] || null)
const list = computed(() => group.value?.lists.find((l) => l.id === listId.value) || group.value?.lists[0] || null)
function pickGroup(name) {
  groupName.value = name
  listId.value = ''
}

const inPrompt = computed(() => new Set(splitTags(prompt.value.replace(/\n/g, ',')).map(tagKey)))
const has = (t) => inPrompt.value.has(tagKey(t))
function toggle(t) {
  const key = tagKey(t)
  if (has(t)) {
    // take it out of whichever line holds it, keeping the rest (group markers too) exactly as typed
    prompt.value = parseLines(prompt.value).map((l) => {
      const pieces = splitTags(l.body)
      const kept = pieces.filter((p) => tagKey(p) !== key)
      return kept.length === pieces.length ? l.text : l.header + kept.join(',').replace(/^[ \t]*,?[ \t]*/, '').replace(/,\s*$/, '')
    }).join('\n')
    return
  }
  const body = prompt.value.replace(/[\s,]+$/, '')
  prompt.value = body ? `${body}, ${promptText(t)}` : promptText(t)
}
</script>

<template>
  <div class="rounded-xl border border-subtle bg-card p-2">
    <div class="flex flex-wrap gap-1" role="tablist" aria-label="Tag list groups">
      <button v-for="g in groups" :key="g.name" role="tab" :aria-selected="group?.name === g.name"
              class="h-7 rounded-md px-2 text-xs" :class="group?.name === g.name ? 'bg-selected font-medium text-fg' : 'text-fg2 hover:bg-hover hover:text-fg'"
              @click="pickGroup(g.name)">{{ g.name }}<span v-if="g.nsfw" class="ml-1 text-[10px] text-warn">18+</span></button>
    </div>
    <div v-if="group" class="mt-1.5 flex flex-wrap gap-1 border-t border-stroke pt-1.5" role="tablist" :aria-label="`${group.name} lists`">
      <button v-for="l in group.lists" :key="l.id" role="tab" :aria-selected="list?.id === l.id"
              class="h-6 rounded px-1.5 text-[11px]" :class="list?.id === l.id ? 'bg-primary-soft font-medium text-primary-hover' : 'text-fg2 hover:text-fg'"
              @click="listId = l.id">{{ l.label }}</button>
    </div>
    <div v-if="list" class="mt-1.5">
      <div class="flex max-h-44 flex-wrap gap-1 overflow-y-auto">
        <button v-for="t in list.tags" :key="t" class="h-6 max-w-full truncate rounded-md border px-1.5 text-[11px]"
                :class="has(t) ? 'border-primary bg-primary-soft text-primary-hover' : 'border-subtle text-fg2 hover:border-border hover:text-fg'"
                :aria-pressed="has(t)" :title="has(t) ? 'In the prompt: click to take it out' : 'Add to the prompt'" @click="toggle(t)">{{ promptText(t) }}</button>
      </div>
      <div class="mt-1.5 flex items-center gap-2">
        <span class="min-w-0 flex-1 text-[11px] text-muted">{{ list.danbooru === false ? 'Rating tags the Danbooru-trained models know.' : 'Danbooru tags.' }} Click to add, again to take out.</span>
        <button class="flex h-6 shrink-0 items-center gap-1 rounded-md px-1.5 text-[11px] text-fg2 hover:bg-hover hover:text-fg"
                title="Each picture of a batch gets one of these at random (Variety across pictures)" @click="emit('pool', list)">
          <Shuffle class="size-3" /> Random pool
        </button>
      </div>
    </div>
  </div>
</template>
