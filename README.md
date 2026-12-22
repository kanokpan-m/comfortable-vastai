<img src="docs/logo.png" alt="Comfortable" width="160" align="right" />

# Comfortable for Vast.ai

Provisioning for the `vastai/comfy` image: installs the Comfortable model manager
dashboard (port 17890, exposed through the Instance Portal on 7890), a Comfortable tab inside
ComfyUI, and an auto-tuned ComfyUI speed boost.

Point the template's `PROVISIONING_SCRIPT` at:

```
https://raw.githubusercontent.com/kanokpan-m/comfortable-vastai/refs/heads/main/provis.sh
```

## What you get

- **Fixer, inside ComfyUI.** When a workflow loads, missing models and custom nodes are found and
  a toast offers to fix them. The Comfortable sidebar tab lists each one with where it will come from
  (your library, the workflow's own links, ComfyUI-Manager's model list, the Hugging Face repos of
  Comfy-Org / Kijai / city96 / QuantStack / lllyasviel, or Civitai), the download size against free
  disk, and installs node packs through ComfyUI-Manager. One click fixes everything; the model lists
  refresh without reloading the page.
  Civitai is searched with the words in the file name (`RealisticSnapshotKrea2V2` → "Realistic
  Snapshot"), which finds 90% of real Civitai files exactly. Files only match when their folder fits
  (a `vae/` file never fills a ControlNet slot), and generic names such as
  `diffusion_pytorch_model.safetensors`, or names several models share, are never downloaded on a
  guess: you pick from suggestions ranked by your checkpoint's base model, and the pick is
  remembered in your library. A downloaded file that turns out to be a VAE is refused anywhere but
  the VAE folders.
- **Library and bundles.** Save models (Civitai, Hugging Face, any URL) into bundles; turn a
  workflow's models into a bundle; mark bundles to install automatically on every new instance.
  Library entries are re-checked in the background and flagged when their source disappears.
- **Suggested by AI.** A researched catalog of packs, each one every file a setup needs (model,
  text encoder, VAE, speed LoRAs, node packs), in categories: NSFW video, NSFW photo, hentai,
  poses & concepts, base models, anime, image edit, video, music & audio, 3D, "this artist"
  styles, stylize, realism, pose & ControlNet, upscale, face & detail, speed, utilities. Packs
  that fit the base models in your library are ranked first ("For you"). One click installs a
  pack (and the packs it needs);
  another saves it as a bundle. Mature suggestions follow "Show mature content" in Settings.
- **Workflows.** Starter workflows (Krea 2, Qwen-Image edit, Z-Image ControlNet, Illustrious,
  MiniMax H3 and DaSiWa video from an image or text, first & last frame, LTX-2.3 with lip sync,
  Wan Animate character swap, anime inpainting and line art, artist and style looks, new camera
  angles, layout, background removal, image to prompt, image to 3D, text to music, SeedVR2
  upscaling, frame interpolation, ...): installs every model and node pack, then opens the
  workflow in ComfyUI with the right model in every node.
- **Create.** Run any starter from a plain form made for phones: prompt, pictures / audio / video
  from your camera roll, size, seed, the template's own switches, LoRAs added on the spot, model
  swaps and every other setting; progress and results on the same screen.
- **Serene.** The easy-to-use side of Comfortable (Comfortable works inside ComfyUI; Serene is the convenient version of it): one screen for every image model, with no workflow to pick: choose any installed
  model (SDXL / Illustrious / Pony, Anima, Z-Image, Krea 2, MOSS-Image, Qwen-Image 2.1), any VAE,
  as many LoRAs as you like, and switch tools on: start picture (choose a file, paste one with Ctrl+V and choose **Start from this image**, or
  have another app hand one over, see `dashboard/ui/src/lib/handover.js`), inpainting with a mask you paint
  on the picture, ControlNets (with edge, line-art and pose extraction), reference pictures (style
  or character), and Edit by instruction with Qwen-Image 2.1 (up to 10 reference pictures) or
  MOSS-Image. The graph is built for you with the same node ids every run, so ComfyUI reloads and
  re-encodes nothing that didn't change; Fast uses the model's speed LoRA, Draft the tiny VAE, and
  each picture's own live preview shows while it works (a job's preview never shows on another job's
  tile; for a batch, the Comfortable extension in ComfyUI sends every picture of it as one grid, so each
  tile shows its own). "Instance speed" keeps models on the GPU between
  pictures. The prompt box completes Danbooru tags as you type (the a1111 tag-autocomplete list,
  fetched once onto the instance) and offers each added LoRA's own tags first (read from the LoRA
  file's training tags); those tags are marked in their LoRA's colour, and a LoRA's tags are left out
  of the prompt when the LoRA or its "Tags" switch is off. A line starting with `<name` begins a group
  (until a blank line or the next `<name`); groups are listed under the prompt, each with a switch,
  and a group that is off is left out. "What the model gets" shows the prompt actually sent.
  **Quality tags** (on by default) put the model's own quality tags before the prompt (Illustrious /
  NoobAI, Pony or Anima, picked from the model; none for the natural-language models) and the usual
  negative when yours is empty. **Tag lists** offer preset Danbooru tags (framing, angle, expression,
  pose, hair, eyes, body, outfits, places, light, styles, and NSFW lists for adult characters; no tag
  for minors or real people); one click adds or removes a tag, and a list can become a random pool.
  **Fix faces** runs Impact Pack's FaceDetailer after the picture (face, hand or other detectors, one
  pass each; the "Face & hand detailer kit" in Suggested installs it). **Any number of pictures** per
  press: more than "Pictures per job" (8 unless raised) become several jobs. **Variety across
  pictures** makes each picture of a press different: random tags from pools, the extreme seed jumper
  (seeds billions apart), a sweep of CFG, steps, a LoRA's strength and more, a random shape; `{a|b}`
  picks anew for every picture. When you paste an image with **Ctrl+V**, choose **Load settings** to
  recover its generation settings or **Start from this image** to use the pixels with your current prompt.
  If copying stripped the settings, choose the original file in the dialog.
  **From a picture** loads the settings a picture was made with: Serene
  stamps every picture with its request (a `serene` text chunk), and ComfyUI, A1111, Forge and Civitai
  pictures are read from their workflow or parameters; the model and LoRAs are matched to this
  instance's files. What isn't here is listed with where it can be downloaded (your library, Suggested, the
  picture's hash, then a search by name): **Install missing** gets it all, and the settings fill in when it is done.
- **Serene tabs.** Each tab keeps its own setup and results. The bar shows the latest picture and
  how many pictures are still in the queue. Drag a tab to move it, double-click or press F2 to rename it,
  and middle-click to close it. Right-click a tab for more actions. **All tabs** lists every setup.
  Alt+1 through Alt+9 switch tabs, Alt+T opens a tab, and Alt+W closes the current one.
- **Retouch (Serene).** Fix or redraw parts of a finished picture, in a browser tab of its own. Paint over the
  part (brush, lasso, or **Find faces / hands** with the Face & hand detailer kit), say what goes there, pick
  Detail, Repair or Replace. Each painted spot is cut out with what is around it, redrawn at the model's full
  size (a small face gets a megapixel to itself) and blended back through a soft edge, so nothing outside the
  paint changes. Every spot gives a few versions to pick from; a ControlNet can hold the shapes. It starts with
  the model, LoRAs and prompt the picture was made with. Every step works on a copy and can be gone back to, and
  **Save a copy** makes a new picture in the gallery: the one you opened is never changed. Open it from a
  picture's Retouch button in Serene or the Gallery.
- **LoRA cards (Serene).** Every LoRA can have a thumbnail, a default prompt, a negative and a strength, also
  the ones you trained yourself. Adding the LoRA puts its default prompt in the box at its strength; removing
  it takes that prompt out again. Set one from a picture you like (its menu: "Make this ...'s look"), from the
  pencil on the LoRA, or in Library → On disk. Cards are in the shared database, so they are there on the
  next instance too.
- **Turbo (Serene).** Makes the current Serene picture again and again with new seeds for a set time
  (or number of pictures), as many an hour as the GPU gives at full quality: jobs always waiting so the
  GPU never idles, the batch size measured on the GPU first (two timed jobs of 1, 2, 4 and 8, then 16
  and 32 on GPUs with the memory for them, while bigger keeps paying), models kept on the GPU, no
  previews; `{a|b|c}` in the prompt, Variety's tag pools and shapes pick anew for each batch. Pictures go
  to `output/turbo/<run>/`, which the hub on the PC copies as they come; **Download now** gives this
  device a zip of the run so far (or only the pictures since the last download), while it runs or after.
  Afterwards it keeps the instance,
  or stops or destroys it once the hub has copied every picture of the run (the hub does the destroy,
  with the user's key); if the hub doesn't report within 30 minutes, the instance is only stopped.
  Measured on an RTX 4090 (Illustrious, 832×1216, 25 steps, a LoRA): about 1,400 pictures an hour.
- **Train a LoRA.** From Serene: make a dataset from your pictures (sized on upload, a caption
  each, or Danbooru tags from the WD tagger with a list of every tag to clean them in bulk), pick the model, press Train; the finished LoRA lands in `models/loras`, ready to use.
  SDXL-family models (Illustrious, NoobAI, Pony) train with kohya's sd-scripts v0.13.1, installed
  into its own environment on first use (about 5 minutes); Z-Image and Krea 2 use ComfyUI's own
  training nodes as a normal job (not yet proven on a GPU). ComfyUI's nodes burn SDXL LoRAs and
  can't train Anima in ComfyUI 0.46, so Anima is not offered. For a character LoRA pipeline, a
  training bundle carries subsets with their own repeats and resolution, alpha-channel loss masks,
  a validation set and sample prompts, kept byte for byte, uploaded and trained from the Train screen with the pipeline's settings; runs pin the checkpoint and the data by
  SHA256, report from sd-scripts' run control and can end with a post-hoc EMA average
  ([docs/training.md](docs/training.md)).
- **Host health.** About 20 s after boot the dashboard measures usable VRAM, power limit, PCIe
  link, host→GPU copy speed, disk read and download speed, and warns about hosts that would give
  you a fraction of the GPU you paid for.
- **GPU value.** A standard SD 1.5 benchmark, saved with the price, gives images per dollar for
  every GPU you rent.
- **Auto-stop** after N idle minutes (warns 5 minutes ahead, inside ComfyUI too; training runs, uploads and SSH file copies count as work), **output backup**
  to a private Hugging Face dataset, **update in place** from Settings, browser notifications,
  Ctrl+K command palette.

## From your phone: the hub

`tools/comfortable_hub.py` runs on your PC (later a small always-on server) and is the phone's way
in, even when no GPU is rented:

```bash
uv run --script tools/comfortable_hub.py --set-pin   # choose the PIN (4-12 digits)
uv run --script tools/comfortable_hub.py             # prints the address to open on the phone
```

- **Start:** what you want to make → which starter workflows → the best GPUs for them right now
  (real cost per hour, speed from your benchmarks, about when it's ready) → one tap rents the offer
  you saw at that price → live setup (boot, host check, model downloads) → Create. Your instances
  with their cost so far; connect, stop, start or destroy, each after a confirmation.
- **Everything else** is the connected instance's dashboard, passed through an SSH tunnel: no
  portal address or token on the phone.
- **Saved:** every new image, video and song is copied to `~/Comfortable/outputs/<instance>/`
  on the PC within about 20 s (`COMFORTABLE_HUB_BACKUP_DIR` to change it), and stays browsable
  from the phone after the instance is gone.
- **Review:** LoRA datasets on the PC (`tools/lora_review.py`), the one human step before
  training: every picture with its caption, filters, keep/reject (A, X, U, J/K), tag edits with the
  fixed caption parts locked, coverage by angle and framing, and Approve, which writes the bundle
  with the decisions applied and records its `bundle_sha256` (see
  [docs/training.md](docs/training.md#review-before-training)). Needs no GPU. Point it at the
  folder holding the datasets once: `--review-dir E:\Database`.

Same Wi-Fi works as is (Windows asks once to allow it: private networks only). From anywhere,
install [Tailscale](https://tailscale.com) on the PC and the phone and open the PC's Tailscale
address. Five wrong PINs lock sign-in for 5 minutes, doubling each time; `--set-pin` signs every
phone out. Renting goes through the MCP server's code and rules: only offers shown in the last 30
minutes, re-checked before renting.

## Template environment variables

| Variable | Default | Effect |
|---|---|---|
| `COMFORTABLE_REF` | `main` | Branch, tag or commit to install (and to update to). Use a branch to test changes. |
| `COMFORTABLE_REPO` | `kanokpan-m/comfortable-vastai` | Repository to install from. |
| `COMFORTABLE_BUNDLES` | | Bundle names or ids to download on boot, comma separated (in addition to bundles marked auto-install). |
| `COMFORTABLE_INSTALL` | | Catalog pack and starter workflow ids to set up on boot, comma separated: files, node packs (then a ComfyUI restart if it's idle), starters saved into ComfyUI. Set by `comfortable rent --install` and the MCP server. |
| `COMFORTABLE_MODEL_VOLUME` | | Path of a mounted Vast volume (e.g. `/mnt/models`). Model folders live there, so they survive the instance. |
| `COMFORTABLE_COMFY_EXTENSION` | `1` | `0`: don't add the Comfortable tab and workflow checks to ComfyUI. |
| `COMFORTABLE_HF_AUTHORS` | `Comfy-Org,Kijai,city96,QuantStack,lllyasviel` | Hugging Face accounts the fixer indexes to find missing models by filename. |
| `SAGE_ATTENTION` | `0` | `1`: SageAttention 1. `2`: SageAttention 2 from a prebuilt wheel (seconds), else a source build (3-5 min), else falls back to 1. |
| `COMFORTABLE_TUNE` | `1` | `0`: skip auto-tuning and use the template's `COMFYUI_ARGS` unchanged. |
| `COMFORTABLE_ATTENTION` | `auto` | Force `sage`, `ck`, `xformers` or `pytorch` instead of the benchmark winner. |
| `COMFORTABLE_HIGHVRAM` | `0` | `1`: start ComfyUI with `--highvram` (models stay on the GPU between jobs: faster pictures, not for models bigger than the GPU's memory). The Serene screen's "Instance speed" switches the same thing. CPU threads are always capped at the container's CPU quota. |
| `COMFY_FAST` | `0` | `1`: the `--fast` features this GPU supports (fp16 accumulation, autotune, fp8 matmul on RTX 40+). `all`: every `--fast` feature. |
| `MONGO_URI` | | MongoDB for library/bundles/settings/benchmarks and the suggestions catalog, shared between instances; SQLite is used if unset or unreachable. |
| `COMFORTABLE_MONGO_DB` | `comfortable` | Database name in that MongoDB (layout: [docs/database.md](docs/database.md)). |
| `DISCORD_WEBHOOK` | | Provisioning, auto-stop and host-health notifications. |

An attention backend is only chosen after it runs on the GPU and matches PyTorch's
output. The chosen flags are written to `/workspace/.env`, which ComfyUI's launcher
reads on every start.

## Renting from your terminal (or from Claude)

`tools/comfortable.py` wraps the `vastai` CLI (`pip install vastai`, then `vastai set api-key ...`) and
talks to the dashboard over SSH, so no portal token is needed:

```bash
python tools/comfortable.py offers --for my_workflow.json                    # best value for this workflow
python tools/comfortable.py offers --rank speed --max-price 1.0                # fastest under $1/h
python tools/comfortable.py rent --for my_workflow.json --auto-swap --bundles starter
python tools/comfortable.py status            # GPU, ComfyUI, disk, host health
python tools/comfortable.py tunnel            # dashboard on localhost:17890, ComfyUI on localhost:17891
python tools/comfortable.py fix my_workflow.json
python tools/comfortable.py destroy 12345678
```

`offers` and `rent` price hosts at what they really cost (GPU + your disk size + the host's
download fee for your models) and rank them by images per dollar (`--rank speed` for the fastest
within `--max-price`). Speed comes from your own benchmarks when you've run one on that GPU
model, else from a built-in table. Hosts scoring well below others with the same GPU
(power-limited, throttled) are hidden, and so are machines that failed the host check in the last
30 days, whether you rented them with `comfortable` or from the Vast website. `--for workflow.json` sets
the VRAM and download size from the workflow (`comfortable needs workflow.json` shows the breakdown), and
`--auto-swap` replaces a host that fails the check automatically.

`--keep-models` creates a Vast local volume (`comfortable-models`) on the first rent and links it
afterwards; local volumes are tied to one machine.

`comfortable catalog [words]` searches the "Suggested by AI" catalog (`--ids a,b` shows what they
install), and `offers` / `rent --install a,b` size the GPU for those packs and starter workflows and
set them up at boot (`COMFORTABLE_INSTALL`): files download while ComfyUI is still starting, node
packs install once it's up, and the starters appear in ComfyUI's Workflows sidebar.

## For AI assistants: MCP server and Claude skill

`tools/comfortable_mcp.py` is an MCP server with 26 tools: find, plan and install catalog setups in
one call, watch downloads, open starters in ComfyUI, check and fix any workflow, search models and
node packs, manage bundles, and find, rent (only offers it showed you, with your confirmation) and
manage GPUs. Install it in Claude Code with
`claude mcp add comfortable --scope user -- uv run --script /path/to/tools/comfortable_mcp.py`;
details in [docs/mcp.md](docs/mcp.md). `tools/claude-skill/` is the matching Claude Code skill (copy
the folder to `~/.claude/skills/comfortable/`).

## Layout

| Path | What it does |
|---|---|
| `provis.sh` | Entry point. Downloads this repo at `COMFORTABLE_REF` to `/opt/comfortable` and runs `lib/main.sh`, retrying up to 4 times. |
| `lib/main.sh` | Runs the steps below in order, logging to `/var/log/provisioning_comfortable.log`. |
| `lib/common.sh` | Shared paths, `log`, `retry`, `send_discord`. |
| `lib/version.sh` | Records the installed commit in `/opt/comfortable/VERSION`. |
| `lib/setup.sh` | apt/pip packages, model folders (on `COMFORTABLE_MODEL_VOLUME` when set), dashboard env file. |
| `lib/extension.sh` | Links `comfyui_ext` into ComfyUI's `custom_nodes` as `ComfyUI-Comfortable`. |
| `lib/service.sh` | Registers the dashboard with supervisord and waits for it to be healthy. Runs before the boost so bundles download in parallel. |
| `lib/boost.sh` | Installs SageAttention if asked, runs `lib/tune.py`, writes the chosen flags to `/workspace/.env`. |
| `lib/sage.sh` | SageAttention install helpers: prebuilt wheel from this repo's releases, else source build. |
| `lib/tune.py` | Benchmarks every attention backend on the GPU, checks accuracy, picks the fastest and the `--fast` features the GPU supports. Cached in `/workspace/.comfortable/tune.json`. |
| `lib/update.sh` | Update in place: swaps `/opt/comfortable` for the latest `COMFORTABLE_REF` and restarts the dashboard. |
| `lib/tagger-setup.sh`, `lib/wd_tagger.py` | The Train screen's auto-tagger: its own CPU environment (ONNX Runtime), and the WD tagger run on a dataset's pictures. |
| `comfyui_ext/` | The ComfyUI extension: proxies `/comfortable/*` to the dashboard and adds the Comfortable tab and workflow-load check; `batch_preview.py` previews every picture of a batch the dashboard queued (one grid, sent to the dashboard only). |
| `dashboard/server.py` | Dashboard entry point (aiohttp, runs in ComfyUI's venv; binds 127.0.0.1:17890 behind the portal). |
| `dashboard/comfortable/` | Backend: `store` (SQLite + incremental MongoDB sync, schema v3), `schema` (document shapes), `sources` (Civitai / Hugging Face), `downloads` (aria2 queue with resume + SHA-256 checks), `models`, `workflows`, `fixer` (model and node-pack resolution), `manager` (ComfyUI-Manager, legacy or built-in `/v2` API), `catalog` (suggestions and starter workflows), `create` (the Create screen: starter forms and runs), `serene` (the Serene screen: builds the ComfyUI graph from a form, plans a press's jobs and batch modifiers), `picture_settings` (Serene's Load settings: a picture's Serene stamp, ComfyUI graph or A1111 parameters), `picture_models` (its Install missing: finds downloads for what a loaded picture needs and the instance lacks), `serene_tools` (Serene's install rows: what the face detailer, ControlNets, the pose reader, reference pictures, the speed LoRA and a family's own files need, installed from the Serene screen), `retouch` (Serene's Retouch tab: working copies, cut-outs, blending), `lora_cards` (a LoRA's thumbnail and default prompt), `prompt_tags` (the prompt box's Danbooru tag list, preset tag lists in `tag_presets.json`, and LoRA training tags), `turbo` (Serene's nonstop mode), `trainer` (LoRA training datasets and runs), `autotag` (WD tagger captions for datasets), `kohya` (SDXL LoRA training with sd-scripts: dataset files, commands, run control), `bundles` (training bundles: upload, hashes, checks), `speedup` (instance speed settings), `library`, `health`, `bench`, `autostop`, `backup`, `updater`, `system`, `gallery`, `api` / `api_more` / `api_catalog` / `api_create` / `api_serene` (routes), `events` (SSE). |
| `catalog/` | The "Suggested by AI" catalog (`catalog.json`), starter workflow graphs (`workflows/`) and the recipes that build them from ComfyUI's official templates (`starters.json`). See [catalog/README.md](catalog/README.md). |
| `docs/database.md` | The MongoDB / SQLite layout and how instances sync. |
| `docs/training.md` | LoRA training: the sd-scripts install, run options, training bundles, run control and the routes. |
| `dashboard/ui/` | Web UI source: Vue 3 + Tailwind CSS 4 + reka-ui + Lucide, the same stack and design tokens as ComfyUI's frontend. |
| `dashboard/web/` | Built web UI (committed, so instances need no Node), served at `/`. |
| `supervisor/` | supervisord program definition and launcher. |
| `tools/` | `comfortable.py` (rent/manage CLI), `comfortable_mcp.py` (MCP server for AI assistants, [docs/mcp.md](docs/mcp.md)), `catalog.py` (check, verify and publish the catalog to MongoDB), `starters.py` (build starter workflows from official templates), `starter_api.py` (save each starter in the form ComfyUI runs, for the Create screen), `comfortable_hub.py` (the phone hub), `lora_review.py` (LoRA dataset review, served by the hub), `claude-skill/` (the Claude Code skill), `build-sage-wheel.sh` (the SageAttention wheel published as a release). |
| `tests/` | `api_test.py` (end-to-end API test, run by CI against a local server) and offline unit tests (`test_cli`, `test_fixer`, `test_store`, `test_mcp`, `test_starters`, `test_hub`, `test_create`, `test_serene`, `test_retouch`, `test_kohya`, `test_autotag`, `test_review`). |

## Development

```bash
cd dashboard/ui && npm install
npm run dev     # hot-reload dev server; proxies /api to COMFORTABLE_API (default http://127.0.0.1:17891)
npm run build   # writes ../web — commit it
```

Run the backend locally with `COMFORTABLE_WORKSPACE=<folder> COMFORTABLE_PORT=17891 python dashboard/server.py`
(needs aiohttp, psutil, pillow, requests, huggingface_hub, pymongo, certifi, av), then
`BASE=http://127.0.0.1:17891 python tests/api_test.py <folder>`.
