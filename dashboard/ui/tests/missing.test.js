// Install missing on Serene's "From a picture" (src/lib/missing.js). Run with: npm test.
import test from 'node:test'
import assert from 'node:assert/strict'
import { fillIn, firstTry, installRow, installSize, notShown, stillMissing } from '../src/lib/missing.js'

const families = { sdxl: { fast: true }, anima: { fast: false } }
const models = [{ name: 'sd15.safetensors', family: 'sdxl' }, { name: 'a/wai.safetensors', family: 'sdxl' }, { name: 'yume.safetensors', family: 'sdxl' }]
const form = (o = {}) => ({ model: 'sd15.safetensors', family: '', fast: false, loras: [], vae: '', controls: [], prompt: 'a knight', steps: 30, ...o })
const ACTIVE = new Set(['queued', 'downloading'])

test('once installed, the model, LoRAs, VAE, ControlNet and Fast fill the gaps and nothing else changes', () => {
  const f = form({ loras: [{ name: 'b.safetensors', strength: 1 }], controls: [{ image: 'p.png', model: '' }] })
  const first = firstTry({ loras: [{ name: 'b.safetensors' }] }, f)
  f.prompt = 'a knight, typed meanwhile'
  const n = fillIn(f, {
    model: 'a/wai.safetensors', fast: true, vae: 'v.safetensors', steps: 12, prompt: 'a knight', controls: [{ model: 'pose.safetensors' }],
    loras: [{ name: 'a.safetensors', strength: 0.5 }, { name: 'b.safetensors', strength: 0.9 }],
  }, first, { models, families, title: (x) => `T ${x}` })
  assert.equal(n, 5)
  assert.equal(f.model, 'a/wai.safetensors')
  assert.equal(f.prompt, 'a knight, typed meanwhile')
  assert.equal(f.steps, 30)
  assert.deepEqual(f.loras, [{ name: 'a.safetensors', strength: 0.5, title: 'T a.safetensors', on: true, tags: true }, { name: 'b.safetensors', strength: 1 }])
  assert.deepEqual([f.vae, f.fast, f.controls[0].model, f.family], ['v.safetensors', true, 'pose.safetensors', ''])
})

test('a model picked meanwhile is kept, and a LoRA taken out does not come back', () => {
  const f = form({ loras: [{ name: 'b.safetensors' }] })
  const first = firstTry({ loras: [{ name: 'b.safetensors' }] }, f)
  f.model = 'yume.safetensors'
  f.loras = []
  assert.equal(fillIn(f, { model: 'a/wai.safetensors', loras: [{ name: 'b.safetensors' }] }, first, { models, families }), 0)
  assert.deepEqual([f.model, f.loras], ['yume.safetensors', []])
})

test('no model before: the picture\'s wins over the one taken by itself', () => {
  const f = form({ model: '' })
  const first = firstTry({}, f)
  f.model = 'sd15.safetensors' // ensureModel, when the first download arrived
  fillIn(f, { model: 'a/wai.safetensors' }, first, { models, families })
  assert.equal(f.model, 'a/wai.safetensors')
})

test('the type found for the model counts when its file name says another', () => {
  const f = form()
  fillIn(f, { model: 'yume.safetensors', fast: true }, firstTry({}, f), { models, families, family: 'anima' })
  assert.deepEqual([f.model, f.family, f.fast], ['yume.safetensors', 'anima', false])
})

test('in two rounds: what came in the first is not put back in the second', () => {
  const f = form()
  const first = firstTry({}, f)
  const one = { loras: [{ name: 'a.safetensors' }] }
  assert.equal(fillIn(f, one, first, { models, families }), 1)
  const second = firstTry(one, f, first)
  f.loras = []
  assert.equal(second.standIn, 'sd15.safetensors') // the model is still to come
  assert.equal(fillIn(f, { ...one, model: 'a/wai.safetensors' }, second, { models, families }), 1)
  assert.deepEqual([f.model, f.loras], ['a/wai.safetensors', []])
})

test('what is still to get after reading the picture again', () => {
  const files = [{ kind: 'model', name: 'm', task: '1' }, { kind: 'lora', name: 'failed', task: '2', error: '401' }, { kind: 'lora', name: 'unknown', task: '' },
    { kind: 'vae', name: 'v', needed_by: 'Anima', task: '3' }, { kind: 'vae', name: 'w', needed_by: 'Anima', task: '' }]
  const left = stillMissing(files, [{ kind: 'lora', name: 'failed' }, { kind: 'lora', name: 'unknown' }])
  assert.deepEqual(left.map((x) => x.name), ['failed', 'unknown', 'w'])
  assert.ok(left.every((x) => x.task === ''))
})

test('sizes: only ticked files count, with 1 GB left free', () => {
  const gb = 1024 ** 3
  const files = [{ on: true, fix: {}, size: 6 * gb }, { on: false, fix: {}, size: 9 * gb }, { on: true, size: 1 }]
  assert.deepEqual(installSize(files, 8 * gb), { count: 1, bytes: 6 * gb, fits: true })
  assert.equal(installSize(files, 6.5 * gb).fits, false)
  assert.equal(installSize(files, null).fits, true)
})

test('notes the list says already are not shown twice', () => {
  assert.deepEqual(notShown(['LoRA x is gone', 'other'], { missing: [{ note: 'LoRA x is gone' }, { note: '' }] }), ['other'])
  assert.deepEqual(notShown(['a'], null), ['a'])
})

test('a line of the list: found, downloading, failed, a lookalike, not found', () => {
  const x = { kind: 'lora', name: 'style/k.safetensors', label: 'LoRA', status: 'found', origin: 'library', size: 1024 ** 3, fix: { candidate: {} }, title: 'Knight' }
  assert.deepEqual([installRow(x, undefined, ACTIVE)].map((r) => [r.name, r.detail, r.right, r.can, r.note])[0], ['k.safetensors', 'LoRA · from your library', '1.0 GB', true, ''])
  assert.equal(installRow(x, { status: 'downloading', done: 42, size: 100 }, ACTIVE).right, '42%')
  assert.equal(installRow({ ...x, error: 'needs a key' }, undefined, ACTIVE).note, 'needs a key')
  const like = installRow({ ...x, status: 'check', page_url: 'https://civitai.com/models/1' }, undefined, ACTIVE)
  assert.ok(like.note.includes('Knight') && like.page)
  const none = installRow({ ...x, status: 'unknown', fix: undefined }, undefined, ACTIVE)
  assert.ok(!none.can && none.note)
})
