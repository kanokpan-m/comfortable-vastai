import { compositePixel, generationMask } from './maskStudio.js'

export function canvas(w, h) {
  const c = document.createElement('canvas')
  c.width = w
  c.height = h
  return c
}
export async function loadImage(src) {
  const url = src instanceof Blob ? URL.createObjectURL(src) : src
  try {
    const image = new Image()
    image.src = url
    await image.decode()
    return image
  } finally {
    if (src instanceof Blob) URL.revokeObjectURL(url)
  }
}

// Serene uses a centered cover resize. Map a generated frame back to that exact part
// of the source and leave the unused margins intact.
export function readImage(image, w, h, original) {
  const ctx = canvas(w, h).getContext('2d')
  if (original) ctx.putImageData(original, 0, 0)
  const scale = Math.min(w / image.width, h / image.height)
  const width = original ? Math.round(scale * image.width) : w
  const height = original ? Math.round(scale * image.height) : h
  const x = Math.floor((w - width) / 2), y = Math.floor((h - height) / 2)
  ctx.clearRect(x, y, width, height)
  ctx.drawImage(image, x, y, width, height)
  return ctx.getImageData(0, 0, w, h)
}

export const png = c => new Promise((resolve, reject) => c.toBlob(
  blob => blob ? resolve(blob) : reject(new Error('Could not encode the PNG.')), 'image/png'))
export function saveFile(blob, name) {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 30000)
}
export function grayCanvas(values, w, h) {
  const c = canvas(w, h), img = new ImageData(w, h)
  for (let i = 0, k = 0; i < values.length; i++, k += 4) {
    img.data[k] = img.data[k + 1] = img.data[k + 2] = values[i]
    img.data[k + 3] = 255
  }
  c.getContext('2d').putImageData(img, 0, 0)
  return c
}

export function renderPixels(ctx, doc, original, result, options, rect) {
  const { w, h, generate, blend, protect, mix } = doc
  const { l, t, r, bot } = rect || { l: 0, t: 0, r: w, bot: h }
  if (r <= l || bot <= t) return
  const image = ctx.createImageData(r - l, bot - t)
  const pixels = image.data, a = original.data, b = result?.data
  const { mode, view, strength, grow, feather, tint } = options
  const matte = view === 'output' ? generationMask(doc, grow, feather) : null
  for (let y = t, q = 0; y < bot; y++) {
    for (let x = l; x < r; x++, q += 4) {
      const i = y * w + x, k = i * 4, lock = protect[i]
      const amount = lock ? 0 : Math.round(mix[i] * strength / 100)
      if (view === 'output' || view === 'matte') {
        pixels[q] = pixels[q + 1] = pixels[q + 2] = matte ? matte[i] : amount
        pixels[q + 3] = 255
      } else if (mode === 'mix' && b && view !== 'original' && view !== 'generated') {
        compositePixel(pixels, a, b, k, amount, q)
      } else {
        const src = view === 'generated' && b ? b : a
        for (let j = 0; j < 4; j++) pixels[q + j] = src[k + j]
        if (view !== 'overlay') continue
        const useBlend = blend[i] > 0
        const color = lock ? green : useBlend ? gold : red
        const alpha = tint / 100 * (lock ? 1 : useBlend ? .3 + .7 * blend[i] / 255 : generate[i] / 255)
        if (alpha > 0) {
          for (let j = 0; j < 3; j++) pixels[q + j] += (color[j] - pixels[q + j]) * alpha
          pixels[q + 3] = Math.max(pixels[q + 3], 255 * alpha)
        }
      }
    }
  }
  ctx.putImageData(image, l, t)
}
const green = [23, 216, 139], gold = [255, 183, 32], red = [255, 57, 93]

// Store only editable mattes locally. Source and output pictures remain on the server.
export async function localLayers(key, data) {
  const db = await new Promise((resolve, reject) => {
    const r = indexedDB.open('serene-masks', 1)
    r.onupgradeneeded = () => r.result.createObjectStore('layers')
    r.onsuccess = () => resolve(r.result)
    r.onerror = () => reject(r.error)
  })
  try {
    return await new Promise((resolve, reject) => {
      const tx = db.transaction('layers', data ? 'readwrite' : 'readonly')
      const store = tx.objectStore('layers')
      const req = data ? store.put(data, key) : store.get(key)
      tx.oncomplete = () => resolve(req.result)
      tx.onabort = () => reject(tx.error)
    })
  } finally { db.close() }
}
