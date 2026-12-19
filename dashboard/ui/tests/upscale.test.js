import test from 'node:test'
import assert from 'node:assert/strict'
import { galleryUpscaleJob, pixelCleanup, upscaleRequest } from '../src/lib/upscale.js'

const models = [{ name: 'test.safetensors', folder: 'checkpoints', family: 'sdxl' }]
const settings = {
  model: models[0].name, prompt: 'dawn', negative: 'rain', seed: 0,
  width: 512, height: 768, loras: [{ name: 'ink.safetensors', strength: 0.7 }],
}

test('Gallery uses the actual output size and saved settings, including a zero seed', () => {
  const job = galleryUpscaleJob({ settings, size: '1008x1152' }, models, 'active')
  const req = upscaleRequest(job, 1.5, { upscaleDenoise: '0.35' }, 'sharp.pth')
  assert.equal(job.tab, 'active')
  assert.equal(req.family, 'sdxl')
  assert.equal(req.folder, 'checkpoints')
  assert.equal(req.prompt, settings.prompt)
  assert.equal(req.negative, settings.negative)
  assert.deepEqual(req.loras, settings.loras)
  assert.equal(req.seed, 0)
  assert.deepEqual([req.width, req.height], [1520, 1728])
  assert.equal(req.upscaler, 'sharp.pth')
  assert.equal(req.denoise, 0.35)
  assert.equal(settings.width, 512)
})

test('one upscale leaves waiting jobs alone and clears earlier pass settings', () => {
  const job = galleryUpscaleJob({ settings: { ...settings, family: 'custom', replace: true, count: 4, runs: 8, batch: 2,
    mask: 'mask.png', edit: true, controls: [{}], modifiers: { seed_jump: true }, draft: true, quick: true } }, models)
  const req = upscaleRequest(job, 2, { upscaleDenoise: 0.2 }, '')
  assert.deepEqual([req.width, req.height], [1024, 1536])
  assert.equal(req.family, 'custom')
  assert.equal(req.upscaled, true)
  for (const k of ['runs', 'count', 'batch']) assert.equal(req[k], 1)
  for (const k of ['replace', 'draft', 'edit', 'quick']) assert.equal(req[k], false)
  for (const k of ['mask', 'controls', 'modifiers', 'upscaler']) assert.equal(req[k], undefined)
})

test('stop before copying or queueing if the model, LoRA or dimensions cannot be used', () => {
  assert.throws(() => galleryUpscaleJob({ settings }, []), /original model/)
  assert.throws(() => galleryUpscaleJob({ settings, missing: [{ kind: 'lora', name: 'ink' }] }, models), /Missing ink/)
  assert.throws(() => galleryUpscaleJob({ settings: { model: settings.model } }, models), /size/)
  const job = galleryUpscaleJob({ settings, size: '2048x3072', missing: [{ kind: 'controlnet' }] }, models)
  assert.throws(() => upscaleRequest(job, 2, {}), /4096/)
})

test('detect pixel art from positive tags and active LoRAs, with explicit style overrides', () => {
  for (const prompt of ['(pixel art:1.2)', 'pixel_art, outdoors', 'retro, PixelArt']) assert.ok(pixelCleanup({ prompt }))
  assert.ok(pixelCleanup({ loras: [{ name: 'styles/PixelXL.safetensors' }] }))
  assert.ok(!pixelCleanup({ negative: 'pixel art', loras: [{ name: 'pixel', strength: 0 }, { name: 'pixel', on: false }] }))
  assert.ok(pixelCleanup(settings, 'pixel'))
  assert.ok(!pixelCleanup({ prompt: 'pixel art', pixel_cleanup: true }, 'standard'))
})

test('pixel art preserves the generation settings, bypasses sharpeners and prefers a whole scale', () => {
  const detailers = [{ denoise: 0.5 }]
  const job = galleryUpscaleJob({ settings: { ...settings, prompt: 'pixel art', detailers }, size: '1008x1152' }, models)
  const gentle = upscaleRequest(job, undefined, {}, '4x-Sharp.pth')
  assert.deepEqual([gentle.width, gentle.height], [2016, 2304])
  assert.deepEqual([gentle.denoise, gentle.pixel_cleanup, gentle.detailers, gentle.upscaler], [0.18, true, undefined, undefined])
  assert.deepEqual([gentle.seed, gentle.prompt, gentle.loras], [0, 'pixel art', settings.loras])
  const explicit = upscaleRequest(job, 1.5, { pixelDenoise: 0.13 })
  assert.deepEqual([explicit.width, explicit.height, explicit.denoise], [1520, 1728, 0.13])
  const standard = upscaleRequest(job, undefined, { upscaleStyle: 'standard' }, 'sharp.pth')
  assert.deepEqual([standard.width, standard.denoise, standard.detailers, standard.upscaler], [1520, 0.35, detailers, 'sharp.pth'])
  const big = upscaleRequest({ ...job, height: 2304 }, undefined, {})
  assert.equal(big.height, 3456)
})
