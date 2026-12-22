// Install missing, on Serene's "From a picture": what a loaded picture needs and this instance lacks is
// downloaded, then filled into the form (views/SereneView.vue; the server finds the files: picture_models.py).
import { bytes, pct } from './format.js'

/** tab id -> a loaded picture whose files are missing or downloading, while another screen is in view. */
export const heldInstalls = new Map()

/** What was filled in the first time, and what stood in for the rest: later only the gaps are filled.
 *  `before`: the last one, when some were installed and others are still missing. */
export function firstTry(settings, form, before = null) {
  return {
    standIn: settings.model ? null : before ? before.standIn : form.model, // the model kept because the picture's isn't here
    loras: (settings.loras || []).map((l) => l.name),
    vae: !!settings.vae,
    fast: !!form.fast,
  }
}

/** Puts what is installed now in the form, where the picture had a gap, and returns how many were filled. What
 *  the user changed meanwhile is kept: another model picked, LoRAs taken out, anything typed. */
export function fillIn(form, settings, first, { models = [], families = {}, family = '', title = (n) => n } = {}) {
  let n = 0
  // (no model at all before: the form may have taken the first one installed by itself)
  if (settings.model && first.standIn !== null && (!first.standIn || form.model === first.standIn)) {
    const own = models.find((m) => m.name === settings.model)?.family || ''
    const said = settings.family || family
    form.model = settings.model
    form.family = said && said !== own ? said : '' // the file's name alone can be read as another type
    n++
  }
  const fam = families[form.family || models.find((m) => m.name === form.model)?.family]
  if (settings.fast && !first.fast && !form.fast && fam?.fast) { form.fast = true; n++ }
  ;(settings.loras || []).forEach((l, i) => {
    if (first.loras.includes(l.name) || form.loras.some((x) => x.name === l.name)) return
    form.loras.splice(Math.min(i, form.loras.length), 0, { name: l.name, strength: l.strength ?? 1,
      ...(l.strength_clip != null && { strength_clip: l.strength_clip }), title: title(l.name), on: true, tags: true })
    n++
  })
  if (settings.vae && !first.vae && !form.vae) { form.vae = settings.vae; n++ }
  ;(settings.controls || []).forEach((c, i) => {
    if (c.model && form.controls[i] && !form.controls[i].model) { form.controls[i].model = c.model; n++ }
  })
  return n
}

/** The files still to get once the picture was read again: those it still misses (`missing`), those that failed,
 *  and a model's own files that weren't installed (a picture can leave its model's type unsaid). */
export const stillMissing = (files, missing) =>
  files.filter((x) => x.error || missing.some((m) => m.kind === x.kind && m.name === x.name) || (x.needed_by && !x.task))
    .map((x) => ({ ...x, task: '' }))

/** The picture's notes without those the list of missing files says already. */
export function notShown(notes = [], install = null) {
  const said = new Set((install?.missing || []).map((m) => m.note).filter(Boolean))
  return notes.filter((x) => !said.has(x))
}

/** How many files Install gets, their size, and whether that fits on the disk (1 GB is left free). */
export function installSize(files, free = null) {
  const on = files.filter((x) => x.on && x.fix)
  const size = on.reduce((s, x) => s + (x.size || 0), 0)
  return { count: on.length, bytes: size, fits: free == null || !on.length || size + 1024 ** 3 < free }
}

const FROM = { library: 'from your library', catalog: 'from Suggested', civitai: 'from Civitai', 'comfyui-manager': "from ComfyUI-Manager's list" }

/** One file's line in the list. `task` is its download, once there is one. */
export function installRow(x, task, active) {
  const busy = !!task && active.has(task.status)
  const from = FROM[x.origin] || (String(x.origin).startsWith('huggingface') ? 'from Hugging Face' : '')
  let note = ''
  if (x.error) note = x.error
  else if (x.status === 'check') note = x.fix?.candidate?.gated ? x.search_note || 'Its licence has to be accepted first.' : `Closest match: ${x.title}. Tick it if that's the one.`
  else if (x.status === 'unknown') note = x.search_note || 'No download found. If you made it yourself, copy it over from your own files.'
  return {
    key: `${x.kind}:${x.name}`, name: x.name.split('/').pop(), title: x.title || x.name, can: !!x.fix, busy, note,
    detail: [x.label, x.needed_by && `needed by ${x.needed_by}`, from].filter(Boolean).join(' · '),
    right: busy ? (task.size ? `${Math.floor(pct(task.done, task.size))}%` : task.status) : task?.status === 'done' ? 'Installed' : x.size ? bytes(x.size) : '',
    percent: busy ? pct(task.done, task.size) : 0, page: x.status === 'check' && !x.error ? x.page_url || '' : '',
  }
}
