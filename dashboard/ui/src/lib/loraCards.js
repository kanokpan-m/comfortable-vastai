// A LoRA's card (backend: lora_cards.py): its thumbnail and the prompt that makes it look good.
import { api } from './api'
import { splitTags, tagKey } from './prompt'

/** The card's id for a LoRA file: its name without folder and extension, in lower case. */
export const cardKey = (name) => String(name || '').replace(/\\/g, '/').split('/').pop().replace(/\.(safetensors|ckpt|pt|sft)$/i, '').trim().toLowerCase()

/** The card of a LoRA file; an -ema file uses the card of the LoRA it averages until it has one. */
export function cardOf(cards, name) {
  const k = cardKey(name)
  return cards?.[k] || (k.endsWith('-ema') ? cards?.[k.slice(0, -4)] : null) || null
}

/** The address of a card's picture, '' without one (its time in it, so browsers keep it until it changes). */
export const cardPicture = (card) => (card?.picture ? api.url('lora-cards/picture', { name: card.id, v: card.picture }) : '')

const startsWithGroup = (text) => /^\s*<[^\s<>,]+/.test(text)
const keysOf = (text) => new Set(splitTags(String(text).replace(/\n/g, ',')).map(tagKey).filter(Boolean))

/** Puts a card's prompt in front of what is typed, without the tags that are there already.
 *  {prompt, added}: `added` is the exact text put in, for takeOut. */
export function putIn(prompt, cardPrompt) {
  const have = keysOf(prompt)
  const added = splitTags(String(cardPrompt || '').replace(/\s*\n\s*/g, ', ')).map((t) => t.trim())
    .filter((t) => t && !have.has(tagKey(t))).join(', ')
  if (!added) return { prompt, added: '' }
  if (!prompt.trim()) return { prompt: added, added }
  // a line that starts with <name is a group: the card's tags go above it, not into it
  return { prompt: startsWithGroup(prompt) ? `${added}\n\n${prompt.trimStart()}` : `${added}, ${prompt.trimStart()}`, added }
}

/** Takes out what putIn put in, if it is still there as it was; text changed by hand stays. */
export function takeOut(prompt, added) {
  const at = added ? prompt.indexOf(added) : -1
  if (at < 0) return prompt
  const before = prompt.slice(0, at)
  const after = prompt.slice(at + added.length)
  // part of a longer tag (", aoi" inside ", aoi hair") is not what was put in
  if (!/(^|[,\n]\s*)$/.test(before) || !/^\s*([,\n]|$)/.test(after)) return prompt
  return before.trimEnd() ? before.replace(/,\s*$/, '') + after : after.replace(/^[\s,]+/, '')
}

/** The tags of `cardPrompt` that went out with `added`: what a LoRA that stays still needs. */
export function shared(added, cardPrompt) {
  const gone = keysOf(added)
  return splitTags(String(cardPrompt || '').replace(/\s*\n\s*/g, ', ')).map((t) => t.trim()).filter((t) => t && gone.has(tagKey(t))).join(', ')
}

/** True when every tag of the card's prompt is in the prompt. */
export const isIn = (prompt, cardPrompt) => {
  const have = keysOf(prompt)
  return [...keysOf(cardPrompt)].every((k) => have.has(k))
}
