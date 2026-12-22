// The part of a picture file that says how it was made, without the picture itself: a few kilobytes of a file
// that is megabytes. Load settings sends this instead of the file, which over a slow upload is the difference
// between a second and minutes. The instance reads it as it would the whole file (picture_settings.py).
//
//   PNG:  every chunk but the pixels (IDAT): the size, the text chunks (ComfyUI's prompt and workflow, Serene's
//         stamp, A1111's parameters) and EXIF.
//   JPEG: everything before the scan data: EXIF (A1111 and Civitai write the parameters there) and the size.
// Anything else (WebP keeps its EXIF after the pixels) goes whole.

const PNG = [137, 80, 78, 71, 13, 10, 26, 10]
const IEND = new Uint8Array([0, 0, 0, 0, 73, 69, 78, 68, 0xae, 0x42, 0x60, 0x82])
const LIMIT = 8 << 20 // settings larger than this are not settings

function pngHead(bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  const parts = [bytes.subarray(0, 8)]
  let off = 8
  let size = 8
  let pixels = false
  while (off + 12 <= bytes.byteLength) {
    const len = view.getUint32(off)
    const type = String.fromCharCode(bytes[off + 4], bytes[off + 5], bytes[off + 6], bytes[off + 7])
    const end = off + 12 + len
    if (end > bytes.byteLength) return null // cut short: let the instance say so
    if (type === 'IEND') return pixels && !len ? [...parts, IEND] : null
    if (type === 'IDAT' || type === 'fdAT') pixels = true
    else {
      parts.push(bytes.subarray(off, end))
      size += end - off
      if (size > LIMIT) return null
    }
    off = end
  }
  return null
}

function jpegHead(bytes) {
  let off = 2
  while (off + 4 <= bytes.byteLength) {
    if (bytes[off] !== 0xff) return null
    const marker = bytes[off + 1]
    if (marker === 0xff) { off++; continue } // padding
    if (marker === 0xda) { // start of scan: the pixels follow
      if (off + 2 > LIMIT) return null
      return [bytes.subarray(0, off + 2), new Uint8Array([0, 2, 0xff, 0xd9])]
    }
    if (marker === 0xd9) return null
    if ((marker >= 0xd0 && marker <= 0xd7) || marker === 0x01) { off += 2; continue } // markers without a length
    off += 2 + ((bytes[off + 2] << 8) | bytes[off + 3])
  }
  return null
}

/** The settings-bearing part of a picture's bytes as a list of pieces, or null when the whole file is needed. */
export function headParts(bytes) {
  if (bytes.byteLength > 16 && PNG.every((b, i) => bytes[i] === b)) return pngHead(bytes)
  if (bytes.byteLength > 4 && bytes[0] === 0xff && bytes[1] === 0xd8) return jpegHead(bytes)
  return null
}

/** What to send in place of `file` to have its settings read: a small file of the same name and type, or the
 *  file itself when it can't be cut down (or is small anyway). */
export async function settingsPart(file) {
  if (!file || file.size < 64 << 10) return file
  try {
    const parts = headParts(new Uint8Array(await file.arrayBuffer()))
    if (!parts) return file
    const head = new File(parts, file.name || 'picture', { type: file.type })
    return head.size < file.size ? head : file
  } catch {
    return file
  }
}
