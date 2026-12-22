// Pictures from outside Serene (src/lib/handover.js). Run with: npm test.
import test from 'node:test'
import assert from 'node:assert/strict'
import { HANDOVER, MAX_BYTES, pastedPicture, pastedSource, readHandover } from '../src/lib/handover.js'

test('copies of a result or thumbnail from this dashboard can recover settings from the original', () => {
  const from = (src) => pastedSource('<img alt="picture" src="' + src + '">', 'https://example.org/gpu/1/#/serene')
  assert.deepEqual(from('api/create/view?filename=a.png&amp;subfolder=cat&amp;type=output'), { view: { filename: 'a.png', subfolder: 'cat', type: 'output' } })
  assert.deepEqual(from('/gpu/1/api/gallery/thumb?path=a%20b.png'), { path: 'a b.png' })
  assert.deepEqual(from('api/gallery/file?path=test%2Fa.png'), { path: 'test/a.png' })
  for (const src of ['https://elsewhere.com/gpu/1/api/gallery/file?path=a.png', '/gpu/2/api/gallery/file?path=a.png',
    'api/create/view?filename=a.png&type=input', 'api/gallery/file?path=..%2Fa.png', 'api/other?path=a.png', 'data:image/png;base64,abc'])
    assert.equal(from(src), null)
  assert.equal(pastedSource('', 'https://example.org/'), null)
})

const png = (name = 'a.png') => new File([new Uint8Array([1, 2, 3])], name, { type: 'image/png' })
const paste = (o, target) => ({ target, clipboardData: { files: o.files || [], items: o.items || [], getData: (k) => (k === 'text/plain' ? o.text || '' : '') } })

test('a pasted picture is found, as a file or as an item', () => {
  const f = png()
  assert.equal(pastedPicture(paste({ files: [f] })), f)
  assert.equal(pastedPicture(paste({ items: [{ kind: 'string', type: 'text/html' }, { kind: 'file', type: 'image/png', getAsFile: () => f }] })), f)
  assert.equal(pastedPicture(paste({ files: [new File(['x'], 'a.txt', { type: 'text/plain' })] })), null)
  assert.equal(pastedPicture(paste({})), null)
  assert.equal(pastedPicture({}), null)
})

test('text pasted into a text box stays text, a picture alone is taken there too', () => {
  const box = { tagName: 'TEXTAREA' }
  assert.equal(pastedPicture(paste({ files: [png()], text: '1girl, pixel art' }, box)), null)
  assert.ok(pastedPicture(paste({ files: [png()] }, box)))
  assert.ok(pastedPicture(paste({ files: [png()], text: 'a caption' }, { tagName: 'DIV' })), 'outside a text box the picture wins')
  assert.equal(pastedPicture(paste({ files: [png()], text: 'words' }, { tagName: 'DIV', isContentEditable: true })), null)
})

test('a hand-over message is read, and anything else is not Serene\'s', async () => {
  assert.equal(readHandover(null), null)
  assert.equal(readHandover('hello'), null)
  assert.equal(readHandover({ type: 'comfortable:workflow' }), null)
  assert.deepEqual(readHandover({ [HANDOVER]: 'hello' }), { hello: true })
  const bytes = new Uint8Array([137, 80, 78, 71]).buffer
  const got = readHandover({ [HANDOVER]: 'picture', bytes, type: 'image/png', name: 'Luffy: basic attack 1.PNG', denoise: 0.8 })
  assert.equal(got.file.name, 'Luffy_ basic attack 1.png')
  assert.equal(got.file.type, 'image/png')
  assert.deepEqual(new Uint8Array(await got.file.arrayBuffer()), new Uint8Array(bytes))
  assert.equal(got.denoise, 0.8)
  assert.equal(readHandover({ [HANDOVER]: 'picture', bytes, type: 'image/webp' }).file.name, 'picture.webp')
})

test('a hand-over that is not a usable picture is refused with the reason', () => {
  const bytes = new Uint8Array(8).buffer
  assert.match(readHandover({ [HANDOVER]: 'picture', bytes, type: 'image/svg+xml' }).refused, /PNG, JPEG and WebP/)
  assert.match(readHandover({ [HANDOVER]: 'picture', bytes: new ArrayBuffer(0), type: 'image/png' }).refused, /empty/)
  assert.match(readHandover({ [HANDOVER]: 'picture', bytes: 'data:image/png;base64,AAAA', type: 'image/png' }).refused, /empty/)
  assert.match(readHandover({ [HANDOVER]: 'picture', bytes: { byteLength: 5 }, type: 'image/png' }).refused, /empty/)
  assert.match(readHandover({ [HANDOVER]: 'picture', bytes: new ArrayBuffer(MAX_BYTES + 1), type: 'image/png' }).refused, /40 MB/)
  for (const denoise of [0, 3, 'much', undefined, -1]) assert.equal(readHandover({ [HANDOVER]: 'picture', bytes, type: 'image/png', denoise }).denoise, undefined)
})
