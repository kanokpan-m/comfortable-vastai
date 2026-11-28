# 09 Verify: ComfyUI core, node packs and the Comfortable catalogue (checked 2026-11-26)

Research and reading only. Nothing was installed, trained or rented. Every verdict gives a file and line or a URL.
"[inference]" marks my own reading of code or design consequences that no source states.

## 0. Method and versions read

- ComfyUI moved: the GitHub API answers `comfyanonymous/ComfyUI` with a 301 to **`Comfy-Org/ComfyUI`** (default branch
  `master`, GPL-3.0). Read: **master at `4a4b340`** (2026-11-26 06:48 UTC), tags **v0.46.0** (`a277b5b`, 2026-11-18)
  and **v0.46.3** (`cab5f4e`, 2026-11-24); v0.46.1 (2026-11-19) and v0.46.2 (2026-11-20) also exist. The patch tags sit
  on a release branch: master is 55 commits ahead of and 26 behind v0.46.3, and master's `comfyui_version.py` still
  says 0.46.0.
- Files were fetched from `https://raw.githubusercontent.com/Comfy-Org/ComfyUI/<ref>/<path>` and diffed. Every file
  cited below has the same content and line numbers in master, v0.46.3 and v0.46.0, except `server.py` (master adds
  only a `/user.css` route; every cited line is identical) and `comfy_extras/nodes_textgen.py` (master adds token
  streaming; v0.46.x lines are given separately).
- To date features, older tags were sampled (tag commit dates from `git fetch` of the tag): v0.18.0 (2026-03-20),
  v0.19.0, v0.20.0 (2026-04-27), v0.21.0 (2026-05-11), v0.25.0 (2026-06-15), v0.28.0 (2026-07-15), v0.29.0
  (2026-07-28), v0.30.0 (2026-08-03), v0.33.1, v0.35.0, v0.37.0, v0.39.0, v0.40.0, v0.42.0, v0.43.0, v0.44.0
  (2026-11-03), v0.45.0.
- Node packs: their GitHub repositories (raw files, GitHub API until its anonymous limit ran out), the Comfy Registry
  API (`https://api.comfy.org/nodes/<id>` and `/versions`), and the Hugging Face and Civitai public APIs for model files.
- Catalogue: `E:\Projects\comfortable-vastai\catalog\catalog.json` (version `2026.11.08.2`, last committed in
  `cb032b1` on 2026-11-08, unmodified in the working tree; 289 packs, 41 starter workflows) and `starters.json`
  (38 recipes). Searched with a script over every pack field (id, title, summary, why, base model, files, node packs,
  links, works_with, settings) and every workflow and recipe; catalogue line numbers are where `"id": "<id>"` appears.

---

## 1. ComfyUI API: client prompt_id, jobs API, history cap

| Claim (notes 06, lines 676-687) | Verdict | Evidence |
|---|---|---|
| `POST /prompt` accepts a client-chosen `prompt_id`, canonical lowercase UUID | **Confirmed; older than stated** | `server.py:1164-1235` (master = v0.46.0 = v0.46.3): `client_prompt_id = json_data.get("prompt_id")` (1182); absent or null, the server mints a uuid4 (1183-1185); otherwise `validate_job_id` (1188); a bad id returns HTTP 400 with error type `invalid_prompt_id` (1189-1196). `comfy_execution/jobs.py:34-51`: the id must be a string and equal `str(uuid.UUID(value))` (line 48), i.e. canonical lowercase hyphenated. v0.18.0 (2026-03-20) already took a client id without checking it (`server.py:924` at v0.18.0); the check exists from **v0.25.0** (2026-06-15, `server.py:947` at that tag). The notes' "since at least v0.30" is true but conservative. |
| `POST /prompt` validates and returns `node_errors` with HTTP 400 | Confirmed | `server.py:1204` validates; `1236-1238` returns `{"error", "node_errors"}` with status 400. |
| `/api/jobs` and `/api/jobs/{id}` exist | **Confirmed** | `server.py:913` `GET /api/jobs` (query: `status` = pending, in_progress, completed, failed, cancelled per `JobStatus.ALL`, `jobs.py:23-32`; `workflow_id`; `sort_by` created_at or execution_duration; `sort_order`; `limit`; `offset`; returns `jobs` and `pagination`), `1011` `GET /api/jobs/{job_id}` (404 "Job not found", 1028-1032), `1063` `POST /api/jobs/{job_id}/cancel` (no-op `{"cancelled": false}` for finished or unknown ids), `1081` `POST /api/jobs/cancel` with `{"job_ids": [...]}` (malformed ids rejected with 400 first, 1110-1125). The two GET routes exist since v0.18.0 (`server.py:756, 854` there); the cancel routes are absent in v0.25.0 and present in v0.28.0. All routes are also reachable under a second `/api` prefix (`server.py:1336-1347`). |
| History capped at `MAXIMUM_HISTORY_SIZE = 10000`, memory only | **Confirmed** | `execution.py:1332`; `1373-1374` drop the oldest entry when the dict already holds more than 10000 before inserting, so up to 10001 entries survive; history is a plain dict on `PromptQueue` (1342), lost on restart, wiped by `POST /history {"clear": true}` or per id with `{"delete": [...]}` (`server.py:1305-1316`). Same constant at v0.18.0 and every later tag sampled. |

New details that change the batch runner in 06 section 3.5:

- **No server-side duplicate check.** `POST /prompt` queues an id that is already queued or finished
  (`server.py:1182-1230` never looks at the queue or history). Idempotency is entirely the client's job, and two
  submitters can double-queue the same id.
- **`GET /api/jobs/{id}` reads history before the queue** (`jobs.py:408-420`). If an id with a failed or cancelled
  history entry is resubmitted, the endpoint keeps reporting the old entry until the rerun finishes and `task_done`
  overwrites the same key (`execution.py:1383-1388`); meanwhile `GET /api/jobs` lists the id twice (queue and history,
  `jobs.py:488-501`). So either `POST /history {"delete": [id]}` before resubmitting, or derive a fresh id per attempt,
  e.g. `uuid5(item id | graph_sha256 | params hash | attempt)` [inference from the code].
- **Five states, not three.** An error is `failed`, an interrupt is `cancelled` (`jobs.py:239-244`). The 06 state
  machine (completed / pending-running / 404) needs: failed -> new attempt id and resubmit (or give up after N),
  cancelled -> resubmit or drop.
- **A durable record exists only with `--enable-assets`** (off by default, `comfy/cli_args.py:281, 308-310`): output
  asset references then carry a `job_id` column in ComfyUI's SQLite database (`alembic_db/versions/0003_add_metadata_job_id.py`,
  2026-03-09), returned by `/api/assets` (`app/assets/api/routes.py:319-320, 352-353`). `/api/assets` has no `job_id`
  filter (it has `name_contains`), so the 06 plan (find outputs by file-name prefix after a restart) stays the
  practical recovery path.

---

## 2. Core nodes (names, files, since when)

| Node: class id -> display name | File:line (master = v0.46.3 unless noted) | In core since | What matters for the pipeline |
|---|---|---|---|
| `SAM3_Detect` -> "SAM3 Detect" | `comfy_extras/nodes_sam3.py:88-111` (schema), `113-257` (execute) | **v0.20.0** (absent in v0.19.0) | Inputs: `model` (MODEL), `image`, optional `conditioning` (from CLIPTextEncode), `bboxes`, `positive_coords` / `negative_coords` (JSON points), `threshold` 0.5, `refine_iterations` 2 (0-5), `individual_masks` false. Outputs: `masks`, `bboxes` (x, y, width, height, score). Same file: `SAM3_VideoTrack`, `SAM3_TrackPreview`, `SAM3_TrackToMask`. |
| How the SAM 3 model is loaded | `comfy/model_detection.py:1224-1230` (recognises SAM3 / SAM3.1 by `detector.*` keys), `1413-1415` (no prefix); `comfy/supported_models.py:2586-2634` (`SAM3` with `text_encoder_key_prefix` for its own text tower and `clip_target` = SAM3 CLIP; `SAM31` subclass) | | One file gives both MODEL and CLIP through the ordinary **Load Checkpoint** (`CheckpointLoaderSimple`). Official template `utility_image_segment_sam3`: CheckpointLoaderSimple(`sam3.1_multiplex_fp16.safetensors`) -> CLIPTextEncode -> SAM3_Detect. File in `models/checkpoints`: Comfy-Org/sam3.1 `checkpoints/sam3.1_multiplex_fp16.safetensors`, 1,745,546,848 bytes, sha256 `9ba99c92...`, SAM License (updated 2025-11-19). The docs tutorial gives the same file and folder. |
| SAM 3 text prompts and **counts** | `comfy/text_encoders/sam3_clip.py:30-44` (prompt parser); `nodes_sam3.py:19-39`, `223` | | The prompt text is split on commas into categories, each with an optional `:N` maximum (`gem:6, hair ornament:8`). **Without `:N` a category keeps at most one detection** (`max_det` defaults to 1 at `sam3_clip.py:43` and `nodes_sam3.py:30, 38`; `argsort(...)[:max_det]` at line 223). Parentheses are stripped, so a concept cannot contain a comma. The threshold applies to the sigmoid score. A count check ("how many X pins") must write `x hair ornament:10`, or it can never see more than one. |
| SAM 3 input size | `nodes_sam3.py:118` | | Every image is resized to 1008x1008 with crop disabled, so non-square frames are squashed; a 30-50 px ornament in a 1216-px-tall render becomes about 25-41 px. Crop the head or piece region first for small ornaments [inference]. |
| `TextGenerateV2` -> "Generate Text" | `comfy_extras/nodes_textgen.py:47-140` (master), `6-100` (v0.46.0 and v0.46.3) | **v0.44.0** (2026-11-03; absent in v0.43.0). The older `TextGenerate` is now "Generate Text (DEPRECATED)" (`nodes_textgen.py:143-159` master) | Inputs: `clip`, `prompt`, `images` (image1-image50), `videos`, `audios`, `max_length` 512, `sampling_mode` on/off (temperature 0.7, top_k 64, top_p 0.95, min_p 0.05, repetition_penalty 1.05, presence_penalty 0, seed), `thinking`, `use_default_template`, `mtp`, `system_prompt`. Outputs `generated_text`, `thinking`. |
| Qwen3-VL text encoder for it | `comfy/sd.py:1775-1782` (TEModel QWEN3VL_4B/8B/32B/2B), `1851-1852` (detected from DeepStack keys; width 2560 = 4B), `2095-2140` (model-specific branches, then the generic Qwen3-VL encoder and tokenizer); `comfy/text_encoders/qwen3vl.py:134` (`generate`) | 4B detection present since at least v0.29.0 | Loaded with **Load CLIP** (`CLIPLoader`). The official template `llm_qwen3vl_text_gen` and the catalogue starter both load `qwen3vl_4b_fp8_scaled.safetensors` with type `ideogram4` (a valid option, `nodes.py:1021`); for the 4B file that type falls through to the generic Qwen3-VL path (the Ideogram branch at `sd.py:2096` is 8B only). The catalogue's copy (Comfy-Org/Krea-2) has the same sha256 (`54bd5144...`) as the template's (Comfy-Org/Qwen3-VL). |
| `LoraLoaderModelOnly` -> **"Load LoRA"** | `nodes.py:761-774`; mapping `2145`; display `2157` | old | Display names changed: "Load LoRA" is now the model-only loader and `LoraLoader` is "Load LoRA (Model and CLIP)" (`nodes.py:2156`). API graphs use class ids, so nothing breaks; worth knowing when reading the UI. |
| `DifferentialDiffusion` -> "Differential Diffusion" | `comfy_extras/nodes_differential_diffusion.py:9-61` | old | Inputs `model`, optional `strength` 1.0 (0-1); category "experimental". It replaces the sampler's denoise-mask function: at each step a pixel changes only while its mask value is at least the step's normalised timestep (39-61), so a soft mask becomes per-pixel strength. The mask must reach the sampler as the latent's noise mask (SetLatentNoiseMask, InpaintModelConditioning) [inference from the code]. |
| Hook nodes | `comfy_extras/nodes_hooks.py` | 2024-12-02 (Comfy blog) | `CreateHookLora` "Create Hook LoRA" (289-336: lora_name, strength_model, strength_clip, prev_hooks); **`CreateHookLoraModelOnly` "Create Hook LoRA (MO)"** (338-359; the one for the trainer's UNet-only LoRAs); `SetClipHooks` "Set CLIP Hooks" (228-258: apply_to_conds, schedule_clip, hooks); `PairConditioningSetProperties` "Cond Pair Set Props" (18-49: strength, set_cond_area default or mask bounds, optional mask, hooks, timesteps); `PairConditioningSetPropertiesAndCombine` "Cond Pair Set Props Combine" (51-84); `PairConditioningSetDefaultCombine` "Cond Pair Set Default Combine" (173-200); keyframe nodes `SetHookKeyframes`, `CreateHookKeyframe`, `CreateHookKeyframesInterpolated`, `CreateHookKeyframesFromFloats` (446-600); `CombineHooks2/4/8` (624-700). All marked EXPERIMENTAL. Blog: each keyframe recalculates weights ("hiccups"), scheduled CLIP is slower; every conditioning needs a mask or a default. |
| `ImageCompositeMasked` -> "Image Composite Masked" | `comfy_extras/nodes_mask.py:80-106` | old | Inputs destination, source, x, y, resize_source, optional mask. |
| `SetUnionControlNetType` (for Xinsir Union ProMax) | `comfy_extras/nodes_controlnet.py:7-30`; types in `comfy/cldm/control_types.py` | old | openpose, depth, hed/pidi/scribble/ted, canny/lineart/anime_lineart/mlsd, normal, segment, tile, repaint. |
| Anima LLLite: `ModelPatchLoader` "Load Model Patch" + `AnimaLLLiteApply` "Apply Anima LLLite" | see section 3.6 | **v0.29.0** | Control and inpainting for Anima in core. |

---

## 3. Node packs

### 3.1 Impact Pack (`ltdrdata/ComfyUI-Impact-Pack`, GPL-3.0)

- **Version**: `pyproject.toml:4` = **9.3.1** (branch `Main`, pushed 2026-11-26). Comfy Registry `comfyui-impact-pack`:
  9.3.1 (2026-11-23) and 9.2.0 (2026-11-21) have status **Flagged**; **9.3.0 (2026-11-21) is the newest Active
  version**; 8.32.0 (2026-11-17) before it. No 9.0.x or 9.1.x was published to the registry. The Comfortable dashboard
  installs node packs through ComfyUI's built-in Manager, which installs registry packs only
  (`dashboard/comfortable/manager.py:27, 194-196`).
- **`ControlNetApply (SEGS)`: confirmed, with a naming trap.** The display name now belongs to class
  **`ImpactControlNetApplyAdvancedSEGS`** (`__init__.py:207, 361`; `modules/impact/segs_nodes.py:1616-1646`: segs,
  control_net, strength, start_percent, end_percent, optional segs_preprocessor, control_image, vae). The older class
  `ImpactControlNetApplySEGS` is shown as "ControlNetApply (SEGS) - DEPRECATED" (`__init__.py:206, 360`;
  `segs_nodes.py:1582-1613`, `DEPRECATED = True`). An API template must use the Advanced class id. README:100-103: with a
  `control_image` the image is cropped per SEG and `segs_preprocessor` (Inspire Pack) is ignored, so the Inspire Pack is
  not needed when the render's line pass is the control image. `MASK to SEGS` is class `MaskToSEGS`
  (`__init__.py:189, 368`).
- **SAM 3: since V9.1, confirmed** (README:11; `is_sam3` is absent at the 9.0.2 commit `51b170a` and present at the 9.1
  commit `37edb8c`, 2026-11-19). `SAMLoader (Impact)` treats a file whose name starts with `sam3` (in `models/sams` or
  `models/checkpoints`) as SAM 3 and loads it with ComfyUI's own implementation (`modules/impact/impact_pack.py:110-131,
  162-169`; needs ComfyUI v0.21.0+, README:70, `modules/impact/core.py:777-778`).
  **Impact uses SAM 3 with box and point prompts from SEGS only** (`core.py:781-826`, `SAM3Wrapper.predict(image,
  points, plabs, bbox, ...)`): SAMDetector (combined / segmented), Simple Detector (SEGS), the detailers'
  `sam_model_opt`, and `SAM3 Video Detector (SEGS)` (README:77, 95). There is no text-prompted SAM 3 in Impact. For
  "find the cyan gem", use core `SAM3 Detect`, then Impact's `Bounding Boxes to SEGS` (`ImpactBoundingBoxesToSEGS`,
  `segs_nodes.py:827-832`, README:163) or `MASK to SEGS`. README:78: SAM 3 gives one mask per prompt without a score, so
  a SAM detector's threshold does not apply.
- Registry installs would get 9.3.0 (Active), which already includes the SAM 3 support. Whether the Manager also serves
  Flagged versions was not checked.

### 3.2 Impact Subpack (`ltdrdata/ComfyUI-Impact-Subpack`)

- 1.3.6 (`pyproject.toml:4`; registry Active 2026-11-23), **AGPL-3.0** (GitHub API), pushed 2026-11-25. Supplies
  `UltralyticsDetectorProvider`, which the catalogue's detector kits need.

### 3.3 Inpaint Crop and Stitch (`lquesada/ComfyUI-Inpaint-CropAndStitch`)

- **3.0.20** (`pyproject.toml:4`; registry `comfyui-inpaint-cropandstitch` Active 2026-10-21; repo last pushed
  2026-10-21), **GPL-3.0** (`LICENSE`, GitHub API). Class ids `InpaintCropImproved` ("✂️ Inpaint Crop") and
  `InpaintStitchImproved` ("✂️ Inpaint Stitch") (`__init__.py:7-13`). README:15, 23: the stitch leaves unmasked pixels
  untouched, not even VAE round-tripped; options include `context_from_mask_extend_factor`, `output_resize_to_target_size`
  with a target width and height, `mask_blend_pixels`, `preresize` (README:44-52). The 03 note (GPL-3.0, updated
  October 2026) is confirmed.

### 3.4 LanPaint (`scraed/LanPaint`)

- **2.1.0** (`pyproject.toml:7`; registry `lanpaint` Active 2026-08-12; repo last pushed 2026-09-28), **GPL-3.0**
  (`pyproject.toml:13`, GitHub API). README:54: v2.1.0 speeds it up with a new schedule. README:166 lists SDXL, Anima,
  Qwen Image 2.1 / Edit, Z-Image, Krea2, Wan 2.2 and more; dedicated Anima (README:102) and SDXL (README:153) examples.
  README:177: weaker on distilled models. Class ids `LanPaint_KSampler`, `LanPaint_KSamplerAdvanced`,
  `LanPaint_SamplerCustom`, `LanPaint_SamplerCustomAdvanced`, `LanPaint_MaskBlend` and others
  (`src/LanPaint/nodes.py:1404-1435`). The 04 note's version and date (2.1.0, 2026-08-12, from comfy.org's listing)
  are now confirmed on GitHub and the registry.

### 3.5 FreeFuse, ComfyUI branch (`yaoliliu/FreeFuse`)

- Branches: `master`, `dev`, **`comfyui`**, and a copilot branch. The ComfyUI nodes live on `comfyui`; README:18-22
  installs with `git clone --branch comfyui`. Version **1.3.2** (`pyproject.toml:4`; registry `freefuse` Active
  2026-11-06, so the Manager route works), **Apache-2.0** (`LICENSE`, GitHub API), repo pushed 2026-11-06.
- **SDXL workflow: confirmed.** `workflows/sdxl_freefuse_complete.json` and `workflows/sdxl_freefuse_with_editor.json`.
  The complete graph: CheckpointLoaderSimple (`sd_xl_base_1.0.safetensors`), two `FreeFuseLoRALoader` (each a LoRA and an
  adapter name, e.g. `harry_potter_xl` / `harry`), `FreeFuseConceptMap`, `FreeFuseTokenPositions`,
  `FreeFusePhase1Sampler`, `FreeFuseMaskPreview`, `FreeFuseMaskApplicator`, KSampler. `tests/test_sdxl_e2e.py` exists.
  README:95 (similarity temperature auto = 300 for SDXL), README:117 (SDXL uses KSampler CFG directly, 7.0).
- Other workflows on the branch: Flux, Flux.2 klein 4B / 9B, Z-Image (also GGUF and ControlNet), Krea2, MOSS Image,
  Anima, MiniMax H3. CHANGELOG: MOSS (experimental) in 1.1.0, Anima Base v1.0 in 1.2.0, MiniMax H3 in 1.3.0, a
  token-masking fix covering SDXL in 1.3.2.
- The examples use photographic SDXL LoRAs (README:46-60). Nothing shows it on Illustrious anime character LoRAs
  [untested].

### 3.6 Anima LLLite control and inpainting in core

- **Confirmed, in core since v0.29.0** (2026-07-28; absent in v0.28.0). `ModelPatchLoader` ("Load Model Patch", files
  in `models/model_patches`) recognises an Anima LLLite file by `lllite_conditioning1.conv1.weight`
  (`comfy_extras/nodes_model_patch.py:247-275`, check at 263-264). `AnimaLLLiteApply` ("Apply Anima LLLite",
  `nodes_model_patch.py:406-447`, mappings 1132 and 1142): model, model_patch, image, strength, start_percent,
  end_percent, optional mask.
- Inpainting: a patch whose conditioning input has four channels takes image + mask (`comfy/ldm/anima/lllite.py:216-235`);
  metadata `lllite.inpaint_masked_input` blanks the masked pixels (151, 232-233); without a mask input the node passes
  an all-zero mask (`nodes_model_patch.py:425-428`). Only named-key v2 checkpoints load (`lllite.py:133-135`); images only
  (T = 1, line 207).
- Files: Comfy-Org/Anima-LLLite (repackaged from `kohya-ss/Anima-LLLite`, CircleStone non-commercial licence, updated
  2026-10-28): `anima-lllite-any-test-like-v2` 16,403,008 bytes; `anima-lllite-depth-1` 7.9 MB; `anima-lllite-lineart-1`
  7.8 MB; `pose-1`; `scribble-1`; `inpainting-v1` / `-v2` 65.8 MB. Official templates: any control, **depth control**
  (`image_anima_lllite_depth_control_to_image`, uses `depth-1` with Depth Anything 3), inpainting.

---

## 4. The Comfortable catalogue: what the pipeline already has

`catalog.json` line numbers; "starters" = `starters.json` recipe line.

| Pipeline component | In catalogue? | Catalogue id(s) | What is there / what is missing |
|---|---|---|---|
| Amanatsu v1.1 (use checkpoint) | **Missing** | none (0 hits for "amanatsu") | Civitai model 1325426 "Amanatsu (Illustrious)", version **1496755 "V1.1"** (2025-03-12), `amanatsuV1_1.safetensors`, about 6.46 GB, SHA256 `0842C2A1D8B8982D042169A8646FE675C4BE7FF3374D5B32C775BEDA71DED935`. A **v2** (version 2288934, 2025-10-29) and an Anima Amanatsu (model 2770902, 2026-07-11) also exist. |
| WAI-Illustrious v17 | **Present** | `wai-illustrious` (4693) | `checkpoints/WAI-Nsfw-Illustrious-17.safetensors`, 6,938,040,682 bytes, Civitai version 2883731 = "v17.0" (2026-04-23), still the newest version on Civitai today. Used by starters `illustrious-hentai` (24056), `illustrious-pose` (24093), `illustrious-artist-styles` (24121; starters 742). Its settings note recommends "R-ESRGAN 4x+ Anime6B" for hires. |
| Illustrious-XL v0.1 (training base) | **Missing** | none | Hugging Face `OnomaAIResearch/Illustrious-xl-early-release-v0`, `Illustrious-XL-v0.1.safetensors` (also a `-GUIDED` file), not gated, licence tag `fair-ai-public-license-1.0-sd`. The trainer accepts any file in `models/checkpoints` (`dashboard/comfortable/trainer.py:256-260`), so a plain checkpoint pack is enough. |
| NoobAI line-art-anime and depth ControlNets | **Present** | `noob-controlnets` (15091) | Eugeoter depth, canny and lineart_anime, fp16, about 2.5 GB each. No SDXL line-art or depth starter. |
| Xinsir Union ProMax | **Present** | `controlnet-union-sdxl` (15017) | `xinsir_controlnet_union_sdxl_promax.safetensors`, 2.51 GB; steer with core `SetUnionControlNetType`. |
| NoobAI inpainting ControlNet | **Present** | `noob-inpaint` (15277) | `NoobAI_Inpainting_ControlNet.safetensors`, 5.0 GB (Wenaka/NoobAI_XL_Inpainting_ControlNet_Full). No SDXL inpaint starter. |
| Anima base v1.0 | **Present** | `anima-base` (15339), requires `anima-core` (5767) and `anima-turbo-official` (15308) | `anima-base-v1.0.safetensors` 4.18 GB; Qwen3 0.6B encoder and Qwen-Image VAE; official turbo LoRA v0.2. Starter `anima-t2i`. |
| Anima LLLite control | **Present** | `anima-lllite-control` (15663) | `anima-lllite-any-test-like-v2.safetensors` (16.4 MB). Starter `anima-lineart` (23617; starters 470; official template `image_anima_lllite_any_control_to_image`, Canny from the input picture). **Missing**: the dedicated `anima-lllite-depth-1` / `lineart-1` patches and the official depth template. |
| Anima LLLite inpainting | **Present** | `anima-lllite-inpaint` (15608) | `anima-lllite-inpainting-v2.safetensors` (65.8 MB). Starter `anima-inpaint` (23580; starters 451; Painter mask). |
| Impact Pack and Subpack | **Partly** (only as node packs of two kits) | `face-detailer-kit` (14848), `nsfw-detailer-kit` (14932); starters `illustrious-hentai` (24056), `illustrious-artist-styles` (24121) | Both kits list `comfyui-impact-pack` and `comfyui-impact-subpack`. `face-detailer-kit` holds face_yolov8m, hand_yolov8s, person_yolov8m-seg and **SAM 1** ViT-B (`sams/sam_vit_b_01ec64.pth`). The starters use FaceDetailer + UltralyticsDetectorProvider. No SEGS ControlNet, MASK-to-SEGS or per-piece detailer starter. |
| Inpaint Crop and Stitch | **Missing** | none (0 hits for cropandstitch, InpaintCrop, lquesada) | Registry `comfyui-inpaint-cropandstitch` 3.0.20, GPL-3.0. |
| LanPaint | **Missing** | none | Registry `lanpaint` 2.1.0, GPL-3.0. |
| SAM 3 weights | **Missing** | none (0 hits for sam3) | Comfy-Org/sam3.1 `checkpoints/sam3.1_multiplex_fp16.safetensors`, 1.75 GB, SAM License; goes in `models/checkpoints` (core and Impact both read it there). |
| BiRefNet | **Present** | `birefnet` (15767) | `background_removal/birefnet.safetensors`, 444 MB (Comfy-Org/BiRefNet), core nodes `LoadBackgroundRemovalModel` / `RemoveBackground`; starter `remove-background` (24183; starters 536). |
| NSFW detectors | **Present** | `nsfw-detailer-kit` (14932) | Ultralytics `segm/ntd11_anime_nsfw_segm_v5-variant1.pt`, `segm/Anzhc Breasts Seg v1 1024m.pt`, `segm/nsfw-anime-medium-x1280.pt`, `bbox/female-breast-v4.7.pt`; Impact + Subpack. **Body parts only: no garment detector.** |
| 2x-AnimeSharpV4 | **Present** | `upscale-anime` (14754) | `upscale_models/2x-AnimeSharpV4_RCAN.safetensors`, 31 MB. |
| Real-ESRGAN anime | **Missing** | none (only named inside `wai-illustrious` settings) | `RealESRGAN_x4plus_anime_6B.pth`, 17.9 MB, from the `xinntao/Real-ESRGAN` release v0.2.2.4, BSD-3-Clause; loads with core `UpscaleModelLoader`. |
| SeedVR2 | **Present** | `seedvr2-image` (14531), `seedvr2-video` (14593) | 7B int8 (image) and 3B int8 (video) + EMA VAE on core nodes; starters `seedvr2-image` (23952; starters 295), `seedvr2-video` (23986; starters 309). |
| Qwen-Image 2.1 edit | **Present** | `qwen21-edit-turbo` (720) + `qwen21-core` (390); `qwen21-controlnet` (15186) | Turbo int8 "edit + generate" (up to 10 references); core = Qwen3-VL 8B int8, Qwen3.5 9B prompt enhancer, 2.1 VAE; Fun ControlNet Union (pose, depth, canny, inpaint). Starter `qwen21-edit` (23336; starters 193). Only the Turbo model is catalogued. |
| Qwen-Image-Edit 2511 | **Present** | `qwen-edit-2511` (16069) + `qwen25vl-core` (16020); `qwen-edit-2511-angles` (16143) | int8 model + Lightning 4-step LoRA; Qwen2.5-VL 7B encoder; fal's Multiple Angles LoRA. Starter `character-angles` (23409; starters 508). |
| FreeFuse | **Missing** | none | Registry `freefuse` 1.3.2, Apache-2.0. |
| IP-Adapter Plus | **Present** | `ipadapter-sdxl` (15225) | `ip-adapter-plus_sdxl_vit-h` + CLIP-ViT-H-14; node pack `comfyui_ipadapter_plus` (registry latest 2.0.0, dated 2024-06-05). |
| Qwen3-VL 4B prompt-from-image starter | **Present** | workflow `prompt-from-image` (24219; starters 550), pack `krea2-core` (341) | `qwen3vl_4b_fp8_scaled.safetensors` 5.24 GB. `catalog/workflows/prompt-from-image.api.json`: CLIPLoader (type `ideogram4`) -> `TextGenerateV2` with `images.image1`; needs ComfyUI v0.44.0 or later. |
| SDXL training-related entries | **None** | none (no training base, no tagger or captioner model, no training workflow) | Training lives outside the catalogue: `trainer.py:256-260` takes any `models/checkpoints/<file>`; `kohya.py:45-60` builds the `sdxl_train_network.py` command; `lib/kohya-setup.sh:10, 15` clones sd-scripts branch **`sd3`** by default, whose head is 2026-06-12 (PR #2377) while `main` is 2026-11-23 (PR #2511) [GitHub API]. This matches the existing report (`reports/Automatic character LoRA pipeline.md:493`). |

Also in the catalogue and useful here (not asked): `noob-openpose` (15054), `sdpose` (14342), `depth-anything-3`
(15150), `noobai-vpred` (5149), starter `illustrious-pose` (24093).

**What to add for the pipeline** (one pack each unless noted): Amanatsu v1.1 (checkpoint); Illustrious-XL v0.1
(checkpoint, marked as a training base); SAM 3.1 weights (tool, `models/checkpoints`); Real-ESRGAN anime 6B (upscaler);
node packs Inpaint Crop and Stitch, LanPaint and FreeFuse (registry ids above; a pack can carry `node_packs` with no
files, as the detector kits do); optionally the Anima LLLite depth-1 and lineart-1 patches and the official Anima depth
template. Templates W1 to W3 do not exist as starters yet: there is no SDXL ControlNet (line art or depth) starter, no
SDXL inpaint starter and no per-piece SEGS detailer starter [inference from the workflow list].

---

## 5. Corrections and additions to the earlier notes

1. `03_stylisation.md:289` lists Inpaint Crop and Stitch among catalogue items **[local]**: **wrong**; it is in neither
   `catalog.json` nor `starters.json`. It installs from the registry (`comfyui-inpaint-cropandstitch`).
2. `03_stylisation.md:418` and the report's W1 ("Impact Pack detailer with `ControlNetApply (SEGS)`"): right node, but
   in API format use class **`ImpactControlNetApplyAdvancedSEGS`**; `ImpactControlNetApplySEGS` is the deprecated one.
3. `05_qa_eval.md:147, 171` (cross-check counts with SAM 3) and `02_concept_separation.md:539` (SAM 3 box): core
   `SAM3 Detect` returns **at most one instance per text concept** unless the prompt says `concept:N`. Every count or
   placement check must set N above the expected count, and comma-separate concepts.
4. `05_qa_eval.md:318-319`, `02_concept_separation.md:560, 663` ("Impact Pack carries SAM3 since V9.1"): **confirmed**,
   but Impact's SAM 3 is box and point prompted only; text prompts need core `SAM3 Detect` (then `Bounding Boxes to SEGS`).
5. `03_stylisation.md:330` ("`anima-lllite-any-test-like-v2` patch (20 MB)"): it is 16,403,008 bytes (16.4 MB).
6. `06_review_orchestration.md:678-681` ("since at least ComfyUI v0.30"): client ids since v0.18.0 or earlier, the
   canonical-UUID check since v0.25.0. Add handling for `failed` and `cancelled`, and use a fresh id per attempt (section 1).
7. `06_review_orchestration.md:685` (cap 10000, memory only): confirmed; at most 10001 entries; `--enable-assets` adds a
   restart-proof `job_id` on output assets, not filterable by job.
8. `04_render_stage.md:612` ("the user's catalog has Impact Pack NSFW body-part detectors"): confirmed
   (`nsfw-detailer-kit`), but they detect body parts only. "No garment detections" needs another detector, e.g. SAM 3
   text concepts such as `shirt:4, skirt:2` or a tagger [inference].
9. `05_qa_eval.md:122` (TextGenerateV2 with `qwen3vl_4b_fp8_scaled`): confirmed; the node needs ComfyUI v0.44.0+.
10. `05_qa_eval.md:313-316` (SAM3 Detect inputs and defaults): confirmed, plus: the model is loaded with Load Checkpoint
    from `models/checkpoints`, and frames are squashed to 1008x1008.

---

## 6. Not verified, and open questions

- Whether ComfyUI's built-in Manager installs a registry version marked **Flagged** (Impact 9.3.1, 9.2.0). 9.3.0 is
  Active and already has SAM 3, so this does not block the pipeline.
- FreeFuse with Illustrious or NoobAI anime character LoRAs: no example or test found; its SDXL examples are photographic.
- LanPaint 2.1.0 (August 2026) and Inpaint Crop and Stitch 3.0.20 (October 2026) on ComfyUI 0.46.x: not run. The
  registry lists no `supported_comfyui_version` for either.
- SAM 3 accuracy on anime accessories: still no benchmark (already open in 05). The `:N` limit and the 1008x1008 squash
  should be part of that calibration.
- Amanatsu: the plan names v1.1, but a v2 (2025-10-29) exists. Which to use was not tested here.
- Licences of Amanatsu and the catalogue's detector models were not checked (the licence task covers them).
- Not opened: Comfy Cloud's `/api/jobs` documentation (06 cites it); the GitHub anonymous API limit ran out near the end,
  after the facts above were collected (later checks used raw files, the registry, Hugging Face and Civitai).

---

## 7. Sources

ComfyUI (Comfy-Org/ComfyUI; refs master `4a4b340`, `v0.46.0`, `v0.46.3`, older tags as listed in section 0):
- https://github.com/Comfy-Org/ComfyUI (repo, licence; API redirect from comfyanonymous/ComfyUI)
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/server.py (and `/v0.46.0/`, `/v0.46.3/`, `/v0.18.0/`,
  `/v0.25.0/`, `/v0.28.0/`, `/v0.30.0/`, `/v0.40.0/`, `/v0.45.0/` copies)
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/comfy_execution/jobs.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/execution.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/nodes.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/comfy_extras/nodes_sam3.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/comfy/text_encoders/sam3_clip.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/comfy/supported_models.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/comfy/model_detection.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/comfy_extras/nodes_textgen.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/comfy/sd.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/comfy/text_encoders/qwen3vl.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/comfy_extras/nodes_differential_diffusion.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/comfy_extras/nodes_hooks.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/comfy_extras/nodes_mask.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/comfy_extras/nodes_controlnet.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/comfy/cldm/control_types.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/comfy_extras/nodes_model_patch.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/comfy/ldm/anima/lllite.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/comfy/cli_args.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/alembic_db/versions/0003_add_metadata_job_id.py
- https://raw.githubusercontent.com/Comfy-Org/ComfyUI/master/app/assets/api/routes.py
- https://api.github.com/repos/Comfy-Org/ComfyUI/tags , /releases , /commits/v0.46.0 to v0.46.3 , /compare/v0.46.3...master
- ComfyUI docs: https://docs.comfy.org/built-in-nodes/SAM3_Detect ,
  https://docs.comfy.org/tutorials/utility/video-segment-sam3.md
- Official templates: https://raw.githubusercontent.com/Comfy-Org/workflow_templates/main/templates/index.json ,
  .../templates/utility_image_segment_sam3.json , .../templates/llm_qwen3vl_text_gen.json ,
  .../templates/image_anima_lllite_depth_control_to_image.json
- Comfy blog (hooks, 6 Dec 2024): https://blog.comfy.org/p/masking-and-scheduling-lora-and-model-weights

Node packs:
- Impact Pack: https://github.com/ltdrdata/ComfyUI-Impact-Pack (README.md, pyproject.toml, __init__.py,
  modules/impact/impact_pack.py, modules/impact/segs_nodes.py, modules/impact/core.py on `Main`; commits 51b170a, 37edb8c);
  https://api.github.com/repos/ltdrdata/ComfyUI-Impact-Pack/commits?path=pyproject.toml ;
  https://api.comfy.org/nodes/comfyui-impact-pack/versions
- Impact Subpack: https://github.com/ltdrdata/ComfyUI-Impact-Subpack ; https://api.comfy.org/nodes/comfyui-impact-subpack
- Inpaint Crop and Stitch: https://github.com/lquesada/ComfyUI-Inpaint-CropAndStitch (README.md, pyproject.toml, LICENSE,
  __init__.py); https://api.comfy.org/nodes/comfyui-inpaint-cropandstitch
- LanPaint: https://github.com/scraed/LanPaint (README.md, pyproject.toml, src/LanPaint/nodes.py);
  https://api.comfy.org/nodes/lanpaint
- FreeFuse: https://github.com/yaoliliu/FreeFuse/tree/comfyui (README.md, CHANGELOG.md, pyproject.toml, LICENSE,
  workflows/sdxl_freefuse_complete.json); https://api.github.com/repos/yaoliliu/FreeFuse/branches ;
  https://api.comfy.org/nodes/freefuse
- IP-Adapter Plus registry: https://api.comfy.org/nodes/comfyui_ipadapter_plus

Models:
- SAM 3.1 for ComfyUI: https://huggingface.co/Comfy-Org/sam3.1 (API listing with sha256; LICENSE)
- Anima LLLite: https://huggingface.co/Comfy-Org/Anima-LLLite (README, file listing); https://huggingface.co/circlestone-labs/Anima
- Qwen3-VL 4B: https://huggingface.co/Comfy-Org/Qwen3-VL , https://huggingface.co/Comfy-Org/Krea-2 (sha256 compared)
- Illustrious-XL v0.1: https://huggingface.co/OnomaAIResearch/Illustrious-xl-early-release-v0
- Amanatsu: https://civitai.com/api/v1/models?query=amanatsu , https://civitai.com/api/v1/model-versions/1496755
- WAI-Illustrious: https://civitai.com/api/v1/models/827184 , https://civitai.com/api/v1/model-versions/2883731
- Real-ESRGAN anime 6B: https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth ;
  https://raw.githubusercontent.com/xinntao/Real-ESRGAN/master/LICENSE
- sd-scripts branches: https://api.github.com/repos/kohya-ss/sd-scripts/commits/sd3 , .../commits/main

Local (read 2026-11-26):
- `E:\Projects\comfortable-vastai\catalog\catalog.json`, `starters.json`, `README.md`,
  `workflows\prompt-from-image.api.json`, `anima-lineart.api.json`, `anima-inpaint.api.json`,
  `illustrious-hentai.api.json`, `remove-background.api.json`
- `E:\Projects\comfortable-vastai\dashboard\comfortable\kohya.py`, `trainer.py`, `manager.py`; `lib\kohya-setup.sh`
- `E:\Projects\comfortable-vastai\reports\Automatic character LoRA pipeline.md` (lines 323-344, 401, 493)
- Notes 00-07 in this folder (claims checked as cited in section 5)
