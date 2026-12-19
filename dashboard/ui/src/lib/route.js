import { ref } from 'vue'

// Minimal hash router: #/view?key=value. Keeps the app a single static bundle.
import { embedded } from './bridge'

export const VIEWS = ['start', 'saved', 'serene', 'retouch', 'train', 'create', 'library', 'suggested', 'workflows', 'discover', 'fix', 'downloads', 'gallery', 'monitor', 'settings', 'review']

function parse() {
  const [path, query = ''] = location.hash.replace(/^#\/?/, '').split('?')
  const view = path === 'simple' ? 'serene' : VIEWS.includes(path) ? path : embedded ? 'fix' : 'library'
  return { view, query: Object.fromEntries(new URLSearchParams(query)) }
}

export const route = ref(parse())
window.addEventListener('hashchange', () => { route.value = parse() })

export function go(view, query = {}) {
  const q = new URLSearchParams(Object.entries(query).filter(([, v]) => v !== undefined && v !== '')).toString()
  location.hash = `/${view}${q ? `?${q}` : ''}`
}

// Only a Gallery click can start a GPU job. A link, reload or history navigation can't replay it.
let pendingUpscale = null
export function upscaleInSerene(path, scale) {
  pendingUpscale = { path, scale }
  go('serene')
}
export function takeGalleryUpscale() {
  const request = pendingUpscale
  pendingUpscale = null
  return request
}
