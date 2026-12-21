// Serene's tabs: several forms kept side by side. A tab is {id, name, form}: `form` is everything the
// screen's form holds, `name` is what the user called it ('' until they do: it is then named after what
// is in it). The state is {v, seq, active, results, tabs}; these functions change it in place.
import { parseLines, splitTags, tagKey } from './prompt.js'

const isObject = (x) => !!x && typeof x === 'object' && !Array.isArray(x)
const clone = (x) => JSON.parse(JSON.stringify(x ?? {}))

/** The tabs as saved, checked; or, before there were tabs, the one saved form as the first tab. */
export function openTabs(saved, oldForm) {
  const state = { v: 1, seq: 0, active: '', results: 'tab', tabs: [] }
  if (isObject(saved) && Array.isArray(saved.tabs)) {
    const seen = new Set()
    for (const t of saved.tabs) {
      if (!isObject(t) || !isObject(t.form)) continue
      let id = typeof t.id === 'string' && t.id && !seen.has(t.id) ? t.id : ''
      if (!id) do { id = `t${++state.seq}` } while (seen.has(id))
      seen.add(id)
      state.tabs.push({ id, name: typeof t.name === 'string' ? t.name : '', form: t.form })
    }
    state.seq = Math.max(state.seq, Number(saved.seq) || 0, ...state.tabs.map((t) => Number(/^t(\d+)$/.exec(t.id)?.[1]) || 0))
    if (saved.results === 'all') state.results = 'all'
    state.active = state.tabs.some((t) => t.id === saved.active) ? saved.active : state.tabs[0]?.id || ''
  }
  if (!state.tabs.length) addTab(state, isObject(oldForm) ? oldForm : {})
  return state
}

const at = (state, id) => state.tabs.findIndex((t) => t.id === id)

/** A new tab right after the one in view, and in view itself. */
export function addTab(state, form = {}, name = '') {
  const tab = { id: `t${++state.seq}`, name, form }
  state.tabs.splice(at(state, state.active) + 1, 0, tab)
  state.active = tab.id
  return tab
}

/** "Knight" -> "Knight 2" -> "Knight 3": the first that no tab has. */
export function freeName(state, name) {
  const base = name.replace(/\s+\d+$/, '') || name
  const taken = new Set(state.tabs.map((t) => t.name))
  let n = 2
  while (taken.has(`${base} ${n}`)) n++
  return `${base} ${n}`
}

/** A copy of a tab, next to it and in view. A tab the user named gets the name with a number. */
export function duplicateTab(state, id) {
  const from = state.tabs[at(state, id)]
  if (!from) return null
  state.active = from.id
  return addTab(state, clone(from.form), from.name ? freeName(state, from.name) : '')
}

/** Closes a tab; the one after it (or before) comes into view. The last tab closed leaves an empty one.
 *  Returns {tab, index} for restoreTab. */
export function closeTab(state, id) {
  const index = at(state, id)
  if (index < 0) return null
  const [tab] = state.tabs.splice(index, 1)
  if (!state.tabs.length) addTab(state)
  else if (state.active === id) state.active = (state.tabs[index] || state.tabs[index - 1]).id
  return { tab, index }
}

/** Puts a closed tab back where it was, in view. */
export function restoreTab(state, closed) {
  if (!closed?.tab || at(state, closed.tab.id) >= 0) return null
  state.tabs.splice(Math.min(closed.index, state.tabs.length), 0, closed.tab)
  state.active = closed.tab.id
  return closed.tab
}

export function renameTab(state, id, name) {
  const tab = state.tabs[at(state, id)]
  if (tab) tab.name = String(name ?? '').trim().slice(0, 40)
  return tab || null
}

/** Moves a tab to where another is (dragging it onto that one). */
export function moveTab(state, id, ontoId) {
  const from = at(state, id)
  const to = at(state, ontoId)
  if (from < 0 || to < 0 || from === to) return false
  state.tabs.splice(to, 0, state.tabs.splice(from, 1)[0])
  return true
}

// The strip uses equal-width tabs. Reorder when the dragged centre crosses
// the midpoint between two slots. Scrolling while dragging adds to the travel.
export function dragPosition(from, count, stride, travel) {
  if (stride <= 0 || count < 2) return { to: from, offset: 0 }
  const offset = Math.max(-from * stride, Math.min((count - 1 - from) * stride, travel))
  return { to: Math.round(from + offset / stride), offset }
}

// ---- a name for a tab the user has not named ---------------------------------------------------------------------

// What nearly every prompt starts with: says nothing about which setup this is.
const COMMON = new Set(['masterpiece', 'best quality', 'amazing quality', 'high quality', 'very aesthetic', 'aesthetic', 'absurdres', 'highres',
  'newest', 'recent', 'solo', 'general', 'sensitive', 'safe', 'nsfw', 'sfw', 'explicit', 'questionable'])
const says = (key) => key && !COMMON.has(key) && !/^\d+\+?(girl|boy|other)s?$/.test(key) && !/^score \d/.test(key)
const WHO = /^(char|who|subject|hero|name)/i // a group that names who is in the picture

/** What to call a tab: its name; or the first tag of its character group (<character, <who ...); or the
 *  first tag of its prompt that isn't a quality or count tag; or its model; or "New tab". */
export function tabLabel(tab, modelTitle = '', limit = 24) {
  if (tab?.name) return tab.name
  const lines = parseLines(tab?.form?.prompt || '')
  const first = (list) => {
    for (const l of list) for (const piece of splitTags(l.body)) {
      const key = tagKey(piece)
      if (says(key)) return key
    }
    return ''
  }
  const found = first(lines.filter((l) => l.group && WHO.test(l.group))) || first(lines)
  const label = found || String(modelTitle || '').trim() || 'New tab'
  return label.length > limit ? `${label.slice(0, limit - 1).trimEnd()}…` : label
}

/** The labels of the tabs in a row, told apart: unnamed tabs on the same thing get a number ("knight",
 *  "knight 2"). `tabs` is [{label, named}]; a name the user typed stays as typed. */
export function tellApart(tabs) {
  const times = new Map()
  return tabs.map(({ label, named }) => {
    const n = (times.get(label) || 0) + 1
    times.set(label, n)
    return n > 1 && !named ? `${label} ${n}` : label
  })
}

/** True when nothing has been put in a form yet: loading something can use it instead of opening a tab. */
export const isEmptyForm = (form) => !String(form?.prompt || '').trim() && !(form?.loras || []).length && !form?.image
