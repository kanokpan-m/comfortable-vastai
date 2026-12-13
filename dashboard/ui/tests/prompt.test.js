// The prompt box draws its text a second time behind the textarea, so what it draws has to be the text
// character for character. Run with: npm test.
import test from 'node:test'
import assert from 'node:assert/strict'
import { highlight, paintRanges, tagKey } from '../src/lib/prompt.js'

const TEXTS = [
  '',
  'a girl, red hair',
  'trailing spaces   ',
  '  leading, and  double  spaces ,, empty tags,',
  'ends with a new line\n',
  '\n\nstarts with empty lines',
  'one\n\n\nthree empty lines between\n\n',
  '<pose standing, arms up\nsitting\n\n<light rim light',
  '<alone',
  '  <indented  two spaces after the name',
  'weights (teeri hat:1.2), [less], {a, b}, escaped \\(brackets\\), a\\, comma',
  'unbalanced ( bracket, then, commas',
  'tabs\tinside,\ta tag\t',
  'pasted\r\nwith windows\r\nline ends\r\n',
  'veera, veera_wings , solo',
]
const MARKS = [
  { label: 'Veera', color: '#f59e0b', on: true, keys: new Set(['veera', 'veera wings'].map(tagKey)) },
  { label: 'Off', color: '#22c55e', on: false, keys: new Set(['solo']) },
]
const OPTS = [{}, { off: ['pose'] }, { marks: MARKS }, { off: ['light', 'alone'], marks: MARKS }]

test('the runs of every line give the text back exactly', () => {
  for (const text of TEXTS) for (const opts of OPTS) {
    const drawn = highlight(text, opts).map((runs) => runs.map((r) => r.text).join('')).join('\n')
    assert.equal(drawn, text)
  }
})

test('no run is empty, and none holds a line end', () => {
  for (const text of TEXTS) for (const runs of highlight(text, { marks: MARKS })) for (const r of runs) {
    assert.ok(r.text.length > 0)
    assert.ok(!r.text.includes('\n'))
  }
})

test('paint ranges point at their own run in the whole text, in order, without overlap', () => {
  for (const text of TEXTS) for (const opts of OPTS) {
    const runs = highlight(text, opts).flat().filter((r) => r.kind !== 'tag' || r.mark >= 0 || r.off)
    const ranges = paintRanges(text, opts)
    assert.equal(ranges.length, runs.length)
    let end = 0
    ranges.forEach((p, i) => {
      assert.ok(p.start >= end && p.end > p.start && p.end <= text.length)
      assert.equal(text.slice(p.start, p.end), runs[i].text)
      assert.deepEqual([p.kind, p.mark, p.off], [runs[i].kind, runs[i].mark, runs[i].off])
      end = p.end
    })
  }
})

test('what is painted: group markers, commas, LoRA tags, and what is left out', () => {
  const text = '<pose veera, standing\n\nsolo, smile' // the empty line ends the group
  const ranges = paintRanges(text, { off: ['pose'], marks: MARKS })
  const got = ranges.map((p) => [text.slice(p.start, p.end), p.kind, p.mark, p.off])
  assert.deepEqual(got, [
    ['<pose ', 'header', -1, true],
    ['veera', 'tag', 0, true], // in a group that is off
    [',', 'sep', -1, true],
    [' ', 'sep', -1, true],
    ['standing', 'tag', -1, true],
    ['solo', 'tag', 1, true], // its LoRA is off
    [',', 'sep', -1, false],
    [' ', 'sep', -1, false],
  ])
  // a plain tag is not painted, and the two line ends before it were counted
  assert.ok(ranges.every((p) => p.end <= text.indexOf('smile')))
  assert.equal(ranges.at(-1).end, text.indexOf('smile'))
})
