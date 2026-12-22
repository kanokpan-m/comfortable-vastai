import { test } from 'node:test'
import assert from 'node:assert/strict'
import { MaskDocument, generationMask, fromMask, compositePixel } from '../src/lib/maskStudio.js'

const pen = { key: 'generate', size: 1, opacity: 100, hardness: 100, target: 255 }
function dab(doc, x, y, changes = {}) {
  doc.stroke({x,y}, {x,y}, {...pen,...changes})
}
test('single source pixels, tile boundaries and multi-stroke history', () => {
  const d = new MaskDocument(1731, 83)
  dab(d, 1730.1, 82.9)
  d.commit()
  assert.equal(d.generate.at(-1),255)
  assert.equal(d.generate.filter(Boolean).length,1)
  d.stroke({x:0,y:64},{x:1729,y:64},pen)
  d.commit()
  assert.ok(d.generate.slice(64*d.w,65*d.w-1).every(v=>v===255))
  d.step()
  assert.equal(d.generate.filter(Boolean).length,1)
  d.step(true)
  assert.equal(d.generate[64*d.w+64],255)
  d.step()
  dab(d,15,2)
  d.commit()
  assert.equal(d.redo.length,0)
})
test('brush opacity is per stroke and protection overrides both mattes', () => {
  const d = new MaskDocument(9,9)
  for (let i=0;i<50;i++) dab(d,4,4,{opacity:50})
  assert.equal(d.generate[40],128)
  dab(d,4,4,{key:'blend',target:64})
  assert.equal(fromMask(d)[40],64)
  assert.equal(generationMask(d)[40],64)
  dab(d,3,4,{key:'protect'})
  dab(d,3,4,{key:'mix',target:0})
  assert.equal(d.mix[39],255)
  assert.equal(generationMask(d,3,2)[39],0)
  assert.ok(generationMask(d,3,2)[41]>0)
  assert.equal(d.generate[41],0)
})
test('dilation, erosion, and feathering never wrap at row edges',()=>{
  const d = new MaskDocument(7,5)
  dab(d,0,2)
  const larger = generationMask(d,1)
  assert.equal(larger.filter(Boolean).length,6)
  assert.equal(larger[13],0)
  assert.equal(generationMask(d,0,1)[14],43)
  d.generate.set(larger)
  assert.equal(generationMask(d,-1).filter(Boolean).length,1)
  assert.equal(generationMask(d,40).filter(Boolean).length,35)
})
test('compositing preserves exact endpoints and blends premultiplied RGBA in a dirty rectangle',()=>{
  const a = [0,0,0,0,180,40,0,255], b = [0,0,0,0,0,0,255,0]
  const out = new Uint8ClampedArray(4)
  for (const amount of [0,255]) {
    compositePixel(out,a,b,4,amount,0)
    assert.deepEqual([...out], (amount ? b : a).slice(4))
  }
  compositePixel(out,a,b,4,128,0)
  assert.deepEqual([...out], [180,40,0,127])
})
