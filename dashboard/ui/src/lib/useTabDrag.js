import { onUnmounted, shallowRef } from 'vue'
import { dragPosition } from './tabs.js'

// A drag moves the tab under the pointer and slides its neighbours out of the
// way. Only commit on release, so Escape and pointer cancellation need no undo.
export function useTabDrag(strip, move) {
  const drag = shallowRef(null)
  let press, frame, suppressClick = false

  function start(e, id, from) {
    if (!e.isPrimary || e.button !== 0 || e.target.closest('button,input')) return
    suppressClick = false
    const el = strip.value
    if (el.children.length < 2) return
    // Leave the labels available for ordinary horizontal swiping on phones.
    if (e.pointerType === 'touch' && !e.target.closest('[data-grip]')) return
    const tab = e.currentTarget
    const stride = tab.getBoundingClientRect().width + parseFloat(getComputedStyle(el).columnGap)
    press = { id, from, stride, pointer: e.pointerId, start: e.clientX, scroll: el.scrollLeft, x: e.clientX }
    tab.setPointerCapture(e.pointerId)
  }

  function position() {
    const { id, from, stride, start, scroll, x } = press
    const el = strip.value
    const travel = x - start + el.scrollLeft - scroll
    drag.value = { id, from, stride, ...dragPosition(from, el.children.length, stride, travel) }
  }
  function scrollEdge() {
    frame = 0
    const el = strip.value
    if (!drag.value || !el || el.scrollWidth <= el.clientWidth) return
    const { left, right } = el.getBoundingClientRect()
    const speed = Math.max(0, 36 - (right - press.x)) - Math.max(0, 36 - (press.x - left))
    if (!speed) return
    const before = el.scrollLeft
    el.scrollLeft += Math.sign(speed) * Math.min(16, Math.ceil(Math.abs(speed) / 2))
    if (before !== el.scrollLeft) {
      position()
      frame = requestAnimationFrame(scrollEdge)
    }
  }
  function update(e) {
    if (press?.pointer !== e.pointerId) return
    press.x = e.clientX
    if (!drag.value && Math.abs(press.x - press.start) < 5) return
    suppressClick = true
    position()
    if (!frame) frame = requestAnimationFrame(scrollEdge)
  }
  function cancel() {
    cancelAnimationFrame(frame)
    frame = 0
    press = null
    drag.value = null
  }
  function finish(e) {
    if (press?.pointer !== e.pointerId) return
    update(e)
    const d = drag.value
    cancel()
    if (d && d.to !== d.from) move(d.id, d.to)
  }
  function offset(i) {
    const d = drag.value
    if (!d) return
    let x = 0
    if (i === d.from) x = d.offset
    else if (i > d.from && i <= d.to) x = -d.stride
    else if (i < d.from && i >= d.to) x = d.stride
    return { transform: `translateX(${x}px)` }
  }
  onUnmounted(cancel)
  return { drag, start, update, finish, cancel, offset, wasDragged: () => suppressClick }
}
