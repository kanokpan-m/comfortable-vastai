// All geometry and brush sizes refer to original image pixels, independent of zoom.
const TILE = 64
const clamp = (n, a, b) => Math.min(b, Math.max(a, n))
export const fields = ['generate', 'protect', 'blend', 'mix']

// Separable max/min and box blur. Each scan line is linear, even for a large brush margin.
function pass(input, w, h, vertical, radius, mode) {
  const out = new Uint8Array(input.length)
  const stride = vertical ? w : 1, length = vertical ? h : w
  const queue = new Int32Array(length)
  for (let line = 0; line < (vertical ? w : h); line++) {
    const start = vertical ? line : line * w
    let head = 0, tail = 0, sum = 0, end = 0
    for (let x = 0; x < length; x++) {
      const left = Math.max(0, x - radius)
      while (end < length && end <= x + radius) {
        const v = input[start + end * stride]
        if (!mode) sum += v
        else {
          while (tail > head && mode * (input[start + queue[tail - 1] * stride] - v) <= 0) tail--
          queue[tail++] = end
        }
        end++
      }
      if (!mode) {
        if (x > radius) sum -= input[start + (left - 1) * stride]
        out[start + x * stride] = Math.round(sum / (end - left))
      } else {
        while (queue[head] < left) head++
        out[start + x * stride] = input[start + queue[head] * stride]
      }
    }
  }
  return out
}

export function generationMask(doc, grow = 0, feather = 0) {
  const { w, h, generate, protect, blend } = doc
  let a = generate.map((v, i) => blend[i] || v)
  for (let i = 0; i < a.length; i++) if (protect[i]) a[i] = 0
  for (const [radius, mode] of [[Math.abs(grow), Math.sign(grow)], [feather, 0]]) {
    if (radius) for (const vertical of [false, true]) a = pass(a, w, h, vertical, radius, mode)
  }
  for (let i = 0; i < a.length; i++) if (protect[i]) a[i] = 0
  return a
}

// The composite has its own matte. Protection wins even when painting over it.
export function fromMask(doc, fallback = 0) {
  const out = doc.generate.map((v, i) => doc.blend[i] || v)
  return out.some(Boolean) ? out : out.fill(fallback)
}

export function compositePixel(dst, a, b, k, amount, q = k) {
  if (!amount || amount === 255) {
    const src = amount ? b : a
    for (let j = 0; j < 4; j++) dst[q + j] = src[k + j]
    return
  }
  const first = (255 - amount) * a[k + 3], second = amount * b[k + 3], total = first + second
  for (let j = 0; j < 3; j++) dst[q + j] = total ? Math.round((a[k + j] * first + b[k + j] * second) / total) : 0
  dst[q + 3] = Math.round(total / 255)
}

export class MaskDocument {
  constructor(w, h) {
    this.w = w
    this.h = h
    for (const key of fields) this[key] = new Uint8Array(w * h)
    this.mix.fill(255)
    this.undo = []
    this.redo = []
    this.tiles = new Map()
  }

  // Store each touched tile once per stroke. Use the initial value to keep opacity
  // independent of pointer frequency, even if the stroke crosses itself.
  touch(key, x, y) {
    const token = key + ':' + x + ':' + y
    if (!this.tiles.has(token)) {
      const tile = { x, y, key, data: new Uint8Array(TILE * TILE) }
      this.swap(tile, true)
      this.tiles.set(token, tile)
    }
    return this.tiles.get(token)
  }
  swap(t, capture = false) {
    const data = this[t.key]
    for (let y = t.y; y < Math.min(t.y + TILE, this.h); y++) {
      const offset = (y - t.y) * TILE
      for (let x = t.x; x < Math.min(t.x + TILE, this.w); x++) {
        const i = y * this.w + x, j = offset + x - t.x, old = data[i]
        if (!capture) data[i] = t.data[j]
        t.data[j] = old
      }
    }
  }
  replace(key, values) {
    const data = this[key]
    for (let i = 0; i < data.length; i++) {
      const v = typeof values === 'number' ? values : values[i]
      if (data[i] === v) continue
      this.touch(key, Math.floor((i % this.w) / TILE) * TILE, Math.floor(i / this.w / TILE) * TILE)
      data[i] = v
    }
  }
  commit() {
    if (!this.tiles.size) return false
    this.redo = []
    this.undo.push([...this.tiles.values()])
    this.tiles.clear()
    let count = this.undo.reduce((n, row) => n + row.length, 0)
    while (this.undo.length > 1 && (this.undo.length > 70 || count > 16384)) count -= this.undo.shift().length
    return true
  }
  step(redo = false) {
    const row = (redo ? this.redo : this.undo).pop()
    if (!row) return
    for (const t of row) this.swap(t)
    ;(redo ? this.undo : this.redo).push(row)
  }

  stroke(a, b, brush, polygon = null) {
    const { key, target, size, hardness, opacity } = brush
    const radius = size / 2, soft = Math.max(.0001, radius * (1 - hardness / 100))
    const x0 = size === 1 ? Math.floor(a.x) + .5 : a.x, y0 = size === 1 ? Math.floor(a.y) + .5 : a.y
    const dx = (size === 1 ? Math.floor(b.x) + .5 : b.x) - x0
    const dy = (size === 1 ? Math.floor(b.y) + .5 : b.y) - y0
    const len = dx * dx + dy * dy || 1
    const l = Math.max(0, Math.floor(Math.min(x0, x0 + dx) - radius))
    const t = Math.max(0, Math.floor(Math.min(y0, y0 + dy) - radius))
    const r = Math.min(this.w, Math.ceil(Math.max(x0, x0 + dx) + radius))
    const bot = Math.min(this.h, Math.ceil(Math.max(y0, y0 + dy) + radius))
    const box = polygon || { l, t, r, bot }
    for (let ty = box.t & ~(TILE - 1); ty < box.bot; ty += TILE) {
      for (let tx = box.l & ~(TILE - 1); tx < box.r; tx += TILE) {
        let tile
        for (let y = Math.max(box.t, ty); y < Math.min(box.bot, ty + TILE); y++) {
          for (let x = Math.max(box.l, tx); x < Math.min(box.r, tx + TILE); x++) {
            const i = y * this.w + x
            let weight
            if (polygon) weight = polygon.alpha[((y - box.t) * (box.r - box.l) + x - box.l) * 4 + 3] / 255
            else {
              const u = x + .5 - x0, v = y + .5 - y0
              const f = clamp((dx * u + dy * v) / len, 0, 1)
              weight = Math.min(1, (radius - Math.hypot(u - f * dx, v - f * dy)) / soft)
            }
            if (weight <= 0 || (key === 'mix' && this.protect[i])) continue
            tile ||= this.touch(key, tx, ty)
            const old = tile.data[(y - ty) * TILE + x - tx]
            const value = key === 'protect' ? target : Math.round(old + (target - old) * weight * opacity / 100)
            this[key][i] = target >= old ? Math.max(this[key][i], value) : Math.min(this[key][i], value)
          }
        }
      }
    }
    return box
  }
}
