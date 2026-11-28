# 06: The review program and the orchestration

Research notes, 2026-11-26. Topic: what the one human step (a dataset review program) should look
like, and how Claude Code skills, workflow scripts, ComfyUI, Vast and the trainer run everything else.

Evidence labels: **[paper]** peer-reviewed or arXiv paper; **[official]** vendor or project
documentation; **[repo]** source code, README, release notes or PRs; **[benchmark]** a measured
benchmark; **[community]** blogs, forums, trackers, third-party write-ups; **[vendor]** a vendor's
claim about its own product; **[local]** files on this PC (the user's repos and datasets);
**[inference]** my own reasoning or estimate.

Note on method: the shared web-search budget ran out near the end of this research, so the last few
facts were read from primary pages fetched directly (GitHub API, docs pages) instead of searched.
Nothing below rests on a search snippet alone unless it is labelled [community] or listed in section 7.

## Contents

- 0. Short answer
- 1. Existing dataset tools
- 2. The review program
- 3. Orchestration
- 4. Cost and time
- 5. Recommendations
- 6. Open questions
- 7. Claims relied on without a primary source
- 8. Sources

---

## 0. Short answer

- No existing tool does this job. Tag editors (TagGUI, BooruDatasetTagManager, the sd-webui dataset
  tag editor, qapyq) edit captions well; trainer UIs (OneTrainer, ai-toolkit, kohya_ss, Civitai
  Training Studio) manage repeats and samples; data platforms (FiftyOne, Label Studio, CVAT) have
  grids, embeddings and QA workflows. None knows that a picture is a restyle of a render, holds the
  renderer's per-piece masks, ingests element-level QA verdicts, shows coverage by camera angle x
  framing x outfit state x style, can ask for one picture to be made again, gates training on an
  approval, or has an adult-only gate for nude subsets. [repo] [official] [inference]
- Build a **Review** screen inside the Comfortable Vue app, served on the PC by the existing phone
  hub (`tools/comfortable_hub.py`, aiohttp, PIN sign-in, `/api` passthrough to the instance). It costs
  nothing while reviewing (the GPU can be stopped), works from the phone, and can call rig-roster and
  Blender for re-renders. [local] [inference]
- The dataset lives in one manifest (`dataset.json` + `items.jsonl` + `events.jsonl`), the single
  source of truth for every script, agent and screen; it exports to kohya TOML, Hugging Face
  ImageFolder and FiftyOne. [inference] [official]
- Orchestration is hybrid: deterministic, idempotent scripts for production stages (render, caption,
  restyle, batch QA, coverage, export, train, evaluate); Claude Code workflow agents only where
  judgment pays (design spec and concept map with adversarial critics, QA disputes, gap planning,
  evaluation diagnosis). Workflows cannot take user input mid-run, so the review splits the
  pipeline into "prepare" and "train and evaluate". [official] [inference]
- Never let an LLM write ComfyUI graphs at run time: frozen templates with `graph_sha256`,
  whitelisted parameters, deterministic `prompt_id`s and ComfyUI's `/api/jobs` API. Papers show
  template-as-module agents reach 100% pass where graph-writing agents reach 56%. [paper] [repo]
- sd-scripts v0.13.0 (2026-11-21) added `--run_control` (status, events, per-image loss, commands)
  and an agent guide, but the dashboard's `kohya-setup.sh` clones the old `sd3` branch (last commit
  2026-06-12) that lacks it. [repo] [local]
- Cost per hero (one RTX 5090 at $0.60/h): about **$9** with local restyles and tiered QA, about
  **$33** with Seedream plus Sonnet/Opus QA at list price, about **$3.5** at the minimum; GPU about
  2-2.5 h per hero. All 50 heroes: about **$190-1,650** and **100-150 GPU hours** (4-6 days of
  one 5090, the upper end if a quarter of the heroes need a second round), plus 8-25 h of human
  review. These are estimates to be replaced by measurements on the first hero. [inference]

---

## 1. Existing dataset tools

### 1.1 What each one does well and what it lacks here

Versions and dates read from the GitHub API on 2026-11-26 unless noted.

| Tool | Latest release / activity | Good at | Missing for this project | Evidence |
|---|---|---|---|---|
| **TagGUI** (jhc13) | v1.34.0, 2025-10-11 (no 2026 release); GPL-3.0; 1.4k stars | Per-image tag lists, drag to reorder, F2 rename, All Tags pane (click to filter or add), filter syntax (`tag:`, `caption:`, `name:`, `tags:>n`, AND/OR/NOT, wildcards), batch rename/delete/sort/find-replace, token counter, keyboard focus shortcuts (Ctrl+J first untagged image). Auto-captioning: JoyCaption Beta One (4-bit), Florence-2 and PromptGen v2.0, WD Tagger v3 (ViT-large, EVA02-large), Moondream2, Phi-3-Vision, LLaVA 1.6. An open issue asks for Qwen3-VL. | Image list, not a grid; no tag frequency counts in the pane per its README; no masks, provenance, QA, coverage, regenerate, approval. Stale. | [repo] |
| **BooruDatasetTagManager** (starik222) | v2.6.3, 2026-02-25; MIT; 1.9k stars | Multi-select tag editing, weighted tags with a slider, undo/redo, copy/paste tags, tag translation, all-tags list, configurable hotkeys, AutoTagger (Florence-2 family, Keye-VL, RMBG, any OpenAI-compatible endpoint; video since 2.5.0, video via OpenAI endpoints in 2.6.2). | Windows C# desktop app; no provenance, QA verdicts, coverage, approval. | [repo] |
| **sd-webui dataset tag editor** (toshiaki1729) | v0.3.4, 2024-05-20; standalone v0.2.4, 2024-07-29; MIT | Filter by tags with AND/OR in positive and negative filters, batch replace/remove/append on the filtered set, regex search-replace, interrogators (BLIP/BLIP2, GIT, DeepDanbooru, Z3D, WD v1-v3), move/delete files. | Unmaintained since mid-2024; Gradio extension. | [repo] |
| **qapyq** (FennelFetish) | active (push 2026-11-24); AGPL-3.0; 164 stars | Most complete open curator found: gallery with captions, Multi-Edit and Focus Mode, tag groups, conditional tag rules, autocomplete from CSV, CLIP token counter; VLM captioning (Florence-2, Gemma 3/4, InternVL, JoyCaption, Qwen2/2.5/3-VL, Qwen3.5/3.6 GGUF, ...), taggers (JoyTag, PixAI, WD); manual multi-layer masks plus AI masks; crop/scale; stats of tags, resolutions, mask regions, concept folder sizes (CSV); semantic sort by CLIP/SigLIP. | No pairing of render and restyle, no QA verdict ingestion, no coverage by camera, no regenerate hook, no approval gate. Qt desktop. | [repo] |
| **OneTrainer** (Nerogar) | active (push 2026-11-24); AGPL-3.0 | Concepts tab: per-concept repeats or "Sample" balancing, loss weight, validation concepts, crop jitter, flip, colour/rotation augmentation, multi-resolution override, tag shuffling with a keep-tag count, tag dropout (full / random / random weighted), white/black-listed special tags (regex). Dataset tools: caption generation (BLIP, BLIP2, WD), mask generation (ClipSeg, Rembg, RembgHuman, MaskByColor), aesthetic and HPSv2 scorers. `GenerateLossesModel` writes a JSON of files sorted by loss (a data-debugging tool). | A trainer's helpers, not a review step; no provenance or QA. | [repo]; concept defaults via a wiki mirror [community] |
| **ai-toolkit** (ostris) | active (push 2026-11-18); MIT; 12.7k stars | Next.js UI on :8675 with dashboard, datasets (create, upload, list, per-image caption edit), jobs and a queue, generate page, auth token (`AI_TOOLKIT_AUTH`); YAML job configs; resumes from the last checkpoint. Many model families incl. SDXL; Illustrious not listed. | Its caption routes only read/write .txt; no QA, coverage or approval; API routes exist but are not documented as a public API. | [repo]; page-level detail partly from DeepWiki [community] |
| **kohya_ss GUI** (bmaltais) | v26.0.0, 2026-07-09 (sd-scripts v0.11.1 submodule, Anima and Lumina 2 added); Apache-2.0 | Utilities: basic/BLIP/BLIP2/GIT/WD14 captioning, manual caption GUI, dataset balancing, group images, verify LoRA. | Forms over sd-scripts; nothing for review. | [repo] |
| **LoRA Easy Training Scripts** (derrian-distro) | last push 2025-06-05; GPL-3.0 | PySide6 UI over sd-scripts with a queue (edit queued configs while one trains), TOML save/load, subsets. | No dataset review; no tag editor found. | [repo]; queue details [community] |
| **Civitai Training Studio** | Guide published 2026-10-26; Kohya engine added 2026-11-18; classic trainer retired 2026-11-16 | Uploads are scanned (blocked files under "Failed"), duplicates skipped, free auto-labelling (1,200 files/day), a label editor that steps through files, **Manage tags** (add/rename/remove across the set, undo the last change, jump from a tag to its images), **Never apply** list, warnings below recommended counts (character 10), up to six sample prompts per checkpoint and a **Compare epochs** grid (every prompt x every checkpoint). AI Toolkit default engine; Kohya for SDXL, Pony, Illustrious, Anima, Flux.1, Chroma. Mature content needs Blue Buzz on a paid membership. | Hosted; no per-character gate beyond policy; no provenance or element QA; datasets of explicit content subject to Civitai's rules. | [official] |
| **FiftyOne** (Voxel51) | OSS v1.22.1, 2026-09-29 (Enterprise 2.26.0, 2026-11-06); Apache-2.0 | Grouped datasets: one group per scene with named slices; the modal shows slices as tiles, a Lanes view shows every slice in a row, so render, restyle and mask can sit side by side. Embeddings panel with lasso selection, similarity sort (by sample or text), Brain: uniqueness, near and exact duplicates, representativeness, hardness, mistakenness. Saved queries, sample tags, plugins (custom panels and operators), "keyboard shortcuts are available for almost every action" (`?` lists them), in-app annotation since 1.13.0. | Closest fit, but: no tag-chip caption editor for booru captions, no coverage-matrix panel, no regenerate or train hooks without writing plugins; a heavy dependency (bundled MongoDB). | [official] |
| **Label Studio** (HumanSignal) | 1.23.2, 2026-09-29; Apache-2.0 | Configurable labelling templates, Data Manager grid, bulk labelling of selected tasks (classification, text area), custom hotkeys since 1.21.0, ML backend. | Built for annotation teams; caption chips, render/restyle pairs and coverage would all be custom; server + database. | [official] |
| **CVAT** | v2.84.0, 2026-11-24; MIT | QA machinery: Ground Truth jobs, honeypots, consensus jobs (merged with scores since Feb 2026), acceptance stage, quality requirements with pass/fail feedback (Aug 2026), mask editing. | Team annotation platform; nothing for caption tags or generation loops. | [official] |
| **Prodigy** (Explosion) | commercial | One decision per screen with keys: accept `a`, reject `x`, ignore `space`, undo backspace; remappable since 1.9; a review recipe. | A pattern to copy, not a tool to adopt (licence, no booru tooling). | [official] |
| **Lightroom culling** | n/a | Pick `P`, reject `X`, unflag `U`, Caps Lock auto-advance after each flag: the reference for fast triage. | Photos only. | [community] |

### 1.2 Patterns worth copying

- One decision per keypress with auto-advance (Prodigy a/x/space; Lightroom P/X/U plus Caps Lock).
  [official] [community]
- Group slices shown side by side (FiftyOne groups, Lanes view): the render, its restyle and its
  mask as one record. [official]
- Embedding lasso and similarity sort to find near-duplicates and odd clusters (FiftyOne). [official]
- Dataset-wide tag operations with undo and a "never apply" list (Civitai Manage tags / Never
  apply; TagGUI All Tags; BooruDatasetTagManager). [official] [repo]
- A protected head of the caption and shuffled rest (OneTrainer keep-tag count; sd-scripts
  `keep_tokens_separator`). [repo]
- Per-image loss after a run to find bad pictures or captions (OneTrainer `GenerateLossesModel`;
  sd-scripts `loss.jsonl` + `analyze_run_loss.py`, see 3.8). [repo]
- Checkpoints judged by a fixed prompt x checkpoint grid (Civitai Compare epochs). [official]
- Exceptions first: CVAT's honeypots and consensus spend human time only where machines disagree.
  [official]

### 1.3 What none of them offers

1. Provenance: which render a restyle came from, with pose, camera, outfit state, template, seed
   and cost. [inference]
2. The renderer's per-piece masks and visibility numbers next to the picture. [inference]
3. Element-level QA verdicts (correct / moved / extra / missing) with boxes, from two adversarial
   checkers. [inference]
4. A coverage matrix by angle x framing x outfit state x style and an element-by-angle table.
   [inference]
5. "Make this one again" with the same parameters and a new seed or style. [inference]
6. Approval that freezes the dataset and starts training on a rented GPU. [inference]
7. An adult-only gate that blocks nude or partly dressed subsets for characters not confirmed as
   adults who look adult. [inference]

### 1.4 Verdict

Build a thin, project-specific review screen; keep FiftyOne as an optional analysis lens (export
the manifest; use its embeddings and duplicate finders) rather than the main tool. [inference]

---

## 2. The review program

### 2.1 Principles

- **Exceptions first.** Machines pre-sort every picture into auto-accepted, auto-rejected and
  disputed; the human sees disputed pictures first, samples the auto-accepted, and skims
  auto-rejects by reason group. [inference]
- **Everything traceable.** Every chip, verdict and number on screen links to the manifest field it
  came from and to the event that changed it. [inference]
- **No GPU bill while reviewing.** Review runs on the PC; the instance may be stopped or destroyed.
  [local] [inference]
- **Gates in code, not in habit.** The program refuses to export a dataset that breaks the adult
  gate, has undecided disputes or fails caption lint. [inference]
- **One click is one decision**, undoable. [inference]

### 2.2 Screens

**Roster and queue.** A table of the 50 heroes and their skins (from rig-roster's `roster.json` /
`stage.json`): pipeline state per dataset (planned, rendering, restyling, checking, gap filling,
ready for review, approved, training, trained, evaluated, needs next version, failed), item counts,
spend so far, adult-gate state (confirmed adult / excluded from nude subsets / pending), next action.
Above it: the GPU instance (state, $/h, spend, auto-stop countdown, read from the hub's
`/hub/state`) and the GPU job queue (restyle batches, trainings, evaluations) with priorities.
[local] [inference]

**Hero overview** (one dataset version):
- *Design spec*: the per-hero spec (like `yue_aov_v2/design_spec.md`), each element with reference
  crops from the 3D renders and its rules ("exactly one", "gold double-X lattice", "never on the
  chest"). Editable; edits re-run only the checks that depend on them. [local] [inference]
- *Concept map*: each rig-roster piece (`PART:PIECE`) with a thumbnail rendered alone
  (`snapshot --focus PART:PIECE`) assigned to a concept tag (`yue_hair`, `yue_hair_ornament`,
  `yue_dress`, none). Drag a piece to reassign; captions are rebuilt from scene data at once and
  pictures whose outfit state depended on the piece are marked for re-render. [local] [inference]
- *Coverage matrix*: rows = angle bins (front, three-quarter left/right, side left/right, back),
  columns = framings (full, cowboy, upper, portrait, close-up); small multiples per outfit state
  (full outfit, partial, nude, other outfit); a style filter; elevation markers (below, level,
  above). Each cell shows count / target and is coloured (under 50%, 50-90%, on target, over 150%);
  a click filters the grid. Targets come from the v4 proposal (angles 30/35/15/20%, framings
  30/25/20/15/10%). [local] [inference]
- *Element coverage*: elements x angle bins, counting pictures where the element's visible fraction
  and pixel size pass thresholds, plus its median size and its share of all training pixels, with
  targets (e.g. at least 3 angle bins and 48 px). This is the number the v1 diagnosis said decides
  ornament fidelity (each ornament held 0.1-1% of the pixels, seen from one viewpoint). [local]
  [inference]
- *Tag balance*: frequency bars per tag; a concept-tag co-occurrence heatmap; confound warnings when
  a concept tag correlates strongly with a nuisance tag (style, angle, background), e.g. `yue_dress`
  in every 3D picture and no restyle, or nude pictures only from the front. [inference]
- *QA summary*: reject reasons ranked, keep rate per style and per template, checker/skeptic
  agreement, cost so far, diff against the previous dataset version. [inference]

**Triage grid.** A virtualised grid of cards: thumbnail, badges for kind (render / restyle / edit /
official), style, outfit state, angle and framing, QA state colour (green auto-accept, amber
disputed, red auto-reject), a "nude" badge. Filters: QA state, reason category, style, template,
outfit state, coverage cell, tag, element, near-duplicate cluster, and after training "high loss
residual". Sort: disputed first, then by checker confidence. Multi-select with Shift/Ctrl. [inference]

**Picture card (loupe).** Candidate on the left, its source render on the right (hold Space to flick
between them, or a slider); mask overlay per piece; an **element strip** under the picture: for each
design element visible, a crop pair (render vs candidate) at 2-4x, taken from the render's mask
bounding box, so a hairpin 40 px wide can be judged at a glance. QA panel: checker and skeptic
verdicts, element table (correct / wrong shape / wrong colour / moved / missing / extra / duplicated
/ not visible), each claim with a box drawn on the picture (v2's skeptic already gave coordinates,
e.g. "about x915,y720"). Caption chips: protected concept tags pinned left with a lock, the rest
draggable, autocomplete from the hero's tag vocabulary and Danbooru tags, and for scene-derived tags
the reason ("x hair ornament: visible 0.91, 66.6 px"). Provenance: pose (clip + frame or pose file),
camera (azimuth, elevation, lens, framing, bucket), renderer and commit, template id and
`graph_sha256`, parameters, seed, `prompt_id`, cost, times. Versions strip when the picture was made
again. [local] [inference]

**Approve and train.** A pre-flight list that must be green (or overridden with a written note):
every picture decided; no open disputes; coverage cells at least 50% of target and every element at
its minimum views; caption lint (trigger first; concept tags if and only if their pieces are
visible; none of the colour tags the trigger owns, as `caption_guide.md` rules; no outfit tag on nude
pictures; no quality tags); adult gate satisfied for every nude or partial picture; near-duplicate
clusters capped. Then the training config (base model Amanatsu v1.1, steps, rank, subsets and
repeats, sample prompts generated from the evaluation matrix), the GPU plan (instance, $/h,
estimated minutes and dollars) and one button: "Start instance and train". That click is also the
money approval the Comfortable rules require (2.7, 3.6). [local] [inference]

**Training monitor.** Progress, ETA, VRAM and anomalies from sd-scripts' `status.json`; sample
images per checkpoint in a prompt x checkpoint grid (Civitai's Compare epochs pattern); after the
run, the per-image loss residual list from `analyze_run_loss.py`, linked back to the cards for the
next dataset version. [repo] [inference]

**Evaluation.** A fixed grid per LoRA: angle x framing x outfit condition (own outfit, another
hero's outfit tag, generic outfits, no outfit for gated adults only) x fixed seeds; per-element
scorecard (VLM plus spot checks); leakage rate (garments of `yue_dress` drawn when the prompt asks
for another outfit or none); comparison with the previous version; "Promote" writes the model card
and links LoRA, manifest hash and pipeline commit. The per-detail checklist on fixed seeds is the
yardstick the v1 report asked for. [local] [inference]

### 2.3 Keyboard map (proposal)

| Key | Action |
|---|---|
| `J` / Right, `K` / Left | next / previous (auto-advance after a verdict) |
| `A` | approve |
| `X` | reject; then `1`-`9` picks a reason (prefilled from QA), Enter confirms |
| `U` | back to undecided |
| `R` | make again (form: new seed / other style / other template / other camera or pose frame) |
| Space (hold) | flick to the source render (restyles) or the mask view (renders) |
| `M` | cycle mask overlays: none, all pieces, selected concept, selected element |
| `E`, `[` `]` | element strip on/off, previous/next element |
| `Z` | loupe 2x/4x at the pointer |
| `T` | tag input (Tab completes, Enter adds, Backspace removes the last chip, Alt+Up/Down reorders) |
| Shift+`1`-`5` | repeats / weight for the selection |
| `H` | move to the evaluation holdout |
| `D` | mark as duplicate of the selected picture |
| Shift+`A` / Shift+`X` | approve / reject the whole selection |
| Ctrl+A, Ctrl+Z, Ctrl+Shift+Z | select all in the filter, undo, redo |
| `F`, `G`, `?` | filter palette, jump to a coverage cell, help |

Lightroom's `P`/`X`/`U` can be offered as an alternative keymap. [community] [inference]

### 2.4 Make one picture again

A request is a small JSON record queued by the hub and run by the local runner (3.1):

```json
{"op": "regen", "item": "yue.v4.s0231", "mode": "restyle",
 "overrides": {"seed": "new", "style": "anime-cel", "template": "restyle-sdxl-lineart"},
 "reason": "extra hairpin", "requested_by": "human", "at": "2026-11-26T10:12:00Z"}
```

`mode` is `reseed` (same everything, new seed), `restyle` (other style or template), or `rerender`
(other camera or pose frame; runs rig-roster headless locally). The new picture becomes a new item
with `parent` set to the old one, goes through the same QA, and appears in the card's versions
strip; approving it rejects the old one. Restyle requests need the instance; when it is stopped they
wait in the queue and the Roster screen says so. [inference]

### 2.5 Bulk actions

Approve/reject the selection or a whole filter (e.g. every `pixiv-soft` restyle the skeptic flagged
for an extra accessory); make again with a new seed for the selection; add/remove/rename a tag
across the selection with undo; set subset and repeats; send to holdout; merge near-duplicate
clusters keeping the best; re-run QA on the selection after a spec edit. [inference]

### 2.6 Adult-only gate

- A per-hero record in the roster: canon age if the game states one, whether the design reads as an
  adult, sources, who decided and when. An agent can pre-fill it from the game's own data and lore
  with links; only a human confirmation sets it to `approved`. It is set once per hero, before any
  nude or partial render is produced, so it is a one-time setup step, not a second review per
  dataset. [inference]
- Enforced in three places: the shot planner produces no nude or partial shots for a hero whose
  gate is not approved; the exporter refuses a dataset with such pictures; QA force-rejects any
  picture flagged as looking young, with no override. [inference]
- Heroes that do not pass the gate still get outfit separation from their other skins (557 skins
  for 50 heroes, about 11 per hero), each skin's outfit with its own outfit tag. [local] [inference]
- Hosted APIs refuse nude pictures (the task's premise), so the nude subset is all-local: render,
  ComfyUI restyle and local QA (3.4). [inference]
- The hub listens on every network of the PC by default (`0.0.0.0`, PIN sign-in, Tailscale
  optional); for datasets with nude pictures, prefer `--host 127.0.0.1` or Tailscale-only access, and
  keep them out of the dashboard's output backup to a Hugging Face dataset. [local] [inference]

### 2.7 "Approve and train" against the Comfortable training API

Current API (read from `dashboard/comfortable/trainer.py`, `kohya.py`, `api_serene.py`) [local]:

- Datasets live in `ComfyUI/input/train-<name>/` as picture + `.txt` pairs.
- `POST /api/train/datasets {name}`; `POST /api/train/datasets/<name>/pictures` (multipart `file`
  fields, optional `resolution` and one `caption` for the whole upload); `PUT
  /api/train/datasets/<name>/caption {file, caption}` per file or `{all, caption, mode}`;
  `POST /api/train/run {dataset, model, family, name, trigger, steps, rank, learning_rate,
  batch_size, resolution, seed, save_every, v_pred}`; `GET /api/train` lists runs with state and
  progress parsed from the kohya log; cancel and forget routes.
- Upload resizes each picture to about `resolution`² pixels and centre-crops sides to multiples of
  32; RGBA is flattened onto white (alpha masks are lost); file stems are cut to 40 characters and
  de-duplicated with `-n`, so the client must map returned names back to manifest ids.
- The kohya run writes a TOML with one subset, `num_repeats = 1`, no `keep_tokens`, no shuffle, no
  caption dropout, no masks; command: networks.lora, rank 16, alpha rank/2, UNet only, AdamW cosine,
  min-SNR 5, bf16, SDPA, cached latents, gradient checkpointing, `--save_every_n_steps` optional.
  One kohya run at a time; ComfyUI models are freed first.

What this pipeline needs and the API lacks: several subsets with their own repeats (renders,
close-ups, restyles, partial, nude), a protected caption head (`keep_tokens_separator = "|||"`),
shuffle and tag dropout, masks for masked loss (`conditioning_data_dir`, grey 127 = weight 0.5),
`network_args`, sample prompts (including reserved `--s 0` prompts), `--run_control`, and
`--training_comment` carrying the manifest hash (sd-scripts writes it to `ss_training_comment`;
`ss_tag_frequency` is written too). [repo] [local]

Proposed extension (about 300 lines in `trainer.py` / `kohya.py` / `api_serene.py`) [inference]:

- `POST /api/train/bundle` (multipart tar or zip): `images/<subset>/`, `captions/`, `masks/<subset>/`,
  `dataset.toml`, `sample_prompts.txt`, `manifest.json` (hash checked).
- `POST /api/train/run` accepts `bundle`, `toml`, a whitelisted `extra_args` list
  (`--network_args`, `--masked_loss`, `--sample_prompts`, `--sample_every_n_steps`,
  `--training_comment`, `--save_state`, `--resume`), and `run_control: true`.
- `GET /api/train/runs/<id>/status|events|samples|loss`, `POST /api/train/runs/<id>/command
  {sample|save|save_state|pause|resume|stop}` (proxies `tools/run_control_cli.py`).
- In `lib/kohya-setup.sh`, change `KOHYA_REF` from `sd3` to the tag `v0.13.1` (or `main`):
  `--run_control`, `tools/run_control_cli.py` and `docs/agent_guide.md` exist on `main` and are
  missing on `sd3`. [repo] [local]

Sequence when the button is pressed [inference]:
1. Freeze: hash `items.jsonl` + picture hashes; `review.state = approved`; event logged.
2. Export the kohya bundle (2.9).
3. Instance: if stopped or absent, the dialog has already shown the exact instance or offer and
   price; the click starts or rents it through the hub's existing flow; wait for the dashboard.
4. Upload the bundle (hub passthrough `/api/...`, the hub accepts 2 GB bodies).
5. `POST /api/train/run`; the monitor polls status; samples appear per checkpoint.
6. On finish: the LoRA is copied to the PC, the evaluation grid is queued, the per-image loss list
   is attached to the manifest.

### 2.8 Where to build it

| Option | Runs on | Cost while reviewing | Phone | Re-render locally | UI reuse | Main risk | Effort |
|---|---|---|---|---|---|---|---|
| **A. Review screen in the Comfortable Vue app, routes served by the hub on the PC (`/hub/review/*`)** | PC | $0 (GPU can be stopped) | yes (hub PIN, Tailscale) | yes (subprocess rig-roster `snapshot`, Blender agent link) | full: Vue 3 views, `ui/` components (Btn, Tag, Modal, Picker, Toasts), `api` lib, router | the hub gains a second job; keep the review backend a separate module | medium |
| B. Screen in the instance dashboard (`/api/review/*` on Vast) | instance | $0.60/h while open; data uploaded before review | via hub passthrough | no (no 3D library on the instance) | full | paying to review; data gone when the instance is destroyed | medium |
| C. Separate local web app (FastAPI, NiceGUI, Gradio...) | PC | $0 | if exposed | yes | none | duplicates auth, UI kit and API client | medium-high |
| D. Inside rig-roster (egui) | PC | $0 | no | best (re-pose and re-render in place) | none | text-heavy chip editing and large virtualised grids are slow to build in egui; scope creep for a viewer (its README lists "no grid of every skin of every hero" as not done) | high |
| E. FiftyOne with plugins | PC | $0 | browser on LAN | via a Python operator | FiftyOne App | coverage matrix and chip editor are custom panels anyway; MongoDB dependency | medium |

Recommendation: **A**, plus two small rig-roster additions (a deep link "open this shot in the
viewer" via its `--hero/--skin` arguments and a pose file, and the ID-buffer export in 3.1), plus an
optional FiftyOne export for embeddings and duplicates. The hub already serves `dashboard/web` (the
same Vue build), passes `/api/*` and `/comfy/*` through an SSH tunnel to the connected instance and
keeps a backup folder on the PC, so the review screen plugs in without a new server. [local]
[inference]

### 2.9 Manifest schema

**Layout on disk** (one folder per hero, skin and dataset version) [inference]:

```
E:/Database/<Hero>/<dataset-id>/v<N>/
  dataset.json        # one per version: hero, gates, spec, concepts, elements, targets, training, review
  items.jsonl         # one line per picture (append-only while producing; frozen at approval)
  events.jsonl        # every state change: who, when, from, to, why
  design_spec.md
  concept_map.json
  images/  masks/  captions/  thumbs/
  exports/kohya-<manifest hash>/   # what was uploaded for training
  eval/<lora name>/                # evaluation grid and scorecard
```

**dataset.json** (example values from Yue; piece ids are placeholders) [local] [inference]:

```json
{
  "schema": "charlora.dataset/1",
  "id": "aov-yue-base", "version": 4, "parent_version": 3,
  "hero": {"game": "aov", "hero": "Yue", "skin": "base",
           "model_files": [{"path": "E:/AoV/export/...", "sha256": "..."}]},
  "gates": {"adult": {"state": "approved", "basis": "game lore and adult proportions",
                      "sources": ["..."], "decided_by": "human", "decided_at": "2026-11-26T09:00:00Z"}},
  "design_spec": {"file": "design_spec.md", "sha256": "..."},
  "concepts": {
    "yue":               {"kind": "identity", "always": true},
    "yue_hair":          {"kind": "hair",      "pieces": ["<part>:<piece>"], "visible": {"frac": 0.1, "px": 20}},
    "yue_hair_ornament": {"kind": "accessory", "pieces": ["<part>:<piece>"], "visible": {"frac": 0.2, "px": 16}},
    "yue_dress":         {"kind": "outfit",    "pieces": ["<part>:<piece>"], "visible": {"frac": 0.2, "px": 16}}
  },
  "elements": [
    {"id": "x_hair_ornament", "concept": "yue_hair_ornament", "pieces": ["<part>:<piece>"],
     "count": 1, "rules": ["gold double-X lattice", "front upper left of the bangs"], "min_views": 3, "min_px": 48},
    {"id": "hip_cord_gem", "concept": "yue_dress", "pieces": ["<part>:<piece>"],
     "count": 1, "rules": ["cyan gem in gold at the top of the red hip cord", "never on chest or sleeves"], "min_views": 3, "min_px": 32}
  ],
  "targets": {"total": 150,
              "angle": {"front": 0.30, "three_quarter": 0.35, "side": 0.15, "back": 0.20},
              "framing": {"full": 0.30, "cowboy": 0.25, "upper": 0.20, "portrait": 0.15, "close_up": 0.10},
              "elevation": {"below": 0.10, "level": 0.70, "above": 0.20},
              "outfit_state": {"full": 0.6, "partial": 0.2, "nude": 0.2}},
  "training": {"engine": "kohya", "family": "sdxl", "base_model": "<amanatsu v1.1 file>",
               "subsets": [{"name": "renders", "where": {"kind": "render", "framing_not": "close_up"}, "num_repeats": 1},
                           {"name": "closeups", "where": {"framing": "close_up"}, "num_repeats": 2},
                           {"name": "restyles", "where": {"kind": "restyle"}, "num_repeats": 1},
                           {"name": "nude", "where": {"outfit_state": "nude"}, "num_repeats": 1, "requires_gate": "adult"}],
               "params": {"steps": 3000, "rank": 16, "alpha": 8, "learning_rate": 1e-4, "batch_size": 2},
               "caption": {"protected_separator": "|||", "shuffle": true, "tag_dropout": 0.05}},
  "review": {"state": "in_review", "approved_manifest_sha256": null, "approved_by": null, "approved_at": null},
  "costs": {"gpu_minutes": 0, "restyle_usd": 0, "qa_usd": 0, "agent_usd": 0}
}
```

The targets are the v4 proposal; subsets, repeats, steps and caption options are placeholders for
the training topic to set.

**items.jsonl**, one render and one restyle (visibility values are Yue v3's real
`idle_full_az0_el0` record) [local] [inference]:

```json
{"id": "yue.v4.r0001", "file_name": "images/r0001.png", "sha256": "...", "w": 1024, "h": 1536,
 "kind": "render", "parent": null,
 "source": {"renderer": "rig-roster snapshot@<commit>", "look": "trace 512 spp, plain grey",
            "pose": {"clip": "Idleshow", "frame": 12},
            "camera": {"az": 0, "el": 0, "lens_mm": 50, "framing": "full", "bucket": [1024, 1536]},
            "outfit_state": "full", "hidden": [], "bare": [], "borrow": null},
 "visible": {"x hair ornament": {"frac": 0.91, "px": 66.6}, "earrings": {"frac": 0.864, "px": 75.1},
             "chinese knot": {"frac": 0.741, "px": 49.7}, "rope ornament": {"frac": 0.3, "px": 300.1}},
 "hidden_elements": ["hair clasp", "hair tie", "backless dress"],
 "masks_file_name": "masks/r0001.png",
 "caption": {"protected": ["yue", "yue_hair", "yue_hair_ornament", "yue_dress"],
             "tags": ["1girl", "solo", "3d", "blender (medium)", "full body", "standing", "simple background", "grey background"],
             "source": "scene"},
 "qa": {"auto": "accept", "checks": [{"stage": "scene", "rule": "subject_in_frame", "ok": true}]},
 "review": {"state": "pending"},
 "train": {"subset": "renders"}}
{"id": "yue.v4.s0231", "file_name": "images/s0231.png", "source_file_name": "images/r0001.png",
 "kind": "restyle", "parent": "yue.v4.r0001",
 "source": {"engine": "comfyui", "template": "restyle-sdxl-lineart", "graph_sha256": "...",
            "params": {"style": "anime-cel", "denoise": 0.55, "control_strength": 0.8, "seed": 1234},
            "prompt_id": "5b6c2c1e-...", "cost_usd": 0.012},
 "qa": {"auto": "disputed",
        "checks": [{"stage": "checker", "model": "<first-pass model>", "verdict": "keep",
                    "elements": {"x_hair_ornament": "correct", "hip_cord_gem": "not_visible"}},
                   {"stage": "skeptic", "model": "<skeptic model>", "verdict": "reject",
                    "claims": [{"type": "extra", "element": "hair accessory", "box": [880, 690, 950, 760],
                                "text": "gold claw-shaped piece in the right hair strands, not in the render"}]}]},
 "review": {"state": "pending"},
 "train": {"subset": "restyles"}}
```

**events.jsonl**: `{"at", "actor" ("human" | "agent:<workflow run>" | "script:<name>@<version>"),
"item" | "dataset", "op", "from", "to", "reason"}`. Append-only; undo writes a new event. [inference]

**States.** Item: `planned -> produced -> checked(auto_accept | auto_reject | disputed) ->
reviewed(approved | rejected | regen_requested)`. Dataset: `planning -> producing -> checking ->
gap_filling -> ready_for_review -> approved (frozen) -> exported -> training -> trained ->
evaluated -> promoted | needs_next_version`. Only a human event can move a dataset to `approved`.
[inference]

**Exports** [official] [repo] [inference]:
- *kohya*: one folder per subset, captions written `protected tags ||| the rest`, `dataset.toml`
  with `num_repeats`, `keep_tokens_separator = "|||"`, `shuffle_caption`,
  `caption_tag_dropout_rate`, and `conditioning_data_dir` per subset when masks are used.
- *Hugging Face ImageFolder*: `items.jsonl` already uses `file_name` (and `source_file_name`,
  `masks_file_name`); ImageFolder accepts `file_name` or any `*_file_name` column and `*_file_names`
  lists, so `load_dataset("imagefolder", data_dir=...)` reads it directly.
- *FiftyOne*: one group per render with slices `render`, `restyle_<n>`, `mask`; QA fields as sample
  fields; for embeddings and duplicate search.
- Croissant 1.1 (MLCommons, 2026-01-29) with the RAI 1.0 vocabulary can describe a released
  dataset; not needed for private training. [official]

**Coverage on real data (Yue v3, 201 pictures)** [local]:

| angle \ framing | full | cowboy | upper | portrait | close-up | total |
|---|---|---|---|---|---|---|
| front (abs az <= 25) | 7 | 10 | 5 | 14 | 3 | 39 (19%) |
| three-quarter (25-60) | 18 | 8 | 7 | 14 | 10 | 57 (28%) |
| side (60-120) | 25 | 0 | 9 | 11 | 8 | 53 (26%) |
| back (> 120) | 25 | 7 | 4 | 11 | 5 | 52 (26%) |

Elevation: 13 pictures from above (el >= 25), **none from below** although requirement 2 asks for
below. Against the v4 targets (scaled to 150) front full-body is half its target and side full-body
almost four times over. Element sizes (visible fraction >= 0.2 and size >= 16 as recorded): braid
cuff median 34 px, hair tie 37 px, eyes 34 px, earrings 45 px; earrings and the chest knot are never
visible from the back. A coverage panel would have shown all of this before training. [local]

---

## 3. Orchestration

### 3.1 Who does what

| # | Stage | Runs on | Done by | Check / gate | Output |
|---|---|---|---|---|---|
| 0 | Roster setup (once) | PC | agent pre-fills adult-gate rows from game data with sources; human confirms | adult gate | gate fields in the roster |
| 1 | Design spec + concept map | PC | drafting agent from rig-roster pieces (`--pieces`, `--focus`), material records, splash art; three critic agents try to refute; script validates | spec lint | `design_spec.md`, `concept_map.json` |
| 2 | Shot plan | PC | script: coverage targets -> shots; poses from the game's own animation frames; plain backgrounds; 50/85 mm | plan lint | shots in `items.jsonl` (`planned`) |
| 3 | Render | PC (rig-roster headless tracer) or the instance (Blender) | script | scene checks: subject in frame, mask area, element sizes | images, masks, visibility |
| 4 | Caption | PC | script (generalised `yue_aov_v3/captions.py` + concept map) | caption lint | captions |
| 5 | Restyle | instance ComfyUI (all, nude only here) and optionally Seedream (clothed) | script | deterministic job ids | candidates |
| 6 | QA | Batch API and/or local VLM; agents only for disputes | script + adjudicator agent | checker -> skeptic -> adjudicator | verdicts with boxes |
| 7 | Coverage and gaps | PC | script finds gaps; agent plans extra shots; at most two rounds | targets | extra items |
| 8 | **Review** | PC (hub) | **human** | pre-flight (2.2) | frozen manifest |
| 9 | Train | instance | script through the dashboard API, `--run_control` | anomalies reported, never auto-stopped | LoRA, samples, `loss.jsonl` |
| 10 | Evaluate | instance ComfyUI + VLM | script; agent writes the diagnosis | scorecard thresholds | report; next-version suggestions |

Stages 2-7 and 9-10 are a deterministic local runner (Python, started with the hub) with a
SQLite job queue; Claude Code is used for stages 0, 1, 6 (disputes), 7 (planning) and 10
(diagnosis), and to triage failures the runner reports. Reason: per-picture work is cheap and
reproducible in code; agents carry a large fixed context per call and are worth it only where a
decision is needed. rig-roster's capture writes framing/side Danbooru tags but no per-piece
visibility or masks today (v3's came from Blender ray casts), so an ID-buffer render with a
visibility JSON in `snapshot --round` is the one renderer feature this needs. [local] [inference]

### 3.2 The skill

Next to `comfortable` (GPU, install, fix, money rules) and `game-rig-repair` (rig fixes through the
Blender agent link), one new skill, following Anthropic's authoring rules: `name` at most 64
characters, lowercase and hyphens, no "claude"/"anthropic"; `description` at most 1,024 characters,
third person, what it does and when; body under 500 lines; references one level deep with a table
of contents when longer than 100 lines; scripts run, not read; validate -> fix -> repeat loops;
fully qualified MCP tool names (`comfortable:find_gpu`); evaluations before long docs. [official]

```
~/.claude/skills/building-character-loras/
  SKILL.md
  references/
    pipeline.md        stages, states, inputs and outputs, what each script prints
    manifest.md        schema, examples, transitions, export formats
    qa-rubric.md       checker / skeptic / adjudicator prompts, element vocabulary, thresholds, adult checks
    templates.md       ComfyUI template ids, the parameters each accepts, models (catalog ids), measured speeds
    coverage.md        targets (v4), bins, gap-filling rules
    costs.md           unit prices, per-hero estimate, how to estimate a batch before starting
    lessons.md         Yue v1-v3: pixel share of ornaments, physics artefacts, HDRI and 35 mm, restyle failure modes
  scripts/
    manifest.py        validate, transition, freeze, hash, export (kohya, ImageFolder, FiftyOne)
    spec_draft.py      pieces, isolated piece renders, six-angle previews for the drafting agent
    plan_shots.py      targets -> shots (game animation frames, cameras, framings, outfit states)
    render_roster.py   rig-roster snapshot wrapper (ID buffer, visibility, --hide/--bare/--borrow), global lock
    captions.py        scene data + concept map -> tags (protected head ||| rest)
    comfy_batch.py     template fill, uploads, deterministic prompt ids, /api/jobs, output collection
    seedream.py        ModelArk client for clothed restyles (optional), cost logging
    qa_batch.py        first pass, skeptic, crops; Message Batches or local VLM; writes verdicts
    coverage.py        matrix, element table, gaps -> shot requests
    train_remote.py    bundle upload, run start, run_control status and commands
    eval_grid.py       evaluation prompts, ComfyUI runs, scorecard
```

Suggested frontmatter description (draft): "Turns a prepared 3D game character from the rig-roster
library or Blender into a character LoRA: plans and renders shots, captions them from scene data,
restyles them with ComfyUI or Seedream, checks every picture against the design spec, fills
coverage gaps, hands the dataset to the review screen, then trains, evaluates and reports. Use when
the user asks for a LoRA or dataset of a hero or skin, wants the next heroes queued, asks why a
picture or check failed, or wants a hero retrained." [inference]

Rules the skill must state (each with its reason): only a human event approves a dataset; never
start training without an approved manifest hash; never plan, render or export nude or partial
pictures for a hero whose adult gate is not approved, and force-reject any picture flagged as
looking young; renting, starting, stopping and destroying follow the `comfortable` rules (the
user's yes to that exact action; 3.6); every script is idempotent and reads the manifest before
working; costs are logged per stage; frozen versions are never edited (a fix is a new version).
[local] [inference]

### 3.3 Workflow scripts

Facts from the Claude Code docs that shape the design [official]:
- No mid-run user input: "For sign-off between stages, run each stage as its own workflow."
- No filesystem or shell access from the script itself; agents do the work.
- Up to 16 concurrent agents by default (fewer on fewer CPUs; 1-256 with
  `CLAUDE_CODE_WORKFLOW_MAX_CONCURRENT_AGENTS`, v2.1.269+); 1,000 agents per run; 4,096 items per
  `parallel()`/`pipeline()` call; `Date.now()` and `Math.random()` throw (resume replays).
- A failed agent reruns, on relaunch, every agent the script started after it, even completed ones.
- A stalled agent restarts up to five times (`stallMs` lengthens the window; time waiting on its own
  tool calls does not count).
- At a claude.ai usage limit an interactive run pauses and continues after the reset; `claude -p`,
  Agent SDK and background sessions do not pause, the agent fails. A run does not continue after
  the session exits until Claude relaunches it.
- "Large workflow" warning above 25 agents or 1.5 M projected tokens; the default size guideline is
  "medium" (fewer than 10 agents) and is advice, not a cap.
- Saved workflows live in `.claude/workflows/` or `~/.claude/workflows/` and run as `/<name>` with
  `args`; in `claude -p` they need an allow rule such as `Workflow(lora-prepare)`.
- Agents in one fan-out share a prompt-cache prefix (5-minute TTL by default, `subagentPromptCacheTtl`
  for an hour).

Consequences [inference]:
- Two saved workflows around the human step: `lora-prepare` (stages 1-7 for a list of heroes,
  ending at `ready_for_review`) and `lora-diagnose` (after evaluation, only when a scorecard fails).
  Training itself starts from the review button, not from an agent.
- Per-hero fault isolation: use `pipeline()` (a stage that throws drops only that hero), not a
  barrier, and keep scripts idempotent so the "rerun everything after a failed agent" rule costs
  little.
- Unattended overnight work belongs to the runner, not to agents (no pause at usage limits outside
  interactive sessions).
- Five heroes per run at about 8-10 agents each stays well inside the limits.

Sketch (plain JavaScript in the documented API; prompts shortened) [inference]:

```javascript
export const meta = {
  name: 'lora-prepare',
  description: 'Build review-ready LoRA datasets for a list of heroes',
  phases: [
    { title: 'Spec', detail: 'design spec and concept map, drafted then attacked' },
    { title: 'Produce', detail: 'renders, captions, restyles through the skill scripts' },
    { title: 'Check', detail: 'batch QA, then disputes adjudicated' },
    { title: 'Gaps', detail: 'coverage gaps filled, at most two rounds' },
    { title: 'Ready', detail: 'completeness critic, hand-off to the review screen' },
  ],
}
const STAGE = { type: 'object', required: ['ok', 'summary', 'manifest'], properties: {
  ok: { type: 'boolean' }, summary: { type: 'string' }, manifest: { type: 'string' },
  problems: { type: 'array', items: { type: 'string' } } } }
const ATTACK = { type: 'object', required: ['refuted', 'wrong'], properties: {
  refuted: { type: 'boolean' }, wrong: { type: 'array', items: { type: 'string' } } } }
const LENSES = ['ornament count and placement', 'piece to concept assignment', 'colours and materials']

const out = await pipeline(args.heroes,
  h => agent(`Skill building-character-loras, stage spec for ${h.hero}/${h.skin} v${h.version}: run scripts/spec_draft.py, then write design_spec.md and concept_map.json. Do not render the training set.`,
    { phase: 'Spec', schema: STAGE, label: `${h.hero}: spec` }),
  async (spec, h) => {
    const votes = await parallel(LENSES.map(l => () => agent(
      `Try to refute ${spec.manifest} (design spec and concept map of ${h.hero}) through the lens "${l}", using the six-angle previews. Default to refuted=true when unsure; list each wrong statement.`,
      { phase: 'Spec', schema: ATTACK, label: `${h.hero}: attack ${l}` })))
    const wrong = votes.filter(Boolean).flatMap(v => v.wrong)
    if (!wrong.length) return spec
    return agent(`Fix only these points in ${spec.manifest}: ${JSON.stringify(wrong)}`,
      { phase: 'Spec', schema: STAGE, label: `${h.hero}: fix spec` })
  },
  (spec, h) => agent(`Run python scripts/produce.py --manifest ${spec.manifest} (renders, captions, restyles; idempotent). Report counts and failures.`,
    { phase: 'Produce', schema: STAGE, label: `${h.hero}: produce` }),
  (p, h) => agent(`Run python scripts/qa_batch.py --manifest ${p.manifest} --stages first,skeptic. Then adjudicate the disputed items it lists from their element crops; write each verdict with reasons and boxes.`,
    { phase: 'Check', schema: STAGE, label: `${h.hero}: check` }),
  async (q, h) => {
    let cur = q
    for (let round = 1; round <= 2; round++) {
      cur = await agent(`Run python scripts/coverage.py --manifest ${cur.manifest}. If every target is met return ok=true; else plan shots for the gaps only, then run produce and qa for them.`,
        { phase: 'Gaps', schema: STAGE, label: `${h.hero}: gaps ${round}` })
      if (cur.ok) break
    }
    return cur
  },
  (g, h) => agent(`Completeness critic for ${g.manifest}: what would the reviewer find missing (gates, lint, coverage, duplicates, cost)? Fix what the scripts can fix, then set ready_for_review.`,
    { phase: 'Ready', schema: STAGE, label: `${h.hero}: ready` }),
)
return out.map((r, i) => ({ hero: args.heroes[i].hero, ...(r || { ok: false, summary: 'failed, see /workflows' }) }))
```

### 3.4 Adversarial checks

- **What v2 measured** [local]: 194 Seedream restyles; final keep 84 (43%). The first checker
  rejected 97; the skeptic rejected 72, of which 13 the checker had passed, i.e. the second pass
  caught 13 of 97 checker-passes (13%). Structured fields: extra hair accessories in 43 restyles
  (22%), braid count other than one in 17 (9%). Keep rate per style from 25% (pixiv soft) to 55%
  (watercolour). Renders: 203 of 215 kept; the 12 rejects were framing or occlusion problems (blank
  frames, feet out of frame, a sleeve hiding the target) plus one rig glitch.
- **Design** [inference]:
  1. *Scene checks first* (free): subject in frame, mask area, element sizes, outfit state matches
     hidden pieces. Most render rejects in v2 are of this kind.
  2. *First pass* on every restyle: whole picture plus element crop pairs; per element a verdict
     from a closed vocabulary; every claim with a box.
  3. *Skeptic* on first-pass keeps only, prompted to refute, with two lenses (invented or moved
     accessories; structure: braid, composition, pose, hair colour). Any skeptic claim with a box
     that the crop confirms vetoes; a claim without a box is ignored.
  4. *Adjudicator* (agent, strongest model) on disagreements only; can request crops.
  5. *Garment leakage* rule for partial and nude restyles: no hidden garment may reappear. This is
     the QA side of requirement 4.
  6. *Adult appearance* check on nude and partial pictures: any flag rejects.
- **Calibrate before scaling** [inference]: run the QA stack on Yue v2's 194 labelled restyles
  (`check_results.json`), have the user spot-check about 50, and measure precision and recall per
  model tier before choosing the tiers in 4.3. The v2 labels are model outputs themselves, so the
  human spot-check is the ground truth.
- Claude vision accepts up to 2,576 px on the long edge on Claude 4.7 and later models; a 1024 x
  1536 picture costs 2,035 visual tokens; crops of 448 x 448 cost 256 each. [official]
- The catalogue already ships a Qwen3-VL 4B ComfyUI starter (`prompt-from-image`, core text
  generation node) that can serve as a free first pass on the GPU and as the QA path for nude
  pictures; its accuracy on 40 px ornaments is unknown. [local] [inference]

### 3.5 ComfyUI batch execution

- **Templates, not generated graphs.** The catalogue stores starters in API format with
  `graph_sha256` (e.g. `catalog/workflows/qwen21-edit.api.json`, `character-angles.api.json`,
  `illustrious-pose.api.json`, `anima-lineart.api.json`). New restyle templates are authored once
  (human + agent), checked with `check_workflow`, frozen with their hash, and listed in
  `references/templates.md` with the inputs a script may set. [local]
- **Validate once per session**: `GET /object_info` for node classes and inputs, the dashboard's
  fixer for missing models. `POST /prompt` validates too and returns `node_errors` with HTTP 400:
  treat that as a broken template, stop the batch, do not retry. [repo] [local]
- **Idempotent submit**: since at least ComfyUI v0.30 (and in v0.46.0) `POST /prompt` accepts a
  client `prompt_id` (canonical lowercase UUID). Use `uuid5(item id | graph_sha256 | params hash)`;
  before submitting, `GET /api/jobs/{id}`: completed -> collect, pending or running -> wait, 404 ->
  submit. [repo] [inference]
- **Jobs API**: `GET /api/jobs?status=pending,in_progress,completed,failed&sort_by=...&limit=...`,
  `GET /api/jobs/{id}`, `POST /api/jobs/{id}/cancel`, `POST /api/jobs/cancel {job_ids}` (idempotent).
  Comfy Cloud documents `/api/jobs/{id}` as the replacement for per-prompt history. [repo] [official]
- **History is memory only** (capped at `MAXIMUM_HISTORY_SIZE = 10000`, lost on restart), so the
  manifest is the record: after a restart, look for the output file by its prefix, else resubmit the
  same `prompt_id`. [repo] [inference]
- **Uploads and outputs**: `POST /upload/image` named by item id; `SaveImage` with
  `filename_prefix = <item id>`; fetch through `/view` (or the dashboard's create/view routes); check
  the picture decodes; record sha256. [repo] [inference]
- **Throughput**: group jobs by template and model so the checkpoint stays loaded; keep the queue
  about four deep so a training job or a cancel is not stuck behind hundreds of restyles. [inference]
- **Runtime failures**: OOM -> one retry at the next smaller bucket; three failures -> the item is
  `failed` and the batch continues. [inference]
- **Where the calls go**: the Comfortable MCP's SSH tunnel (dashboard from local port 17990, ComfyUI
  on the next), `comfortable.py tunnel` (17890/17891) or the hub's `/comfy/*` passthrough. [local]
- **comfy-mcp** (Comfy Org, v0.11.0, 2026-11-16, beta, 42 tools, AGPL-3.0 or commercial):
  `validate_workflow` against live `object_info` ("validation has blind spots"), a `job` tool
  (status, wait, watch, cancel, queue), `fetch_outputs`; a remote ComfyUI must be reachable and
  unauthenticated, so it could point at the tunnel. For batches of hundreds of pictures a script is
  cheaper than one MCP tool call per picture; the Comfortable MCP keeps install, fix and renting.
  [repo] [official] [inference]

### 3.6 The Vast GPU lifecycle

- Money rules (Comfortable skill): renting, start, stop and destroy need the user's yes to that exact
  action; `rent_gpu` only takes offers shown in the session, re-checks the price and needs `confirm`.
  [local] So a fully automatic run cannot rent on its own. Fold the approval into the review:
  the Approve dialog shows the exact instance or offer, $/h and the estimated GPU time, and the click
  is the yes. Restyle batches for the next heroes can ride on the same click ("also restyle the next
  8 heroes, about 5 h, about $3"). [inference]
- Boot: `rent` waits for the dashboard and host check (about 2 minutes); a host that does not come
  up within 8 minutes is remembered as bad. Bundles with auto-install bring the models back on a new
  instance; the first kohya run installs sd-scripts (about 5 minutes). [local]
- Auto-stop: idle means ComfyUI not running, empty queue, no downloads, no backup or benchmark, GPU
  load under 10%; warning 5 minutes before; backup first if configured. It will stop the instance
  during long local stages and while the human reviews, which saves money; starting again then needs
  the user's yes. [local]
- Stopped instances keep paying for storage (about $0.40-1.80 a day for 80 GB, measured 2026-10-16);
  recreating costs one model download (about $0.10); for breaks over about 6-8 hours destroying is
  cheaper. Interruptible instances are 35-40% cheaper but can be paused when outbid: fine for restyle
  batches, risky for training without `--save_state`. [local]
- Vast bills storage even when stopped, per GB while a volume exists; volumes are tied to one
  machine. [official]
- Vast Serverless (pay per second at instance prices, workergroups, a ComfyUI template with a
  PyWorker) is not needed for one user's queue. [vendor]

### 3.7 Queueing 50 heroes

- A persistent queue in the hub's data folder (SQLite): jobs per (hero, version, stage) with
  priority train > evaluate > restyle > first-pass QA on GPU, so approved datasets train first.
  [inference]
- Local stages (renders, captions, scene checks, API QA) run ahead for the next heroes while the GPU
  works, so the GPU never waits for the PC and the human never waits for the GPU. [inference]
- Review in batches (e.g. 5-10 heroes per sitting); approved datasets train back to back overnight;
  evaluations land in the morning. [inference]
- One kohya run at a time on one instance (the dashboard refuses a second); restyles and training do
  not overlap on one GPU (ComfyUI models are freed before training). A second 5090 halves the
  calendar at the same price per GPU-hour. [local] [inference]
- Claude Code workflows are started per batch of heroes for the judgment stages; unattended stages
  never depend on an agent being alive. [official] [inference]

### 3.8 Failure recovery

- Every script reads the manifest and does only what is missing; outputs are content-addressed
  (sha256) so a rerun is a no-op. [inference]
- Retries with caps: network and 5xx with backoff; ComfyUI OOM once at a smaller bucket; template
  errors never retried; a picture that fails three times is `failed` and shown in the Roster.
  [inference]
- Instance loss: outputs are copied to the PC after each batch, so a destroyed instance loses at
  most the batch in flight. [inference]
- Training: `--save_state` (and `--resume <state dir>`); with `--run_control` a `save_state`
  command before a planned stop; `stop` saves model and state with the step in the name (not the
  final name), so a stopped run is never mistaken for a finished one. [repo]
- sd-scripts' `--run_control` (v0.13.0, 2026-11-21): `status.json` about every 5 s (state, step,
  loss, speed, ETA, VRAM, last outputs, anomalies such as `non_finite_loss`), `events.jsonl`,
  `loss.jsonl` (loss per training sample with image, timestep, resolution), and commands `sample`,
  `save`, `save_state`, `stop`, `pause` (moves base models to CPU), `resume`.
  `tools/analyze_run_loss.py` lists images whose loss residual stays high: "use it to pick the
  images to look at, not as a verdict". Pitfalls it documents: `updated_at` stops during sampling
  and saving; `state` stays `running` if the process is killed (check the pid); a reused run
  directory shows the previous run (use a new `output_name`); on Windows do not keep `status.json`
  open. [repo]
- The same guide's rule for agents: "Decisions about the training belong to the user"; no "stop if
  the loss is above X" rules; sample images say more than the loss. The pipeline's monitor therefore
  reports and only acts on conditions the user set in advance (e.g. stop on NaN). [repo] [inference]
- Workflow resume: relaunch the same script; completed agents return cached results up to the first
  changed or failed one. [official]

### 3.9 Versioning

- Datasets: immutable once approved; a fix is version N+1 with `parent_version`; the approved hash
  goes into the LoRA's `ss_training_comment`; `ss_tag_frequency` and `ss_dataset_dirs` are written
  by sd-scripts. [repo] [inference]
- Templates: `graph_sha256` per starter (already in the catalogue); scripts record it per item.
  [local]
- Code: skill and runner commits recorded in `dataset.json`; rig-roster commit per render.
  [inference]
- LoRA names: `<hero>_<skin>_v<dataset version>_r<run>.safetensors`, never overwritten (the
  dashboard already appends `-vN` on a clash). [local] [inference]
- Pictures: plain folders plus hashes are enough; DVC (3.67.1, 2026-03-31) or Oxen (v0.68.2,
  2026-11-22) if versions must be pushed and pulled between machines. [repo] [inference]

### 3.10 Lessons from LLM agents that drive ComfyUI

1. **Modules beat graphs.** ComfyMind wraps tested workflows as callable modules: pass rate 100% and
   resolve rate 83.0% on ComfyBench, against ComfyAgent's 56.0% and 32.5%; without its feedback loop
   resolve falls to 54.5%, without tree planning to 66.0%. It blames "the vulnerability of low-level
   representations to LLMs". [paper]
2. **Generic LLMs write poor workflow JSON.** ComfyGPT's FlowBench: few-shot Claude-3.5-Sonnet scored
   12.6 on format validation, ComfyAgent 15.2, the GRPO-trained 14B ComfyGPT 90.0 (authors' own
   benchmark). [paper]
3. **Representation matters.** ComfyBench, GPT-4o with RAG: pass 52.0% with JSON, 62.0% with code on
   vanilla tasks; the failures of retrieval agents are mostly hallucinated nodes or parameters. Creative
   tasks resolved at most 15%. [paper]
4. **Reasoning models trained on workflows** (ComfyUI-R1, 7B, ACL 2026 Findings) and knowledge-centric
   agents (ECCV 2026, July 2026) improve generation but still treat it as the hard part; this
   pipeline sidesteps it by never generating graphs at run time. [paper] [inference]
5. **Copilots**: ComfyUI-Copilot (ACL 2025 demo; v2.0, 2025-08-14) offers one-click debug, workflow
   rewrite and GenLab parameter sweeps; its README warns that rewrites carry a lot of context and can
   be interrupted, that very new models confuse the LLM, and that its hosted API service has been
   suspended (bring your own key). Keep agent contexts small and rely on the curated catalogue for new
   models. [paper] [repo]
6. **Official MCP** (comfy-mcp): validate before a slow run, then run, wait, fetch; it says validation
   has blind spots. [repo] [official]
7. **Training agents**: sd-scripts now ships a guide for agents operating a training (3.8). [repo]
8. **Local precedent**: Comfortable's `check_workflow` / `fix_workflow` and the starters with every
   model preselected already follow lessons 1 and 6. [local]

---

## 4. Cost and time

### 4.1 Unit prices and speeds

| Item | Value | Evidence |
|---|---|---|
| RTX 5090 on Vast | listing-weighted median $0.60/h (13 listings, 2026-11-23); medians $0.71 (2026-11-17) and $0.79 (2026-11-13); the user's usual $0.60/h | [community] [local] |
| Stopped storage | about $0.40-1.80/day for 80 GB | [local] |
| Interruptible | 35-40% cheaper, can be paused | [local] |
| Seedream 5.5 (`dola-seedream-5-5-261028`) | $0.020 per output image from 0.92 to 2.6 MP, $0.035 to 4.6 MP; $0.008 per input (reference) image; outputs blocked by moderation are not billed | [official] |
| Claude, per million tokens (skill cache of 2026-11-03) | Opus 5.5 $4 in / $20 out; Sonnet 5.5 $2 / $10; Haiku 5.5 $0.10 / $0.50; Message Batches half price | [official] |
| Claude image tokens | ceil(w/28) x ceil(h/28); 1024 x 1536 = 2,035; long edge up to 2,576 px on Claude 4.7+ | [official] |
| SDXL 1024² on a 5090 in ComfyUI | about 2-6 s per image (sources disagree; one reports 6.8 it/s, 13.6 images/min) | [community] |
| Qwen-Image 2.1 edit on a 5090 | about 5.5 s per 768 x 1024 edit, 33 s per 1536 x 2048 | [community] (via the local report) |
| kohya SDXL LoRA on a 5090 | no clean benchmark; reports range from fast to 4.8 s/it depending on batch, checkpointing, attention backend | [community] |
| rig-roster captures (user's PC, a 4 GB laptop GPU) | toon about 20 ms each; path traced 48 spp about 0.13 s at 416 x 608; 512 spp of 1000² 2-6 s | [local] |

### 4.2 Per-hero workload (assumptions)

- 300 renders: 150 clothed shots (v4) + 30 element close-ups + 60 partial + 60 nude (gated heroes).
- 350 restyle attempts for about 150 kept (v2's 43% keep rate).
- About 450 pictures reach review (300 renders + 150 restyles).
- QA calls: about 520 first-pass (350 restyles, 120 nude/partial checks, about 50 render spot
  checks), 175 skeptic, 30 adjudications. Per call about 6,100 image tokens (two pictures plus four
  crop pairs) + 2,000 text tokens + about 1,200 output tokens including thinking.
- Training: 3,000 steps at batch 2 (about 13 passes over 450 pictures), estimated 1.0-1.3 s/it.
- Evaluation: 144 pictures (6 angles x 4 framings x 3 outfit conditions x 2 seeds).

All [inference]; the training topic will set the real step count and dataset size.

### 4.3 Per hero, one RTX 5090 at $0.60/h

| Stage | Where | Time | Tiered, local-first (recommended) | Seedream + Sonnet/Opus at list price | Minimum |
|---|---|---|---|---|---|
| Spec + concept map | Claude Code agents (about 5) | 10-20 min | about $1 API-equivalent (or subscription usage) | $1 | $1 |
| Renders (300) | PC, rig-roster tracer | about 25 min | $0 | $0 | $0 |
| Captions, scene checks | PC | < 1 min | $0 | $0 | $0 |
| Restyles (350) | 5090 SDXL + ControlNet, about 7 s each (est.) | about 41 min | $0.41 | Seedream for 210 clothed: $5.88; local 140: $0.16 | $0.41 |
| QA first pass (520) | Haiku 5.5 batch / local VLM | batch latency up to hours | $0.36 | Sonnet standard for first pass + skeptic (695 calls x about $0.028): $19.5 | local VLM about 25 min GPU: $0.25 |
| QA skeptic (175) | Sonnet 5.5 batch | | $2.45 | (included) | Sonnet batch on disputes only (60): $0.84 |
| Adjudication (30) | Opus 5.5 | | $1.68 | $1.68 | $0 (human) |
| Human review | PC | 10-30 min | $0 | $0 | $0 |
| Training | 5090 kohya | 55-70 min | $0.55-0.70 | $0.55-0.70 | $0.55-0.70 |
| Evaluation | 5090 + scoring | about 12 min | $0.12 + $2.0 (Sonnet batch) | $0.12 + $4.0 | $0.12 + local |
| GPU overheads (boot, model loads) | 5090 | 10-20 min | $0.10-0.20 | $0.10-0.20 | $0.10-0.20 |
| **Total** | | GPU about 2-2.5 h; wall 4-6 h + review | **about $9** | **about $33** | **about $3.5** |

Per-call QA prices: Haiku 5.5 about $0.0014 ($0.0007 batch), Sonnet 5.5 about $0.028 ($0.014
batch), Opus 5.5 about $0.056 ($0.028 batch), from the token assumptions above. Thinking tokens at
higher effort could double the output side. [inference]

Swapping SDXL restyles for Qwen-Image edit restyles adds about 35 GPU minutes per hero (about
$0.35). A hero that needs a second dataset round after evaluation adds roughly half the GPU time
again. [inference]

### 4.4 All 50 heroes

| | Tiered | Seedream + list-price QA | Minimum |
|---|---|---|---|
| API and restyle spend (agents, QA, eval scoring, Seedream) | about $375 | about $1,600 | about $95 |
| GPU hours | 100-120 h | 80-100 h | 130-150 h |
| GPU cost at $0.60/h | $60-72 | $48-60 | $78-90 |
| Storage while stopped (about 2 weeks) | about $15 | about $15 | about $15 |
| **Total** | **about $450-460** | **about $1,650-1,680** | **about $190-200** |
| Human time | 8-25 h review + about 1 h roster gate | same | same |

A second dataset round for a quarter of the heroes adds about 25% to GPU hours and evaluation spend.
Calendar: 100-150 GPU hours is 4-6 days of one 5090 running around the clock; local renders for 50
heroes take about 21 h and overlap; with reviews in daily batches the whole roster takes about 1-2
weeks; two GPUs shorten the GPU part to 2-3 days at the same total price. [inference]

### 4.5 Measure on the first hero

Kohya s/it with the dashboard's settings (`status.json` speed), restyle seconds per picture per
template, QA tokens per call (`usage` in each response), the QA tiers' precision and recall against
the user's spot-checks, review minutes per hero, Batch API latency. Replace section 4.3 with these.
[inference]

---

## 5. Recommendations

1. Build the Review screen in the Comfortable Vue app with hub routes `/hub/review/*` and a local
   runner; screens as in 2.2, keys as in 2.3. [inference]
2. Make the manifest (2.9) the only source of truth; every script idempotent and hash-addressed.
   [inference]
3. Extend the training API with a bundle upload (subsets, masks, TOML), `--run_control` status and
   command routes, and pin sd-scripts to v0.13.1 instead of the `sd3` branch. [repo] [local]
4. Run production stages in code and use Claude Code workflows only for spec critique, disputes, gap
   planning and evaluation diagnosis; split at the review (`lora-prepare` / train / `lora-diagnose`).
   [official] [inference]
5. QA in tiers with boxes and element crops; calibrate on Yue v2's 194 restyles before scaling.
   [local] [inference]
6. Execute ComfyUI only from frozen templates (`graph_sha256`), whitelisted parameters,
   deterministic `prompt_id`s and `/api/jobs`. [repo] [paper]
7. Set the adult gate once per hero in the roster, enforce it at planning, export and QA; keep the
   nude subset local end to end. [inference]
8. Add an ID-buffer mask and visibility export to rig-roster's `snapshot --round`, and a close-up
   planner driven by the element table. [local] [inference]
9. Put the GPU money approval inside the Approve dialog; batch GPU sessions; destroy rather than stop
   for breaks over 6-8 hours. [local] [inference]
10. Measure the first hero (4.5) and rewrite `costs.md` before queueing the other 49. [inference]

---

## 6. Open questions

- Real kohya speed on a 5090 with the dashboard's settings, and the step count and dataset size the
  training topic settles on.
- Whether Claude's vision models accept QA of nude adult character renders (usage policy and
  classifiers); how accurate a local Qwen3-VL 4B (or a larger local VLM) is on 30-50 px ornaments.
- Keep rate of local ComfyUI restyles compared with Seedream's 43%.
- Whether concept maps can be drafted reliably from piece names and isolated renders across 557
  skins, or need a human pass per hero (which would add to the single review).
- Which heroes pass the adult gate, from the game's own data.
- Whether Message Batches latency fits the pipeline's rhythm or standard calls are needed for the
  first heroes.
- Whether the user will review on the phone (affects layout and image sizes).
- Host variance of rented 5090s (power caps of 400-520 W) on the GPU-hour totals.
- Whether a claude.ai subscription's limits cover about 400-500 agents for 50 heroes, or the
  judgment stages should call the API.

## 7. Claims relied on without a primary source

- Vast RTX 5090 market medians ($0.60-0.79/h) come from third-party price trackers.
- SDXL speed on a 5090 (2-6 s per 1024² image) and the 7 s estimate for SDXL + ControlNet at
  1024 x 1536 are community figures and my estimate.
- The kohya estimate of 1.0-1.3 s/it at batch 2 is my estimate; no clean benchmark was found.
- Qwen-Image 2.1 edit timings on a 5090 are from a practitioner blog cited in the local report.
- Local Qwen3-VL throughput (2-4 s per check) is an estimate.
- QA token counts per call (especially thinking tokens) are assumptions.
- OneTrainer concept-tab defaults were read through a wiki mirror (github-wiki-see.page), not the
  GitHub wiki itself.
- ai-toolkit UI page details partly from DeepWiki; the route listing was read from the repo.
- LoRA Easy Training Scripts' queue behaviour from a fork's notes and a 2023 usage page; its README
  was not opened.
- Lightroom culling keys from photography blogs.
- Label Studio image side-by-side templates were not opened (search budget ran out).
- ComfyUI-R1's exact numbers and the knowledge-centric agents' figures (86.9% pass in a search
  snippet) were not read in the papers.
- Civitai's switch of the Flux default captioner to JoyCaption is a single third-party blog.
- Read through search-result summaries of official pages rather than by opening the page: Label
  Studio's hotkey, bulk-labelling and grid details; CVAT's QA, consensus and quality-requirement
  details; Prodigy's key bindings; kohya_ss v26.0.0's change list (the release date itself came from
  the GitHub API); Croissant 1.1's date; Vast's storage-billing and volume pages (the stopped-storage
  billing is also measured in the user's own `cli.md`); Comfy Cloud's note that `/api/jobs/{id}`
  replaces per-prompt history; ComfyGPT's FlowBench table rows.

---

## 8. Sources

Local (read 2026-11-26):
- `E:\Projects\comfortable-vastai\dashboard\comfortable\trainer.py`, `kohya.py`, `api_serene.py`,
  `autostop.py`, `bench.py`; `dashboard\ui\src\views\TrainView.vue`
- `E:\Projects\comfortable-vastai\tools\comfortable_hub.py`
- `E:\Projects\comfortable-vastai\tools\claude-skill\SKILL.md`, `references\ecosystem.md`,
  `references\mcp.md`, `references\cli.md`
- `E:\Projects\comfortable-vastai\lib\kohya-setup.sh`
- `E:\Projects\comfortable-vastai\catalog\workflows\prompt-from-image.api.json`,
  `qwen21-edit.api.json`, `character-angles.api.json`, `catalog\starters.json`
- `E:\Projects\comfortable-vastai\reports\Few image character LoRA detail fidelity.md`,
  `reports\Automatic rigging pipeline.md`
- `D:\Projects\Apps\rig-roster\README.md`
- `E:\Database\Yue\yue_aov_v2\check_results.json`, `design_spec.md`, `caption_guide.md`,
  `dropped.txt`
- `E:\Database\Yue\yue_aov_v3\captions.py`, `build.py`, `visibility.jsonl`
- `C:\Users\KNP\.claude\skills\game-rig-repair\SKILL.md`

Dataset and review tools:
- TagGUI: https://github.com/jhc13/taggui ; releases https://github.com/jhc13/taggui/releases
- BooruDatasetTagManager: https://github.com/starik222/BooruDatasetTagManager ; releases
  https://github.com/starik222/BooruDatasetTagManager/releases
- sd-webui dataset tag editor: https://github.com/toshiaki1729/stable-diffusion-webui-dataset-tag-editor ;
  standalone https://github.com/toshiaki1729/dataset-tag-editor-standalone
- qapyq: https://github.com/FennelFetish/qapyq
- OneTrainer: https://github.com/Nerogar/OneTrainer ; concepts (mirror)
  https://github-wiki-see.page/m/Nerogar/OneTrainer/wiki/Concepts ;
  https://github.com/Nerogar/OneTrainer/blob/master/modules/module/GenerateLossesModel.py
- ai-toolkit: https://github.com/ostris/ai-toolkit ; UI https://github.com/ostris/ai-toolkit/tree/main/ui/src/app ;
  DeepWiki https://deepwiki.com/ostris/ai-toolkit/16-web-ui-system
- kohya_ss: https://github.com/bmaltais/kohya_ss ; v26.0.0 https://github.com/bmaltais/kohya_ss/releases/tag/v26.0.0 ;
  utilities https://github.com/bmaltais/kohya_ss/tree/master/kohya_gui
- LoRA Easy Training Scripts: https://github.com/derrian-distro/LoRA_Easy_Training_Scripts
- Civitai classic trainer (archived): https://education.civitai.com/using-civitai-the-on-site-lora-trainer/ ;
  Training Studio: https://education.civitai.com/civitais-guide-to-training-studio/ ;
  third-party https://apatero.com/blog/civitai-lora-training-2026-flux-2-datasets
- FiftyOne: https://github.com/voxel51/fiftyone ; release notes https://docs.voxel51.com/release-notes.html ;
  groups https://docs.voxel51.com/user_guide/groups.html ; App https://docs.voxel51.com/user_guide/app.html ;
  Brain https://docs.voxel51.com/brain/index.html ; annotation https://docs.voxel51.com/user_guide/annotation.html
- Label Studio: https://github.com/HumanSignal/label-studio ; hotkeys https://labelstud.io/guide/hotkeys ;
  bulk labelling https://docs.humansignal.com/guide/labeling_bulk ; 1.21 https://labelstud.io/blog/label-studio-1-21-0 ;
  2.26.0 https://labelstud.io/guide/release_notes/onprem/2.26.0.html
- CVAT: https://github.com/cvat-ai/cvat ; QA https://docs.cvat.ai/docs/qa-analytics/ ;
  auto QA https://docs.cvat.ai/docs/qa-analytics/auto-qa/ ; consensus https://docs.cvat.ai/docs/qa-analytics/consensus/ ;
  changelog https://www.cvat.ai/resources/changelog/2026-02-12 , https://www.cvat.ai/resources/changelog/2026-08-31
- Prodigy: https://prodi.gy/docs/web-app ; https://prodi.gy/docs/review
- Lightroom culling: https://fstoppers.com/lightroom/keyboard-shortcuts-actually-speed-lightroom-classic-718346 ;
  https://photofocus.com/photography/lightroom-shortcuts-for-faster-culling/
- Versioning: https://github.com/Oxen-AI/Oxen ; https://github.com/iterative/dvc ; https://github.com/treeverse/lakeFS ;
  https://github.com/rerun-io/rerun
- Formats: https://huggingface.co/docs/datasets/image_dataset ;
  https://docs.mlcommons.org/croissant/docs/croissant-spec-1.1.html ; https://mlcommons.org/croissant/RAI/1.0

Training:
- sd-scripts releases: https://github.com/kohya-ss/sd-scripts/releases ;
  run control https://github.com/kohya-ss/sd-scripts/blob/main/docs/run_control.md ;
  agent guide https://github.com/kohya-ss/sd-scripts/blob/main/docs/agent_guide.md ;
  PR https://github.com/kohya-ss/sd-scripts/pull/2498 ;
  dataset config https://github.com/kohya-ss/sd-scripts/blob/main/docs/config_README-en.md ;
  masked loss https://github.com/kohya-ss/sd-scripts/blob/main/docs/masked_loss_README.md ;
  metadata https://github.com/kohya-ss/sd-scripts/blob/main/train_network.py
- 5090 training reports: https://github.com/bmaltais/kohya_ss/issues/3332 ;
  https://github.com/bmaltais/kohya_ss/issues/3296 ; https://bestgpuforai.com/articles/best-gpu-for-kohya-ss/

Orchestration and agents:
- Claude Code workflows: https://code.claude.com/docs/en/workflows
- Skill authoring: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices
- Claude vision: https://platform.claude.com/docs/en/build-with-claude/vision ; pricing https://claude.com/pricing
- ComfyUI server: https://github.com/comfyanonymous/ComfyUI/blob/master/server.py ;
  https://github.com/comfyanonymous/ComfyUI/blob/v0.46.0/server.py ;
  https://github.com/comfyanonymous/ComfyUI/blob/master/execution.py
- Comfy Cloud jobs: https://docs.comfy.org/api-reference/cloud/job/get-history-for-specific-prompt
- comfy-mcp: https://github.com/Comfy-Org/comfy-mcp ; https://docs.comfy.org/agent-tools/mcp ;
  https://docs.comfy.org/agent-tools/local ; https://comfyui-wiki.com/en/news/2026-08-11-comfy-mcp-local-server
- Other MCP servers: https://github.com/joenorton/comfyui-mcp-server ; https://github.com/IO-AtelierTech/comfyui-mcp ;
  https://github.com/lalanikarim/comfy-mcp-server
- ComfyUI-Copilot: https://github.com/AIDC-AI/ComfyUI-Copilot ; https://arxiv.org/abs/2506.05010
- ComfyGPT: https://arxiv.org/abs/2503.17671 ; https://comfygpt.github.io
- ComfyBench: https://arxiv.org/abs/2409.01392 (HTML v3 read)
- ComfyMind: https://arxiv.org/abs/2505.17908
- ComfyUI-R1: https://arxiv.org/abs/2506.09790 ; https://aclanthology.org/2026.findings-acl.146.pdf
- Knowledge-Centric Agents for Workflow Generation in ComfyUI: https://arxiv.org/abs/2607.15845

Compute and prices:
- Vast docs: https://docs.vast.ai/guides/instances/storage ; https://docs.vast.ai/documentation/instances/pricing ;
  https://docs.vast.ai/guides/serverless/pricing ; https://docs.vast.ai/guides/serverless/comfy-ui
- 5090 price trackers: https://www.aiminingco.com/provider/vast/rtx-5090 ;
  https://www.thundercompute.com/blog/nvidia-rtx-5090-pricing ; https://aliteq.com/rtx-5090-price ;
  https://gpus.io/en/gpus/rtx5090
- Seedream pricing: https://ai.byteplus.com/ark/region:ap-southeast-1/docs/model-pricing ;
  https://www.byteplus.com/en/product/modelark/pricing
- SDXL on a 5090: https://gigagpu.com/sdxl-on-rtx-5090-benchmark/ ;
  https://www.databasemart.com/blog/stable-diffusion-benchmark-in-comfyui-on-rtx5090
- Qwen-Image 2.1 on a 5090: https://ai-muninn.com/en/blog/qwen-image-21-same-face-8-outfits-rtx-5090
