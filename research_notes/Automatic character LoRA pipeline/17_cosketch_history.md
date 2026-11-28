# 17 · cosketch: generation history, results and lessons for the LoRA pipeline

A read-only pass over the user's cosketch project (2026-11-26) for the stylisation step of the automatic character
LoRA pipeline (draft report section 5: W1 Amanatsu img2img locked to the render, W2 Anima, W3 Qwen one-piece repair).
Nothing in cosketch was run, built, rented or changed, and the canvas server was left alone.

Assigned sources: `docs/STATUS.md`, the old project's memory file, `pc/tools/test-ipadapter.py`,
`pc/tools/build-workflow.mjs`. Where STATUS points to details, I followed it into the GENERATION.md sections, `fix.js`,
`detail.js`, the guide table in `graph.js`, GPU.md's speed flags and research/RESULTS.md. I also read the archived
`lora/veera` folder, because it turned out to be an earlier Arena of Valor character-LoRA attempt.

## Abbreviations (all paths absolute)

| Key | File |
|---|---|
| S | `D:\Projects\Apps\cosketch-native\docs\STATUS.md` |
| M | `C:\Users\KNP\.claude\projects\E--Projects\memory\live-cosketch-ai-project.md` (the old project's history) |
| G | `D:\Projects\Apps\cosketch-native\docs\GENERATION.md` |
| R | `D:\Projects\Apps\cosketch-native\docs\research\RESULTS.md` |
| GPU | `D:\Projects\Apps\cosketch-native\docs\GPU.md` |
| U | `D:\Projects\Apps\cosketch-native\docs\USER.md` |
| BW | `D:\Projects\Apps\cosketch-native\pc\tools\build-workflow.mjs` |
| TI | `D:\Projects\Apps\cosketch-native\pc\tools\test-ipadapter.py` |
| FX | `D:\Projects\Apps\cosketch-native\pc\web\fix.js` |
| DT | `D:\Projects\Apps\cosketch-native\pc\web\detail.js` |
| GJ | `D:\Projects\Apps\cosketch-native\pc\web\graph.js` |
| SRC | `D:\Projects\Apps\cosketch-native\docs\research\data\sources.json` |
| A | `D:\Projects\Archive\cosketch` (the old copy; `E:\Projects\cosketch` is now empty) |
| TR | `D:\Projects\Archive\cosketch\test-runs` |
| V | `D:\Projects\Archive\cosketch\lora\veera` |
| RPT | `E:\Projects\comfortable-vastai\reports\Automatic character LoRA pipeline.md` |

`S:171` means STATUS.md line 171. Tags follow the cosketch docs: **measured** (a number from a run), **observed**
(looked at, no number), **decided** (a chosen setting or rule), **inferred** (my reading, not tested).
**Observed here** means I looked at a saved result sheet during this review; the project did not record that observation.

---

## 0. Five things to know first

1. **"Ananmatsu SDXL V2" is a repo name. The file is v1.1.** Every cosketch graph loads
   `amanatsuIllustrious_v11.safetensors`, downloaded from the user's Hugging Face repo `Unzanezx/ananmatsu_v2`
   (BW:59; G:14; GPU:53). U:6-7 calls it "Amanatsu (Illustrious) v1.1 … Civitai 1325426; their copy on Hugging Face
   `Unzanezx/ananmatsu_v2`". No cosketch run used a file named v2. RPT:330 (W1) already says v1.1; the computed task
   text says v2. **observed.** Ask the user whether they mean a separate Amanatsu v2 release.
2. **The old copy has moved.** `E:\Projects\cosketch` is empty (listed 2026-11-26). It was copied to
   `D:\Projects\Archive\cosketch` on 2026-11-11, with every file's hash compared (S:1629-1634). The archive holds the
   result sheets that the memory cites (`TR\ipadapter`, `TR\layers`, `TR\detail`, `TR\user-session-1..8`, …).
   **observed**
3. **There was already an AoV character-LoRA attempt: Veera, 2026-11-10.** It used Qwen-Image-Edit 2511 (W3's model)
   on the official splash art and made 43 candidates, of which 29 were kept (V\README.md:47-51). It is in no
   repository, because `lora/` is in the archive's `.git/info/exclude`, and cosketch's docs and memory never mention
   it. Section 10 has the details. **observed**
4. **"279 of 280" is not a generation result.** It is the native app's device test suite on the tablet. The one
   failure was the Soft airbrush's per-pen-event time: 0.484 ms against 0.477 ms allowed (S:171-179). Nothing in it
   scores pictures. **measured**
5. **Most cosketch numbers come from a different problem.** The inputs were sparse hand-drawn lines on white and the
   target was the user's preferred sketch look. Nearly every timing and setting is for DMD2 Turbo (3-8 steps, CFG
   1.5) at about 1 MP, tuned for latency. The depth, normal and OpenPose path from a 3D layer was built (nodes
   TD1-TD4: Hold 0.5, ending at 0.6) but "not checked on a real GPU" (S:1146-1153; G:42, 65-67). The old mannequin's
   depth feed was also built (both halves took 4.6 s, M:58), but the user never switched it on (M:67).
   **cosketch has no quality evidence for a depth ControlNet.** **observed**

---

## 1. The stack cosketch settled on

| Role | File (folder) | Source | How it is wired | Ref |
|---|---|---|---|---|
| Checkpoint | `amanatsuIllustrious_v11.safetensors` (checkpoints) | HF `Unzanezx/ananmatsu_v2`; Civitai 1325426 | `CheckpointLoaderSimple` titled "Amanatsu Illustrious" | BW:59, 114; G:14; U:6-7 |
| Speed LoRA | `dmd2_sdxl_4step_lora.safetensors` (loras) | `tianweiy/DMD2` | `LoraLoaderModelOnly`, `strength_model` 0.8, behind a `ComfySwitchNode` | BW:60, 122, 127-129 |
| Line guide | `noob_sdxl_controlnet_canny.fp16.safetensors` | `Eugeoter/noob-sdxl-controlnet-canny` | core `Canny` 0.17 / 0.45 → `ControlNetApplyAdvanced` | BW:61, 139-140, 147 |
| Line guide | `noob_sdxl_controlnet_scribble_pidinet.fp16.safetensors` | `Eugeoter/noob-sdxl-controlnet-scribble_pidinet` | the sketch through `ImageInvert` (white lines on black) | BW:62, 141-146 |
| Line guide | `noob_sdxl_controlnet_lineart_anime.fp16.safetensors` | Eugeoter (HF) | white lines on black | S:850-851; GJ:695-700 |
| Line guide | `noob_sdxl_controlnet_softedge_hed.fp16.safetensors` | Eugeoter (HF) | white on black, then `ImageBlur` radius 3, sigma 1.5 | GJ:701, 705, 711 |
| Line guide | `CN-anytest4_illustrious2_A.safetensors` | `2vXpSwA7/iroiro-lora` | dark lines on white, as drawn | S:851; GJ:702 |
| Pose (dropped) | `openpose_noob.safetensors` | `Laxhar/noob_openpose` (`openpose_pre.safetensors`) | the final pass only | BW:63, 176-181 |
| Colour reference | `noob_ipa_mark1.safetensors` + `CLIP-ViT-bigG-14-laion2B-39B-b160k.safetensors` | Civitai 1000401; h94 SDXL image encoder | `IPAdapterModelLoader`, `CLIPVisionLoader`, `IPAdapterAdvanced` | M:321; TI:22, 95-102; G:41, 81-82 |
| Colour words | WD14 `wd-eva02-large-tagger-v3`, threshold 0.35 | downloaded by the node on first use | `WD14Tagger\|pysssss` | G:43, 56; M:317-318 |
| Preview decoder | `taesdxl_encoder` / `taesdxl_decoder` (vae_approx) | | `VAELoader` "Tiny VAE (previews)" | G:24, 131-132 |
| Pose reader | `sdpose_wholebody_fp16.safetensors` | `Comfy-Org/SDPose` | `SDPoseKeypointExtractor`, keypoints out as text through core `PreviewAny` | BW:64, 155-161; G:202-206 |
| Detailers | `bbox/face_yolov8m.pt`, `bbox/hand_yolov8s.pt`, SAM ViT-B; embedding `SmoothNegative_Hands-neg`; hands LoRA `detailed hand focus style illustriousXL v1.1` | Comfortable catalog setups `face-detailer-kit`, `hands-illustrious`, `smooth-negative-hands` | Impact Pack `FaceDetailer` + Subpack `UltralyticsDetectorProvider` | G:179-182; DT:12-18; GPU:42 |
| Style LoRAs | Fantasy Graphite Sketch, Flat Color | catalog `style-fantasy-graphite-sketch-illustrious`, `style-flat-color-style-illustrious` | `LoraLoader` 9201-9203 chained after the checkpoint | G:147-162 |
| Edit model (Veera) | `qwen_image_edit_2511_int8_convrot`, `qwen_2.5_vl_7b_fp8_scaled`, `qwen_image_vae`, `Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16`, `qwen-image-edit-2511-multiple-angles-lora` | the nodes of Comfortable's "character-angles" starter | section 10 | V\work\edit.py:1, 13-17 |
| Upscaler (Veera) | `4x-UltraSharpV2.safetensors` | | `UpscaleModelLoader` → `ImageUpscaleWithModel` | V\work\step1_upscale.py:21-27 |

- **Node packs.**
  - comfyui-tooling-nodes (`ETN_LoadImageBase64`, `ETN_LoadMaskBase64`, `ETN_SendImageWebSocket`): install it **by
    GitHub URL** (`https://github.com/Acly/comfyui-tooling-nodes`), then restart. The registry id install "didn't
    take" (M:159; G:133-135).
  - comfyui_ipadapter_plus and comfyui-wd14-tagger (G:133-135).
  - ComfyUI-Impact-Pack and ComfyUI-Impact-Subpack (G:179-182).

  **observed / decided**
- **Checkpoints compared once,** in a pose test: NoobAI-XL 1.1, WAI-NSFW-illustrious v17 and Illustrious-XL 2.0, plus
  xinsir OpenPose. Together they took 23.5 GB and left about 10 GB of disk (M:106, 241). **measured**
- **Untested leads in cosketch's own research:**
  - Fooocus inpaint patch, marked "try-next", for an inpaint-specialised Amanatsu. Its README says distilled merges
    don't work, and whether DMD2 on top works is untested (SRC:1486).
  - BrushNet, marked "future" (SRC:1429).
  - Anima as a backbone for refines: "keep; test Anima" (`D:\Projects\Apps\cosketch-native\docs\research\MAP.md`:215,
    279). This is W2's model; cosketch never ran it.

  **decided (as research leads)**

---

## 2. Milestones and what each one measured (in date order)

| Date | Built or tested | Result | Tag | Ref |
|---|---|---|---|---|
| 11-09 | Poser-loop workflow; first GPU test on a Vast RTX 3090, ComfyUI 0.44.0, synthetic sketches | Plain img2img clean-up fails on line art. The clean-up that works is a full redraw (denoise 1.0) held by NoobAI canny; the final pass is img2img at 0.6 with NoobAI OpenPose 0.8. SAM 3D Body misreads anime arms (even with SAM 3 masks); SDPose reads them correctly. Full quality about 13 s; Turbo 3.9 s warm but unfinished at CFG 1. Stick figures are too thin to work. | measured / observed | M:30-45; BW:131-137 |
| 11-09 | Live canvas, Turbo at CFG 1.5 | Looks finished. 6.6 s an update on a power-capped 3090, plus 1.2 s to upload | measured | M:52 |
| 11-09 | First real session: 48 updates of the user's own NSFW sketches | 6.2 s of GPU plus about 2 s of network per update. Each request through the SSH tunnel to Croatia cost 0.55-1.1 s (raw round trip 290 ms). Clean-up only: 3.0 s; at 4 steps and CFG 1: 1.4 s, looking nearly the same. Plain img2img at 0.6 stays line art. Canny at 0.45, released at 50% of the steps, looked great but lost the pose. Canny drew placeholders literally (a box head became a mask or a sign). Some runs stayed uncoloured, and hair colour flickered between strokes. SDPose found a hip in only 30 of 48 runs. | measured / observed | M:60-68 |
| 11-09 | Redesign: preview 4 steps CFG 1; refine 8 steps CFG 1.5 after a 2 s pause; final pass off; scribble as the default; the image sent inside `/prompt` as base64 and returned over the websocket | Pen-up to picture 1.9-2.1 s (was 9-15 s); refine 4.1-4.4 s. The user preferred the clean-up as "not over-detailed". | measured / observed | M:69-77 |
| 11-09 | CFG 1 ignores the negative prompt (previews drew genitals the negative excluded) | Preview CFG raised to 1.5: 1.9 s of GPU against 1.3 s | measured | M:90 |
| 11-09 | "Keep the picture steady" | img2img from the last picture at denoise 0.7, with erased areas blanked, kept the figure in place. Dropped: a whole-canvas noise mask, hold 0.95, a silhouette depth hint, a weak canny | observed | M:91-96 |
| 11-09 | Raised-hand benchmark: 4 checkpoints, NoobAI vs xinsir OpenPose | No checkpoint raised the hand above the head; the best reached the chest (0.31 of image height). WAI does at pose strength 1.0 what Amanatsu and NoobAI need 1.3 for. Illustrious 2.0 was worst. xinsir was worse than NoobAI (no lift, and colours burned at 1.3). Drawing the moved limb into the line guide put the wrist within 0.01. | measured | M:105-116 |
| 11-09 | Suggestions built from the user's sketch instead of from noise | Denoise 0.75 kept 99-100% of the user's lines; 5-6 s for 2 variants | measured | M:127-132 |
| 11-09 | Portrait session: every picture built on the previous one | 36 updates followed a wrong first guess. Hair went blonde → orange and colourfulness 45 → 72. Building every update on the last from-scratch picture (the anchor) instead: drift 21.5 instead of 61, median change per update 3.6 instead of 7.6. | measured | M:135-140 |
| 11-10 | RTX 4090 (Poland, $0.45/h) | Previews 1.0-1.2 s of GPU (1.9 s on the 3090); refines 1.7 s. `fix_workflow` downloaded 21.7 GB. | measured | M:158-160 |
| 11-10 | A lone head circle with an explicit close-up tag in the prompt | A crotch close-up whatever the frame, even on the whole canvas at hold 1.0. Fix: close-up tags held back while the drawing covers under 40% of the canvas. | observed / decided | M:161-169; G:69-70 |
| 11-10 | The user's look (a 195-run session) | Scribble with the default prompt had "too much AI vibe"; canny read as "sketch refine"; Scribble plus the `sketch` tag at hold about 0.7 was the look they liked | observed | M:170-179 |
| 11-10 | Area tags and colour-coded people (regional prompts) | A head circle tagged "face" got a face, and two figures kept their own features. In one combined prompt both girls got horns. Lines beat tags, and hair colour was weak in the sketch look. | observed | M:180-191 |
| 11-10 | Detail control on one drawing (edge pixels, relative to the current refine) | 6 steps 96%, 4 steps 94%, CFG 1.0 95%. No-hatching negative 87%; "clean lineart, simple shading" 80%; both 77%; hold 0.85 82%; all with 6 steps and hold 0.8: 70%. "highly detailed, intricate details": 149%. The clean versions turned the paper cream. | measured | M:201-209 |
| 11-10 | Session 8 analysis | Bare area words (each area just "boob") gave extra breasts, a third hand, a lost face and washed-out colour. Writing "<main prompt>, <words>", merging same-word areas and using strength 1.5 fixed it; strength 1 was too weak. Cost: 1.05 s with no tags, 2.9 s with 6, 2.0 s with them merged to 4. "clean lineart" whitened the picture (brightness 0.81 → 0.87, saturation 0.28 → 0.24). A side graph without the SDXL loader unloaded the model (the next preview took 13.7 s instead of 2.5 s); with the loader nodes copied in unwired, 3.2 s. The "against glass" tags drew a framed glass pane on every seed. | measured / observed | M:226-237 |
| 11-10 | Suggestion "judges" to find lines to erase | 2 judges at hold 0.4, denoise 0.85, 6 steps, 0.4 MP: a stray zigzag kept 0%, the figure 98% (the variants at hold 0.7 kept the zigzag 87-99%). One judge, or judges at 4 steps, gave many false hits. Same time as the variants at 0.4 MP. | measured | M:269-272 |
| 11-10 | A fresh 4090 instance (60069454) | First preview about 80 s (model load plus autotune), then preview 1.9 s and refine 3.1 s | measured | M:257-261 |
| 11-10 | Veera dataset with Qwen-Image-Edit 2511 (section 10) | 43 candidates: 29 kept, 6 to look at again, 8 rejected | measured | V\README.md:47-51 |
| 11-11 | Fix an area (inpainting on the drawing) | A sketch circle labelled "hand" became 3 good waving hands in the drawing's line weight; on a render, skin-coloured hands. The first sketch-or-colour test used mean saturation (0.115), called a pale render a sketch and gave grey hands, so it became a fill-share test. | observed | M:283-291, 383 |
| 11-11 | Reference colours: WD14 tagger, then IP-Adapter | eva02-large took about 13 s a read (vit was faster but got the eyes wrong). The IP-Adapter works with Amanatsu: linear at 0.6 gave each part its reference colour and kept the pose; style transfer mixed the parts up. About 4 s a refine. With the sketch look the yellow top went red; words plus the IP-Adapter fixed the parts, but a bare mannequin sketch's pose drifted. | measured / observed | M:316-324; TI |
| 11-11 | Preview speed | 2.3 s from pen-up to picture, 1.5 s of it GPU; half resolution saved only 0.1 s | measured | M:335 |
| 11-11 | Colour and rough layers | Colour hold 0.2: at 0.3 or more the face blanked where skin was painted flat; at 0.1 the green was lost. Same-take colour changes drift blue → teal unless the flat colour is pasted into the start image. Rough hold 0.35, ending at 0.5, sets the pose without drawing the construction in (as lines, the circles became knee pads and elbow patches). | measured / observed | M:395-398; G:110-119 |
| 11-12 | Native port | The app's graphs equal graph.js's on 323 cases | measured | S:1358-1363 |
| 11-13 | Speed flags on the Malaysia 4090 | Previews 6.2 → 0.86 s of GPU. The fixes: a thread cap at the CPU quota (PyTorch had started 255 threads and the container was throttled), `--highvram`, PyTorch attention instead of ck, keeping `--fast fp16_accumulation autotune` | measured | GPU:71-81; R:84 |
| 11-13 | Tiny VAE for previews | 0.90 → 0.71 s of GPU a preview. The tunnel to Malaysia: 0.09-0.23 s a request, about 5 MB/s up | measured | S:929-933 |
| 11-13 | Autotune per image size | The first run at each new size took 1.8-2.2 s instead of 0.87-0.92 s. Fix: warm all 7 bucket sizes on connect | measured | S:879-886, 932 |
| 11-13 | Refines that "reinvent the character" | The page asked what the GPU could do only at load. After a tunnel drop every update was drawn fresh (denoise 1) and uploads went the slow way. Fix: check again on every reconnect. | observed | S:858-863 |
| 11-13 | The user's guide numbers | Canny works best at 0.65; Scribble needs 0.75 or more (below that, a fresh start with few lines lost them) | decided (user) | S:888-895; G:72-74 |
| 11-13 | Three more line guides | lineart_anime, softedge_hed and AnyTest v4 A (7.5 GB), holds 0.7 / 0.75 / 0.7. Five ControlNets at once ran the 4090 out of memory under `--highvram`, so the page calls `/free` when the guide is switched. | observed / decided | S:848-856 |
| 11-13 | The sketch look (4 rounds) | Winner: the user's prompt plus sketch tags, a no-render negative, Lineart 0.7 ending at 0.7, from noise, CFG 1.5, 8 steps (4 for previews). Fill 27% → 5%. | measured | S:838-842 |
| 11-13 | Soft painted colour | Positive + `flat color, pale colors, light blush`; negative + `colored pencil (medium), hatching (texture), traditional media, anime coloring, shiny skin, 3d, realistic`. It held from a 3-step preview to an 8-step refine on three seeds. `pastel colors` brought coloured-pencil hatching. The look is Canny 0.65 ending at 0.7, CFG 1.5, 6 refine steps. | observed / decided | S:804-812 |
| 11-13 | Redo an area of the picture (soft-mask inpainting) | Seamless, with 0 change outside the mask. An empty stomach was drawn in. "long hair" over white paper stayed white with the guide everywhere, and grew hair with the guide only near the area's lines. 2.4-4 s for 2 versions. | measured / observed | S:792-802 |
| 11-13 | One Area tool for tags and Redo | A "red hair" Redo gave 30% red; a new take with two areas, 34-36% red on two seeds. Bug: a `ConditioningSetMask` over the combined prompt replaced every area's mask. A free area around drawn hair grew a red cap (so "draw where I didn't" is on only under 5% ink). Darkness tracing filled red hair grey. Two areas made the refine 3.3-4 s (2.7 s of GPU) against 1.8 s. | measured / observed | S:776-790 |
| 11-13 | Faster Redo | A Redo had sent every area its crop touched; now only its own words and the regions that reach its box, with JPEG versions. Red hair 3.4 → 2.2 s, long hair 5.1 → 3.9 s, a hand 8.1 → 2.3 s | measured | S:768-774 |
| 11-15 | Style LoRAs | Graphite Sketch 0.9 and Flat Color 0.9 on seed 424242 (Turbo, canny 0.65): 3-4 s each warm, and the pose held in all three | measured / observed | S:180-185; G:158-162 |
| 11-15 | Detailers (4090 in Bulgaria) | The face came out clearly better (a garbled eye made whole); hands got a small cleanup, and once a yellow dot appeared on a palm. Refine 4.0 s; one face 1.9 s; two hands 3.7 s; both 5.6 s; with the hands LoRA 10.6 s (putting its weights on and off costs about 5 s a run, for no clearer hands). Guide 512 and 768 both took 3.7 s. Wall clock through the tunnel: Faces 8 s, Hands 10 s. | measured / observed | S:163-170; G:185-193 |
| 11-15 | Proportion fixer | SDPose reads a stick figure at confidence 0.55-0.8, in 1.5 s on a 4090 | measured | G:202-207; S:147-150 |
| 11-15 | Device test run (not generation) | 279 of 280 | measured | S:171-179 |
| 11-16 | Masked redraw after a warp (RTX 3090, seed 424242; mean difference, 0-255) | Unmasked: 5.4 outside, 21.2 inside, 52 on the face. Differential Diffusion through the limb mask: 1.8 outside (encoding noise), 14.4 inside, face kept. Adding OpenPose on the corrected skeleton changed nothing (1.8 / 14.7), so it is off. On the page with the GPU: 2.5 outside, colours within 0.3 levels. | measured | G:228-238; S:153-155 |
| 11-16 | Head to Rough | A construction-shape head moved to the Rough guide came out as a real face, with pose and body unchanged | observed | G:248-255 |
| 11-18 | Research session on a 4090 (Poland, $0.435/h): 15 sketches, 30 sketch-seed pairs | Normal sampling (28 steps, CFG 6): 4.35 s, line recall 95.9%, aesthetic 5.99. Turbo-off refine (20 steps, CFG 7): 3.29 s, 95.0%. DMD2 refine (8 steps, CFG 1.5): 1.45 s, 99.2%, 6.06. Preview: 0.72 s, 98.9%, 6.01. The distilled pictures are different pictures (LPIPS about 0.12 to the normal one), not degraded copies. | measured | R:27-40; S:82-85 |
| 11-18 | The same session: one change at a time | CFG 1: 0.505 s (the negative is off). NAG at CFG 1: no saving, and worse (aesthetic 5.09). Guide ending at 0.5: line recall 95.7%. No guide: 55.0%. T2I-Adapter: not faster, 81.7%. 0.5 MP: 97.3%. 2-step LoRAs lose 0.2-0.5 aesthetic. Batching: 0.709 s a picture alone, 0.639 s at 4. | measured | R:54-73, 104-105 |
| 11-18 | Takes over a growing drawing | Takes halve the change within a take (LPIPS 0.017 against 0.033), but the take's second picture jumps (0.083). A settle pass fixes it. | measured | R:112-126; S:56-59, 96-97 |
| 11-18 | Agreement among variants | 8 variants with at least 3 agreeing: 23.1% recall at 75.7% precision, against one variant's 14.7% at 55.3%. With the guide let go where nothing is drawn, 62.0% at 56.0%. | measured | R:133-148; S:93-95 |
| 11-18 | RTX 5090 (South Korea, $0.556/h) | Normal 3.38 s against 4.22 s, refine 1.15 s against 1.46 s (1.25×), only with PyTorch attention. As rented (ck attention) it was slower than the 4090. At those prices the 4090 gives slightly more pictures per dollar. | measured | R:87-100; S:98-99 |

---

## 3. Settings that worked

### 3.1 Sampling

- **The frozen workflow's samplers.** euler / simple. Full quality: 20 steps, CFG 7. Turbo (DMD2 at 0.8): 8 steps,
  CFG 1.5. A switch node picks the model, steps and CFG (BW:120-133). Previews use 3 steps at CFG 1.5 (they were 4
  until 2026-11-18) (G:51-52; S:60). **decided**
- **Fixed seed** (123456789 in the template), so that small edits don't reshuffle the picture (BW:101, 121). **decided**
- **CFG 1 ignores the negative.** Previews at CFG 1 drew what the negative excluded (M:90). R:59-60 measured it too:
  CFG 1 saves 0.21 s, and CFG 1.5 on the first step only kept about 40% of the negative's effect. **measured.** Any W1
  variant that uses DMD2 at CFG 1 loses its negative prompt, and the nude subset relies on negatives. **inferred**
- **The denoise is quantised at low step counts.** ComfyUI runs the last `steps` of `int(steps / denoise)` steps.
  "At a fixed 6 steps, 0.9 is really 1", and the suggestion run picks 6-8 steps so that the effective denoise lands on
  the slider (M:130; G:53). **observed by the project.** My worked examples: at 8 steps, 0.55 → 8/14 = 0.57,
  0.6 → 8/13 = 0.62, 0.65 → 8/12 = 0.67, 0.7 → 8/11 = 0.73. At 28 steps the error is under 0.01. **inferred**
- **Few-step distillation held the line guide better than 28 steps.** DMD2 at 8 steps reached 99.2% line recall
  against 95.9% for normal sampling at 28 steps and CFG 6, at 3× the speed, with the same aesthetic score. Normal
  sampling "never passes 96% line recall" (R:31-33, 48-52). **measured** on sketches, not on accessories.

### 3.2 Line ControlNets

- **The hold.** `ControlNetApplyAdvanced` "Hold the sketch's pose": strength 0.7, start 0, end 0.7 (BW:147). The end is
  a setting of its own, `holdEnd` (G:21; GJ:253). **decided**
- **Per-guide strengths, the user's numbers.** Canny 0.65; Scribble 0.75 (G:72-74; S:888-895). Lineart, softedge and
  AnyTest: 0.7 / 0.75 / 0.7 (S:853). **decided**
- **Looks.**
  - Digital sketch: Lineart 0.7 ending at 0.5, CFG 2 (S:836).
  - Sketch-look winner: Lineart 0.7 ending at 0.7, from noise, CFG 1.5, 8 steps (S:842).
  - Soft colour: Canny 0.65 ending at 0.7, CFG 1.5, 6 steps (S:810).

  **measured / decided**
- **Input formats, checked on the user's sketches on the 4090.**
  - lineart_anime takes **white lines on black**.
  - softedge takes white on black, blurred (radius 3, sigma 1.5).
  - AnyTest takes dark lines on white.
  - scribble takes the inverted sketch.
  - canny takes core `Canny` (0.17, 0.45) edges.

  Sources: GJ:695-712; BW:139-146. **decided.** For W1, a renderer line pass must reach the NoobAI lineart ControlNet
  as white lines on black. **inferred**
- **Lines must reach the guide black.** Coloured ink is made dark (`darkLines`) before it goes to the line guide
  (G:72; M:184, 188). **decided**
- **A loose second guide.** A second `ControlNetApplyAdvanced` after the hold at 0.35, ending at 0.5, places a figure
  without drawing its lines in (G:116-119; M:398). **observed**
- **Guide end and recall.** A guide ending at 0.5 lost 3 points of line recall against 0.7 (95.7% against 98.9%,
  R:62). With no guide, recall fell to 55% (R:63). **measured**
- **VRAM.** Five ControlNets loaded at once ran a 24 GB 4090 out of memory under `--highvram`; the page calls `/free`
  when the guide changes (S:853-854). **observed**

### 3.3 img2img from an existing picture ("takes")

- **New take:** denoise 1 from the drawing plus the guides. **Build on last:** start from the **anchor** picture (the
  take's from-scratch picture) at Change 0.7, with erased cells blanked (4 px cells grown by 6). Never build on the
  previous output (G:86-93). **decided**
- **Why: chaining drifts.** Blonde became orange over 30 updates, and colourfulness went 45 → 72. Anchored: drift 21.5
  against 61 (M:136-139). **measured**
- **Settle pass:** re-encode the first picture with the full VAE and redraw it once at Change, with the same seed,
  steps, CFG and guides. The jump to the next picture falls from 0.083 to about 0.017 LPIPS, for about 0.6 s more of
  GPU (G:94-101; S:56-59; R:119-124). **measured** in research.

### 3.4 Masked redraw (inpainting)

- **Fix (the drawing).**
  - The crop: the mask's box, padded by max(48 px, 0.6 × its longer side), at least 256 px a side, in the bucket
    shape nearest its own, scaled up to that bucket, so a small hand gets the model's full resolution (FX:5-8, 12-13,
    28-40).
  - The graph: `ETN_LoadImageBase64` and `ETN_LoadMaskBase64` → `VAEEncode` → `RepeatLatentBatch` (2 versions) →
    `SetLatentNoiseMask`; the model through `DifferentialDiffusion`; denoise ("change") 0.9 (FX:69-110; FX:22-23;
    G:54).
  - Optional scribble ControlNet at "hold", ending at 0.7 (default off) (FX:89-99).
  - The seed: the run's seed + 104729 × (round + 1) (FX:20, 101).
  - The style LoRAs go into the fix graph too, so the repainted part matches the picture (FX:112).

  **decided**
- **Soft mask and blend.** The painted mask is blurred 8 px and brightened 1.8×, so its edge reaches a little past
  what was painted (FX:17-19). Each version is blended back in pixels through the same soft mask, so the pixels
  outside it stay the drawing's (`blendFix`, FX:143-153). **decided**
- **Words.** The area's words first, then the prompt; for a sketch, the sketch tags, with colour and shading words in
  the negative (FX:24, 54-63). Sketch or colour is decided by the share of light, saturated fill pixels (max > 170,
  saturation > 0.1, at least 15% of the marks) (FX:14-16, 41-53). **decided**
- **Redo (the picture).** The picture's own refine graph, started from its crop at Change, with `SetLatentNoiseMask`
  and `DifferentialDiffusion` over the area mask, several versions in one batch, returned as JPEG (quality 95)
  (FX:119-141).
  - Result: seamless, 0 change outside the mask (S:798-802). **measured**
  - The line guide is applied with `ConditioningSetMask` only near the lines inside the area, and not at all when the
    area has none (S:795-797). Without that, a guide over blank paper keeps it blank (S:800-801; R:146-148).
    **observed / measured**
- **Heal after a warp.** `limbMask`: within 0.45 heads of each changed bone, fading over 0.3 more, through Differential
  Diffusion, with Change as the most a pixel may change. Outside the mask the difference was 1.8/255 (2.5 on the
  page), against 5.4 for an unmasked redraw (G:228-238). **measured**
- **Colour layers.** The colour image is the latent, `SetLatentNoiseMask` with 1 − colour hold where painted (blurred
  4 px), through `DifferentialDiffusion` at denoise 1; colour hold 0.2 (G:110-112). For a same-take change, the flat
  colours are pasted into the start image: a 35% pull or a mask both drifted blue → teal (G:113-115; M:395). **measured**
- **Region masks.** An area is filled, grown 12 px with round joins and blurred with sigma 6. A person's ink cells are
  grown 32 px, shrunk 16 px and blurred with sigma 8 (three box blurs) (G:397-399). A sigma-8 blur needs room: a small
  test shape read 254 at its middle (S:1321). **decided / measured**

### 3.5 Regional prompts

- **The chain.** `ETN_LoadMaskBase64` → `CLIPTextEncode` → `ConditioningSetMask` (strength 1.5) →
  `ConditioningCombine` with the base prompt, **before** the line guides (G:40, 79-80, 388-393; M:181, 188).
  **decided**
- **The text** is "<main prompt>, <words>", and areas with the same words share one mask (MaskComposite add,
  `unionMask`). Strength 1 with the prompt in front was too weak; 1.5 worked (M:228-229, 236). **measured / observed**
- **Cost.** A preview took 1.05 s with no regions, 2.9 s with 6 and 2.0 s with 4 merged (M:230). **measured**
- **Pitfall.** A `ConditioningSetMask` applied over the combined prompt replaced every area's mask, and two areas came
  to nothing (S:787). **observed**

### 3.6 IP-Adapter and tagger

- **The settings.** `IPAdapterAdvanced`: weight 0.6, `weight_type` linear, `combine_embeds` concat, start 0, end 1,
  `embeds_scaling` 'V only'. It goes on every KSampler that uses the checkpoint's model, but not on suggestions. A fix
  uses it only for colour (TI:100; G:81-82; M:323). **decided**
- **The test** (TI:16-18, 60-68, 105-108). Weights 0.4, 0.6 and 0.8, each as linear and as style transfer. The
  reference was made at 832×1216, 24 steps, CFG 6, euler_ancestral / normal, seed 777. The sketch was rendered with
  the canvas's refine settings and a prompt with no colour words. **decided**
- **The result.** Linear 0.6 gave each part its reference colour and kept the pose; style transfer mixed the parts up;
  about 4 s a refine (M:322). **measured / observed**
- **Observed here** (`TR\ipadapter\sheet.jpg`). Linear 0.6 and 0.8 carried the red jacket, yellow top and black
  thighhighs, but changed the jacket's cut and the boots. Style transfer 0.6 and 0.8 put the yellow on trousers and
  made a long red coat. The IP-Adapter carries a palette, not a design. **observed here**
- **Tagger.** WD14 eva02-large at 0.35 takes about 13 s a read; vit was faster but got the eye colour wrong (M:318).
  **measured**

### 3.7 Detailers (Impact Pack FaceDetailer, complete input set, DT:54-72)

```
guide_size 768, guide_size_for true, max_size 1024,
denoise: face 0.4, hand 0.5,
feather 5, noise_mask true, force_inpaint true,
bbox_threshold 0.5, bbox_dilation 10, bbox_crop_factor 3,
sam_detection_hint center-1, sam_dilation 0, sam_threshold 0.93, sam_bbox_expansion 0,
sam_mask_hint_threshold 0.7, sam_mask_hint_use_negative False,
drop_size 10, cycle 1, inpaint_model false, noise_mask_feather 20,
tiled_encode false, tiled_decode false
```

- **Model, prompt and sampler** are the picture's own: checkpoint, Turbo, style LoRAs and reference; prompt +
  `detailed face, detailed eyes, beautiful face` (negative + `blurry face, deformed face`) or + `detailed hands, five
  fingers, perfect hands` (negative + `bad hands, extra fingers, fused fingers, missing fingers, deformed hands`); the
  same seed, steps, CFG, sampler and scheduler (DT:20-25, 32-53, 78-101). **decided**
- **The hands LoRA** goes in at 0.8 / 0.8, after the style chain, only when switched on; it is off by default (DT:42-49).
  **decided**

### 3.8 Style LoRAs and look words

- **The chain.** `LoraLoader` 9201-9203 sit after the checkpoint (model and text encoder, each at its strength), and
  everything that took the checkpoint's model or text encoder takes the chain's end: the DMD2 LoRA, prompts, areas,
  IP-Adapter and fix. The VAE stays the checkpoint's. At most three LoRAs. Each LoRA's trigger words are added after
  the prompt once (G:147-153). **decided**
- **The run** (G:158-162). Graphite Sketch at 0.9 (words "graphite (medium), sketch, monochrome") and Flat Color at
  0.9 ("flat color"): 3-4 s each, warm; the pose held. **measured / observed**
- **Observed here** (`D:\Projects\Apps\cosketch-native\docs\design\lora-styles-2026-11-15.png`). The pose holds, but
  the hair colour and the outfit change completely between the three pictures: a blonde girl in armour, a red
  monochrome dress, a green-haired sheer dress. Only the lines constrained them. **observed here**
- **What words do.**
  - "lineart" cleans the lines further; "monochrome" gives pencil grey but adds a frame border (M:174).
  - "clean lineart" whitens the picture (M:231).
  - "pastel colors" brings coloured-pencil hatching (S:808).
  - "highly detailed, intricate details" gives 149% of the lines (M:209).

  **measured / observed**

### 3.9 Framing and prompts

- **Sizes.** Seven SDXL buckets: 768×1344, 832×1216, 896×1152, 1024×1024, 1152×896, 1216×832, 1344×768 (G:75-78). The
  input is first fitted to about 1 MP (`ResizeImageMaskNode`, "scale total pixels" 1, lanczos; BW:112-113). Sizes
  are bucketed partly because `--fast autotune` tunes each new shape (M:84; S:879-886). **decided**
- **Default prompts.** Positive: `masterpiece, best quality, amazing quality, 1girl, solo, simple background, white
  background`, pose-neutral on purpose (a leftover "standing" fought a face-down drawing). Negative: `worst quality,
  bad quality, low quality, bad anatomy, bad hands, extra limbs, missing limbs, extra fingers, fused fingers,
  signature, watermark, text` (BW:98-100). The built-in negative is always prepended to the user's words (M:154; G:71).
  **decided**

---

## 4. Inpainting evidence, mapped to W1's region pass and paste-back

| W1 element (RPT:330) | What cosketch did or measured | What it suggests (inferred unless tagged) |
|---|---|---|
| Crop and size (Inpaint Crop and Stitch at about 1024 px, guide size 1024) | Fix: pad max(48, 0.6 × side), at least 256, scaled to a 1 MP bucket (FX:28-40). FaceDetailer: crop factor 3, short side 768, max 1024. Guide 512 and 768 cost the same 3.7 s (G:191-192; DT:58-65). | Same scale. Give each accessory a crop of about 1.6-3× its box so the model sees what it is attached to. Resolution isn't the cost; sampling is. |
| Mask softness | Fix: blur 8 px, ×1.8 bright (FX:17-19). Areas: grow 12 px, sigma 6. People: sigma 8 (G:397-399). FaceDetailer: feather 5, noise_mask_feather 20 (DT:64, 69). | Grow the ID mask a few pixels and blur it. A sigma-8 blur on a small mask never reaches full white (S:1321), so blur in proportion to the mask's size. |
| Denoise 0.35-0.5 for region passes | Detailers: face 0.4 "keeps who it is", hands 0.5 "allowed to change more" (DT:20-25). Fix to replace a part: 0.9. Redo: Change (0.7 default). Heal: Change as a cap. | 0.35-0.5 matches the detailer evidence for keeping a design. 0.9 is for replacing a part, not keeping it. |
| Line art ControlNet 0.85-1.0 inside the region | Fix's optional scribble ran at "hold", ending at 0.7, off by default (FX:89-99). Redo uses the picture's own guide, masked near the area's lines (S:795-797). The heal: OpenPose added nothing when lines hold the limb (G:234-236). | Lines carry shape. cosketch never measured a region pass at 0.85-1.0, so measure it. |
| Paste-back of render pixels, harmonised with DD | `blendFix` composites in pixel space through the soft mask: outside is exact (FX:143-153). DD + `SetLatentNoiseMask` alone leaves VAE noise outside (1.8-2.5/255; G:233-238). Same-take colour: flat colours pasted into the start image, because pulling or masking drifted (G:113-115). | Decode, then composite in pixels. Use DD for the seam, not for keeping. Pasting render pixels and then running DD at low Change is cosketch's "flat colour pasted" plus "heal" recipe. |
| Prompt per region (that piece's tags only) | Fix: area words first, then the prompt (FX:54-63). Regions: "<main prompt>, <words>" at 1.5 (G:79-80). Bare words broke anatomy (M:227). A Redo sends only its own area's words (S:770-772). | Piece tags first, then the hero's identity tags. Never bare piece words, and never words for pieces outside the crop. |
| Versions per region | 2 versions per run (`RepeatLatentBatch`), new seeds via + 104729 × round (FX:20, 86, 101). Batching saves under 10% a picture (R:104-105). | N versions cost about N passes. Pick by the automatic checks rather than by eye. |
| Failure modes seen | A free area around drawn hair grew a red cap (S:787-788). A detailer put a yellow dot on a palm on one seed (G:188-189). Colours drifted without a hard paste (G:113-115). A light refine turned colours greener and grainier (G:256-260). | Region passes can add small coloured things: an invented gem is exactly the AoV failure. Use multi-seed agreement or a colour and shape check against the render crop. |

**Observed here** (`TR\layers\touchup-final.jpg`, "skirt red (same take)", the final method): with the flat red pasted
into the start image, the hair stayed blue and the jacket green, as intended. But the eyes turned from brown to red,
and red hair bows appeared that no stroke asked for. The new colour spread to other places. This is the Yue v2
failure ("a described piece transplanted into a view") in miniature: a colour or word introduced for one part shows
up on another. `TR\layers\touchup-sheet.jpg` shows the earlier blue → teal drift (M:395). **observed here**

---

## 5. Style-transfer evidence

1. **Style LoRAs, from lines only** (Graphite Sketch 0.9, Flat Color 0.9): the pose held, at 3-4 s; the design did not
   (section 3.8, observed here). In W1 the render's colours must come in through img2img or a colour-hold mask; a
   style LoRA at 0.9 over a line guide alone will repaint hair and clothes. **measured / observed here / inferred**
2. **Look words change detail density and paper colour** more than steps or CFG do (M:203-209). "Clean" words whiten
   the picture and lower saturation (M:231). Style words therefore shift colours, which a per-element colour check
   will flag. **measured**
3. **IP-Adapter**: "style transfer" mixes colours across parts; linear 0.6 keeps per-part colours but not exact cuts
   (section 3.6). An IP-Adapter is no substitute for render pixels on accessories. **measured / observed here**
4. **Qwen-Image-Edit 2511 style redraws of Veera** (section 10): anime cel (whole figure and upper body) and
   watercolour were kept; monochrome line art was "maybe", because the line drawing was scribbly and the tail lost its
   crystal blade (V\candidates\manifest.json, entries C01-C04). 3 kept and 1 maybe out of 4, at about 15 s each with
   Lightning. The user's Seedream 5.5 restyles of Yue kept 43%
   (`E:\Projects\comfortable-vastai\research_notes\Automatic character LoRA pipeline\00_local_evidence.md`,
   section 3). **measured** (the judge is not recorded).
5. **The user's own taste** is a light sketch look, not glossy painting (M:171-172, M:77). It suits a drawing aid. For
   training pictures, the style buckets are the report's decision, not cosketch's. **observed**

---

## 6. Fidelity and drift: what moved details, and what held them

| Mechanism | Evidence | What held it | Ref |
|---|---|---|---|
| Building on your own outputs | Hair blonde → orange, colourfulness 45 → 72, a wrong first guess carried for 36 updates | Always start from the anchor (the source), never from the last output | M:135-140; G:88-89 |
| Words for things not in view get drawn wherever there is room | A close-up tag turned a head circle into a crotch close-up at any frame; "full body, standing" stretched a small figure; "against glass" drew a glass pane every time; prompt words over blank paper drew an extra lower body | Hold words back unless the part is in view; keep the base prompt pose-neutral | M:79-83, 161-169, 234, 381 |
| Bare regional words | "boob" per area drew extra breasts and a third hand, and lost the face | "<main prompt>, <words>", same words merged, strength 1.5 | M:227-229 |
| One prompt for two characters | Both girls got horns | Regional prompts per person | M:183 |
| Reference colours on the wrong parts | IP-Adapter style transfer moved the yellow to trousers | Linear weight type | M:322; observed here |
| A new colour leaks | A red skirt also gave red eyes and red bows | (not fixed) | observed here, `TR\layers\touchup-final.jpg` |
| Global resampling drifts colours that weren't masked | Blue → teal with a 35% pull or a DD mask | Paste the flat colour, then build on it | G:113-115 |
| A light "tidy" refine | Warping plus a refine at denoise 0.35-0.5: colours greener and grainier; the warp alone looked cleaner | Don't refine an image that is already right | G:256-260 |
| Line guides copy what they see | A box head became a mask, a sign or "a tape"; construction circles became knee pads | Construction lines go to a loose guide (0.35, ending at 0.5) | M:66; G:248-255; M:398 |
| A pose skeleton alone doesn't move limbs | OpenPose at 1.0-1.3 never raised the hand; lines plus words did | Draw the limb into the line guide | M:105-116 |
| Detailers invent small things | A yellow dot on a palm on one seed | Several seeds; other seeds were clean | G:188-189 |
| Edits redraw neighbours (Qwen Edit) | Removing the heart redrew the wing behind it; "make it sharper" on a face crop redrew the whole picture; pose changes turned the horns into ram curls and the skirt into a leotard | Edit one thing that touches nothing else; no pose edits | V\README.md:30-45 |
| Age drift (Qwen Edit) | The surprised face had much larger eyes and read younger than the official art (E24, "maybe") | Reject it; check age read on adult heroes | V\candidates\manifest.json (E24) |
| A silent fallback in the runner | After a tunnel drop, every update was drawn from scratch, because the GPU's capabilities were asked only at load | Check the capabilities on every reconnect, and fail loudly | S:858-863 |
| A model unloaded by a side graph | The next run reloaded the model (13.7 s instead of 2.5 s) | Copy the loader nodes, unwired, into every graph (`keepLoaded`) | M:232-233; G:58-61 |

---

## 7. Speed, cost and running on Vast

### 7.1 Measured times

| GPU (instance, price) | Workload | Time | Ref |
|---|---|---|---|
| RTX 3090 (Vast, power-capped) | Poser loop at full quality / Turbo | about 13 s / 3.9 s | M:40 |
| RTX 3090 | Live Turbo update at CFG 1.5 | 6.6 s + 1.2 s upload | M:52 |
| RTX 3090 | Clean-up only / at 4 steps CFG 1 / preview | 3.0 s / 1.4 s / 1.9 s | M:63-64, 160 |
| RTX 4090 (Poland, $0.45/h) | Preview / refine | 1.0-1.2 s / 1.7 s of GPU | M:160 |
| RTX 4090 (Poland, $0.47/h, fresh) | First preview, then preview / refine | about 80 s, then 1.9 s / 3.1 s | M:261 |
| RTX 4090 (Malaysia, about $0.45/h) | Preview before and after the speed flags | 6.2 → 0.86 s; tiny VAE 0.90 → 0.71 s | GPU:71; S:929-931 |
| RTX 4090 (Bulgaria) | Refine (Turbo 8 steps); one face; two hands; both; with the hands LoRA | 4.0; 1.9; 3.7; 5.6; 10.6 s | G:189-191 |
| RTX 4090 (Poland, $0.435/h, research) | Normal 28 steps CFG 6; Turbo-off 20/7; DMD2 8/1.5; preview | 4.35; 3.29; 1.45; 0.72 s | R:31-35 |
| RTX 5090 (South Korea, $0.556/h) | Normal; refine; preview (PyTorch attention) | 3.38; 1.15; 0.60 s | R:96-97 |
| RTX 4090 (Poland, $0.42/h, current) | A take's first preview (two passes); refine, through the tunnel from Thailand | 1.7-2.1 s (1.3 s of GPU); 2.7 s | GPU:42 |
| Unknown (Veera, port 17993) | Qwen-Image-Edit 2511 int8 + Lightning, 4 steps, 1 edit, queue to download | 13.5-17.9 s (median about 15.4) | V\candidates\manifest.json |
| Same | Qwen-Image-Edit 2511 at 40 steps without Lightning | about 7 min a picture | V\README.md:37 |
| 4090 | WD14 eva02-large read; IP-Adapter refine; SDPose read | about 13 s; about 4 s; 1.5 s | M:318, 322; G:206 |

### 7.2 Fixed costs that matter for batches

- **A fresh instance's first run:** 30-80 s for model loading, plus `--fast autotune` at each new size (G:124-125;
  GPU:30).
- **Autotune:** 1.8-2.5 s extra the first time at each image shape, and forgotten on a restart (S:879-883; M:84). Use
  a fixed set of sizes and warm each one (S:884-885). **measured / decided**
- **Model unloading:** ComfyUI forgets every node not in the newest prompt and unloads the models whose loaders it
  forgot, so a graph without the loaders costs a reload (13.7 s against 2.5 s) (G:58-61; M:232-233). **measured**
- **LoRA switching:** putting the hands LoRA's weights on and off cost about 5 s a run (G:189-191). `--highvram` stops
  ComfyUI 0.44's dynamic VRAM from re-staging the models and LoRA patches on every run, about 0.6 s a preview
  (GPU:78-79). A batch with many style LoRAs should be grouped by LoRA set. **measured / inferred**
- **The tunnel:**
  - Per request: 0.55-1.1 s to Croatia (M:61), 0.09-0.23 s to Malaysia (S:933), about 0.5 s to Bulgaria (G:192).
  - Upload: about 5 MB/s (S:933).
  - Sending the image inside `/prompt` as base64 and returning pictures over the websocket cut pen-up to picture from
    9-15 s to about 2 s (M:75-76).
  - For a batch: queue many prompts so that the tunnel never idles the GPU. **inferred**
- **Batching:** 1 at a time 0.709 s, 2 → 0.651 s, 4 → 0.639 s, 8 → 0.662 s per picture. Guidance already doubles the
  batch, and the 4090 is saturated at 1 MP (R:104-105). Scale out over GPUs or time, not over batch size. **measured**

### 7.3 Host setup (GPU:71-92)

- **Thread cap:** `OMP_NUM_THREADS` and `MKL_NUM_THREADS` at the container's CPU quota. Without it PyTorch started a
  thread per host core (255) and the container was throttled: 6.2 s previews. Check
  `/sys/fs/cgroup/cpu/cpu.cfs_quota_us` (GPU:76-77).
- **Flags:** `--highvram` (−28% on Poland); `--use-pytorch-cross-attention` rather than the tuner's
  `--use-ck-attention` on hosts where ck is slower (it also breaks `torch.compile`); keep `--fast fp16_accumulation
  autotune` (fp16 accumulation is worth 12-13%) (GPU:78-87).
- **Which fix matters depends on the host,** so time a preview on every new instance (GPU:89-90; R:84-85).
- **Quote `COMFYUI_ARGS='--a --b'`.** An unescaped space makes ComfyUI start silently with the template's defaults
  (GPU:91-92).

**measured / decided**

### 7.4 Vast operations

- **Idle stops.** Comfortable auto-stops an instance after 30 idle minutes, and the page shows "Keep running" (M:248;
  S:34).
- **Restarts can fail.** A stopped instance's restart can fail with "Required resources are currently unavailable",
  because someone else rented the GPU. Cancel the queued start so it can't come up later and double-bill; the disk
  stays (M:157, 281).
- **Lost instances.** A 5090 auto-stopped when idle, and Vast refused the restart (S:102). The Bulgaria instance was
  stopped by Vast when its GPU was taken (S:161-162).
- **Offers vanish.** The Malaysia 4090 wouldn't start for about 10 minutes, and an approved offer was gone before it
  could be rented (S:845-846).
- **Disk.** Four SDXL checkpoints plus an OpenPose ControlNet: 23.5 GB, leaving about 10 GB (M:241). `fix_workflow`
  on the poser loop downloaded 21.7 GB (M:158).
- **Cost.** The research day cost about $2.2 for a 4090 for 2.7 h, a 5090 for 1.7 h and a 3080 (S:100-103).

**observed / measured**

### 7.5 Cost per picture for W1 (inferred from the measured times)

- **Base pass.** At 4.35 s per 28-step 1 MP pass on a 4090 at $0.42-0.49/h, a base pass costs about $0.0005-0.0006.
- **Region passes.** A FaceDetailer pass took 1.9 s at 8 Turbo steps. At 25-28 steps, expect about 5-7 s per region,
  assuming sampling dominates. **inferred**
- **Total.** With four region passes, about 30 s and about $0.004 a picture; with DMD2 at 8 steps, about 9 s and about
  $0.001.
- **Against Seedream.** The report puts Seedream at about $0.065 per kept picture (RPT:316). The local route is more
  than 10× cheaper even at a 43% keep rate. **inferred**

---

## 8. Tried and dropped

| Tried | Why it was dropped | Tag | Ref |
|---|---|---|---|
| Plain img2img clean-up of line art | Low denoise keeps bare lines; high denoise loses the pose | measured | M:38, 65; BW:131-132 |
| SAM 3D Body as a pose source | Misreads anime arm poses, even with SAM 3 masks; kept as a reference picture, then archived | observed | M:36, 249-252; BW:93-94 |
| Final OpenPose pass (img2img 0.6, OpenPose 0.8) | Over-details; loses hands-behind-head poses where SDPose finds no wrists | observed | M:39, 72; BW:81 |
| xinsir SDXL OpenPose | Worse than NoobAI's: no lift, and colours burned at 1.3 | measured | M:110 |
| Swapping between Illustrious-family checkpoints for pose | They share Danbooru data, so it barely matters; Illustrious 2.0 was worst | measured | M:106-109 |
| Canny as the main guide | Copies placeholders and thick strokes as black outlines; can leave the figure uncoloured. Kept at 0.65 as an option at the user's wish | observed | M:66, 144, 150 |
| Turbo at CFG 1 | Ignores the negative prompt; unfinished look | observed | M:40, 90 |
| Chaining img2img on the previous output | Drift (above) | measured | M:136-139 |
| Whole-canvas noise mask, hold 0.95, silhouette depth, weak canny (for floating details) | The figure still stretched or clipped | observed | M:92-94 |
| A stray-line check with 1 judge, or judges at 4 steps | Many false hits | observed | M:272 |
| Mean saturation as the sketch-or-colour test | A pale render read as a sketch, giving grey hands | observed | M:291 |
| "clean lineart" words for fewer lines | Whiten the picture | measured | M:231, 237 |
| Hands LoRA in the detailer | +5 s a run, no clearer hands | measured | G:189-191; DT:7-8 |
| NAG at CFG 1; T2I-Adapter; 2-step LoRAs | No time saved and worse; much weaker hold; lose 0.2-0.5 aesthetic | measured | R:61, 64, 67-73 |
| Half resolution or 0.5 MP previews | Saves about 0.1 s, or moves away from the refine | measured | M:335; R:65 |
| Rigid MLS warp for proportions | Gaps stretched: thick arms, smeared hands | observed | G:256-258 |
| Warp plus a light refine (0.35 or 0.5) | Colours greener and grainier | observed | G:258-260 |
| A 35% pull or a DD mask for same-take colour | Blue → teal drift | observed | G:113-115 |
| SDPose as a ruler for stylised results | Legs not found; a forearm read as 3 heads | observed | G:246-247 |
| IP-Adapter "style transfer" weight type | Mixes the parts' colours | observed | M:322 |
| WD14 vit tagger | Faster, but wrong eye colour | observed | M:318 |
| Reference finder (Safebooru search ranked by SDPose) | Removed at the user's request | decided (user) | M:192-200, 295-297 |
| Qwen Edit 2511: new poses, angle LoRA on official art, 40 steps without Lightning, "make it sharper" | Section 10 | measured / observed | V\README.md:30-45 |

---

## 9. What the user said looks right or wrong

- **First session:** the results were "kinda satisfying", but slow and not what they meant (M:60).
- **What they like:** the clean-up, "not over-detailed" (M:77); the final pass over-details (M:72).
- **The look they want:** the default Scribble prompt had "too much AI vibe" (painted, glossy). Canny reads as "sketch
  refine". Scribble plus the `sketch` tag at hold about 0.7 is the look they want (M:171-172). Their digital
  preference: Lineart 0.7 ending at 0.5, CFG 2 (S:836).
- **One style:** "the one style the user wants (Amanatsu Illustrious's sketch look; other models' 'sketch' prompts
  don't match it)" (S:303-304).
- **Too much detail:** the refine "adds too many lines sometimes" (M:201).
- **Suggestions:** suggestions drawn from noise "look very different from what the original sketch is" (M:127).
- **Proportions:** a mannequin limb drawn in "looks off-proportion" (M:117); their own proportions must win (M:120).
- **Placement:** "it draws in a wrong place and doesn't follow the line" (M:161). The picture "drifted off the drawing"
  (M:78).
- **Fix:** Fix was "useless", with its lines out of place, and erasing a part to get a new picture gave paper (S:794).
- **Tags:** tags felt weak, with little control (S:778). "The result doesn't look as good": the bare area words
  (M:226-227).
- **Placeholders:** their box head showed "as a tape" on the girl (G:248).
- **Colours:** fan art needs an "accurate color palette on specific part" (M:320).
- **Veera:** the user named the horn shape, the wing shape and the plated skirt as what makes her recognisable. A
  picture that gets any of them wrong is rejected (V\design-sheet.md:20-29).

These are **observed** (the user's words, as the docs record them).

---

## 10. The Veera dataset attempt (2026-11-10, archived, not in cosketch's docs)

**What it was.** A character LoRA of Veera (Arena of Valor / RoV, the "new model"), for "the Illustrious checkpoint
cosketch runs on". The candidates were made by editing the official splash art with Qwen-Image-Edit 2511 through the
Comfortable tunnel (V\README.md:1-26). The `dataset/` folder is empty, and nothing on disk shows a LoRA was trained.

**The design sheet** (V\design-sheet.md) lists every feature as "seen" or "unknown", by reference:

- **"Check these three first"** (lines 20-29): horn shape, wing shape and skirt, each with the wrong versions to
  reject: a ram's curl; ordinary bat wings with finger bones; a pleated skirt or a leotard.
- **An "Unknown" list** (line 60): the back and the horn profile.
- **A note that a concept illustration differs** (line 66), so it is not to be used as the design.

This is the per-element check list the report's "design specs" need, already written for one of the 49 heroes. It
was made from 2D art; the 3D library now covers Veera's 17 skins. **observed**

**The pipeline** (V\work):

- `step1_upscale.py`: the 800 px transparent splash is upscaled 4× with 4x-UltraSharpV2, once over white and once over
  black. Transparency is rebuilt as `alpha = 1 − (white − black)`, `colour = black / alpha` (lines 1-6, 44-49).
  **decided**
- `edit.py`: the Qwen-Image-Edit 2511 graph (lines 20-70).
  - Models: `UNETLoader` int8 convrot; `CLIPLoader` qwen_2.5_vl_7b_fp8_scaled, type qwen_image; `VAELoader`.
  - The model path: `ModelSamplingAuraFlow` shift 3.1 → `CFGNorm` 1.0 → Lightning 4-step LoRA at 1.0.
  - Prompts: `TextEncodeQwenImageEditPlus` with up to 3 reference images; the first is scaled by
    `FluxKontextImageScale`. The negative is an empty prompt with the same references.
  - `FluxKontextMultiReferenceLatentMethod` index_timestep_zero.
  - The latent: `VAEEncode` of the scaled first image, or `EmptySD3LatentImage` for a new size.
  - `KSampler` euler / simple, 4 steps, CFG 1.0, denoise 1.0.
  - For the angle LoRA: `CameraAngle` (azimuth, elevation, zoom) supplies the prompt (lines 31-37).

  **decided**
- **References.** The cutout's stray specks are removed with an alpha open (`MinFilter(9)` then `MaxFilter(17)`). The
  figure is placed on a soft grey studio backdrop and cropped into full, upper body, face and legs, at most 1280 px
  (lines 73-128). **decided**
- `step2_candidates.py` makes seven kinds of candidate (lines 1-14):
  - R: real crops of the art, no AI.
  - B: background swaps.
  - C: style redraws.
  - E: expression changes.
  - M: one small pose change.
  - A: angle LoRA.
  - D: new poses, off by default.
- **Prompt templates** (lines 33-37): KEEP = "Keep the character exactly as she is: the same pose, size and position,
  the same colours, and every detail of her horns, wings, skirt, tail and outfit unchanged." SAME and COPY are similar.
  **decided**
- **Up to 3 attempts per candidate,** with seed 1000 + 10 × index + attempt. A failed run doesn't stop the batch. Each
  candidate's row goes into `manifest.json`, with refs, prompt, seed, size, seconds and a checkerboard flag
  (lines 183-219). **decided**
- **`patterned()`** detects a fake transparency checkerboard. In an outer frame 8% of the picture wide, it looks at
  pairs of neighbouring light grey pixels and counts the share that jump by more than 12 levels. A clean picture
  measures 0.001-0.005, a checkerboard 0.04-0.12 and a faint one 0.015; the rule is more than 2000 pairs and a share
  over 0.009 (lines 123-141). **measured**

**Results** (V\candidates\manifest.json; V\README.md:28-51):

| Kind | Kept / maybe / rejected | Notes |
|---|---|---|
| R: real crops (no AI) | 8 / 0 / 0 | every shape is true |
| B: background swap | 5 / 0 / 0 | figure unchanged (observed here in `contact-sheet-keep.jpg`) |
| C: style redraw | 3 / 1 / 0 | anime cel (full and upper body) and watercolour kept. Line art "maybe": scribbly, and the tail ended in a tuft instead of the crystal blade |
| E: expression | 12 / 3 / 1 | "maybe": the wing behind the removed heart redrawn; a head turned to the front with the face redrawn; eyes much larger, reading younger. Rejected: "make it sharper" redrew the whole picture with bat wings |
| M: one pose change | 1 / 2 / 2 | legs down and arms up gave ram horns and a leotard; heart removal redrew a wing |
| A: angle LoRA | 0 / 0 / 5 | 30° turns distorted the figure; above, below and closer returned the picture unchanged |
| Total | 29 / 6 / 8 | all 29 kept pictures show the official floating pose, so the set leans to one pose |

- **Edits that left the figure alone kept its shapes:** background swaps, style redraws and expressions. New poses
  drifted: 7 of 8 standing poses drew ordinary bat wings, with plainer horns and a pleated skirt, and three prompt
  wordings made no clear difference. **measured / observed**
- **A cutout on pure white** came back with a fake checkerboard in about half the runs; a soft grey backdrop fixed it.
  **measured**
- **Time:** 40 steps without Lightning took 7 minutes against 20 s, and still drew bat wings. **measured**
- **The angle LoRA** did turn a *generated* standing figure to 45°, 90° and 180° (V\README.md:38-40). **observed**

**What it means for W3** (inferred):

- Qwen-Image-Edit 2511 keeps the design when the instruction leaves the figure alone: a style or a background.
- It reinvents the design when asked to move the body.
- A one-piece repair must not touch neighbouring pieces: the heart removal shows that an edit near a piece redraws it.
- The render crop as reference plus "change only X" is the right shape for W3. Pose or angle edits are not.
- For adult heroes, add an age-read check: the edit made the face read younger.

---

## 11. Code worth reusing (for the runner and the checks)

| What | Where | How the pipeline uses it |
|---|---|---|
| A frozen template generated from one typed description | BW:12-54 (node definitions with typed sockets), 196-225 (fails on unknown inputs, type mismatches and unconnected required inputs), 227-237 (Kahn order, cycle check), 239-280 (writes the UI and the API JSON) | W1-W3 templates as code: both formats from one source, checked before any GPU time |
| Model download links inside the template | BW:57-67 and `properties.models` at BW:250 | Comfortable's Fixer and ComfyUI's missing-models dialog fetch absent files; the runner can preflight with `check_workflow` / `fix_workflow` |
| Find nodes by class and title, not by id | G:9-11 (`start()`, `ids`); FX:75, 89 (`findNode`) | TI:74-92 edits by numeric ids ('26', '41'…), which breaks when the template changes. Address frozen templates by `_meta.title` |
| A minimal Python API runner | TI:25-46: POST `/prompt` with a `client_id`, poll `/history/{id}` every 0.4 s, raise on `status_str == 'error'`, GPU time from `execution_start` / `execution_success`, fetch `/view`. V\work\comfy.py:20-92: multipart upload to `/upload/image`, queue, wait, save every output image | Stdlib-only starting point for the batch runner |
| Images inside the prompt, pictures out over the websocket | G:34-35; `ETN_LoadImageBase64`, `ETN_LoadMaskBase64`, `ETN_SendImageWebSocket` | No upload round trip per job; masks travel as base64 |
| Defeat ComfyUI's cache | `resend: Date.now()` on the sender (G:34, 58; M:274, 279) | Repeating a job (same inputs, new check) still returns its picture |
| Keep models loaded across different graphs | `keepLoaded`: the loader nodes copied in unwired (G:58-61; M:233, 238) | Mixed region, tagger or check graphs don't unload the checkpoint |
| Region pass | FX:28-40 (crop), FX:69-118 (graph), FX:129-141 (Redo on the picture), FX:143-153 (blend) | A W1 region pass as a pure function: crop, DD + noise mask, N versions, pixel composite |
| FaceDetailer passes with the picture's own model and prompt | DT:35-76 (`detailPasses`), 89-101 (`addDetailers`) | The Impact-detailer variant of the region pass; swap the detector for the ID-mask SEGS |
| Line-guide input formats | GJ:695-712 | Feed renderer line passes in the format each NoobAI ControlNet expects |
| Agreement among variants as a confidence | R:133-148; S:55-56 (agreed lines: at least 3 of 8, never fewer than 2); G:446-451 | A per-element check: a hairpin "exists" only if most seeds draw it in the same place; a detail drawn by one seed is an invention |
| Judges at low hold to find lines the model won't keep | M:269-272; G:53, 417-418 | Inverse check: what a loosely held redraw leaves out is probably not supported by the design |
| Checkerboard detector | V\work\step2_candidates.py:123-141 | Reject edit outputs with fake transparency |
| Alpha from white and black upscales | V\work\step1_upscale.py:44-49 | Rebuild render cutouts after any upscale |
| Per-candidate manifest with verdict and reason | V\candidates\manifest.json; V\work\step2_candidates.py:209-217 | The review program's record format |
| Replay from `/history` | M:135, 141, 240: same seed, the sender swapped for PreviewImage; deterministic | Re-run any training picture exactly; registration within 1-2 px matters |
| Timing from `/history` messages | M:275 | Per-job GPU time even while others use the GPU |

---

## 12. Reuse, change, avoid (recommendations; all inferred unless marked)

**Reuse**

1. **The anchor rule.** Every restyle and every region pass starts from the render (or from the one accepted base
   picture), never from another output. Measured drift without it: M:136-139.
2. **The region-pass recipe** from `fix.js` and `detail.js`: crop with context, scaled to a bucket; a soft mask;
   `SetLatentNoiseMask` + `DifferentialDiffusion`; the picture's own model, LoRAs and seed; then **a pixel composite
   through the same mask**. Outside the mask, DD alone leaves 1.8-2.5/255 of VAE noise (G:233-238), and the composite
   leaves 0.
3. **Prompt discipline** (cosketch reached the same rule as the report's visibility rule):
   - Piece tags first, then the hero's identity tags.
   - Never bare piece words, and no words for pieces outside the crop or view.
   - Merge same-word regions at strength 1.5.
   - Keep the base prompt pose-neutral.
4. **Frozen templates built by code,** with model URLs in node properties, nodes found by title, a capability check
   before every batch and after every reconnect, `resend` on senders and `keepLoaded` on side graphs.
5. **Vast throughput hygiene:**
   - Time a preview on every new host.
   - Set the thread cap, `--highvram`, the attention choice and `--fast`.
   - Use fixed bucket sizes, warmed.
   - Group jobs by LoRA set.
   - Queue deep, and don't rely on batch size.
6. **Multi-seed agreement as an automatic check** for invented details (R:144-145).
7. **The Veera assets:** the design sheet's "check these three first" format, the checkerboard detector, the grey
   backdrop for edit models, and the manifest with a verdict and a reason.

**Change**

1. **Denoise and steps.** At 25-28 steps the denoise quantisation is negligible. If DMD2 is used for speed, pick
   (steps, denoise) pairs whose `steps / int(steps / denoise)` is the value you want (3.1). Keep CFG ≥ 1.5, or the
   negative is off (R:59-60).
2. **Consider DMD2 8 steps at CFG 1.5 as an A/B arm for W1.** It held line guides better than 28-step sampling (99.2%
   against 95.9% line recall, 3× faster, R:31-33). Nobody has measured its effect on accessory fidelity.
3. **Line passes reach lineart_anime as white lines on black** (GJ:700). Coloured lines are made dark first (G:72).
4. **Detailers target accessories by ID mask, not by detector.** cosketch's face and hand detectors can't find a
   hairpin. Its settings (DT:54-72) are a start; the report's ControlNet-SEGS addition was never tested in cosketch.
5. **Style LoRAs:** test strengths per LoRA with the render's colours in play. At 0.9 over a line guide alone, they
   repainted hair and clothes (section 3.8).

**Avoid**

1. Chaining outputs; "tidy" low-denoise refines of an accepted picture (colour shift, G:258-260).
2. IP-Adapter "style transfer" when colours must stay on their parts. The IP-Adapter in general does not carry a
   design (section 3.6).
3. Qwen-Image-Edit pose or angle edits, whole-picture "sharpen" requests, and one-piece edits next to other pieces
   (section 10).
4. The hands LoRA in detailers (5 s a run, no gain, G:189-191).
5. Loading five or more ControlNets at once on a 24 GB card under `--highvram` (S:853-854).
6. SDPose as a measuring tool on stylised outputs (G:246-247).

---

## 13. What does not transfer

- **Device tests and pen latency.** The 279/280 tablet run (S:171-179) and the latency record (S:603-727) are about the
  drawing app, not about pictures.
- **Live-preview tricks:** previews while drawing, the tiny VAE for previews, pen-up interrupts, step previews, the 3-
  or 4-step preview settings (S:870-886, 900-909, 925-939; G:51).
- **The user's sketch-look taste** (fill %, the `sketch` tag, Soft colour). It suits a drawing aid. Training pictures
  need fidelity to the render, with style buckets chosen for coverage.
- **Sketch-specific thresholds.** The suggestion keep-out (9 px), group sizes (80 px), judge thresholds, the
  sketch-or-colour fill test, and Canny 0.65 / Scribble 0.75 holds were all tuned on sparse hand lines, not renders.
- **The poser loop:** SAM 3D Body, the mannequin, the Safebooru reference finder, and the raised-hand pose benchmark
  (it compared checkpoints on pose, not on design fidelity).
- **Proportion-fixer specifics** (bone maps, head-unit presets). Only its masked "heal" recipe transfers.
- **The native app's Kotlin port.** It is the same graphs as graph.js, for the tablet.

---

## 14. Open questions

1. Which Amanatsu does the user mean by "V2"? cosketch only ever ran `amanatsuIllustrious_v11.safetensors`, from their
   HF repo `Unzanezx/ananmatsu_v2`.
2. Does DMD2 (8 steps, CFG 1.5) keep accessories as well as 25-28-step sampling on renders? It kept sketch lines
   better (R:31-33), but accessories were never measured.
3. How do NoobAI lineart and depth ControlNets behave on dense renderer passes, at the report's 0.5-0.7 line strength
   and 0.3-0.5 depth? cosketch tuned on sparse sketches and never ran depth on a real GPU.
4. A region pass with line art at 0.85-1.0 inside the crop: does it hold a hairpin's shape at denoise 0.35-0.5, or does
   it need render-pixel paste-back every time?
5. Who judged the Veera verdicts, the agent or the user? The README and manifest don't say. And was a Veera LoRA ever
   trained? `dataset/` is empty.
6. Which GPU ran the Veera edits (tunnel port 17993, about 15 s an edit)? It isn't recorded.
7. With `--highvram`, what does switching style LoRAs between jobs cost? It was measured once without the comparison:
   about 5 s for the hands LoRA on the Bulgaria host.
8. The colour leak observed here (a red skirt also made red eyes and bows): does it happen with render img2img at
   0.55-0.7, and does a per-element colour check catch it?
9. Should the Veera design sheet seed the hero-spec format for all 49 heroes? It was written from 2D splash art; the
   3D library has 17 Veera skins.
