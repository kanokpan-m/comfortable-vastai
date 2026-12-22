// Pictures that reach Serene from outside it: pasted from the clipboard (Ctrl+V), or handed over by the window of
// another app that opened Serene (Sprite Bench's "Send to Serene"). Only manual paste asks how to use it.
//
// The hand-over, by window messages, all under the key "comfortableSerene":
//   opener -> Serene   { comfortableSerene: 'hello' }                                  asked again until answered
//   Serene -> opener   { comfortableSerene: 'ready' }                                  Serene is up and can take one
//   opener -> Serene   { comfortableSerene: 'picture', bytes, type, name, denoise? }   bytes: an ArrayBuffer
//   Serene -> opener   { comfortableSerene: 'taken' } or { comfortableSerene: 'refused', why }
// Serene only listens to the window that opened it, and a message can do no more than a person choosing a file.

export const HANDOVER = 'comfortableSerene'
export const MAX_BYTES = 40 * 1024 * 1024
const KINDS = { 'image/png': 'png', 'image/jpeg': 'jpg', 'image/webp': 'webp' }

/** The picture in a paste, or null. Text pasted into a text box is left to that box, even when a picture comes with it. */
export function pastedPicture(event) {
  const data = event?.clipboardData
  if (!data) return null
  const at = event.target
  const typing = !!at && (/^(INPUT|TEXTAREA)$/.test(at.tagName || '') || !!at.isContentEditable)
  if (typing && (data.getData?.('text/plain') || '').trim()) return null
  for (const file of Array.from(data.files || [])) if (KINDS[file.type]) return file
  for (const item of Array.from(data.items || [])) {
    if (item.kind !== 'file' || !KINDS[item.type]) continue
    const file = item.getAsFile?.()
    if (file) return file
  }
  return null
}

// Clipboard images can lose their metadata. Resolve copies of our own results to the original on the
// instance. Never navigate to, render or fetch clipboard HTML or a clipboard URL.
export function pastedSource(html, base) {
  const src = /<img\b[^>]*?\ssrc\s*=\s*["']([^"']+)["']/i.exec(html || '')?.[1]
  if (!src) return null
  let url
  try { url = new URL(src.replace(/&amp;/gi, '&'), base) } catch { return null }
  const api = new URL('api/', base)
  if (url.origin !== api.origin || !url.pathname.startsWith(api.pathname)) return null
  const route = url.pathname.slice(api.pathname.length)
  const get = (key) => url.searchParams.get(key) || ''
  const safe = (s) => !s.startsWith('/') && !s.includes('\\') && !s.split('/').includes('..')
  if (route === 'gallery/file' || route === 'gallery/thumb') {
    const path = get('path')
    if (path && safe(path)) return { path }
  } else if (route === 'create/view') {
    const filename = get('filename'), subfolder = get('subfolder'), type = get('type') || 'output'
    if (filename && safe(filename) && !filename.includes('/') && safe(subfolder) && type === 'output')
      return { view: { filename, subfolder, type } }
  }
  return null
}

/** What a window message asks of Serene: { hello }, { file, denoise } or { refused: why }. Null for any other message. */
export function readHandover(data) {
  const kind = data && typeof data === 'object' ? data[HANDOVER] : null
  if (kind === 'hello') return { hello: true }
  if (kind !== 'picture') return null
  const type = String(data.type || '')
  if (!KINDS[type]) return { refused: 'Serene takes PNG, JPEG and WebP pictures.' }
  if (!(data.bytes instanceof ArrayBuffer) || !data.bytes.byteLength) return { refused: 'The picture came empty.' }
  if (data.bytes.byteLength > MAX_BYTES) return { refused: 'The picture is larger than 40 MB.' }
  const stem = String(data.name || 'picture').replace(/\.[a-z0-9]+$/i, '').replace(/[^\w .-]+/g, '_').trim().slice(0, 60) || 'picture'
  const n = Number(data.denoise)
  return { file: new File([data.bytes], `${stem}.${KINDS[type]}`, { type }), denoise: n >= 0.05 && n <= 1 ? Math.round(n * 100) / 100 : undefined }
}
