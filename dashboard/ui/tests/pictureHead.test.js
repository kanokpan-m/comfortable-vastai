import test from 'node:test'
import assert from 'node:assert/strict'
import { headParts, settingsPart } from '../src/lib/pictureHead.js'

const u32 = (n) => [(n >>> 24) & 255, (n >>> 16) & 255, (n >>> 8) & 255, n & 255]
const chunk = (type, data) => [...u32(data.length), ...[...type].map((c) => c.charCodeAt(0)), ...data, 0, 0, 0, 0]
const SIG = [137, 80, 78, 71, 13, 10, 26, 10]
const text = (k, v) => chunk('tEXt', [...Buffer.from(`${k}\0${v}`, 'latin1')])
const pixels = (n) => chunk('IDAT', new Array(n).fill(7))
const join = (parts) => Buffer.concat(parts.map((p) => Buffer.from(p)))
const types = (bytes) => {
  const out = []
  for (let off = 8; off + 12 <= bytes.length;) {
    const len = bytes.readUInt32BE(off)
    out.push(bytes.toString('latin1', off + 4, off + 8))
    off += 12 + len
  }
  return out
}

test('a PNG keeps every chunk but its pixels', () => {
  const png = Uint8Array.from([...SIG, ...chunk('IHDR', new Array(13).fill(1)), ...text('serene', '{"seed":7}'), ...pixels(5000), ...pixels(5000),
    ...text('parameters', 'after the pixels'), ...chunk('IEND', [])])
  const head = join(headParts(png))
  assert.deepEqual(types(head), ['IHDR', 'tEXt', 'tEXt', 'IEND'])
  assert.ok(head.includes('{"seed":7}') && head.includes('after the pixels'))
  assert.ok(head.length < 200)
  assert.deepEqual([...head.subarray(-12)], [0, 0, 0, 0, 73, 69, 78, 68, 0xae, 0x42, 0x60, 0x82]) // a true IEND, checksum and all
})

test('a PNG cut short, or without pixels, goes whole', () => {
  const whole = [...SIG, ...chunk('IHDR', new Array(13).fill(1)), ...pixels(500), ...chunk('IEND', [])]
  assert.equal(headParts(Uint8Array.from(whole.slice(0, 200))), null)
  assert.equal(headParts(Uint8Array.from(whole.slice(0, -12))), null)
  assert.equal(headParts(Uint8Array.from([...SIG, ...chunk('IHDR', new Array(13).fill(1)), ...chunk('IEND', [])])), null)
})

test('a JPEG is cut where its pixels start', () => {
  const seg = (marker, data) => [0xff, marker, ...[(data.length + 2) >> 8, (data.length + 2) & 255], ...data]
  const exif = [...Buffer.from('Exif\0\0 Steps: 20, Seed: 99', 'latin1')]
  const jpeg = Uint8Array.from([0xff, 0xd8, ...seg(0xe1, exif), ...seg(0xdb, new Array(64).fill(1)), ...seg(0xc0, new Array(15).fill(1)),
    0xff, 0xda, 0, 8, 1, 2, 3, 4, 5, 6, ...new Array(4000).fill(9), 0xff, 0xd9])
  const head = join(headParts(jpeg))
  assert.ok(head.includes('Seed: 99'))
  assert.ok(head.length < 200)
  assert.deepEqual([...head.subarray(-6)], [0xff, 0xda, 0, 2, 0xff, 0xd9])
  assert.equal(headParts(Uint8Array.from([0xff, 0xd8, 1, 2, 3, 4, 5])), null) // not the segments a JPEG has
})

test('other files go whole', () => {
  assert.equal(headParts(Uint8Array.from(Buffer.from('RIFF....WEBPVP8 ............'))), null)
})

test('settingsPart gives a small file of the same name, or the file itself', async () => {
  const png = Uint8Array.from([...SIG, ...chunk('IHDR', new Array(13).fill(1)), ...text('serene', '{}'), ...pixels(200000), ...chunk('IEND', [])])
  const file = new File([png], 'fox.png', { type: 'image/png' })
  const head = await settingsPart(file)
  assert.equal(head.name, 'fox.png')
  assert.equal(head.type, 'image/png')
  assert.ok(head.size < 200)
  const small = new File([png.subarray(0, 1000)], 'small.png', { type: 'image/png' })
  assert.equal(await settingsPart(small), small)
  const other = new File([new Uint8Array(100000)], 'x.webp', { type: 'image/webp' })
  assert.equal(await settingsPart(other), other)
})
