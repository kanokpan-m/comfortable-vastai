// Colours parts of a text without cutting it into elements (the CSS Custom Highlight API). A text drawn
// behind a textarea has to wrap exactly as the textarea's own: cut into a span per tag and comma it does
// not quite (each piece's width is rounded on its own, so a long line can wrap one word early, and every
// line under it is then drawn a row away from where the caret really is). Painted this way the text stays
// one piece, as it is in the textarea.

export const canPaint = typeof CSS !== 'undefined' && !!CSS.highlights && typeof Highlight !== 'undefined'

const names = new Map() // a style's CSS -> the highlight that carries it, shared by every box on the page
let sheet = null
function nameFor(css) {
  let name = names.get(css)
  if (!name) {
    name = `prompt-ink-${names.size}`
    names.set(css, name)
    if (!sheet) {
      sheet = document.createElement('style')
      document.head.append(sheet)
    }
    sheet.textContent += `::highlight(${name}){${css}}\n`
    CSS.highlights.set(name, new Highlight())
  }
  return name
}

/** One box's paint: paint(textNode, [{start, end, css}]) replaces what it painted before; clear() removes it. */
export function painter() {
  let mine = [] // [highlight name, range]
  const clear = () => {
    for (const [name, range] of mine) CSS.highlights.get(name)?.delete(range)
    mine = []
  }
  function paint(node, parts) {
    clear()
    if (!node) return
    for (const p of parts) {
      if (!p.css || p.start >= p.end || p.end > node.length) continue
      const range = new Range()
      range.setStart(node, p.start)
      range.setEnd(node, p.end)
      const name = nameFor(p.css)
      CSS.highlights.get(name).add(range)
      mine.push([name, range])
    }
  }
  return { paint, clear }
}
