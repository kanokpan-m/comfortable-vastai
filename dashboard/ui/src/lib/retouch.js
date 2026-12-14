// Retouch's own rules, apart from the screen (views/RetouchView.vue): what counts as one painted spot, what is cut
// out around it, the size it is redrawn at, and the words the model gets for it. From cosketch's Redo (pc/web/fix.js).
import { splitTags, tagKey } from './prompt.js'

/** Opens Retouch in a browser tab of its own: from = {path: a gallery picture} or {view: a result or an upload}. */
export function retouchUrl(from = {}, loc = location) {
  const search = new URLSearchParams(loc.search)
  search.delete('embed') // from ComfyUI's sidebar: the new tab has the whole window
  const q = new URLSearchParams()
  if (from.path) q.set('path', from.path)
  else if (from.view) for (const k of ['filename', 'subfolder', 'type']) if (from.view[k]) q.set(k, from.view[k])
  const s = search.toString()
  const h = q.toString()
  return `${loc.pathname}${s ? `?${s}` : ''}#/retouch${h ? `?${h}` : ''}`
}
export const openRetouch = (from) => window.open(retouchUrl(from), '_blank', 'noopener')

// ---- what is painted: strokes, lassos, found faces ------------------------------------------------------------------
// The mask is a list of operations in picture pixels, drawn again from the start on Undo:
//   {kind: 'brush' | 'erase', size, pts: [[x, y], ...]}, {kind: 'lasso', pts}, {kind: 'ovals', boxes: [[x, y, w, h]]},
//   {kind: 'image', url} (an outline a detector gave; images: url -> picture), {kind: 'clear'}
export const TINT = '#ff4d8d' // the paint's colour on the screen; the mask itself is how see-through it is
export function drawOp(ctx, op, k, { images, from = 0 } = {}) {
  const { width, height } = ctx.canvas
  ctx.globalCompositeOperation = op.kind === 'erase' ? 'destination-out' : 'source-over'
  ctx.fillStyle = ctx.strokeStyle = TINT
  if (op.kind === 'clear') ctx.clearRect(0, 0, width, height)
  else if (op.kind === 'ovals') {
    for (const [x, y, w, h] of op.boxes) {
      ctx.beginPath()
      ctx.ellipse((x + w / 2) * k, (y + h / 2) * k, (w / 2) * k, (h / 2) * k, 0, 0, Math.PI * 2)
      ctx.fill()
    }
  } else if (op.kind === 'image') {
    const im = images?.get(op.url)
    if (im) ctx.drawImage(im, 0, 0, width, height)
  } else if (op.kind === 'lasso') {
    if (op.pts.length < 3) return
    ctx.beginPath()
    op.pts.forEach(([x, y], i) => (i ? ctx.lineTo(x * k, y * k) : ctx.moveTo(x * k, y * k)))
    ctx.closePath()
    ctx.fill()
  } else if (op.pts.length) {
    const pts = op.pts.slice(Math.max(0, from - 1)) // from: only the stroke's newest part
    ctx.lineCap = ctx.lineJoin = 'round'
    ctx.lineWidth = op.size * k
    ctx.beginPath()
    ctx.moveTo(pts[0][0] * k, pts[0][1] * k)
    if (pts.length === 1) ctx.lineTo(pts[0][0] * k + 0.01, pts[0][1] * k)
    for (const [x, y] of pts.slice(1)) ctx.lineTo(x * k, y * k)
    ctx.stroke()
  }
}

// ---- spots: separate painted parts, each redrawn on its own --------------------------------------------------------
const GAP = 0.02 // parts closer than this share of the picture's longer side are one spot
const union = (a, b) => {
  const x = Math.min(a.x, b.x)
  const y = Math.min(a.y, b.y)
  return { x, y, w: Math.max(a.x + a.w, b.x + b.w) - x, h: Math.max(a.y + a.h, b.y + b.h) - y }
}
const near = (a, b, gap) => a.x - gap < b.x + b.w && b.x - gap < a.x + a.w && a.y - gap < b.y + b.h && b.y - gap < a.y + a.h

/** The bounds of each separate painted part, in picture pixels, reading order. `grid` is the mask made small
 *  (gw x gh values, over `min` is painted), W x H the picture. Parts whose bounds meet or nearly meet are one:
 *  the server tells spots apart by their bounds. `separate` false: everything painted is one spot. */
export function spotsOf(grid, gw, gh, W, H, { separate = true, min = 24, gap = GAP } = {}) {
  const seen = new Uint8Array(gw * gh)
  const found = []
  const sx = W / gw
  const sy = H / gh
  for (let i = 0; i < grid.length; i++) {
    if (seen[i] || grid[i] <= min) continue
    let x0 = gw, y0 = gh, x1 = -1, y1 = -1
    const todo = [i]
    seen[i] = 1
    while (todo.length) {
      const c = todo.pop()
      const x = c % gw
      const y = (c - x) / gw
      x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y)
      for (let dy = -1; dy <= 1; dy++) {
        for (let dx = -1; dx <= 1; dx++) {
          const nx = x + dx
          const ny = y + dy
          const n = ny * gw + nx
          if (nx < 0 || ny < 0 || nx >= gw || ny >= gh || seen[n] || grid[n] <= min) continue
          seen[n] = 1
          todo.push(n)
        }
      }
    }
    // a cell more on each side: the small copy rounds the edges away
    const x = Math.max(0, Math.floor((x0 - 1) * sx))
    const y = Math.max(0, Math.floor((y0 - 1) * sy))
    found.push({ x, y, w: Math.min(W, Math.ceil((x1 + 2) * sx)) - x, h: Math.min(H, Math.ceil((y1 + 2) * sy)) - y })
  }
  const reach = separate ? gap * Math.max(W, H) : Infinity
  for (let again = true; again;) {
    again = false
    for (let a = 0; a < found.length && !again; a++) {
      for (let b = a + 1; b < found.length && !again; b++) {
        if (!near(found[a], found[b], reach)) continue
        found[a] = union(found[a], found[b])
        found.splice(b, 1)
        again = true
      }
    }
  }
  return found.sort((a, b) => a.y - b.y || a.x - b.x)
}

// The shapes SDXL was trained on, near one megapixel; the other families draw well at them too.
export const BUCKETS = [[768, 1344], [832, 1216], [896, 1152], [1024, 1024], [1152, 896], [1216, 832], [1344, 768]]
const MIN_SIDE = 256 // the least that is cut out: a smaller cut-out has too little around it to fit in with
const MAX_PIXELS = 1536 * 1536
const round16 = (n) => Math.max(256, Math.round(n / 16) * 16)

/** What is cut out around a spot and the size it is redrawn at: {box: {x, y, w, h}, width, height, scale}. `context`
 *  is how much of the surroundings come along, as a share of the spot's size (cosketch: 0.6). `scale` is how many
 *  times larger than in the picture it is drawn. The cut-out stays inside the picture. */
export function cutOut(area, W, H, context = 0.6) {
  const pad = Math.max(48, context * Math.max(area.w, area.h))
  let w = Math.min(W, Math.max(MIN_SIDE, area.w + 2 * pad))
  let h = Math.min(H, Math.max(MIN_SIDE, area.h + 2 * pad))
  const off = (s) => Math.abs(Math.log(s[0] / s[1] / (w / h)))
  const [bw, bh] = BUCKETS.reduce((best, s) => (off(s) < off(best) ? s : best))
  if (w / h < bw / bh) w = Math.min(W, (h * bw) / bh)
  else h = Math.min(H, (w * bh) / bw)
  w = Math.round(w)
  h = Math.round(h)
  let [width, height] = [bw, bh]
  if (Math.abs(Math.log(w / h / (bw / bh))) > 0.01) { // the picture's edge is in the way: the cut-out's own shape
    const r = w / h
    width = round16(Math.sqrt(1024 * 1024 * r))
    height = round16(Math.sqrt((1024 * 1024) / r))
  }
  if (w > width) { // a big area of a big picture: drawn at its own size, as far as the model can, so it isn't softened
    const k = Math.min(w / width, Math.sqrt(MAX_PIXELS / (width * height)))
    if (k > 1) [width, height] = [round16(width * k), round16(height * k)]
  }
  const place = (c, size, side) => Math.max(0, Math.min(side - size, Math.round(c - size / 2)))
  return { box: { x: place(area.x + area.w / 2, w, W), y: place(area.y + area.h / 2, h, H), w, h }, width, height, scale: width / w }
}

// ---- the words ------------------------------------------------------------------------------------------------------
const COLOURS = ['light blue', 'light brown', 'light green', 'light purple', 'dark blue', 'dark green', 'dark brown', 'dark red', 'red', 'orange', 'yellow',
  'green', 'blue', 'aqua', 'purple', 'pink', 'brown', 'black', 'white', 'grey', 'gray', 'silver', 'blonde', 'golden', 'multicolored', 'two tone', 'gradient']
function colourOf(key) {
  const c = COLOURS.find((x) => key.startsWith(`${x} `))
  return c ? key.slice(c.length + 1) : ''
}
// How much of somebody the whole picture shows: not true of a cut-out of it, where it makes a second, tiny figure.
const FRAMING = new Set(['full body', 'cowboy shot', 'upper body', 'lower body', 'wide shot', 'very wide shot', 'multiple views', 'feet out of frame', 'head out of frame', 'portrait', 'close up'])

/** A spot's prompt: its own words first (the model weighs earlier words more), then the picture's prompt without
 *  what says how much of the figure is shown, and without another colour for something the words give a colour
 *  ("green eyes" drops the picture's "blue eyes"; cosketch's areaPrompt). */
export function spotPrompt(words, main = '') {
  const own = splitTags(String(words || '').replace(/\n/g, ',')).map((t) => t.trim()).filter(Boolean)
  const keys = new Set(own.map(tagKey))
  const things = new Set([...keys].map(colourOf).filter(Boolean))
  const rest = splitTags(String(main || '').replace(/\n/g, ',')).map((t) => t.trim()).filter((t) => {
    const k = tagKey(t)
    return t && !keys.has(k) && !FRAMING.has(k) && !things.has(colourOf(k))
  })
  return [...own, ...rest].join(', ')
}

/** How much changes: the buttons, with what each is for. */
export const CHANGES = [
  { id: 'detail', label: 'Detail', change: 0.35, hint: 'Sharper and cleaner, the same shapes' },
  { id: 'repair', label: 'Repair', change: 0.6, hint: 'Fixes hands, eyes and messy edges' },
  { id: 'replace', label: 'Replace', change: 0.95, hint: 'Something new, from your words' },
]

/** What a detector's finds usually need, when nothing was typed (cosketch's detailer words). */
const PART_WORDS = {
  Faces: { words: 'detailed face, detailed eyes', keepOut: 'blurry face, deformed face' },
  Eyes: { words: 'detailed eyes', keepOut: 'blurry eyes' },
  Hands: { words: 'detailed hands, five fingers', keepOut: 'bad hands, extra fingers, fused fingers, missing fingers' },
}
export const partWords = (kind) => PART_WORDS[kind] || { words: '', keepOut: '' }
export function partOf(detector) {
  const n = String(detector || '').split('/').pop()
  return /eye/i.test(n) ? 'Eyes' : /face/i.test(n) ? 'Faces' : /hand/i.test(n) ? 'Hands' : /person/i.test(n) ? 'People'
    : /breast|nipple|nsfw|pussy|penis|genital/i.test(n) ? 'NSFW parts' : n.replace(/\.pt$/, '')
}
/** One button per kind of thing the installed detectors find: [{kind, detector}]. */
export function parts(detectors = []) {
  const seen = new Map()
  for (const d of detectors) if (!seen.has(partOf(d))) seen.set(partOf(d), d)
  return [...seen].map(([kind, detector]) => ({ kind, detector }))
}

/** Which line reader a ControlNet file wants of the cut-out (serene.py's preprocessors), or null when it isn't one
 *  that can hold a picture's shapes. */
export function holdReader(name) {
  const n = String(name || '').split('/').pop().toLowerCase()
  if (/inpaint|depth|pose|normal|ip.?adapter|reference|style|recolor|qr/.test(n)) return null
  if (/tile|blur/.test(n)) return 'none'
  if (/lineart|line.?art|anime.?line/.test(n)) return 'lineart'
  return /canny|union|scribble|control|edge|hed|mlsd|lllite/.test(n) ? 'canny' : null
}
