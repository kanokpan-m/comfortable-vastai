// Reconstruct a Serene result from the output itself, independent of the active prompt or tab history.
export function galleryUpscaleJob({ settings = {}, size, missing = [] }, models, tab) {
  const needed = missing.find((file) => file.kind !== 'controlnet')
  if (needed) throw new Error(`Missing ${needed.name}. Use “Open in Serene” on this picture to find its missing models.`)
  const model = models.find((m) => m.name === settings.model)
  if (!model) throw new Error('This picture needs its original model installed in Serene to upscale.')
  // A workflow may have resized the image after sampling. Scale the saved pixels.
  const pixels = /^(\d+)x(\d+)$/.exec(size)
  const width = pixels ? Number(pixels[1]) : settings.width
  const height = pixels ? Number(pixels[2]) : settings.height
  if (!(width > 0 && height > 0)) throw new Error('Could not read the size of this picture.')
  const req = { ...settings, folder: model.folder, family: settings.family || model.family }
  return { req, width, height, seed: settings.seed, tab }
}

export function pixelCleanup(req, style = 'auto') {
  if (style !== 'auto') return style === 'pixel'
  return !!req.pixel_cleanup || /\bpixel[\s_-]*art\b/i.test(req.prompt || '') ||
    (req.loras || []).some((l) => l.on !== false && Number(l.strength ?? 1) !== 0 && /pixel/i.test(l.name))
}

export function upscaleRequest(job, scale, { upscaleDenoise = 0.35, upscaleStyle, pixelDenoise = 0.18 }, upscaler) {
  const pixel = pixelCleanup(job.req, upscaleStyle)
  // Quick upscale uses whole pixels where possible. The viewer's explicit size always wins.
  const factor = scale ?? (pixel && Math.max(job.width, job.height) <= 2048 ? 2 : 1.5)
  const scaled = (n) => Math.round((n || 1024) * factor / 16) * 16
  const width = scaled(job.width)
  const height = scaled(job.height)
  if (Math.min(width, height) < 256 || Math.max(width, height) > 4096) {
    throw new Error(`${width} × ${height} is outside Serene’s range. Each side must be between 256 and 4096 pixels.`)
  }
  return {
    ...job.req, width, height, seed: job.seed, denoise: Number(pixel ? pixelDenoise : upscaleDenoise),
    pixel_cleanup: pixel || undefined, upscaler: pixel ? undefined : upscaler || undefined,
    detailers: pixel ? undefined : job.req.detailers,
    mask: undefined, edit: false, controls: undefined, modifiers: undefined, replace: false,
    count: 1, batch: 1, runs: 1, draft: false, quick: false, upscaled: true,
  }
}
