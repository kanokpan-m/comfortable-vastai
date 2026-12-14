import test from 'node:test'
import assert from 'node:assert/strict'
import { spotsOf, cutOut, spotPrompt, parts, partOf, holdReader, retouchUrl, drawOp, BUCKETS } from '../src/lib/retouch.js'

/** A mask of w x h with the rectangles painted. */
function mask(w, h, ...rects) {
  const g = new Uint8ClampedArray(w * h)
  for (const [x, y, rw, rh] of rects) for (let j = y; j < y + rh; j++) for (let i = x; i < x + rw; i++) g[j * w + i] = 255
  return g
}
const inside = (a, b) => a.x >= b.x && a.y >= b.y && a.x + a.w <= b.x + b.w && a.y + a.h <= b.y + b.h

test('separate painted parts are separate spots, in reading order', () => {
  const s = spotsOf(mask(100, 100, [70, 60, 10, 10], [10, 10, 10, 10]), 100, 100, 1000, 1000)
  assert.equal(s.length, 2)
  assert.ok(inside({ x: 100, y: 100, w: 100, h: 100 }, s[0]))
  assert.ok(inside({ x: 700, y: 600, w: 100, h: 100 }, s[1]))
  assert.ok(s[0].w <= 130)
  assert.equal(spotsOf(mask(100, 100, [70, 60, 10, 10], [10, 10, 10, 10]), 100, 100, 1000, 1000, { separate: false }).length, 1)
  assert.deepEqual(spotsOf(mask(20, 20), 20, 20, 500, 500), [])
})

test('parts whose bounds meet become one spot, so no two spots share a pixel', () => {
  const l = spotsOf(mask(100, 100, [10, 10, 60, 3], [40, 11, 3, 3], [30, 30, 5, 5], [34, 37, 3, 3]), 100, 100, 1000, 1000)
  for (let a = 0; a < l.length; a++) {
    for (let b = a + 1; b < l.length; b++) {
      const [p, q] = [l[a], l[b]]
      assert.ok(p.x + p.w <= q.x || q.x + q.w <= p.x || p.y + p.h <= q.y || q.y + q.h <= p.y)
    }
  }
  assert.equal(l.length, 2)
  // a spot at the very edge stays in the picture
  const e = spotsOf(mask(50, 50, [45, 45, 5, 5]), 50, 50, 832, 1216)[0]
  assert.ok(inside(e, { x: 0, y: 0, w: 832, h: 1216 }))
})

test('a small spot is cut out with its surroundings and drawn much larger', () => {
  const c = cutOut({ x: 400, y: 200, w: 60, h: 70 }, 832, 1216)
  assert.ok(inside({ x: 400, y: 200, w: 60, h: 70 }, c.box))
  assert.ok(c.box.w >= 256 && c.box.h >= 256)
  assert.ok(c.scale > 3)
  assert.ok(BUCKETS.some(([w, h]) => w === c.width && h === c.height))
  const more = cutOut({ x: 300, y: 400, w: 200, h: 200 }, 832, 1216, 1)
  assert.ok(more.box.w > cutOut({ x: 300, y: 400, w: 200, h: 200 }, 832, 1216, 0.3).box.w)
})

test('every cut-out stays in the picture, holds its spot and keeps its shape', () => {
  for (const [W, H] of [[832, 1216], [1216, 832], [512, 512], [300, 2000], [2496, 3648], [200, 180]]) {
    for (const [fx, fy, fw, fh] of [[0, 0, .1, .1], [.9, .9, .1, .1], [.2, .3, .5, .05], [0, 0, 1, 1], [.4, .1, .1, .8]]) {
      const area = { x: Math.floor(W * fx), y: Math.floor(H * fy), w: Math.ceil(W * fw), h: Math.ceil(H * fh) }
      const c = cutOut(area, W, H)
      const at = `${W}x${H} ${JSON.stringify(area)} ${JSON.stringify(c)}`
      assert.ok(inside(c.box, { x: 0, y: 0, w: W, h: H }), at)
      assert.ok(inside({ ...area, w: Math.min(area.w, W - area.x), h: Math.min(area.h, H - area.y) }, c.box), at)
      assert.equal(c.width % 16, 0)
      assert.equal(c.height % 16, 0)
      assert.ok(c.width * c.height <= 1536 * 1536 * 1.05, at)
      if (c.width > 256 && c.height > 256) assert.ok(Math.abs(Math.log(c.box.w / c.box.h / (c.width / c.height))) < 0.04, at)
    }
  }
})

test('a large area of a large picture is not drawn smaller than it is, until the model runs out', () => {
  const c = cutOut({ x: 200, y: 200, w: 700, h: 700 }, 2496, 3648)
  assert.ok(c.scale >= 0.98)
})

test('a spot gets its own words first, and the picture\'s prompt without what they replace', () => {
  assert.equal(spotPrompt('green eyes', '1girl, full body, blue_eyes, (blue hair:1.2), cowboy shot, smile'), 'green eyes, 1girl, (blue hair:1.2), smile')
  assert.equal(spotPrompt('', 'a, b'), 'a, b')
  assert.equal(spotPrompt('smile, light blue dress', 'Smile, red dress, red ribbon'), 'smile, light blue dress, red ribbon')
  assert.equal(spotPrompt('a cup', ''), 'a cup')
})

test('detectors become one button per kind', () => {
  assert.deepEqual(parts(['bbox/face_yolov8m.pt', 'bbox/face_yolov8s.pt', 'bbox/hand_yolov8s.pt', 'segm/person_yolov8m-seg.pt']).map((p) => p.kind), ['Faces', 'Hands', 'People'])
  assert.equal(partOf('bbox/Eyes.pt'), 'Eyes')
})

test('only ControlNets that read shapes can hold them', () => {
  assert.equal(holdReader('controlnet-canny-sdxl.safetensors'), 'canny')
  assert.equal(holdReader('NoobAI/lineart_anime.safetensors'), 'lineart')
  assert.equal(holdReader('xinsir-tile.safetensors'), 'none')
  assert.equal(holdReader('anima-lllite-inpainting-v2.safetensors'), null)
  assert.equal(holdReader('openpose.safetensors'), null)
})

test('it opens in a tab of its own, whole even from ComfyUI\'s sidebar', () => {
  const loc = { pathname: '/comfortable/', search: '?embed=1&token=x' }
  assert.equal(retouchUrl({ path: 'serene/a b.png' }, loc), '/comfortable/?token=x#/retouch?path=serene%2Fa+b.png')
  assert.equal(retouchUrl({ view: { filename: 'a.png', subfolder: '', type: 'input' } }, { pathname: '/', search: '' }), '/#/retouch?filename=a.png&type=input')
  assert.equal(retouchUrl({}, { pathname: '/', search: '' }), '/#/retouch')
})

test('strokes are drawn in the mask\'s own size', () => {
  const calls = []
  const ctx = new Proxy({ canvas: { width: 100, height: 100 } }, { get: (t, k) => (k in t ? t[k] : (...a) => calls.push([k, ...a])), set: (t, k, v) => { t[k] = v; return true } })
  drawOp(ctx, { kind: 'brush', size: 40, pts: [[10, 10], [20, 30]] }, 0.5)
  assert.equal(ctx.lineWidth, 20)
  assert.deepEqual(calls.filter((c) => /To/.test(c[0])), [['moveTo', 5, 5], ['lineTo', 10, 15]])
  drawOp(ctx, { kind: 'erase', size: 10, pts: [[1, 1]] }, 1)
  assert.equal(ctx.globalCompositeOperation, 'destination-out')
})
