import { onMounted, onUnmounted, ref } from 'vue'
import { api } from './api'

// Jobs queued in ComfyUI from a screen (Serene, the trainer): remembered for the tab, polled while open.
export const OPEN = ['queued', 'running', 'unknown', 'sent']

// The backend looks at 50 at a time; ComfyUI runs jobs in the order they came, so the oldest waiting ones are
// the ones that can have changed (a press of 500 pictures is many jobs).
const POLL_AT_ONCE = 40

export function useJobs(key, keep = 40) {
  const read = () => { try { return JSON.parse(sessionStorage.getItem(key) || '[]') } catch { return [] } }
  const jobs = ref(read())
  const save = () => { try { sessionStorage.setItem(key, JSON.stringify(jobs.value.slice(0, keep))) } catch { /* private mode */ } }
  let timer = null
  async function poll() {
    clearTimeout(timer)
    const waiting = jobs.value.filter((j) => OPEN.includes(j.state) && Date.now() - j.at < 12 * 3600e3)
      .sort((a, b) => a.at - b.at || (a.n || 0) - (b.n || 0)).slice(0, POLL_AT_ONCE)
    if (!waiting.length) return
    try {
      const r = await api.get('create/jobs', { ids: waiting.map((j) => j.id).join(',') })
      for (const s of r.jobs) {
        const j = jobs.value.find((x) => x.id === s.id)
        // "unknown" right after queueing only means ComfyUI hasn't listed it yet.
        if (j && !(s.state === 'unknown' && Date.now() - j.at < 20e3)) Object.assign(j, s.state === 'unknown' ? { state: 'cancelled' } : s)
      }
      save()
    } catch { /* the instance may be busy loading a model; try again */ }
    timer = setTimeout(poll, 1500)
  }
  onMounted(poll)
  onUnmounted(() => clearTimeout(timer))
  function add(id, extra = {}) {
    jobs.value.unshift({ id, state: 'sent', files: [], at: Date.now(), ...extra })
    save()
    poll()
  }
  /** Several at once ([{id, ...}]): one call, newest first in the list as add() would put them. */
  function addMany(list) {
    const now = Date.now()
    jobs.value.unshift(...list.map((x) => ({ state: 'sent', files: [], at: now, ...x })).reverse())
    save()
    poll()
  }
  async function cancel(j) {
    await api.post('create/cancel', { prompt_id: j.id })
    j.state = 'cancelled'
    save()
  }
  /** Stop many jobs with one call (the running one interrupted, the waiting ones dropped). */
  async function cancelMany(list) {
    if (!list.length) return
    await api.post('create/cancel', { prompt_ids: list.map((j) => j.id) })
    for (const j of list) j.state = 'cancelled'
    save()
  }
  function clear() {
    jobs.value = jobs.value.filter((j) => OPEN.includes(j.state))
    save()
  }
  return { jobs, add, addMany, cancel, cancelMany, clear, poll, save }
}

/** Send a picture (File or Blob) to ComfyUI's input folder; returns the name its loaders use. */
export async function uploadPicture(file, name) {
  const fd = new FormData()
  fd.append('file', file, name || file.name || 'picture.png')
  const res = await fetch('api/create/upload', { method: 'POST', body: fd })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.error || res.statusText)
  return data.value
}

export const viewUrl = (view) => api.url('create/view', view)
export const inputUrl = (v) => api.url('create/view', { filename: String(v).split('/').pop(), subfolder: String(v).split('/').slice(0, -1).join('/'), type: 'input' })
