// Serene's tabs (src/lib/tabs.js). Run with: npm test.
import test from 'node:test'
import assert from 'node:assert/strict'
import { openTabs, addTab, duplicateTab, closeTab, restoreTab, renameTab, moveTab, tabLabel, freeName, isEmptyForm, tellApart, dragPosition } from '../src/lib/tabs.js'

const names = (s) => s.tabs.map((t) => t.name || t.id)

test('the form saved before there were tabs becomes the first tab', () => {
  const old = { model: 'wai.safetensors', prompt: 'a knight', loras: [{ name: 'pixel.safetensors' }], v: 2 }
  const s = openTabs(null, old)
  assert.equal(s.tabs.length, 1)
  assert.equal(s.tabs[0].form, old)
  assert.equal(s.active, s.tabs[0].id)
  assert.equal(s.results, 'tab')
})

test('nothing saved at all: one empty tab', () => {
  for (const [saved, old] of [[null, null], [undefined, undefined], [{}, {}], ['junk', 7], [{ tabs: [] }, null], [{ tabs: 'x' }, []]]) {
    const s = openTabs(saved, old)
    assert.equal(s.tabs.length, 1)
    assert.equal(s.active, s.tabs[0].id)
    assert.ok(isEmptyForm(s.tabs[0].form))
  }
})

test('saved tabs come back as they were, and the old single form is not added again', () => {
  const saved = { v: 1, seq: 5, active: 't4', results: 'all', tabs: [{ id: 't2', name: 'Knight', form: { prompt: 'a' } }, { id: 't4', name: '', form: { prompt: 'b' } }] }
  const s = openTabs(JSON.parse(JSON.stringify(saved)), { prompt: 'old' })
  assert.deepEqual(s, saved)
  assert.equal(addTab(s).id, 't6') // ids go on from where they were
})

test('saved tabs that are damaged are repaired, not dropped', () => {
  const s = openTabs({ active: 'gone', tabs: [{ id: 't1', form: { prompt: 'a' } }, { id: 't1', name: 5, form: { prompt: 'b' } }, { id: 't9' }, null, { form: {} }] }, null)
  assert.equal(s.tabs.length, 3) // the two without a form are left out
  assert.equal(new Set(s.tabs.map((t) => t.id)).size, 3)
  assert.deepEqual(s.tabs.map((t) => t.name), ['', '', ''])
  assert.equal(s.active, 't1')
  const added = addTab(s)
  assert.equal(s.tabs.filter((t) => t.id === added.id).length, 1)
})

test('a new tab goes after the one in view and comes into view', () => {
  const s = openTabs(null, { prompt: 'one' })
  const first = s.active
  const b = addTab(s, { prompt: 'two' })
  const c = addTab(s, { prompt: 'three' }, 'Mage')
  s.active = first
  const d = addTab(s)
  assert.deepEqual(s.tabs.map((t) => t.id), [first, d.id, b.id, c.id])
  assert.equal(s.active, d.id)
  assert.equal(c.name, 'Mage')
})

test('duplicate: its own copy of the form, next to the original', () => {
  const s = openTabs(null, { prompt: 'a knight', loras: [{ name: 'x', strength: 0.8 }], mods: { pools: [] } })
  const a = s.tabs[0]
  addTab(s, { prompt: 'other' })
  const copy = duplicateTab(s, a.id)
  assert.deepEqual(copy.form, a.form)
  assert.notEqual(copy.form, a.form)
  copy.form.loras[0].strength = 0.3
  assert.equal(a.form.loras[0].strength, 0.8)
  assert.deepEqual(s.tabs.map((t) => t.id), [a.id, copy.id, s.tabs[2].id])
  assert.equal(s.active, copy.id)
  assert.equal(copy.name, '') // not named: named after what is in it
  renameTab(s, a.id, 'Knight')
  assert.equal(duplicateTab(s, a.id).name, 'Knight 2')
  assert.equal(duplicateTab(s, a.id).name, 'Knight 3')
  assert.equal(freeName(s, 'Knight 3'), 'Knight 4')
  assert.equal(duplicateTab(s, 'nope'), null)
})

test('close: the neighbour comes into view, and there is never no tab', () => {
  const s = openTabs(null, { prompt: 'a' })
  const a = s.tabs[0]
  const b = addTab(s, { prompt: 'b' })
  const c = addTab(s, { prompt: 'c' })
  s.active = b.id
  assert.deepEqual(closeTab(s, b.id), { tab: b, index: 1 })
  assert.equal(s.active, c.id) // the one after it
  assert.deepEqual(closeTab(s, c.id), { tab: c, index: 1 })
  assert.equal(s.active, a.id) // none after: the one before
  addTab(s, { prompt: 'd' })
  s.active = a.id
  closeTab(s, s.tabs[1].id) // a tab that is not in view: the view stays
  assert.equal(s.active, a.id)
  const last = closeTab(s, a.id)
  assert.equal(s.tabs.length, 1)
  assert.notEqual(s.tabs[0].id, a.id)
  assert.ok(isEmptyForm(s.tabs[0].form))
  assert.equal(s.active, s.tabs[0].id)
  assert.equal(last.tab, a)
  assert.equal(closeTab(s, 'nope'), null)
})

test('a closed tab can be put back where it was', () => {
  const s = openTabs(null, { prompt: 'a' })
  const b = addTab(s, { prompt: 'b' }, 'B')
  addTab(s, { prompt: 'c' }, 'C')
  const closed = closeTab(s, b.id)
  assert.deepEqual(names(s), ['t1', 'C'])
  assert.equal(restoreTab(s, closed), b)
  assert.deepEqual(names(s), ['t1', 'B', 'C'])
  assert.equal(s.active, b.id)
  assert.equal(restoreTab(s, closed), null) // already back
  assert.equal(s.tabs.length, 3)
})

test('rename and move', () => {
  const s = openTabs(null, {})
  const a = s.tabs[0]
  const b = addTab(s, {}, 'B')
  const c = addTab(s, {}, 'C')
  renameTab(s, a.id, '  Archer  ')
  assert.equal(a.name, 'Archer')
  renameTab(s, a.id, 'x'.repeat(90))
  assert.equal(a.name.length, 40)
  renameTab(s, a.id, '') // cleared: named after what is in it again
  assert.equal(a.name, '')
  assert.equal(moveTab(s, c.id, a.id), true)
  assert.deepEqual(s.tabs.map((t) => t.id), [c.id, a.id, b.id])
  assert.equal(moveTab(s, c.id, b.id), true)
  assert.deepEqual(s.tabs.map((t) => t.id), [a.id, b.id, c.id])
  assert.equal(moveTab(s, a.id, a.id), false)
  assert.equal(moveTab(s, a.id, 'nope'), false)
})

test('a tab without a name is named after what is in it', () => {
  const label = (prompt, model) => tabLabel({ name: '', form: { prompt } }, model)
  assert.equal(tabLabel({ name: 'Mine', form: { prompt: 'a knight' } }), 'Mine')
  assert.equal(label('masterpiece, best quality, 1girl, solo, red knight, castle'), 'red knight')
  assert.equal(label('masterpiece, pixel art\n\n<pose standing\n\n<character Blue_Mage, staff'), 'blue mage') // the group that says who
  assert.equal(label('<pose standing, arms up'), 'standing')
  assert.equal(label('score_9, score_8_up, 2girls, (dragon rider:1.2)'), 'dragon rider')
  assert.equal(label('masterpiece, 1boy', 'WAI Illustrious'), 'WAI Illustrious')
  assert.equal(label('', ''), 'New tab')
  assert.equal(tabLabel(null), 'New tab')
  assert.equal(label('a very long first tag that goes on and on and on').length, 24)
  assert.equal(tabLabel({}, 'Descriptive model name in the tab bar', 40), 'Descriptive model name in the tab bar')
})

test('an empty form', () => {
  assert.ok(isEmptyForm({}))
  assert.ok(isEmptyForm({ prompt: '  \n', loras: [], image: '' }))
  assert.ok(!isEmptyForm({ prompt: 'a' }))
  assert.ok(!isEmptyForm({ loras: [{ name: 'x' }] }))
  assert.ok(!isEmptyForm({ image: 'x.png' }))
})

test('unnamed tabs on the same thing are told apart, typed names stay', () => {
  assert.deepEqual(tellApart([{ label: 'knight' }, { label: 'mage' }, { label: 'knight' }, { label: 'knight', named: true }, { label: 'knight' }]),
    ['knight', 'mage', 'knight 2', 'knight', 'knight 4'])
  assert.deepEqual(tellApart([]), [])
  assert.deepEqual(tellApart([{ label: 'constructor' }, { label: 'constructor' }]), ['constructor', 'constructor 2'])
})

test('drag moves at the midpoint and stops at the ends even with edge scrolling', () => {
  assert.deepEqual(dragPosition(1, 4, 160, 79), { to: 1, offset: 79 })
  assert.deepEqual(dragPosition(1, 4, 160, 81), { to: 2, offset: 81 })
  assert.deepEqual(dragPosition(1, 4, 160, -420), { to: 0, offset: -160 })
  assert.deepEqual(dragPosition(1, 4, 160, 820), { to: 3, offset: 320 })
  assert.deepEqual(dragPosition(0, 1, 160, 180), { to: 0, offset: 0 })
})

test('moved and renamed tabs reload with the same selected setup, input and controls', () => {
  const s = openTabs(null, { prompt: 'first' })
  const a = s.tabs[0]
  const b = addTab(s, { image: 'source.png', controls: [{ image: 'pose.png', strength: 0.7 }] })
  const c = addTab(s, { prompt: 'last' })
  renameTab(s, b.id, 'Red scarf')
  moveTab(s, b.id, a.id)
  const loaded = openTabs(JSON.parse(JSON.stringify(s)))
  assert.equal(loaded.active, c.id)
  assert.deepEqual(loaded.tabs, [b, a, c])
})
