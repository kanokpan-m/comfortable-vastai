# 18 Amanatsu (Illustrious): the file the user runs, its lineage, prediction type, licence and the best training base

Written 2026-11-26 (second pass; it replaces the first version of this file) for the "Automatic character LoRA
pipeline" research. Questions: which Amanatsu file the user runs (they call it "ananmatsu SDXL V2"); Amanatsu V1.1's
base, lineage, prediction type, resolution, settings and licence; what the author's real v2 is and what switching to it
changes; which training base gives LoRAs that work best on the checkpoint actually used.

Labels, as the cosketch docs use them: **measured** (read from a primary record: a hash, an API field, file metadata,
a timed run), **observed** (seen on a page, in a comment, in files or pictures), **decided** (a choice recorded by the
user's project or by the model's author), **inferred** (my reasoning from the cited facts, not tested). Source kinds in
brackets: [official] the model author's (Ikena's) or OnomaAI's own text; [community] other people's comments and blogs;
[local] files on this PC.

Method and limits. Civitai's public API answers where its pages give 403 (`/api/v1/models/<id>`,
`/api/v1/model-versions/<id>`, `/api/v1/model-versions/by-hash/<sha256>`, `/api/v1/models?username=Ikena`).
CivArchive pages were read raw, from the page data embedded in each page (`__NEXT_DATA__`), so comment quotes below are
verbatim. Hugging Face's API gave the user's repo and the Illustrious cards. Local reads: cosketch's docs and code, the
user's saved workflows, and the Comfortable folder on this PC (LoRA file headers, PNG metadata, comparison sheets). No
weights were downloaded (two header-only requests to Civitai's download endpoint, no body), nothing was generated or
trained, and no instance or server was touched.

**What changed from the first version of this file** (it said "no `amanatsuV2` file appears anywhere local" and "no
local LoRA was ever trained for or scored on Amanatsu"; both are wrong):
- The author's real v2 **was** run: four Yue LoRAs were trained on it on 22-23 Nov 2026 and 200+ test pictures were
  drawn with it; the hashes in the LoRA files match Civitai's v2 exactly (section 1.2).
- The author himself answered that Hassaku V2 and V2.1, V1.1's base, contain Illustrious v0.1 and no Illustrious 1.0
  (section 2.2): no longer only an inference.
- V1.1 is built on Hassaku 2.1 before its fix; 2.1 had a "too high style merge" with scheduler problems (section 4.2).
- v2's base is the further-trained Hassaku v3 line by the author's own comments, and the author says v3.2 is not v-pred
  (sections 3, 6).
- Smaller fixes: Civitai's per-image fee shows only in the by-hash record; Amanatsu (Anima) has a bf16 primary file
  besides the int8 one.

---

## 0. The answer in one screen

1. **Two Amanatsu files are in use, and the hashes say which is which.**
   - **The cosketch canvas runs V1.1.** The user's Hugging Face repo `Unzanezx/ananmatsu_v2` holds
     `amanatsuIllustrious_v11.safetensors` (6,938,042,568 bytes, SHA256 `0842c2a1…71ded935`), which is Civitai version
     1496755 "V1.1" byte for byte **[measured]**. Every cosketch graph, test and doc and all 18 of the user's saved
     workflows in `D:\AI\Workflows` that load Amanatsu load this file **[measured: grep]**.
   - **The LoRA work of 22-23 Nov 2026 ran the author's real v2.** Four Yue LoRAs in `C:\Users\KNP\Comfortable\loras`
     record their base as `amanatsuIllustrious_v2.safetensors` with sd-scripts' full-file SHA256 `190dec16…9a7fab80`
     and legacy hash `f67908ea`, which are Civitai's SHA256 and AutoV1 for version 2288934 "v2"; all 200 pictures of
     the style grid drawn with the first of them load the same file **[measured: LoRA and PNG metadata]**. The name has been in
     Comfortable's tests since 2026-10-17 **[observed]**.
   - So "ananmatsu SDXL V2" is the repo's name for V1.1, and the user has also been running Civitai's v2. The draft's
     "the author's real v2 was never run" (`reports\Automatic character LoRA pipeline.md:376-377`) holds for cosketch
     only. **Ask the user which one the pipeline targets, then pin it by SHA256 in every frozen template.**
2. **V1.1's lineage:** Illustrious-XL v0.1 + WAI-NSFW-illustrious v7.0 → Hassaku XL V1 (own training on 70k-440k) →
   V2 (trained only, "Base was V1") → V2.1 (Mar 2025, before its "fix") + a back-merge of Style B (Hassaku v1.3 Style B,
   which is Amanatsu v1.0 byte for byte) = **Amanatsu V1.1** **[official; hashes measured]**. Ikena on V2: trained "on
   0.1"; "no merge with Illustrious 1.0"; on V2.1: "Does this model have Illustrious XL 1.0?" "No" **[official]**. No
   NoobAI part and no v-prediction part is named anywhere in the chain **[observed]**. Ikena's "style merges" are merged
   style LoRAs **[official]**.
3. **Prediction type: epsilon for both.** V1.1: **[inferred, high confidence]** (v0.1-only ancestry, no v-pred parent,
   eps-trained LoRAs recommended on its siblings). v2: the author answers "no" to "3.2 is V-Pred?" for the line it is
   built on **[official]**, and the four LoRAs trained on v2 in eps mode give clean pictures **[measured metadata;
   observed pictures]**. A ComfyUI load log line (`model_type EPS`) would close it for free on the next instance start.
4. **Resolution and settings (V1.1):** about 1 MP SDXL buckets, 832×1216 "most recommended"; "hires or adetailer are
   recommended"; positive "masterpiece", negative "worst quality, bad quality" plus "signature"; CLIP skip left at the
   SDXL default; Euler a, CFG 6 (3-7), the author tests at 20 steps **[official]**. On the V2/V2.1 line users found
   karras, exponential and polyexponential schedulers noisy ("not fully denoised"); normal, simple, sgm_uniform and beta
   work **[community]**, so keep W1 on those until karras is tested on V1.1 **[inferred]**.
5. **Licence:** Civitai flags: credit Ikena; selling generated pictures and running it on generation services allowed;
   merges may be shared with the same permissions; selling the model not allowed **[measured: API]**. FAIPL-1.0-SD by
   inheritance from Hassaku and Illustrious v0.1 **[official text; inheritance inferred]**. Outputs are not covered, so
   stylised renders may be training data; hero LoRAs are derivatives (share openly under FAIPL, credit, never sell)
   **[inferred]**.
6. **The real v2** (version 2288934, created 2025-10-07, public 2025-10-29, bf16 label): Amanatsu's style recreated on
   the further-trained Hassaku base ("9-months training", "another set of style merges", "sensitivity to artist tags")
   **[official]**; the author on 2025-07-31: "the base of amanatsu is hassaku and i want to update it with a model that i
   consider ready", and on 2025-10-31: "i have trouble to recreate the style with the further trained model"
   **[official]**. Its look differs from V1.1 (the author ranks it further from V1.1 than his Anima version) and it
   "reacts to Lora differently" **[official; community]**.
7. **Best training base: the exact checkpoint the LoRA will be used on.** For v2 there is local evidence: on v2 with the
   same seeds, the Yue LoRA trained on v2 drew the chest knot buttons, sash and cords more fully and regularly than the
   same recipe trained on WAI v17 **[observed, 3 seed pairs, not scored]**. The author says his later models drift away from
   Illustrious and NoobAI LoRAs **[official]**. Ranking for V1.1: V1.1 itself, then Illustrious-XL v0.1 (its confirmed
   root, the portable arm), then NoobAI eps 1.1 or WAI; Illustrious v1.0, v1.1 and v2.0 are outside the lineage. For v2:
   v2 itself, then Hassaku XL v3_Base, then NoobAI eps 1.1, then v0.1 or WAI.
8. **Cheapest next step:** score the LoRAs that already exist (WAI-trained and v2-trained, same 12 pictures and recipe)
   with the pipeline's per-element checks on both Amanatsu files. That settles the base for the pilot without training
   anything.

---

## 1. Which file the user runs

### 1.1 cosketch: Amanatsu V1.1 (local and Hugging Face evidence)

| What | Where | Label |
|---|---|---|
| HF repo `Unzanezx/ananmatsu_v2`: created 2026-04-19 15:58 UTC, last change 2026-09-06; card `license: unknown`; not gated. Files: `amanatsuIllustrious_v11.safetensors` 6,938,042,568 bytes, LFS SHA256 `0842c2a1d8b8982d042169a8646fe675c4be7ff3374d5b32c775beda71ded935`, commit `ddbad4e26a` 2026-04-19 16:03; `anima_baseV10.safetensors` 4,182,218,328 bytes, SHA256 `bd43b7cf…` (2026-06-13); LoRAs `8.0-sprite pixel art style by skormino`, `IFL_v1.0_IL` (2026-09-06), `momiahair`, `momiahair pixelart ilustrius`. Five commits in all; no v2 checkpoint was ever in the repo | https://huggingface.co/api/models/Unzanezx/ananmatsu_v2?blobs=true ; https://huggingface.co/api/models/Unzanezx/ananmatsu_v2/commits/main ; `/tree/main?expand=true` | measured |
| That SHA256 is Civitai 1325426, version 1496755 "V1.1", stored as `amanatsuV1_1.safetensors` (6,775,432.195 KB = 6,938,042,568 bytes) | https://civitai.com/api/v1/model-versions/by-hash/0842c2a1d8b8982d042169a8646fe675c4be7ff3374d5b32c775beda71ded935 | measured |
| `anima_baseV10` is not Amanatsu (Anima): its SHA256 differs from both Civitai files of that model (bf16 `9D421CB2…`, int8 `FB0303FF…`); by name probably Anima base v1.0 | HF tree; https://civitai.com/api/v1/models?username=Ikena&types=Checkpoint | measured (hashes); inferred (name) |
| cosketch loads V1.1: `docs/USER.md:6-7` ("Amanatsu (Illustrious) v1.1 … their copy on Hugging Face `Unzanezx/ananmatsu_v2`"); `docs/GPU.md:53`; `docs/GENERATION.md:14` (node 4 `CheckpointLoaderSimple` "Amanatsu Illustrious"); `docs/SKETCH-LOOK.md:28,49`; `pc/README.md:566` ("which is Amanatsu (Illustrious) V1.1 by Ikena"); `pc/tools/build-workflow.mjs:59` (download URL of the HF file), `:96`, `:114`; `pc/workflows/poser-loop.api.json:28`; `pc/tools/test-ipadapter.py:61`; `tools/research/testset.py:38`; `tools/test/mock-comfy.mjs:854` | `D:\Projects\Apps\cosketch-native` | observed |
| Loaders are found by class and title, not by file name: `android/app/src/main/java/app/cosketch/gen/Graph.kt:127` (`f("CheckpointLoaderSimple", "Amanatsu")`), `pc/web/graph.js:138` | same | observed |
| `D:\AI\Workflows`: 18 files load `amanatsuIllustrious_v11.safetensors` (controlnet 8, redraw-inpaint 8, experiments 1, upscale 1); one loads `hassakuXLPony_v13BetterEyesVersion.safetensors`; none loads a v2 file | grep, 2026-11-26 | measured |
| The user's install script downloads Civitai version 1496755 and the HF copy of the same file | `D:\AI\Scripts\model-downloads\install-illustrious-and-qwen-image-edit-stack.sh:54-64` | observed |
| `docs/MODELS.md` is about cosketch's 3D layer, not checkpoints; `docs/MODEL-SPEED.md:20` names the pipeline "Amanatsu Illustrious v1.1 (SDXL), the DMD2 4-step LoRA at 0.8 …" | cosketch docs | observed |
| `E:\Projects\cosketch` (the older copy) is an empty folder | ls, 2026-11-26 | observed |

### 1.2 The LoRA work on Vast, 22-23 Nov 2026: the author's real v2

Read from the safetensors headers of the LoRA files (kohya writes `ss_sd_model_name`, the legacy model hash
`ss_sd_model_hash` and the full-file SHA256 `ss_new_sd_model_hash` of the checkpoint it trained on):

| LoRA file (`C:\Users\KNP\Comfortable\loras\`) | Base recorded | Data | Recipe | Wall time | Label |
|---|---|---|---|---|---|
| `yue_arena_of_valor_il.safetensors` (2026-11-22 11:48 UTC) | `WAI-Nsfw-Illustrious-17.safetensors`, SHA256 `f116b0c7…` | 12 pictures (10 renders, 2 official arts), buckets 832×1216 ×10, 768×704, 384×384 | `networks.lora` dim 16 / alpha 8, UNet only, AdamW 1e-4, cosine, 1000 steps × batch 2 (143 epochs), min-SNR 5, bf16, seed 42 | 1,639 s | measured |
| `yue_arena_of_valor_amanatsu2.safetensors` (2026-11-22 20:28 UTC) | `amanatsuIllustrious_v2.safetensors`, `ss_sd_model_hash f67908ea`, `ss_new_sd_model_hash 190dec1694ad327926c2d867a3fda5ecf8fbcfcd76a11d5ac2803ada9a7fab80` | the same 12 pictures and captions | the same recipe, seed 1795378211 | 1,081 s | measured |
| `yue_aov_v2_lora32.safetensors` (2026-11-23 05:57 UTC) | v2, same hashes | 379 samples per epoch: `renders` 203 ×1, `seedream` 84 ×2, `official` 2 ×4; buckets 384-1536 (1024² 214, 832×1216 67, 832×1088 50, …) | `networks.lora` dim 32 / alpha 16, AdamW 1e-4 cosine, 1600 steps × batch 4 (17 epochs), min-SNR 5, `shuffle_caption` with `keep_tokens 1`, bf16, seed 42 | 1,510 s | measured |
| `yue_aov_v2_locon.safetensors` (2026-11-23 06:38 UTC) | v2 | as above | LyCORIS LoCon dim 32 / alpha 16, conv 16 / 8 | 2,432 s | measured |
| `yue_aov_v2_lora32_te.safetensors` (2026-11-23 07:09 UTC) | v2 | as above | as lora32 plus text encoders at 2e-5 (UNet 1e-4) | 1,835 s | measured |

- Every file: `modelspec.prediction_type epsilon`, `ss_v2 False`, `ss_zero_terminal_snr False`, no noise offset,
  `ss_clip_skip None`, cached latents, gradient checkpointing, sd-scripts commit `b8d1eb0` (= tag v0.11.0 of
  2026-06-12, the frozen `sd3` head, per `01_base_models.md:378-379`) **[measured]**. GPU not recorded.
- Civitai's v2: SHA256 `190DEC1694AD327926C2D867A3FDA5ECF8FBCFCD76A11D5AC2803ADA9A7FAB80`, AutoV1 `F67908EA`
  (https://civitai.com/api/v1/model-versions/2288934). Both hashes match the LoRAs' base **[measured]**.
- Test pictures: `C:\Users\KNP\Comfortable\outputs\yue-styles-amanatsu2\` (20 styles × 10 poses = 200 PNGs,
  `settings.json`, `contact-sheet.jpg`, `old-vs-new-lora.jpg`). The PNG graph of `01-flat-color-style/01-portrait.png`:
  `CheckpointLoaderSimple amanatsuIllustrious_v2.safetensors` → `LoraLoader yue_arena_of_valor_amanatsu2` 0.85/0.85 →
  `LoraLoader illustrious_flat_color_v2` 0.8 → `KSampler` seed 1000, 25 steps, CFG 6, `euler_ancestral`, `normal`,
  denoise 1, `EmptyLatentImage` 832×1216 **[measured]**. The WAI runs (`outputs\yue-styles\`, `outputs\yue-probe\`)
  load `WAI-Nsfw-Illustrious-17.safetensors` with the same sampler settings **[measured]**.
- `E:\Database\Yue\yue_aov_v2\caption_guide.md:1`: "Caption guide (Danbooru tags for an Illustrious / Amanatsu SDXL
  LoRA)" **[observed]**.
- `E:\Projects\comfortable-vastai\tests\test_fixer.py:45,73` use `amanatsuIllustrious_v2.safetensors` as a workflow's
  checkpoint; added in commit `945d1c4` (2026-10-17) **[observed: git log -S]**; so a v2 workflow existed by mid-October
  **[inferred]**.
- File name: Civitai stores v2 as `amanatsuV2.safetensors`; `amanatsuIllustrious_v2` follows the same pattern as the
  user's `amanatsuIllustrious_v11` (stored by Civitai as `amanatsuV1_1`), so the name came from the user's download
  route, not from Civitai's current download (which now names V1.1 `amanatsuV1_1.safetensors`) **[measured: HEAD
  request; route inferred]**. Civitai's v2 download now redirects to a login (`/login?…reason=download-auth`), so
  installing v2 needs the user's Civitai token **[measured 2026-11-26]**.
- Earlier AoV character LoRAs are listed in `D:\AI\_inventory\AI_FileManifest.csv` (`AOV_YUE-000003`,
  `AOV_Keera_Occultist-000009`, `teeri_aov-000009`, `Veera_-_Arena_of_Valor-000010`, `yue_hassaku_pony-000003`, the
  `yue-08…20` series), but are no longer at `D:\AI\Models\loras\characters` **[observed]**.

### 1.3 Identity table for pinning

| File | Bytes | SHA256 | AutoV1 | Where it runs |
|---|---|---|---|---|
| Amanatsu v1.0 `amanatsuV1.safetensors` (= Hassaku v1.3 Style B) | 6,938,041,104 | `5A5B23FADDADB80AC4868BE758A6FD1B5EDB4F82C14F473C7D91BFE347B12793` | `53AB2175` | not used |
| **Amanatsu V1.1** `amanatsuV1_1` / user's `amanatsuIllustrious_v11` | 6,938,042,568 | `0842C2A1D8B8982D042169A8646FE675C4BE7FF3374D5B32C775BEDA71DED935` | `EC4531F7` | cosketch, saved workflows |
| **Amanatsu v2** `amanatsuV2` / user's `amanatsuIllustrious_v2` | 6,938,065,408 | `190DEC1694AD327926C2D867A3FDA5ECF8FBCFCD76A11D5AC2803ADA9A7FAB80` | `F67908EA` | Yue LoRA training and tests, 22-23 Nov 2026 |

Sources: https://civitai.com/api/v1/models/1325426 and the version records **[measured]**. A runner can check a LoRA's
base from its header (`ss_new_sd_model_hash`) and a checkpoint by size plus SHA256 **[inferred]**.

---

## 2. Amanatsu V1.1: base and lineage

### 2.1 The Civitai record (model 1325426, creator Ikena)

| Version (id) | Created → public | File, fp label | Author's text |
|---|---|---|---|
| v1.0 (1496424) | 2025-03-05 → 2025-03-05 | `amanatsuV1.safetensors`, fp16 | "Style B of Hassaku (Illustrious) as its own model"; "Recommended to use hires fix" |
| V1.1 (1496755) | 2025-03-05 → 2025-03-12 | `amanatsuV1_1.safetensors`, fp16 | "Update to Style B that is now amanatsu"; "A bit more stable with backgrounds", "Less blurry", "Better eyes (if they don't artifact or used with hires or adetailer)", "Slightly less artifacs (still many, hires or adetailer are recommended)", "Brighter"; "Its based on hassaku 2.1, but have back mergin with style V1. So its a bit of a combo of V1 and hassakuV2.1. The versatility of 2.1 + the style of B in one model." |
| v2 (2288934) | 2025-10-07 → 2025-10-29 (record updated 2025-10-22, file scanned 2025-10-21) | `amanatsuV2.safetensors`, bf16 | section 6 |

All three: base model "Illustrious", type "Standard", no trained words; model tags anime, base model, woman,
characters, nsfw; 30,846 downloads, 3,553 thumbs up (V1.1: 19,328 / 2,828; v2: 10,563 / 951) on 2026-11-26
**[measured: API]**. Civitai's fp label is typed by the uploader, not detected **[inferred]**. Model description:
"Amanatsu aims to be a model with a distinctive detailed anime look" **[official]**.

### 2.2 The chain, with the author's own statements

Hassaku XL (Illustrious), Civitai 140272 (https://civitai.com/api/v1/models/140272) **[official text, measured
dates and hashes]**, plus the author's replies on CivArchive's mirror pages (cited by version page and date):

- **Root: Illustrious-XL v0.1 + WAI v7.0.** Card: "Version V1 use Illustrious-XL & WAI-illustrious-SDXL with additional
  training"; the Illustrious link is Civitai 795765, which holds only v0.1 (version 889818, 2024-09-25, "built upon
  Kohaku XL-Beta - Revision 5"); the WAI link is version 1068947 = WAI-NSFW-illustrious v7.0, 2024-11-16, base
  "Illustrious", no version text. V1.0 text (2024-11-27): "The base model is Illustrious-XL, trained on a dataset
  ranging from 70k to 440k images … It was later merged with WAI-NSFW-illustrious-SDXL"; "it can be considered between
  Illustrius and NoobAI-XL in terms of its look" (a look, not a merge).
- **The author settles the Illustrious release.** Hassaku v2 page: "Did v2 is trained on ILXL 1.0 or 0.1?" — Ikena: "on
  0.1, or better say on the model i train on since V1" (2025-02-15); "correct, no merge with Illustrious 1.0"
  (2025-02-23, again 2025-02-24). Hassaku v2.1 page: "Does this model have Illustrious XL 1.0?" — Ikena: "No"
  (2025-03-04) **[official]**. Illustrious v1.0's open weights appeared on Hugging Face on 2025-02-13, v1.1 on
  2025-03-19, v2.0 on Civitai 2025-03-18 **[measured: HF API, Civitai API]**, all after or around V2's training.
- **Hassaku V2** (created 2025-02-14): "trained on its own and don't include any extra merge. Base was V1"; "build up
  from the ground up, without any other merge, like mergin with wai"; "around 60k (more recent characters) to 600k
  (total images)" **[official]**.
- **Hassaku V2.1** (created 2025-03-02, public 03-10): "Only a performance update". Its later fix explains what it
  carried: v2.1fix (2025-04-03): "Issues of this version was a to high style merge overall, resulting in unexpected
  issues with samplers and unwanted side effects. I reduced the style merge significatly and merged style A in"; v2.2:
  "a prototype to not make the same mistakes of V2.1, that resulted in sampler problems" **[official]**.
- **Amanatsu V1.1** (created 2025-03-05, three days after V2.1, a month before 2.1fix) = V2.1 + Style B back-merge
  **[official text; dates measured]**; Ikena on the v2.1 page, 2025-03-06: "Style B is now its own model here, named
  Amanatsu"; on the v2 page, 2025-02-24, asked for a V2 Style B: "For 2.1 maybe" **[official]**.
- **Style B = Amanatsu v1.0, byte for byte.** Hassaku v1.3 Style B (1240756, created 2025-01-04) has SHA256
  `5A5B23FA…12793` and 6,938,041,104 bytes, the same as Amanatsu v1.0 **[measured]**; Ikena answered "yes" when asked
  (Amanatsu V1.1 page, 2025-03-06) **[official]**. Ikena, 2025-02-27: "B have a much stronger style merge with another
  goal in mind. Its artstyle is forced for more details, but have its own flaws … Style B have a more narrow variety of
  compositions, filled with much more random wrong placed contents" **[official]**.
- **The Style line's merges.** V1.0 - Style (2024-12-03): "V1 - Style Variant got a 'soft' treatment of my hassaku
  pony V1.3 model", "a style merge, but not that much"; "noise noticeble, because of heavy merging for better
  backgrounds" **[official]**. Hassaku XL (Pony) v1.3 (Civitai 376031, a Pony Diffusion V6 continuation) was "a merge
  with normal sdxl and my training" **[official]**. Whether "treatment" means Pony or plain-SDXL weights went into the
  Style line, or only the same kind of style merge, is not stated **[open]**.
- **"Style merge" means merged style LoRAs.** Hassaku Pony v1.1: "It used a lora to force a relative stable default
  style"; v3_Base: "the style got natively trained into the model, instead of merging it into the model per loras";
  v3 WIP page, 2025-07-29: "Every training resets a model to behave like base illustrious or noob, it gets style
  stability through lora merges" **[official]**.
- **VAE:** for v1.3 (Style A/B page, 2025-01-09): "It used the normal sdxl vae" **[official]**. For the v3 line
  (2025-07-25, 2025-10-06): "i train with the fix vae", link to `madebyollin/sdxl-vae-fp16-fix`, "my model have it
  baked in" **[official]**. Which VAE is baked into V1.1 is not stated **[open]**.

```
Illustrious-XL v0.1 (2024-09)  +  WAI-NSFW-illustrious v7.0 (2024-11-16, Illustrious v0.1 era)
  └─ Hassaku XL V1.0 (2024-11-27: own training 70k-440k, then the WAI merge)
       ├─ V1.0-Style … v1.3 Style A / Style B (2025-01-04; style LoRA merges, "soft treatment" of Hassaku Pony 1.3)
       │                   Style B ═══ Amanatsu v1.0 (2025-03-05, same file)
       └─ V2 (2025-02-14, trained only, "on 0.1") → V2.1 (2025-03-02, too-high style merge)
                                                      └─ + Style B back-merge = Amanatsu V1.1 (2025-03-05)   ← cosketch
            V2.1fix (2025-04-03) → V2.2 (2025-04-23) → V3 "a merge of Illustrious-XL and V2.2", trained to mid-2025
                 → v3.1 (2025-09-28) · v3_Base (2025-10-13, unmerged) · v3.2 (2025-10-22) · v3.3 · v3.4 (2026-01-20)
                 → Amanatsu v2 (2025-10-07 / 10-29) = further-trained Hassaku + new style merges   ← Yue LoRA work
```

### 2.3 NoobAI or v-prediction parts

None named in any Amanatsu or Hassaku XL (Illustrious) version text, in the Hassaku card, or in WAI v7.0's (empty)
record **[observed]**. Community signals agree: an Amanatsu V1.1 commenter, 2025-09-23: "It's no vpred noobai model,
but it does very well!"; on Hassaku v1.3 a LoRA author compared his eps and v-pred LoRA versions and "I suggest using eps
version" (2025-01-21) **[community]**.

---

## 3. Epsilon or v-prediction

| File | Verdict | Evidence |
|---|---|---|
| V1.1 | **epsilon** [inferred, high confidence] | Ancestors all eps: Illustrious v0.1 (OnomaAI's v-param variants were announced for v1.0's successors and v3.5, `Illustrious-xl-early-release-v0` README:314-319; v1.0 card:57 "in preparation"), WAI v7, Hassaku V1-V2.1 (no parameterisation change in any text) [official]; author's sampler advice Euler a at CFG 6 (a v-pred model needs ztsnr handling and lower CFG, cf. NoobAI v-pred "Euler only … CFG 4-5", cosketch `docs/research/sources/backbones.md:85-87`) [official; observed]; "no vpred noobai model" [community]. Note: cosketch's clean pictures do not prove it, because ComfyUI switches to v-pred by itself when the file carries a `v_pred` key [inferred from ComfyUI's loader]. |
| v2 | **epsilon** [official for the line + measured training evidence] | Hassaku v3.2 page, 2025-11-03: "3.2 is V-Pred?" — Ikena: "no" [official]. The four v2 LoRAs were trained without `--v_parameterization` (`modelspec.prediction_type epsilon`, `ss_zero_terminal_snr False`) [measured]; all 200 PNGs of `outputs\yue-styles-amanatsu2\` load v2 with the v2-trained LoRA at 0.85 [measured] and no broken picture shows on `contact-sheet.jpg` [observed]; eps training on a v-pred checkpoint would have broken them [inferred]. |

Free checks, no extra download: ComfyUI logs `model_type EPS` (or `V_PREDICTION`) when it loads a checkpoint (read it
with `mcp__comfortable__instance_logs` on the next start); or read the safetensors header on the instance and look for
`v_pred` / `ztsnr` keys **[inferred from ComfyUI's loader]**. For training: no `--v_parameterization`, no
`--zero_terminal_snr`, no noise offset, and Comfortable's file-name v-pred switch (`00_local_evidence.md:102`) must
never fire on these files **[inferred; matches the four v2 LoRAs]**.

---

## 4. Native resolution and recommended settings (V1.1)

### 4.1 What the author publishes

| Setting | Value | Source | Label |
|---|---|---|---|
| Resolution | 1024², 1152×896, 896×1152, 1216×832, **832×1216 (most recommended)**, 1344×768, 768×1344, 1536×640, 640×1536 | Amanatsu card, https://civitai.com/api/v1/models/1325426 | official |
| Native size | about 1 MP: the v0.1 root trained at 1024 (v1.0 and later at 1536, cosketch `docs/MODEL-SPEED.md:267-268` citing arXiv 2409.19946; v1.0 card:24) | as cited | official (root); inferred (Amanatsu) |
| Hires / detailer | V1.1: "hires or adetailer are recommended"; v1.0: "Recommended to use hires fix". The showcase pictures on the version records are about 2.0-2.7 MP (V1.1: 1432×1840, 1320×1848, 1440×1728, 1488×1784 …; v2: 1432×1840, 1160×1696, 1152×2016 …) | version texts; image sizes in the version API records | official; measured (sizes); hires-fixed inferred |
| Hires recipe | Ikena: "I personaly use R-ESRGAN 4x+ Anime6B for my highress images" (Hassaku v2.1fix page, 2025-04-04); a user: Anime6B, denoise 0.35-0.45, 15-20 hires steps, ×1.5-1.95 from 832×1216 (v2.1 page, 2025-03-09) | https://civarchive.com/models/140272?modelVersionId=1617798 ; `…=1483080` | official; community |
| CLIP skip | "You can use 1 or 2, but the model is trained with clip 1 and tested with 1"; "the default clip of sdxl is 2. When i say 1, its the default that is 2" (2025-05-04, 06-17). In ComfyUI: no `CLIPSetLastLayer`; in sd-scripts: no `--clip_skip` (the four LoRAs: `ss_clip_skip None`) | https://civarchive.com/models/1325426?modelVersionId=1496755 | official; measured (LoRAs) |
| Quality tags | "masterpiece and worst quality, bad quality are the quality tags for it" (2025-05-11); "masterpiece … works weaker on models with style merges" (Hassaku v2.1 page, 2025-03-05) | same; `…/140272?modelVersionId=1483080` | official |
| Negative | "signature" when text, logos or speech bubbles appear; users add "sketch, simple background" (V1.1 page, 2025-05-13) | Amanatsu card; V1.1 page | official; community |
| Prompt rules | no Danbooru meta tags ("highres") and no franchise tags (pruned on characters); order: number of characters, character tags, the rest; tags with spaces: "Please don't use underscores, it is not trained in with underscores" (Hassaku v3.3 page, 2025-12-21) | Amanatsu and Hassaku cards; https://civarchive.com/models/140272?modelVersionId=2518501 | official |
| Sampler, CFG, steps | Hassaku card: "A CFG scale between 3 and 7 … use CFG 6 with the Euler a sampler"; Ikena: "I test and generate my images over basic EULA A with balanced 20 steps" (Hassaku v2 page, 2025-02-15); a V1.1 user recommends Euler a (2025-07-27); Illustrious v0.1 card: Euler a, 20-28 steps, CFG 5-7.5 (README:269) | as cited | official; community |
| VAE | baked in; SDXL VAE for the v1.3 era | section 2.2 | official |

### 4.2 Scheduler caution inherited from Hassaku V2 / V2.1 [community; inferred for V1.1]

On the Hassaku v2 and v2.1 pages (https://civarchive.com/models/140272?modelVersionId=1411148 and `…=1483080`):
"v2 will generate noisy images if I use karras scheduler … using character lora make the noise even worse" (2025-02-24);
"V2 and V2.1 seems to have a Problem with the Karras Scheduler … Looks like a Oil Brush Painting" (2025-03-15);
"using comphy was able to generate images only with euler_ancestral + sgm_uniform … with styling loras all goes south"
(2025-03-14); "artifacts with karras, exponential and polyexpoenential. Yet Sg Uniform works well with Euler, Euler A,
DPM++ 2M, DPM++ 2S A and DPM++ 2M/3M SDE" and "Simple and Beta also works" (2025-03-30, 04-03); "most schedulers will
not function properly, resulting in images that are not fully denoised" (2025-04-01). Ikena acknowledged and fixed it in
2.1fix; in Dec 2025 he saw "the same issues, that i had in V2, only a bit weaker" with DPM++ 2M on v3.3 **[official]**.
Amanatsu V1.1 is built on the pre-fix V2.1, so: **W1 and the evaluation grid stay on `normal`, `simple`,
`sgm_uniform` or `beta`; test karras/exponential on V1.1 before using them, with a character LoRA loaded**
**[inferred]**. cosketch's `euler`/`simple` already fits.

### 4.3 What cosketch runs and measured on V1.1 (re-validate before using any of it on v2)

| Setting or number | Value | File:line | Label |
|---|---|---|---|
| Checkpoint loader | `CheckpointLoaderSimple` "Amanatsu Illustrious" | `docs/GENERATION.md:14`; `pc/workflows/poser-loop.api.json:28` | decided |
| Speed LoRA | DMD2 4-step via `LoraLoaderModelOnly`, 0.8 | `GENERATION.md:15`; `poser-loop.api.json:97-98` | decided |
| Sampler | `euler` / `simple`, denoise 1 on a new take, 0.6 in the second sampler | `poser-loop.api.json:343-345, 621-623` | decided |
| Preview / refine | preview 3 steps (4 until 2026-11-18), CFG 1.5; refine with DMD2 8 steps CFG 1.5 ("above 2 the colours start to burn"), without DMD2 20 steps CFG 7 ("5 to 7 is usual for this checkpoint") | `GENERATION.md:51-52`; `pc/web/index.html:316-319,325,328` | decided, measured |
| Line hold | `ControlNetApplyAdvanced` 0.7, start 0, end 0.7 (second guide 0.8 / end 0.8); the user's numbers: scribble 0.75, canny 0.65 | `poser-loop.api.json:300-302, 578-580`; `GENERATION.md:73` | decided |
| OpenPose, skeleton only | never above 0.31 in 56 runs over Amanatsu v1.1, NoobAI-XL 1.1, WAI v17 and Illustrious-XL 2.0 at strength 0.8-1.5; "WAI got to the chest already at 1.0. The others needed 1.3. Illustrious 2.0 was worst"; xinsir's OpenPose worse than NoobAI's | `pc/README.md:542-545` | measured |
| CFG 1 | ignores the negative prompt; preview CFG stays 1.5 | `docs/LESSONS.md:29,44-45` | measured |
| Speed, RTX 4090 | preview 0.71 s of GPU with the TAESD decode; refine 1.39 s; a `KSampler` step 126-143 ms with the ControlNet at CFG 1.5, 100-113 ms without; `VAEEncode` 83 ms, `VAEDecode` 154 ms at about 1 MP; RTX 5090 1.2-1.3× faster with PyTorch attention | `docs/MODEL-SPEED.md:8-17,55-65,76-88` | measured |
| Instance | `OMP_NUM_THREADS` at the CPU quota (6.2 → 1.50 s), `--highvram` (→ 0.91 s), PyTorch attention (→ 0.85 s), keep `--fast fp16_accumulation` (12-13 %) | `MODEL-SPEED.md:44-50,85,100-104` | measured, decided |
| AnyTest v4 "illustrious2" A | the user found it "faithful and clean" on V1.1, although trained on Illustrious v2 | `docs/CONTROLNET-RESEARCH.md:4-10,97` | observed |

What carries to v2 **[inferred]**: per-step cost and the instance flags (same SDXL UNet). What does not: the holds,
DMD2 at CFG 1.5, the OpenPose strength and the "sketch" look, all tuned on V1.1's weights. v2 is labelled bf16
(V1.1 fp16): check the weight dtype in the load log, since `fp16_accumulation` helps only fp16 weights.

### 4.4 What the Yue tests ran on v2 (22-23 Nov 2026)

`KSampler` `euler_ancestral` / `normal`, 25 steps, CFG 6, 832×1216, character LoRA 0.85 (model and clip), one style
LoRA at its listed strength (0.75-1.2), negative "bad quality, worst quality, worst detail, censor, watermark,
signature, artist name, text, bad anatomy, bad hands, extra digits" (+ "3d" except for the 3D style)
(`outputs\yue-styles-amanatsu2\settings.json`; PNG metadata of all 200 pictures) **[measured; decided by that
session]**. No broken picture shows at contact-sheet scale and each style is visible **[observed: contact-sheet.jpg]**.
The WAI grid (`outputs\yue-styles\`, 200 PNGs) used the same sampler settings with the WAI-trained LoRA on WAI v17
**[measured]**.

---

## 5. Licence and permissions

| Item | Value | Source | Label |
|---|---|---|---|
| Civitai flags (model level, all versions) | `allowNoCredit: false` (credit Ikena); `allowCommercialUse: Image, RentCivit, Rent` (sell generated pictures; run it on Civitai's and other generation services; not "Sell"); `allowDerivatives: true`; `allowDifferentLicense: false` (merges keep these permissions) | https://civitai.com/api/v1/models/1325426 | measured |
| Per-image fee | only the by-hash response for V1.1 carries `licensingFee 1, PerImageBuzz`; the version records show none; it concerns Civitai's on-site generator | by-hash and version API | measured; meaning inferred |
| Licence text on the Amanatsu page | none; the user's HF copy says `license: unknown` | API; HF API | observed |
| Family licence | Hassaku card: "All Models using the Fair AI Public License 1.0-SD license" (same flags as Amanatsu: credit, Image/RentCivit/Rent, derivatives, same licence) | https://civitai.com/api/v1/models/140272 | official |
| Root licence | Illustrious v0.1: FAIPL-1.0-SD (card metadata); "You may fine-tune, merge, or train LoRA based on this model", share derived models openly with "merge recipes" (README:248-253); "We do not restrict any upload or spread of the generation results … This includes 'personally trained models / finetuned models / trained lora-related results'" (README:257); no monetising closed-source derivatives (README:262) | https://huggingface.co/OnomaAIResearch/Illustrious-xl-early-release-v0 | official |
| FAIPL terms (as cosketch recorded them) | training or merging counts as modification, to be provided under FAIPL with source; network-served derivatives need a download offer; prohibited uses include harming minors; "The output of this software is not covered by this license" | cosketch `docs/research/sources/eval-device.md:1029-1033` | observed |
| Other Illustrious releases | v1.0, v1.1: "sdxl-license" (SDXL base licence link); v2.0: creativeml-openrail-m | HF API | measured |
| Hassaku XL (Pony) | modified FAIPL: no inference on monetised websites or apps, "This applies to any derivative models or model merges" | https://civitai.com/api/v1/models?username=Ikena&types=Checkpoint (model 376031) | official |

For the pipeline **[inferred]**:
- Amanatsu's outputs (the stylised renders, the nude subset of adult heroes included) are restricted neither by FAIPL
  nor by the Civitai flags, so they may become LoRA training data. FAIPL's use restrictions still apply (nothing
  involving minors): the adult gate stays.
- Hero LoRAs trained on V1.1, v2, Hassaku v3_Base or Illustrious v0.1 are derivatives: private use adds no duty; if
  published, openly, under FAIPL-1.0-SD, crediting Ikena (and OnomaAI), never sold.
- If the Style line holds Hassaku Pony weights (section 2.2, open), the Pony clause bans monetised hosted inference; it
  does not touch private use **[inferred, uncertain]**.
- The heroes are Tencent's characters: a separate copyright and trademark matter that no model licence covers.

---

## 6. The author's v2

### 6.1 What it is

- Record: version 2288934 "v2", `amanatsuV2.safetensors`, bf16 label, 6,938,065,408 bytes, SHA256 `190DEC16…7FAB80`,
  AIR `urn:air:sdxl:checkpoint:civitai:1325426@2288934`, early access from 2025-10-07, public 2025-10-29
  (https://civitai.com/api/v1/model-versions/2288934) **[measured]**.
- Author's text: "Amanatsu 1.1 is a bit older now and have a difference of 9-months training to V2 and needed another
  set of style merges to work, I tried to keep it as close as possible to the original. As a result, some concepts may
  look quite different in this update." "The biggest difference is from the new base model acquired sensitivity to
  artist tags. If you used artist tags before, you will notice that the results can look completely different to version
  1.1." **[official]**

### 6.2 Lineage and prediction type

- Ikena, Hassaku v3 WIP page, 2025-07-31: "I plan to update it, the base of amanatsu is hassaku and i want to update it
  with a model that i consider ready for it (v3 is a WIP)"; Hassaku v3.2 page, 2025-10-31, asked for an Amanatsu
  update: "It got one, but i probably need to do another update, because i have trouble to recreate the style with the
  further trained model" **[official]**. So v2 = the further-trained Hassaku v3-line weights + a new set of style
  merges.
- Which trained state: v3.1 (created 2025-09-28) and v3_Base (2025-10-13, "one trained epoch more (400k images)" than
  3.1) bracket v2's creation (2025-10-07); v2's byte size equals v3.2's and v3.4's exactly (6,938,065,408), V1.1 and
  v3.1 (6,938,042,720) and v3_Base (6,938,084,280) differ **[measured]**. Equal size means equal header length, not
  equal weights **[inferred; weak]**. The exact state is **[open]**.
- Hassaku V3: "a merge of Illustrious-XL and V2.2", the link again to 795765 (v0.1 only); Ikena 2025-11-19: "Base was
  Illustrious, all data after it is added with characters of at least 100 images on danbooru" **[official]**. Which
  Illustrious release went into the V3 merge is not stated **[open]**.
- Prediction: epsilon (section 3).

### 6.3 How its look differs

- The author: concepts "may look quite different"; artist tags "can look completely different to version 1.1"
  **[official]**. Amanatsu (Anima) v1.0 text (2026-07-11): "it is closer to 1.1 than V2 on Illustrious was" (the
  paragraph names "Sudachi", apparently a slip, but the 1.1 / V2 pair fits Amanatsu's versions) **[official;
  reading inferred]**.
- v2 comments (https://civarchive.com/models/1325426?modelVersionId=2288934) **[community]**: "the v2 looks nice but
  it isn't the same style at all" (2025-10-24); "much, much worse than v.1 or v.1.1" and later "Style is missplaced and
  artists tag are not reading normally. Also, much more artifacts especially with eyes" (2025-10-30, 12-09); "doesn't
  have a worse style; rather, it's more sensitive to style prompts" (2025-10-31); same variety per prompt, "the art style
  has changed" (2025-11-04); knows a February 2025 character (2025-12-19); "not quite as pretty as 1.1 out of the box,
  but it reacts to Lora differently" (2026-04-16).
- Hassaku v3-line traits it may share **[community and official for Hassaku; unchecked on Amanatsu v2]**: shinier,
  more "detailed/realistic shiny/glossy bodys" (v3 WIP text); "3.0 is not compatible with openpose" (2025-07-24);
  "V3+ is impossible to use with CFG 2" (v3_Base page, 2025-10-29); multiple views "butchered esp with loras"
  (2025-10-20); LoRA stacking deteriorates or "seems to explode" (v3.4 page, Jan-Mar 2026); tall 1024×1536 fills the
  sides with extra figures, use 640×1536 (author, 2025-07-24).
- Local, on v2 **[observed]**: 20 Illustrious style LoRAs, each with the v2-trained Yue LoRA, gave 200 pictures in
  visibly different styles with no broken one at contact-sheet scale (`yue-styles-amanatsu2\contact-sheet.jpg`): one
  character LoRA plus one style LoRA did not "explode".

### 6.4 What switching to v2 changes

For LoRAs **[inferred unless marked]**:
- The author, for the line v2 sits on: "Versions 2 and 3 is less compatible to most loras trained on Illustrious or
  Noob, because it got further trained away of both. Style A is still the most compatible for it" (Hassaku card; v3.4
  page 2026-03-15); "Use if possible noob loras. More training makes my model more and more its own thing. Like what
  illustrious to noob is. Loras will get less compatible" (2026-01-21, 01-24) **[official]**. So LoRAs trained on
  Illustrious v0.1 fit v2 worse than they fit V1.1, and a v2-trained library is tied to v2 and the Hassaku v3 line.
- Local evidence agrees (section 7.2): on v2, the v2-trained Yue LoRA drew the design closer to the renders than the
  WAI-trained one **[observed]**.
- v2's artist-tag sensitivity is a cheap source of style spread for W1 (artist tags instead of style LoRAs), which
  matters because style LoRAs stacked on a character LoRA cost fidelity (earlier report).

For W1 and the runner **[inferred]**: re-tune every hold on v2 (NoobAI line-art-anime and depth ControlNets, OpenPose
if used), keep CFG above 2, re-test DMD2 before any fast path, pin `190dec16…` instead of `0842c2a1…`, and install v2
with the user's Civitai token (the download needs a login).

---

## 7. Which training base

### 7.1 Evidence on LoRA transfer between Illustrious releases and merges

| Claim | Kind | Source |
|---|---|---|
| v1.0 "Trained from the previous checkpoint, Illustrious XL v0.1"; "Thanks to native support of v0.1 LoRA, knowledge limits are largely mitigated"; "Supports seamless integration of LoRA, ControlNet modules, and other adaptation methods previously trained on Illustrious v0.1"; native 1536² | official claim (v0.1 → v1.0 direction only) | https://huggingface.co/OnomaAIResearch/Illustrious-XL-v1.0 (card lines 24, 28, 43) |
| v1.1 "continued from v1.0" | official | https://huggingface.co/OnomaAIResearch/Illustrious-XL-v1.1 (line 22) |
| v2.0: "we consider the compatibility & finetuning capability the most important feature"; "'untuned' base version, which should work as better merging / training bases"; example LoRAs "widely compatible across versions"; 512-1536 px | official claim | https://civitai.com/api/v1/models/1369089 |
| v0.1: "untuned BASE model … LoRAs / Adapters can be trained on this model, ensuring future usecases" (README:213); "Every model we've built is designed with backward compatibility in mind" (README:341) | official | v0.1 README |
| A LoRA trained on v2.0 shows "some degree of backward compatibility" on v0.1 (pictures, one author) | community | https://www.digitalcreativeai.net/en/post/original-character-lora-illustrious-character-training |
| Illustrious (especially v0.1) LoRAs work fairly well on NoobAI; NoobAI LoRAs have problems on Illustrious merges; eps and v-pred LoRAs do not cross | community | `01_base_models.md:102-104` |
| Hassaku v1.3: "Pony and SDXL loras will work with this" (2025-01-15); a character LoRA's nails and clothing "amazing" (2025-01-28); Style B "Maybe not the best model concerning LoRa" (2025-02-24) | community | https://civarchive.com/models/140272?modelVersionId=1240756 |
| Hassaku v2.1: Ikena: next update "stronger style merge … But is also less compatible with loras" (2025-03-11); "not a fan of the incompatibility with lora's" (2025-03-12); "I trained some on both base illustrious and hassaku 1.3. they are both good but give different style" (2025-03-20); Ikena: "noob is a illustrious model, it will also work on hassaku" (2025-03-21); noob LoRAs "work 50% of the times" (2025-03-22) | official; community | https://civarchive.com/models/140272?modelVersionId=1483080 |
| Amanatsu V1.1: "almost incompatible with the painter's serial and LORA. This will cause some color blocks to become strangely mixed" (2025-08-31); style LoRAs "a bit unsatisfying" (2025-05-15) | community | https://civarchive.com/models/1325426?modelVersionId=1496755 |
| Hassaku v3 line: "a good model to gen, but not as good to train loras on" (2025-08-02); some LoRAs make characters "uglier or unnerving" (2025-09-24); author: NoobAI LoRAs preferred, Style A most compatible (2026) | community; official | https://civarchive.com/models/140272?modelVersionId=2010753 ; `…=2615702` |
| NoobAI OpenPose ControlNet: Illustrious 2.0 worst of four checkpoints, WAI best | measured (cosketch; a ControlNet, not a LoRA) | `cosketch pc/README.md:542-545` |
| Krita uses NoobAI's own ControlNets for Illustrious models because the weights "have diverged significantly enough to require their own set of control models" | observed (third-party code) | `cosketch docs/CONTROLNET-RESEARCH.md:40-42` |

No public test trains one character on two Illustrious releases and scores both on a third merge (searched
2026-11-26) **[observed]**. The only controlled pair found is local (7.2).

### 7.2 Local A/B: the same Yue LoRA recipe trained on WAI v17 and on Amanatsu v2, both used on v2

- Same 12 pictures and captions, same recipe (dim 16 / alpha 8, AdamW 1e-4 cosine, 1000 steps × 2, min-SNR 5), only
  the base and the seed differ (section 1.2) **[measured]**.
- `C:\Users\KNP\Comfortable\outputs\yue-styles-amanatsu2\old-vs-new-lora.jpg`, labelled "old LoRA (trained on WAI)" and
  "new LoRA (trained on Amanatsu v2) (both generated on Amanatsu v2, same seeds)", 3 seed pairs: the v2-trained LoRA
  draws three rows of red knot buttons on the chest in all three, the gold sash, the red hip cord with tassels and red
  under-eye marks; the WAI-trained LoRA gives a glossier, more rendered body whose knots and gold trim appear less often
  and less regularly **[observed; not scored; whether both rows used the same prompt is not recorded]**.
- `outputs\yue-v2-lora-compare.jpg` (lora32, LoCon, lora32+TE at 800/1200/1600 steps × full, portrait, back,
  no-dress, no-hair, anime style): every row keeps the braided hair loop, the gold X hair ornament and the eye colour,
  and the "no-dress" prompt gives a T-shirt and denim shorts in every row (the outfit separates) **[observed;
  generation checkpoint not recorded in the JPG, v2 inferred]**. `yue-v2-lora-closeups.jpg`: the gold hair ornament's
  shape changes between rows (crossed bars vs one diamond) while its colour and place hold: the "bag of attributes"
  failure of the earlier report (`Few image character LoRA detail fidelity\local_evidence.md:39-40`) **[observed]**.
- Read together with 7.1: training on the checkpoint used for generation helped on v2 in the one local pair
  **[observed]**; it is consistent with the author's drift statements **[inferred]**.

### 7.3 Ranking for Amanatsu V1.1 (cosketch's file)

| Rank | Base | Why | Risk |
|---|---|---|---|
| 1 | **V1.1 itself** | the LoRA learns the hero as a delta on the exact weights it runs on, including Style B's merge; W1 already draws the training pictures with it, so the LoRA spends no capacity on Amanatsu's look (local note `Few image character LoRA detail fidelity\data_bootstrapping.md:136`); the local v2 pair points the same way | tied to V1.1; training on a style-merged model can burn in at high LR; V2.1's scheduler sensitivity (4.2) |
| 2 | **Illustrious-XL v0.1** | V1.1's confirmed root (author's answers, 2.2); the most portable to WAI and other v0.1-era merges; the draft's current primary | Style B and V2.1's merges sit between the base and V1.1; a v0.1 LoRA learns Amanatsu's look too when the data is Amanatsu-drawn |
| 3 | NoobAI-XL eps 1.1, or WAI v17 | v0.1 descendants; the author: noob LoRAs "will also work on hassaku"; the user's earlier Yue LoRA used WAI v17 | "work 50% of the times" (community); WAI's lineage not confirmed |
| 4 | Hassaku v2.1 / v2.1fix | V1.1's parent | the author calls versions 2 and 3 "less compatible"; no gain over training on V1.1 itself |
| 5 | Illustrious v1.0 / v1.1 | v0.1 descendants trained at 1536 | not in V1.1's lineage ("no merge with Illustrious 1.0"); OnomaAI claims v0.1 → v1.x, not the reverse |
| 6 | Illustrious v2.0 | the "untuned" base with the newest data | outside the lineage; worst of four at following a NoobAI ControlNet in cosketch |

### 7.4 Ranking for Amanatsu v2 (the Yue LoRA file)

| Rank | Base | Why | Risk |
|---|---|---|---|
| 1 | **v2 itself** | the local pair (7.2); the author's drift statements; four working LoRAs and a tested recipe already exist | tied to v2 and the Hassaku v3 line |
| 2 | **Hassaku XL v3_Base** (version 2310765, `hassakuXLIllustrious_v3Base.safetensors`, bf16, 6,938,084,280 bytes, SHA256 `5E709EFE7A51BA4409BF425C7435D09CE76B6A44784F02A6441A8CC6884829A2`) | the author's unmerged trained weights, "intended as base for further training, merges, using Loras"; the nearest public unmerged relative of v2's base | if v2 sits on the 3.1 state, one epoch away; "train on 3.4 or 3 Base?" went unanswered (2026-04-10) |
| 3 | NoobAI-XL eps 1.1 | the author's own advice for the v3 line ("Use if possible noob loras") | still "less compatible" |
| 4 | Illustrious v0.1 or WAI v17 | portable; the WAI-trained Yue LoRA works on v2 | drew fewer design elements on v2 in the local pair |
| 5-6 | Illustrious v1.x, v2.0 | as in 7.3 | as in 7.3 |

### 7.5 Training settings that follow

- eps; no `--v_parameterization`, `--zero_terminal_snr` or noise offset; 1024² area, buckets about 384-1536 (as the
  four LoRAs used); CLIP skip left at the default **[measured on the existing LoRAs; inferred as policy]**.
- `--no_half_vae` when caching latents with the checkpoint's own VAE, at least for V1.1 (normal SDXL VAE in its era):
  sd-scripts: "VAE for SDXL seems to produce NaNs in some cases. This option is useful to avoid the NaNs"
  (`docs/train_SDXL-en.md:19`, https://github.com/kohya-ss/sd-scripts) **[official doc; need inferred]**.
- UNet only by default: "`--network_train_unet_only` option is highly recommended for SDXL LoRA" (same doc, line 59);
  the existing `lora32_te` arm (TE 2e-5) is the test of the alternative **[official doc; measured arm]**.
- Captions with spaces, underscores only in the trigger (the Yue caption guide already does this,
  `E:\Database\Yue\yue_aov_v2\caption_guide.md:3`; the author: "not trained in with underscores") **[official;
  observed]**.
- `sdxl_train_network.py` takes the single checkpoint file as `--pretrained_model_name_or_path`; record and check the
  base hash from the LoRA header at packaging **[inferred]**.
- Score and generate at 832×1216-class sizes with Euler a or euler, `normal`/`simple`/`sgm_uniform`, CFG 5-6
  **[official; inferred]**.

### 7.6 The pilot that settles it

Before training anything new: run the evaluation grid (the `yue-styles` template: 10 poses × a few styles, fixed seeds)
for `yue_arena_of_valor_il` (WAI-trained) and `yue_arena_of_valor_amanatsu2` (v2-trained) on **both** Amanatsu files,
and score each picture with the per-element checks (knot buttons, sash, hip cord, gem, hair ornament shape, facial
marks). Four cells, two existing LoRAs: with 10 poses × 3 styles × 2 seeds per cell, 240 pictures at about 3-4 s
each (25 steps at about 0.11 s plus the VAE), so 15-30 minutes of a 4090 with model loads **[inferred from cosketch's
step times, `MODEL-SPEED.md:55-65`]**. If the target is V1.1, add one V1.1-trained arm with the same recipe (18-27
minutes of training for the 12-picture recipe, section 1.2 times).

---

## 8. Changes for the draft report and earlier notes

- `reports\Automatic character LoRA pipeline.md:376-377` ("the author's real v2 was never run"): true for cosketch
  only; the Yue LoRA work trained and generated on v2 (section 1.2). Same correction for
  `15_cosketch_control_research.md:22-25`, `16_cosketch_speed_lessons.md:20-25` and `17_cosketch_history.md:41-46`
  ("No cosketch run used a file named v2" stays true).
- `report:41-42`, `:546-557` and `01_base_models.md:22-24, 406-411`: Illustrious v0.1 as primary with an Amanatsu arm.
  Proposed: name the target file first (V1.1 or v2, by SHA256); make **the target checkpoint the default base**, with
  v0.1 (for V1.1) or Hassaku v3_Base (for v2) as the second arm; run 7.6 first.
- `report:352` (W1a "Amanatsu v1.1 img2img"): pin the hash; if the target is v2, W1's holds and CFG are V1.1-era starting
  points to re-tune.
- `01_base_models.md:109-112` ("not confirmed by its author"): the author did confirm v0.1 and no Illustrious 1.0
  (section 2.2).
- Frozen templates: pin checkpoints by SHA256 (or at least byte size: V1.1 6,938,042,568, v2 6,938,065,408); names
  already misled twice (the repo `ananmatsu_v2` holding V1.1; Civitai's `amanatsuV2` arriving as `amanatsuIllustrious_v2`).

---

## 9. Other findings for the second project

- **Amanatsu (Anima) v1.0** (Civitai model 2770902, version 3119669, public 2026-07-11): primary file
  `amanatsuV1.safetensors` bf16 (4,084,209.6 KB), SHA256 `9D421CB200AC095701B3522A95AFB698FC70E02A4D9F41E127FEEDFF7A68DDFC`,
  plus `amanatsuV1_int8.safetensors` (SHA256 `FB0303FF…`); ComfyUI or Forge Neo; 20-50 steps, CFG 3-6 (the author:
  20-25 steps, CFG 3.5-4, er_sde); "@" before artist tags; lowercase tags with spaces; positive "masterpiece, best
  quality, score_7"; negative "worst quality, low quality, score_1, score_2, score_3, blurry, jpeg artifacts";
  832×1216 most recommended; licence "Anima"; flags: no credit needed, images may be sold, rental, derivatives and a
  different licence allowed **[official; measured]**. cosketch's "there is no Amanatsu for Anima"
  (`docs/research/sources/backbones.md:205`) is out of date. For W2 this is the Amanatsu look on Anima; LLLite on it is
  untested **[inferred]**.
- **A name coincidence:** cosketch lists MIC-Lab's Illustrious XL v1.1 ControlNets as trained on "the same version
  Amanatsu v1.1 is named for (unverified that it's the base)" (`docs/CONTROLNET-RESEARCH.md:86`). Amanatsu's "V1.1" is
  its own version number; its root is Illustrious v0.1; the NoobAI ControlNets (v0.1 lineage) stay the right family
  for W1 **[inferred]**.
- **Ready style set for "many art styles":** 20 Illustrious style LoRAs with strengths and triggers, tested on WAI v17
  and on v2 with the Yue LoRA (`C:\Users\KNP\Comfortable\outputs\yue-styles-amanatsu2\settings.json`; identical list
  in `outputs\yue-styles\settings.json`): flat colour 0.8, anime screencap 1.0, Niji semi-realism 1.0, retro sci-fi 0.8,
  S1 dramatic lighting 0.8, Xu Er thick paint 1.0, watercolor 1.0, graphite sketch 1.0, 3D style 0.9, sumi-e 1.2, Art
  Nouveau 1.0, CPS II pixel art 1.0, Marvel Rivals 1.0, lineart 0.8, Sakimi Chan 1.0, Yoneyama Mai LoKr 0.95, Frazetta
  1.1, Adam Hughes 0.9, Batman/Superman TAS 0.8, Masami Obari 0.75 **[measured: settings files]**.
- **Ikena on genital artifacts** (relevant to the nude subset): glowing or distorted genitals are "a common problem on
  every model (except base model like noob, animagine, illustrius). It comes with mergin styles into a model" (Hassaku v2
  page, 2025-02-24) **[official]**: nude pictures from a style-merged checkpoint need the region pass or a check there
  **[inferred]**.
- **3D input:** a V1.1 user wished it were "a bit more amiable towards 3DCG" (2025-04-14) **[community]**: good for
  turning renders into drawings, a reason the "3d" negative stays.
- **Civitai and CivArchive access:** `/api/v1/models/<id>`, `/api/v1/model-versions/<id>`,
  `/api/v1/model-versions/by-hash/<sha256>` and `/api/v1/models?username=<name>` answer without a key; CivArchive's
  pages carry the full comment threads as JSON in `__NEXT_DATA__` **[measured 2026-11-26]**.

---

## 10. Open questions

1. Which Amanatsu does the pipeline target: V1.1 (cosketch, `0842c2a1…`) or v2 (Yue LoRA work, `190dec16…`)? The user's
   recent LoRA work points to v2; cosketch's measurements are V1.1's.
2. The ComfyUI `model_type` line for both files (free at the next instance start).
3. Does V1.1 share V2.1's karras/exponential noise, with a character LoRA loaded? A few-minute test.
4. Which VAE is baked into V1.1 (SDXL original or fp16-fix): decides whether `--no_half_vae` is required.
5. Which Hassaku state is under v2 (3.1-era or v3_Base), and which Illustrious release went into Hassaku V3's merge.
6. Do the Style-line merges include Hassaku Pony or plain SDXL weights ("soft treatment of my hassaku pony V1.3 model")?
7. The 7.6 scores: WAI-trained vs v2-trained Yue LoRA on both files; then a V1.1-trained arm if V1.1 is the target.
8. NoobAI line-art-anime and depth ControlNet holds and Impact detailer results on v2: untested anywhere found.
9. Which GPU ran the 22-23 Nov trainings (1,081-2,432 s each).

---

## Sources

Civitai API (fetched 2026-11-26)
- Amanatsu (Illustrious): https://civitai.com/api/v1/models/1325426 ; https://civitai.com/api/v1/model-versions/1496424 , `/1496755` , `/2288934` ; by-hash: https://civitai.com/api/v1/model-versions/by-hash/0842c2a1d8b8982d042169a8646fe675c4be7ff3374d5b32c775beda71ded935 ; download headers (HEAD only): https://civitai.com/api/download/models/2288934 , `/1496755`
- Ikena's checkpoints (Hassaku XL (Pony) 376031, Sudachi XL 1288125, Amanatsu (Anima) 2770902, Hassaku (Anima) 2641326): https://civitai.com/api/v1/models?username=Ikena&types=Checkpoint&limit=50&nsfw=true
- Hassaku XL (Illustrious): https://civitai.com/api/v1/models/140272
- Illustrious-XL (v0.1 only): https://civitai.com/api/v1/models/795765 ; Illustrious XL 2.0: https://civitai.com/api/v1/models/1369089 ; WAI v7.0: https://civitai.com/api/v1/model-versions/1068947 ; WAI-illustrious-SDXL: https://civitai.com/api/v1/models/827184

CivArchive (comments, verbatim from the embedded page data)
- Amanatsu V1.1: https://civarchive.com/models/1325426?modelVersionId=1496755 ; v2: https://civarchive.com/models/1325426?modelVersionId=2288934
- Hassaku: v1.3 Style A/B https://civarchive.com/models/140272?modelVersionId=1240288 , `…=1240756` ; v2 `…=1411148` ; v2.1 `…=1483080` ; v2.1fix `…=1617798` ; v3 WIP `…=2010753` ; v3.1 `…=2262382` ; v3_Base `…=2310765` ; v3.2 `…=2337366` ; v3.3 `…=2518501` ; v3.4 `…=2615702`

Hugging Face
- The user's repo: https://huggingface.co/api/models/Unzanezx/ananmatsu_v2?blobs=true ; `/commits/main` ; `/tree/main?recursive=true&expand=true`
- Illustrious: https://huggingface.co/OnomaAIResearch/Illustrious-xl-early-release-v0 (raw README lines 3-4, 213, 248-263, 269, 298, 314-319, 341) ; https://huggingface.co/OnomaAIResearch/Illustrious-XL-v1.0 (lines 24, 28, 43, 57) ; https://huggingface.co/OnomaAIResearch/Illustrious-XL-v1.1 (lines 22, 24) ; https://huggingface.co/OnomaAIResearch/Illustrious-XL-v2.0 ; repo dates from `https://huggingface.co/api/models/OnomaAIResearch/<repo>`
- FAIPL-1.0-SD: https://freedevproject.org/faipl-1.0-sd/

Other
- sd-scripts SDXL doc: https://raw.githubusercontent.com/kohya-ss/sd-scripts/main/docs/train_SDXL-en.md (lines 19, 47, 59)
- DCAI, Illustrious character LoRA on v2.0: https://www.digitalcreativeai.net/en/post/original-character-lora-illustrious-character-training

Local
- `D:\Projects\Apps\cosketch-native`: `docs/USER.md:6-7`; `docs/GPU.md:53`; `docs/GENERATION.md:14-15,51-52,73`; `docs/MODEL-SPEED.md:8-24,44-65,76-88,98-117,267-268`; `docs/LESSONS.md:29,44-45`; `docs/SKETCH-LOOK.md:28,49`; `docs/CONTROLNET-RESEARCH.md:4-10,40-42,66,86,97`; `docs/research/sources/backbones.md:49-78,85-87,205`; `docs/research/sources/eval-device.md:1011-1015,1029-1044`; `pc/README.md:542-545,566`; `pc/web/index.html:316-319,325,328`; `pc/web/graph.js:138`; `pc/workflows/poser-loop.api.json:28,97-98,300-302,343-345,578-580,621-623`; `pc/tools/build-workflow.mjs:59,96,114`; `android/app/src/main/java/app/cosketch/gen/Graph.kt:127`
- `C:\Users\KNP\Comfortable\loras\` (five Yue LoRAs, headers read); `C:\Users\KNP\Comfortable\outputs\` (`yue-styles\`, `yue-styles-amanatsu2\` with `settings.json`, `contact-sheet.jpg`, `old-vs-new-lora.jpg`; `yue-probe\`; `yue-v2-lora-compare.jpg`, `yue-v2-lora-closeups.jpg`, `yue-v2-lora-sketch.jpg`)
- `E:\Database\Yue\yue_aov_v2\caption_guide.md:1-3`
- `D:\AI\Workflows\**\*.json` (19 files with Amanatsu or Hassaku); `D:\AI\Scripts\model-downloads\install-illustrious-and-qwen-image-edit-stack.sh:54-64`; `D:\AI\_inventory\AI_FileManifest.csv`
- `E:\Projects\comfortable-vastai`: `tests\test_fixer.py:45,73` (commit `945d1c4`, 2026-10-17); `catalog\catalog.json:4974-4989` (Hassaku XL v3.4, no Amanatsu entry); `reports\Automatic character LoRA pipeline.md:35-42,352,370-377,546-557`; `research_notes\Automatic character LoRA pipeline\01_base_models.md:22-24,102-104,109-112,378-379,406-420`; `00_local_evidence.md:102`; `15_cosketch_control_research.md:22-25`; `16_cosketch_speed_lessons.md:20-25`; `17_cosketch_history.md:41-46`; `research_notes\Few image character LoRA detail fidelity\local_evidence.md:21-40`, `data_bootstrapping.md:136`
