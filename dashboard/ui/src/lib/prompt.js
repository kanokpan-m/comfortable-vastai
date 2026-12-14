// The prompt box's language: comma-separated tags, groups, and the tag list for autocomplete.
//
// Groups: a line that starts with <name begins a group. The group holds the rest of that line and the
// lines under it, until a blank line or the next <name. Text outside any group is always used. A group
// switched off is left out of the prompt the model gets; so are the tags of a LoRA that is off.

const HEADER = /^(\s*)<([^\s<>,]+)[ \t]?(.*)$/

/** One entry per line: {text, group (name or null), header (the "<name" prefix, '' if not a header), body}. */
export function parseLines(raw) {
  const out = []
  let group = null
  for (const text of String(raw ?? '').split('\n')) {
    const m = HEADER.exec(text)
    if (m) {
      group = m[2]
      const head = text.length - m[3].length
      out.push({ text, group, header: text.slice(0, head), body: m[3] })
    } else {
      if (!text.trim()) group = null
      out.push({ text, group: text.trim() ? group : null, header: '', body: text })
    }
  }
  return out
}

/** The groups in the order they first appear: [{name, text, tags}]. */
export function groupsOf(raw) {
  const by = new Map()
  for (const l of parseLines(raw)) {
    if (!l.group) continue
    const g = by.get(l.group) || { name: l.group, text: '', tags: 0 }
    const body = l.body.trim().replace(/^[\s,]+|[\s,]+$/g, '')
    if (body) {
      g.text = g.text ? `${g.text}, ${body}` : body
      g.tags += splitTags(body).filter((t) => t.trim()).length
    }
    by.set(l.group, g)
  }
  return [...by.values()]
}

/** Splits at commas that are not inside (), [] or {} and not escaped. Keeps every character:
 *  the pieces joined with ',' give the text back. */
export function splitTags(text) {
  const parts = []
  let depth = 0
  let start = 0
  for (let i = 0; i < text.length; i++) {
    const c = text[i]
    if (c === '\\') { i++; continue }
    if (c === '(' || c === '[' || c === '{') depth++
    else if ((c === ')' || c === ']' || c === '}') && depth > 0) depth--
    else if (c === ',' && depth === 0) { parts.push(text.slice(start, i)); start = i + 1 }
  }
  parts.push(text.slice(start))
  return parts
}

/** A tag reduced to what it means: weights and escapes gone, lower case, underscores and hyphens as
 *  spaces. "(Teeri_Hat:1.2)" and "teeri hat" give the same key, so do "three-quarter view" and
 *  "three_quarter_view". */
export function tagKey(tag) {
  let t = String(tag ?? '').trim()
  for (let k = 0; k < 4; k++) {
    const m = /^[([{]\s*(.*?)\s*(?::\s*-?[\d.]+)?\s*[)\]}]$/.exec(t)
    if (!m) break
    t = m[1]
  }
  t = t.replace(/:\s*-?[\d.]+$/, '')
  return t.replace(/\\(.)/g, '$1').toLowerCase().replace(/(?<=\w)-(?=\w)/g, ' ').replace(/_/g, ' ').replace(/\s+/g, ' ').trim()
}

/** The prompt the model gets: groups that are off left out, tags whose key is in `drop` taken out,
 *  group markers removed, lines joined with commas. */
export function effectivePrompt(raw, { off = [], drop = new Set() } = {}) {
  const offSet = new Set(off)
  const kept = []
  for (const l of parseLines(raw)) {
    if (l.group && offSet.has(l.group)) continue
    for (const piece of splitTags(l.body)) {
      const t = piece.trim()
      if (t && !drop.has(tagKey(t))) kept.push(t)
    }
  }
  return kept.join(', ')
}

// ---- highlighting -------------------------------------------------------------------------------------------

/** The text as runs to draw behind the textarea: [{text, kind, mark, off}] per line, the runs of a line
 *  joined giving the line back exactly (the overlay must line up with the textarea character for
 *  character). kind: 'header' | 'tag' | 'sep'. mark: the index of the LoRA a tag belongs to, or -1. */
export function highlight(raw, { off = [], marks = [] } = {}) {
  const offSet = new Set(off)
  return parseLines(raw).map((l) => {
    const groupOff = !!(l.group && offSet.has(l.group))
    const runs = []
    if (l.header) runs.push({ text: l.header, kind: 'header', mark: -1, off: groupOff })
    const pieces = splitTags(l.body)
    pieces.forEach((piece, i) => {
      const lead = piece.length - piece.trimStart().length
      const trail = piece.length - piece.trimEnd().length
      if (lead) runs.push({ text: piece.slice(0, lead), kind: 'sep', mark: -1, off: groupOff })
      const core = piece.slice(lead, piece.length - trail)
      if (core) {
        const key = tagKey(core)
        const mark = marks.findIndex((m) => m.keys.has(key))
        runs.push({ text: core, kind: 'tag', mark, off: groupOff || (mark >= 0 && !marks[mark].on) })
      }
      if (trail) runs.push({ text: piece.slice(piece.length - trail), kind: 'sep', mark: -1, off: groupOff })
      if (i < pieces.length - 1) runs.push({ text: ',', kind: 'sep', mark: -1, off: groupOff })
    })
    return runs
  })
}

/** The same runs as ranges of the whole text, [{start, end, kind, mark, off}] in order, for painting it
 *  in one piece (lib/paint.js). A plain tag (no LoRA's, not left out) needs no paint and is not listed. */
export function paintRanges(raw, opts) {
  const out = []
  let at = 0
  for (const runs of highlight(raw, opts)) {
    for (const r of runs) {
      if (r.kind !== 'tag' || r.mark >= 0 || r.off) out.push({ start: at, end: at + r.text.length, kind: r.kind, mark: r.mark, off: r.off })
      at += r.text.length
    }
    at += 1 // the line's "\n"
  }
  return out
}

// ---- the Danbooru tag list ----------------------------------------------------------------------------------

// Danbooru's categories, as the list numbers them.
export const CATEGORY = { 0: 'general', 1: 'artist', 3: 'copyright', 4: 'character', 5: 'meta' }

/** danbooru.csv (tag,category,count,"alias,alias") into [{name, cat, count, aliases}], most used first. */
export function parseTagList(csv) {
  const out = []
  for (const line of String(csv).split('\n')) {
    if (!line) continue
    // name,cat,count[,"aliases"] - names never hold a comma; the aliases column may be quoted
    const a = line.indexOf(',')
    const b = line.indexOf(',', a + 1)
    if (a < 0 || b < 0) continue
    const c = line.indexOf(',', b + 1)
    const name = line.slice(0, a)
    const cat = Number(line.slice(a + 1, b)) || 0
    const count = Number(c < 0 ? line.slice(b + 1) : line.slice(b + 1, c)) || 0
    let aliases = c < 0 ? '' : line.slice(c + 1).trim()
    if (aliases.startsWith('"')) aliases = aliases.slice(1, aliases.endsWith('"') ? -1 : undefined)
    out.push({ name, cat, count, aliases: aliases ? aliases.split(',').filter(Boolean) : [] })
  }
  return out.sort((x, y) => y.count - x.count)
}

/** How a Danbooru tag is written in a prompt: underscores as spaces (but not in faces like ^_^),
 *  brackets escaped so the prompt does not read them as weights. */
export function promptText(name) {
  const t = /[a-z0-9]{2}/i.test(name) ? name.replace(/_/g, ' ') : name
  return t.replace(/([()[\]{}])/g, '\\$1')
}

/** The best matches for what is being typed, from the LoRAs' own tags first, then the Danbooru list:
 *  tags that start with it, then aliases that do, then tags with a word that does. */
export function suggest(query, { list = [], extra = [], limit = 10 } = {}) {
  const q = tagKey(query).replace(/ /g, '_')
  if (q.length < 1) return []
  const out = []
  const seen = new Set()
  const add = (s) => {
    const k = tagKey(s.name)
    if (seen.has(k) || out.length >= limit) return
    seen.add(k)
    out.push(s)
  }
  for (const e of extra) {
    const n = e.name.toLowerCase().replace(/ /g, '_')
    if (n.startsWith(q) || n.includes(`_${q}`) || (q.length >= 3 && n.includes(q))) add({ ...e, insert: e.name })
  }
  if (q.length < 2) return out
  const alias = []
  const word = []
  for (const t of list) {
    if (out.length >= limit) break
    if (t.name.startsWith(q)) { add({ name: t.name, cat: t.cat, count: t.count, insert: promptText(t.name) }); continue }
    if (alias.length < limit) {
      const a = t.aliases.find((x) => x.startsWith(q))
      if (a) { alias.push({ name: t.name, cat: t.cat, count: t.count, alias: a, insert: promptText(t.name) }); continue }
    }
    if (word.length < limit && t.name.includes(`_${q}`)) word.push({ name: t.name, cat: t.cat, count: t.count, insert: promptText(t.name) })
  }
  alias.forEach(add)
  word.forEach(add)
  return out
}

/** The tag being typed at `caret`: {start, end, text} (start after the comma/line start and spaces). */
export function wordAt(value, caret) {
  let start = caret
  let depth = 0
  while (start > 0) {
    const c = value[start - 1]
    if (c === '\n') break
    if (c === ',' && depth === 0) break
    if (c === ')') depth++
    if (c === '(' && depth > 0) depth--
    start--
  }
  const lineStart = value.lastIndexOf('\n', caret - 1) + 1
  const lineEnd = value.indexOf('\n', lineStart)
  const m = HEADER.exec(value.slice(lineStart, lineEnd < 0 ? undefined : lineEnd))
  if (m) {
    // the "<name" of a group header is not a tag; the text after it is
    const bodyAt = lineStart + (m[0].length - m[3].length)
    const nameEnd = lineStart + m[1].length + 1 + m[2].length
    if (caret <= nameEnd) return { start: caret, end: caret, text: '', header: true }
    if (start < bodyAt) start = bodyAt
  }
  while (start < caret && /[\s(]/.test(value[start])) start++
  return { start, end: caret, text: value.slice(start, caret) }
}

/** "1234567" -> "1.2M" */
export const shortCount = (n) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1e3 ? `${Math.round(n / 1e3)}k` : String(n || ''))
