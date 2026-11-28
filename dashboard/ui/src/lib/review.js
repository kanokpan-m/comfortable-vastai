// LoRA dataset review (the hub's /hub/review routes, tools/lora_review.py): what the grid filters and the
// coverage view group by, worked out from each picture's record and caption.
import { hubApi } from './hub'

export const STATES = ['accept', 'reject', 'undecided']
export const VIEW_TAGS = ['from side', 'from behind', 'from above', 'from below']
export const FRAMINGS = ['face', 'chest', 'waist', 'thighs', 'full']
// Eight camera sectors of 45°, front first, going round through the + side.
export const ANGLES = ['front', '+45°', '+90°', '+135°', 'back', '−135°', '−90°', '−45°']

export const q = (d, extra = {}) => new URLSearchParams({ d, ...extra }).toString()
export const pictureUrl = (d, name, kind = 'picture') => `hub/review/picture?${q(d, { name, kind })}`

export const reviewApi = {
  datasets: () => hubApi.get('review/datasets'),
  items: (d) => hubApi.get(`review/items?${q(d)}`),
  card: (d, name) => hubApi.get(`review/card?${q(d, { name })}`),
  status: (d) => hubApi.get(`review/status?${q(d)}`),
  decide: (d, names, state) => hubApi.post(`review/decide?${q(d)}`, { names, state }),
  caption: (d, name, parts, unlock) => hubApi.post(`review/caption?${q(d)}`, { name, parts, unlock_fixed: !!unlock }),
  approve: (d, sha) => hubApi.post(`review/approve?${q(d)}`, { confirm: true, bundle_sha256: sha }),
}

export function angleOf(az) {
  if (az === null || az === undefined || Number.isNaN(Number(az))) return '?'
  const i = ((Math.round(Number(az) / 45) % 8) + 8) % 8
  return ANGLES[i]
}

export function elevationOf(el) {
  if (el === null || el === undefined) return '?'
  return el < -10 ? 'below' : el > 10 ? 'above' : 'level'
}

export const allTags = (it) => [...it.parts.fixed_a, ...it.parts.droppable, ...it.parts.fixed_b]

/** The fields the filters work on, added to each item once. */
export function derive(it) {
  const tags = allTags(it)
  const views = tags.filter((t) => VIEW_TAGS.includes(t))
  return {
    ...it,
    tags,
    tagSet: new Set(tags),
    views: views.length ? views : ['(no view tag)'],
    backgrounds: tags.filter((t) => t.endsWith(' background') && t !== 'simple background'),
    angle: angleOf(it.azimuth),
    elevationBand: elevationOf(it.elevation),
  }
}

/** Does an item pass the filters? tags: {tag: 'in' | 'out'}. */
export function passes(it, f) {
  if (f.subset && it.subset !== f.subset) return false
  if (f.block && it.block !== f.block) return false
  if (f.framing && it.framing !== f.framing) return false
  if (f.look && it.look !== f.look) return false
  if (f.view && !it.views.includes(f.view)) return false
  if (f.background && !it.backgrounds.includes(f.background)) return false
  if (f.angle && it.angle !== f.angle) return false
  if (f.state && it.state !== f.state) return false
  if (f.edited && !it.edited) return false
  for (const [tag, mode] of Object.entries(f.tags || {})) {
    if (mode === 'in' && !it.tagSet.has(tag)) return false
    if (mode === 'out' && it.tagSet.has(tag)) return false
  }
  if (f.text) {
    const s = f.text.toLowerCase()
    if (!it.name.toLowerCase().includes(s) && !it.caption_now.toLowerCase().includes(s)) return false
  }
  return true
}

/** {value: count} of one field over items; arrays count each value. */
export function countBy(items, key) {
  const out = {}
  for (const it of items) {
    const v = it[key]
    for (const x of Array.isArray(v) ? v : [v]) if (x !== null && x !== undefined && x !== '') out[x] = (out[x] || 0) + 1
  }
  return out
}

export function tagCounts(items) {
  const out = new Map()
  for (const it of items) for (const t of it.tags) out.set(t, (out.get(t) || 0) + 1)
  return [...out.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
}

/** Pictures per angle x framing (x look), counting what would be trained on (rejected ones left out). */
export function coverage(items, { look = '', training = null } = {}) {
  const kept = items.filter((it) => it.state !== 'reject' && (!training || training.includes(it.subset)))
  const framings = [...FRAMINGS, ...Object.keys(countBy(kept, 'framing')).filter((f) => !FRAMINGS.includes(f))]
  const angles = [...ANGLES, ...(kept.some((it) => it.angle === '?') ? ['?'] : [])]
  const cells = {}
  const looks = {}
  for (const it of kept) {
    const key = `${it.angle}|${it.framing}`
    looks[key] = looks[key] || {}
    looks[key][it.look] = (looks[key][it.look] || 0) + 1
    if (look && it.look !== look) continue
    cells[key] = (cells[key] || 0) + 1
  }
  const elevation = {}
  for (const it of kept) {
    if (look && it.look !== look) continue
    const key = `${it.angle}|${it.elevationBand}`
    elevation[key] = (elevation[key] || 0) + 1
  }
  return { angles, framings, cells, looks, elevation, total: kept.filter((it) => !look || it.look === look).length }
}
