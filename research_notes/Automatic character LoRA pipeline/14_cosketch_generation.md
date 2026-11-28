# 14. cosketch's generation graphs: what the LoRA pipeline can reuse, change or avoid

Read on 2026-11-26 from `D:\Projects\Apps\cosketch-native`, the working tree. The last commit is `64e687d` of
2026-11-15. The work of 2026-11-16 to 11-19 is not committed: `pc/web/detail.js`, `proportion.js`, `comfortable.js`,
`docs/research/` and `tools/research/`. The older copy, `E:\Projects\cosketch`, is an empty folder now, so nothing was
read there.

Nothing in cosketch was built, run or changed, and no GPU was rented. There was one outside lookup: the Hugging Face
API for the Amanatsu mirror (its file list, a file size and a sha256).

**Labels**, as cosketch's own docs use them:
- **[measured]**: a number from a run, with its source.
- **[observed]**: seen in a run, a picture or a file, but not measured (often a single case).
- **[decided]**: a default or rule the project chose, with its recorded reason where there is one.
- **[inferred]**: my reading for the LoRA pipeline. Nobody has tested it.

**What the measurements cover.** Unless a line says otherwise, cosketch's numbers come from:
- rented RTX 4090s on Vast.ai, with ComfyUI 0.44, PyTorch 2.10 and CUDA 12.8;
- pictures of about 1 MP in one of seven SDXL buckets;
- Amanatsu v1.1 with the DMD2 LoRA at 8 steps, CFG 1.5 and euler/simple;
- the user's own sketches, or the research set of 15 sketches.

None of it was measured on 3D renders.

---

## 0. Short answer

1. **The checkpoint.** "ananmatsu SDXL V2" is the name of a Hugging Face repository, not a version of the model.
   - The mirror `Unzanezx/ananmatsu_v2` holds `amanatsuIllustrious_v11.safetensors`, which is Amanatsu (Illustrious)
     **v1.1**. Its size is 6,938,042,568 bytes and its sha256 starts `0842c2a1`.
   - cosketch uses that same file everywhere. **[observed: HF API 2026-11-26; `pc/workflows/poser-loop.api.json` node 4]**
   - The author has also released a real Amanatsu v2, said to be "more sensitive to artist tags". cosketch has never
     run it. **[observed: `docs/research/sources/backbones.md:62-63`]**
   - The report already says v1.1. Keep it, and pin the hash.
2. **How a picture is made.** A take's first picture is a **full redraw from noise** (denoise 1), held by a NoobAI line
   ControlNet at 0.65-0.75 until 0.7 of the steps. Later updates are img2img at 0.7 from that first picture, still
   held by the guide.
   - Plain img2img without a guide failed on line art. **[observed: `docs/LESSONS.md:12-13`, `pc/README.md:506`]**
   - Measured line fidelity at 1 MP, with Lineart at 0.7 until 0.7 **[measured: `docs/research/RESULTS.md:29-35, 63`]**:
     - DMD2 at 8 steps: 99.2% line recall within 4 px;
     - normal sampling at 28 steps, CFG 6: 95.9%;
     - no guide: 55%.
3. **Inpainting.** The piece to reuse is the PC page's **Redo**: `pc/web/fix.js:119-153` with
   `pc/web/app.js:1787-1881`.
   - It crops around the mask: 60% context, at least 48 px of padding, at least 256 px a side, snapped to an SDXL
     bucket.
   - It reuses the picture's own full graph: prompt, LoRAs and line guide.
   - It starts from the picture's pixels and runs `SetLatentNoiseMask` with `DifferentialDiffusion` over a soft mask
     (grown 12 px, blurred 6 px).
   - It makes 2 versions in one batch and blends each back at the picture's resolution through the same mask.
   - Result: no seam and **zero change outside the mask** (it is a pixel composite). 2.2-3.9 s for 2 versions on a 4090,
     wall clock. **[measured: `pc/README.md:410-421`, `docs/STATUS.md:768-802`]**
4. **A seam band.** `addHeal` / `limbMask` in `pc/web/proportion.js:253-320` is the template for a band along a seam.
   - The mask is 1 within 0.45 heads of each moved bone and fades over 0.3 heads more (a cosine), times a maximum
     change of 0.7. It runs with Differential Diffusion at denoise 1.
   - Mean change outside the band was 1.8/255, which is VAE noise, and the face was kept. Redrawing the whole picture at
     0.7 instead changed the face by 52/255. **[measured: `docs/GENERATION.md:228-238`]**
5. **Colour hold.** cosketch can start a picture from flat colour paint, and the renderer's flat-colour pass is the
   same kind of input.
   - The start image is the flat colours. The mask is `1 - 0.2` (grey 204) where painted and 255 elsewhere, blurred
     4 px, through `SetLatentNoiseMask` and `DifferentialDiffusion`, at denoise 1, with the line guide on.
   - A hold of 0.2 kept the colours where they were painted. At 0.1 a green jacket went teal. At 0.3 and up, faces
     painted flat came out blank. **[measured on one sheet: `pc/README.md:312-314`, `graph.js:667-694`]**
   - This is a W1 arm the report does not have yet. **[inferred]**
6. **Detail passes.** The Impact Pack FaceDetailer settings are in `pc/web/detail.js:54-72`: guide 768, max 1024,
   crop factor 3, feather 5, noise-mask feather 20, denoise 0.4 for faces and 0.5 for hands.
   - Cost on a 4090: a face 1.9 s, two hands 3.7 s. **[measured]**
   - Faces came out clearly better. Hands changed little, and once a hand pass **invented a yellow dot** on a palm.
     **[observed: `docs/design/detailers-2026-11-15.png`]**
7. **Style.** Three ways, each tested in a small way:
   - Up to three style LoRAs (`LoraLoader` with model and CLIP at the same strength, 0.8 by default), with their
     trigger words added.
   - "Sketch look" word sets, scored with a paper/ink/fill measure.
   - The NoobAI IP-Adapter (`noob_ipa_mark1`, "linear", 0.6). Its "style transfer" weight type **mixed colours across
     parts**. **[observed: `pc/README.md:393`]**
   - No artist tags were tried, and no style reference images were tried.
8. **Regional prompts.** Per-region prompts come from masks: `ConditioningSetMask`, with the region's words first,
   the main prompt masked to outside the regions, and `MaskComposite` multiply for intersections.
   - They kept two described characters' attributes apart, where one shared prompt mixed them. **[observed:
     `pc/README.md:430-432`]**
   - That is the same failure as v2's transplanted accessories. **[inferred]**
9. **The ControlNet window inside img2img.** cosketch documented that `start_percent` and `end_percent` sit on the
   model's full noise schedule. From that I computed what W1's own settings would do at 28 steps, denoise 0.6, with the
   simple scheduler **[inferred, computed]**:
   - a line guide ending at 0.6 holds only **10 of 28 steps**;
   - one ending at 0.75 holds 17;
   - a depth guide ending at 0.5 holds **5**.

   The table is in section 6.2.
10. **Ready-made tooling.** `tools/research/runner.py` is a working ComfyUI API runner: websocket, inline base64
    images, nonce on the senders, timings per node. `tools/research/metrics.py` scores line recall (XDoG, skeleton,
    distance transform), chamfer distance, LPIPS, SSIM, colour difference in Lab, CLIP-T and aesthetic score. Both can
    be lifted almost as they are.
11. **Speed.** At 1 MP with one ControlNet:

    | GPU | DMD2, 8 steps | 28 steps, CFG 6 |
    |---|---|---|
    | RTX 4090 | 1.45 s | 4.35 s |
    | RTX 5090 (PyTorch attention, `--highvram`) | 1.15 s | 3.38 s |

    **[measured: `docs/research/RESULTS.md:29-35, 92-98`]** The instance's flags mattered more than the graph: one host
    went from 6.2 s to 0.86 s a preview.
12. **What not to copy.** The live-drawing machinery:
    - takes and anchors;
    - framing to the ink;
    - previews through the tiny VAE;
    - the scribble, canny and AnyTest guides for renders;
    - the hands LoRA, NAG, the T2I-Adapter and `torch.compile`;
    - whole-picture "tidy" img2img at 0.35-0.5, which turned the colours greener and grainier.

---

## 1. Models, files and node packs

| Role | File, as cosketch names it | Where it comes from | Comfortable `catalog.json` id | Label |
|---|---|---|---|---|
| Checkpoint | `amanatsuIllustrious_v11.safetensors` (6,938,042,568 bytes; LFS sha256 `0842c2a1d8b8982d042169a8646fe675c4be7ff3374d5b32c775beda71ded935`) | The user's library; Hugging Face mirror `Unzanezx/ananmatsu_v2` (third-party, created 2026-04-19, licence "unknown"; it also holds `anima_baseV10.safetensors` and a few LoRAs). Original: Amanatsu (Illustrious) by Ikena, Civitai 1325426 ([CivArchive v1.1](https://civarchive.com/models/1325426?modelVersionId=1496755)), Tensor.art 865321207942145999 | none: no Amanatsu entry in `catalog/catalog.json` | observed (HF API 2026-11-26; `docs/GPU.md:53`; `docs/research/README.md:21`; `backbones.md:54-67`; `eval-device.md:1038-1045`) |
| Speed LoRA | `dmd2_sdxl_4step_lora.safetensors`, `LoraLoaderModelOnly` at 0.8 | `tianweiy/DMD2` | `dmd2-sdxl` (Civitai 1820705) | decided (`poser-loop.api.json` node 10) |
| Line guide (default on the PC page) | `noob_sdxl_controlnet_canny.fp16.safetensors` + core `Canny` (0.17 / 0.45) | `Eugeoter/noob-sdxl-controlnet-canny` | `noob-controlnets` | decided (`index.html:291`; `app.js:3562`) |
| Line guide | `noob_sdxl_controlnet_lineart_anime.fp16.safetensors`, fed white lines on black | `Eugeoter/noob-sdxl-controlnet-lineart_anime` | `noob-controlnets` | decided (`graph.js:699-703`) |
| Line guide | `noob_sdxl_controlnet_scribble_pidinet.fp16.safetensors` | Eugeoter | not found in the catalog | decided (workflow node 22) |
| Line guide | `noob_sdxl_controlnet_softedge_hed.fp16.safetensors` (inverted, blurred radius 3, sigma 1.5) | Eugeoter | not found | decided |
| Line guide | `CN-anytest4_illustrious2_A.safetensors`, fed plain (dark lines on white) | `2vXpSwA7/iroiro-lora`, `test_controlnet2/` | not found | decided |
| Depth / normal / pose guide (3D layer) | any ControlNet whose name says depth, openpose (or pose) or normal; the test cases use placeholder names | catalog: `noob_sdxl_controlnet_depth.fp16.safetensors` (Eugeoter); `openpose_noob.safetensors` (`Laxhar/noob_openpose`) | `noob-controlnets`, `noob-openpose` | observed: **never run on a real GPU** (`docs/MODELS.md:98-99`) |
| IP-Adapter | `ipadapter/noob_ipa_mark1.safetensors` (1.4 GB) + `clip_vision/CLIP-ViT-bigG-14-laion2B-39B-b160k.safetensors` (3.7 GB; `h94/IP-Adapter` `sdxl_models/image_encoder/model.safetensors`, renamed) | Civitai 1000401 | not in the catalog. The catalog's `ipadapter-sdxl` is a different pair: `ip-adapter-plus_sdxl_vit-h` + ViT-H | observed (`docs/GPU.md:57-59`; `pc/README.md:401`) |
| Tiny VAE (previews only) | `vae_approx/taesdxl_encoder.safetensors`, `taesdxl_decoder.safetensors` | `madebyollin/taesdxl` | not found | decided |
| Tagger | `wd-eva02-large-tagger-v3`, through `WD14Tagger|pysssss` (the model downloads on first use) | comfyui-wd14-tagger | | decided (`ref.js:18, 59-68`) |
| Detectors (FaceDetailer) | `ultralytics/bbox/face_yolov8m.pt`, `bbox/hand_yolov8s.pt`, `segm/person_yolov8m-seg.pt`, `sams/sam_vit_b_01ec64.pth` | `Bingsu/adetailer`; `ybelkada/segment-anything` | `face-detailer-kit` (adds Impact Pack + Subpack) | observed |
| Hands LoRA (off by default) | `detailed hand focus style illustriousXL v1.1.safetensors` (456 MB), 0.8 | Civitai 2212079 | `hands-illustrious` | decided (`detail.js:17`) |
| Hands negative | `embeddings/SmoothNegative_Hands-neg.safetensors`, used as `embedding:SmoothNegative_Hands-neg` | Civitai 1668031 | `smooth-negative-hands` | decided (`detail.js:18`) |
| Style LoRAs actually run | `GraphiteSketch_v4_Buns.safetensors` (range 0.5-1.0), `illustrious_flat_color_v2.safetensors` (range 0.6-1.0) | Civitai 2582455, 1311848 | `style-fantasy-graphite-sketch-illustrious`, `style-flat-color-style-illustrious` | measured, one sheet (`docs/GENERATION.md:158-162`) |
| Pose reader | `sdpose_wholebody_fp16.safetensors` (`SDPoseKeypointExtractor`, `PreviewAny`) | | | observed: it read stick figures, but not line-art pictures |
| Inpaint ControlNet, **not used by cosketch** | `controlnet/NoobAI_Inpainting_ControlNet.safetensors` | `Wenaka/NoobAI_XL_Inpainting_ControlNet_Full` | `noob-inpaint` | observed in the catalog only |

**Node packs** cosketch needs **[observed: `docs/GENERATION.md:129-135`, `docs/GPU.md:64-67`]**:
- **comfyui-tooling-nodes** by Acly: `ETN_LoadImageBase64`, `ETN_LoadMaskBase64`, `ETN_SendImageWebSocket`. Install it
  by its GitHub URL, because the registry id did not install.
- **comfyui_ipadapter_plus**: `IPAdapterModelLoader`, `IPAdapterAdvanced`.
- **comfyui-wd14-tagger**.
- **ComfyUI-Impact-Pack** and **Impact-Subpack**: `FaceDetailer`, `UltralyticsDetectorProvider`.
- Everything else is core: `CheckpointLoaderSimple`, `LoraLoader`, `LoraLoaderModelOnly`, `CLIPTextEncode`,
  `ResizeImageMaskNode`, `VAEEncode`, `VAEDecode`, `ImageInvert`, `ImageBlur`, `Canny`, `ControlNetLoader`,
  `ControlNetApplyAdvanced`, `KSampler`, `KSamplerAdvanced` (research only), `RepeatLatentBatch`, `SetLatentNoiseMask`,
  `DifferentialDiffusion`, `ConditioningSetMask`, `ConditioningCombine`, `MaskComposite`, `InvertMask`,
  `ComfySwitchNode`, `PrimitiveBoolean`, `PrimitiveInt`, `PrimitiveFloat`, `SaveImageWebsocket`, `PreviewImage`,
  `PreviewAny`, `VAELoader`.
- Not used: Inpaint Crop and Stitch (cosketch crops and stitches in its own client), BrushNet, the Fooocus inpaint
  patch, Anima, Qwen edit models.

---

## 2. The base workflow and how graphs are built

### 2.1 `pc/workflows/poser-loop.api.json`, the nodes that still run

| Node | Class | Title | Settings |
|---|---|---|---|
| 2 | `LoadImage` (replaced by `ETN_LoadImageBase64` at run time) | Your sketch | |
| 3 | `ResizeImageMaskNode` | Fit to about 1 megapixel | `scale total pixels`, 1 MP, lanczos |
| 4 | `CheckpointLoaderSimple` | Amanatsu Illustrious | `amanatsuIllustrious_v11.safetensors` |
| 5 | `CLIPTextEncode` | Positive | default text: `masterpiece, best quality, amazing quality, 1girl, solo, simple background, white background` |
| 6 | `CLIPTextEncode` | Negative (built in, always sent) | `worst quality, bad quality, low quality, bad anatomy, bad hands, extra limbs, missing limbs, extra fingers, fused fingers, signature, watermark, text` |
| 7 | `VAEEncode` | Sketch to latent | |
| 8, 11-17 | `PrimitiveBoolean` / `PrimitiveInt` / `PrimitiveFloat` + `ComfySwitchNode` | Turbo switch | Turbo off: 20 steps, CFG 7. Turbo on: DMD2, 8 steps, CFG 1.5 |
| 9 | `PrimitiveInt` | Seed | fixed |
| 10 | `LoraLoaderModelOnly` | DMD2 speed LoRA | `dmd2_sdxl_4step_lora.safetensors`, 0.8 |
| 18-24 | `PrimitiveBoolean`, `Canny` (0.17 / 0.45), `ImageInvert`, two `ControlNetLoader`, two switches | Line guide | scribble or canny |
| 25 | `ControlNetApplyAdvanced` | Hold the sketch's pose | 0.7, 0 to 0.7; the page writes each guide's own hold |
| 26 | `KSampler` | Clean-up pass | **euler / simple**, denoise 1 |
| 27 | `VAEDecode` | | |

Nodes 28-45 are pruned or left unwired before sending: SDPose, SAM 3.1, SAM 3D Body, the OpenPose "final pass" at 0.6,
`ImageCompare` and `SaveImage` **[decided: `docs/GENERATION.md:27-28`, `graph.js:259-264`]**. The final pass was
dropped because it "over-detailed and lost poses" **[observed: `docs/LESSONS.md:14-15`]**.

### 2.2 How a graph is built (a pattern for frozen templates)

- **One base API workflow, nodes found by role.** Nodes are found by class plus a title prefix (`graph.js:116-151`,
  `findIds`; `Graph.kt:117-146`). The checkpoint is "the `CheckpointLoaderSimple` whose title starts with Amanatsu".
  **[decided]**
- **Additions take string ids in reserved ranges** **[decided: `docs/GENERATION.md:30-45`]**:

  | Ids | What |
  |---|---|
  | 9001 | sender |
  | 9002-9003 | start image |
  | 9030-9041 | Fix |
  | 9050-9053 | Redo |
  | 9070-9076… | area masks |
  | 9201-9203 | style LoRAs |
  | 9301-9325 | detailers |
  | `COL1-5`, `RGH1-6`, `TD1-4`, `LG1-3`, `IPA1-4`, `PF1-5` | colour, rough, 3D, line guide, IP-Adapter, heal |

- **Pure builder functions.** `buildGraph(base, ids, options)` (`graph.js:219-302`) copies the base, rewires it and
  deletes what isn't used. Hooks such as `ipa`, `regions` and `threeD` add their subgraphs (`graph.js:234-258`).
- **Golden tests.** `android/app/src/test/resources/graph-cases.json` holds 32 drawing graphs, 5 Fix graphs, suggestion
  graphs, 305 frames and more, as graph.js built them. JVM `GraphTest` and `FixTest` require the Kotlin port to be
  byte-identical (`docs/GENERATION.md:296-301`). `tools/test/pc-checks.mjs` checks every `FaceDetailer` input against
  the GPU's `/object_info/FaceDetailer` (`docs/GENERATION.md:183-184`). **[observed]**
- **Cache busting.** A repeated identical prompt sends no picture, because ComfyUI caches the sender. Every sender
  gets an extra `resend: Date.now()` input, which is part of the cache key, so the cached picture is sent again at no
  GPU cost (`graph.js:271-273`; `pc/README.md:467`). The research runner also nudges the fit node's megapixels by a
  millionth, which forces a real re-run for timing (`runner.py:46-61`). **[observed]**
- **Keeping models loaded.** ComfyUI drops every node that is not in the newest prompt, and unloads models whose
  loaders it dropped. So side runs carry the main graph's loader nodes, unwired (`keepLoaded`, `app.js:4407-4411`;
  `loaderNodes`, `graph.js:533`).
  - Without them, the next preview took **13.7 s instead of 2.5 s**. **[measured, 2026-11-10: `docs/GENERATION.md:58-61`]**
- **Freeing VRAM.** Between ControlNet switches, POST `/free {unload_models: true, free_memory: true}`
  (`tools/gen-speed/guides.mjs:45`). Five ControlNets at once ran a 4090 out of memory under `--highvram`.
  **[observed: `docs/STATUS.md:853-854`]**

### 2.3 How a graph is sent and the pictures collected

- **The PC page** (`app.js:4503-4515`, `4638-4692`):
  - It opens a websocket with its own client id, then POSTs `/prompt {prompt, client_id, extra_data: {preview_method:
    'none' | 'taesd'}}`.
  - Messages that arrive before the POST answers are kept and replayed. Other prompts' messages are dropped.
  - `execution_start` and `execution_success` timestamps give the GPU time.
  - Binary frames are pictures: 4 bytes of type (1 = image), 4 bytes of format (1 JPEG, 2 PNG), then the image. They
    are sorted to their sender node by the last `executing` message.
  - Cancelling: `/interrupt {prompt_id}`, and `/queue {delete: [id]}` if the run hasn't started.
  - The fallback without tooling-nodes is `SaveImageWebsocket` (core), or `PreviewImage` fetched through `/view`.
    **[observed]**
- **The native app** (`android/.../gen/Comfy.kt:92-219`) does the same in Kotlin: `caps()` through `/object_info`,
  `run`, a multipart `upload` to `cosketch/`, `history`, `cancel`.
  - Images go inline as base64: sketches as lossless WebP, the start image as WebP 85, colour layers as WebP 90, masks
    as PNG (`Generator.kt:98, 281, 330-342, 503-504`). **[observed]**
- **The research runner** (`tools/research/runner.py`) runs **on the GPU box**, because node times taken over the SSH
  tunnel round to the round trip (about 90-213 ms). **[observed: `docs/LESSONS.md:386-387`]**
  - It uses aiohttp, a websocket, and placeholders `@SKETCH@`, `@START@`, `@FREE@` filled per job.
  - It runs warm-up and timed runs, then one PNG per seed.
  - It logs totals, queue time, time per node, time per step, the first latent glimpse and the container's CPU
    throttling counters (cgroup `cpu.stat`). **[observed]**
- **Keep with provenance** (`comfortable.js:540-622`). A kept PNG carries ComfyUI's own `prompt` iTXt chunk with the
  full graph (strings over 1,500 characters replaced) and a `cosketch` JSON chunk (seed, prompt, negative, LoRAs,
  frame). It is uploaded with ComfyUI's `/upload/image` (`type=output`, subfolder `cosketch`), where Comfortable's
  gallery shows it. **[observed]**
- **Comfortable's API as cosketch uses it**, through ComfyUI at `/comfortable/api/` (`comfortable.js:9, 136-212`):

  | Endpoint | Use |
  |---|---|
  | `fix/plan` | given a workflow, the missing models and node packs ("every loader carries its download link") |
  | `fix/apply` | install what `fix/plan` found |
  | `catalog/plan`, `catalog/install`, `catalog/progress` | install catalog packs and watch them |
  | `comfy/free`, `comfy/interrupt`, `comfy/restart` | memory, the running job, ComfyUI itself |
  | `autostop`, `autostop/snooze` | the idle auto-stop |
  | `system`, `library`, `catalog`, `gallery…` | the GPU, the installed models, the gallery |

  **[observed]**

---

## 3. The generation modes

### 3.1 Sketch to picture: a full redraw held by a line ControlNet (the nearest analogue to W1)

- **Graph.** The base above, with `ETN_LoadImageBase64` for the sketch. The sketch is cropped to the ink and snapped to
  one of 7 buckets: 768×1344, 832×1216, 896×1152, 1024², 1152×896, 1216×832, 1344×768 (`graph.js:44, 84-112`). It
  goes to `VAEEncode` only for its size. The `KSampler` runs at denoise 1.
- **Run settings.**

  | Run | Steps | CFG | Picture |
  |---|---|---|---|
  | Preview (Turbo forced) | 3 on the PC page, 4 in the app (`index.html:325`) | 1.5 | JPEG |
  | Refine, Turbo | 8 | 1.5 | PNG |
  | Refine, Turbo off | 20 | 7 | PNG |

  **[decided: `docs/GENERATION.md:51-52`]**
- **Why the guide.**
  - Without a guide, a 4-step picture keeps 55% of the sketch's lines; with Lineart at 0.7 until 0.7 it keeps 98.9%.
    **[measured: `RESULTS.md:58, 63`]**
  - Plain img2img: "at denoise 0.55 a line sketch stays line art, and at 0.8 the pose is lost". **[observed:
    `pc/README.md:506`]**
  - Starting from the sketch at 0.7 or 0.85 "keeps exactly what's drawn and adds little: right for 'only clean up my
    lines', not for 'finish my sketch'". **[measured, paper/ink/fill: `docs/SKETCH-LOOK.md:86-100`]**
- **The ladder** (RTX 4090, 15 sketches, 30 sketch-and-seed pairs, Lineart at 0.7 until 0.7)
  **[measured: `RESULTS.md:29-35`]**:

  | Run | Steps / CFG | GPU time | Line recall within 4 px | Aesthetic | CLIP-T |
  |---|---|---|---|---|---|
  | Normal sampling | 28 / 6 | 4.35 s | 95.9% | 5.99 | 24.3 |
  | The app's Turbo-off refine | 20 / 7 | 3.29 s | 95.0% | 5.98 | 24.2 |
  | DMD2 refine | 8 / 1.5 | 1.45 s | 99.2% | 6.06 | 23.8 |
  | Shipped preview | 4 / 1.5, tiny VAE | 0.72 s | 98.9% | 6.01 | 23.6 |

  - DMD2 pictures are different pictures from the normal ones (LPIPS about 0.12), not worse copies.
  - Normal sampling "never passes 96% line recall". **[measured: `RESULTS.md:40, 48-52`]**

### 3.2 Building on a picture (img2img at 0.7) and what it taught

- **Graph.** `graph.js:224-232`: the start picture goes in through `ETN_LoadImageBase64` and a copy of the fit node.
  `VAEEncode` takes it and the `KSampler` runs at denoise `start.denoise` (Change per update, default 0.7,
  `index.html:333`). Erased lines are blanked in the start image: 4 px cells, grown by 6 (24 px), in
  `graph.js:620-665`. **[decided]**
- **Lessons.**
  - **Build on the take's first picture, never on the previous one.** Chaining drifted from blonde to orange within
    about ten updates. **[observed: `pc/README.md:159`]**
  - **Hue drift.** Built on the picture's own colours, a 0.7 redraw turned blue twin-tails and a green jacket teal,
    with or without a colour mask. Built from the flat paint, they stayed. **[observed: `pc/README.md:314`]**
  - **Whole-picture "tidy" passes** at 0.35 and 0.5 after a warp kept the proportions but turned the colours greener
    and grainier. The warp alone looked cleaner. **[observed: `docs/GENERATION.md:256-262`]**
  - **The size of a 0.7 self-redraw.** The take's second picture moved LPIPS 0.083, against 0.017 between later
    updates. **[measured: `RESULTS.md:117-121`]**
- **Settle** (`graph.js:597-618`) redraws a from-scratch picture once at 0.7 inside the same run. It exists for the
  live canvas only.
- **The KSampler denoise quantisation** (`suggest.js:336-345`). With partial denoise, KSampler runs the last `steps` of
  `int(steps / denoise)` steps, so the real denoise is `steps / int(steps / denoise)`.
  - At 6 steps, 0.7 is really 0.75 and 0.9 is really 1. At 8 steps, 0.55 is 0.571 and 0.7 is 0.727.
  - `stepsFor` picks 6-8 steps so the slider's value lands. **[decided]**

### 3.3 Colour hold: flat colours through Differential Diffusion (a W1 arm)

- **Graph.** `graph.js:667-694`, `Graph.kt:393-416`; graph-cases case 16 "colour layers":
  - `ETN_LoadImageBase64` with the colour layers → fit → `VAEEncode`;
  - `ETN_LoadMaskBase64` → `SetLatentNoiseMask`;
  - `DifferentialDiffusion` on the model;
  - `KSampler` at denoise 1.
- **The mask** (`app.js:4328-4352`; `Graph.kt:525-543`):
  - grey `round(255 × (1 − hold))` where painted (204 at 0.2), 255 on bare paper;
  - "painted" means R+G+B < 750 (`graph.js:544`);
  - softened by a Gaussian of 4 px (`COLOUR_BLUR`);
  - the colour picture travels as WebP 0.9, the mask as PNG.
- **Settings** **[decided, from a sheet]**:
  - Colour hold 0.2 by default (range 0.05-0.7, `index.html:557`).
  - 0.2 firmer when only rough lines guide, capped at 0.8 (`colourHoldFor`, `graph.js:675-678`). With only rough lines
    "the loose guide lets the model invent its own clothes and the colours land on those".
- **Tested on `construction.png`** (seed 123456789, a prompt without colour words) **[measured on one sheet:
  `pc/README.md:312-314`, `docs/GENERATION.md:112-113`]**:
  - 0.3 and up gave every colour but blanked the face where the skin was painted flat;
  - 0.1 let the green jacket drift to teal;
  - 0.15-0.2 kept the colours and gave the face its features.
  - "To keep faces drawn, leave them unpainted or paint skin lightly."

### 3.4 Second guides: rough lines, and the 3D layer (depth, normals, pose)

- **Rough lines** (`graph.js:723-747`): a second `ControlNetApplyAdvanced` after the line hold, with the same
  ControlNet and guide image kind, at **Rough hold 0.35 until 0.5**. It sets pose and proportion without drawing the
  construction lines in. Construction circles fed as normal lines became knee pads. **[observed: `docs/LESSONS.md:49-50`]**
- **The 3D layer** (`graph.js:749-767`, `Graph.kt:418-445`, `docs/MODELS.md:82-99`, D35 at `docs/DECISIONS.md:448-460`):
  its own ControlNet after the line guides, **Hold 0.5 until 0.6**, "so the lines still decide the details".
  - The depth map is white at the model's nearest point, 0.2 grey at its farthest, and black behind it ("MiDaS-like").
  - The normal map is in view space: +X red, +Y green, toward the camera blue, with the background in the facing
    colour.
  - The pose is OpenPose's 18-point skeleton, drawn the way OpenPose draws it.
  - The ControlNet file is picked by name, an SDXL-looking one first. **[decided]**
  - **Not tuned on a real GPU**, because no depth ControlNet was installed. **[observed: `docs/MODELS.md:98-99`]**

### 3.5 Which line ControlNet, and how to feed it

- **Feeding** (`graph.js:699-721`):

  | Guide | File | Input |
  |---|---|---|
  | lineart | `noob_sdxl_controlnet_lineart_anime.fp16` | **white lines on black** (`ImageInvert` of a dark-on-white sketch) |
  | softedge | NoobAI HED | the inverted lines, then `ImageBlur` radius 3, sigma 1.5 |
  | AnyTest | v4 A | the plain dark-on-white sketch |
  | scribble (workflow) | NoobAI PiDiNet | the inverted sketch |
  | canny (workflow) | NoobAI canny | core `Canny` 0.17 / 0.45 on the fitted sketch |

- **Holds per guide** **[decided, the user's numbers]**: canny 0.65, scribble 0.75, lineart 0.7, softedge 0.75,
  AnyTest 0.7 (`app.js:3562`). Scribble "below 0.75 drew something else" (`docs/GENERATION.md:72-74`). The default
  end is 0.7 ("Hold until", `index.html:585`).
- **How each guide looks**, on the user's sketch with the sketch-look prompt **[measured paper/ink/fill:
  `docs/SKETCH-LOOK.md:73-84`]**:
  - Lineart 0.7 "keeps the lines as drawn and adds fine drawing" (fill 5.4%).
  - Canny makes "heavy marker lines".
  - Scribble "redraws the arm, hair, top".
  - Softedge is "very faint, grey".
  - AnyTest makes "clean comic inks, a fake panel border at the edge". It also drew a fake toolbar once
    (`CONTROLNET-RESEARCH.md:91-93, 151-152`).
- **What `end` means.** A ControlNet runs on a step when the step's sigma lies between `percent_to_sigma(start)` and
  `percent_to_sigma(end)`, with `percent_to_sigma(p) = sigma(timestep (1 − p) × 999)`.
  - From noise, end 0.7 holds 3 of 4 steps and 6 of 8.
  - At denoise 0.7 and 8 steps, end 0.7 holds 5 of 8.
  - **[observed in ComfyUI's source by cosketch: `CONTROLNET-RESEARCH.md:156-180`]**

  The same rule applied to W1's settings is in section 6.2.
- **Ideas from the ControlNet research that were never run** (`CONTROLNET-RESEARCH.md:182-212`): chained applies as a
  strength ramp (at 4 steps, [0, 0.25], [0.25, 0.5], [0.5, 0.75] are exactly steps 1-3); "strict early, loose late"
  pairs; keeping the sum of overlapping strengths near what one guide needed; NoobAI tile or blur on the previous
  picture; IP-Adapter at 0.3-0.4 to "not reinvent the character".

### 3.6 Regional prompts: areas and people

- **Graph** (`graph.js:304-492`):
  - `ETN_LoadMaskBase64` → `CLIPTextEncode` (the area's text) → `ConditioningSetMask` (strength, `default` area) →
    `ConditioningCombine` with the prompt. The result replaces the positive input of the line guide.
  - Since 2026-11-13 the PC page also masks the main prompt **to outside the areas** (`mainOutside`, `graph.js:417-426`).
  - Inside an area, its conditioning is the only one: `areaPrompt` puts the area's words first, then the main prompt
    without the colour tags the area overrides (`graph.js:477-492`).
- **Weights.** An area's words are weighted `(words:1.2)` (`AREA_STRENGTH`, 0.5-2). People by ink colour use
  `ConditioningSetMask` strength 1.5 (`tagS`, `index.html:371`). **[decided]**
- **Masks** **[decided]**:

  | Mask | How it is made |
  |---|---|
  | An area | the lasso polygon filled and stroked 24 px wide (+12 px), CSS `blur(6px)` (`app.js:3148-3169`) |
  | A person | ink cells of 4 px, grown 32 px, shrunk 16 px, inside filled, blur 8 px (`graph.js:330-370`) |
  | Where the guide lets go | more than 2.5% of the frame's width from any line (`LINE_REACH`), on by default for areas with less than 5% ink (`graph.js:495-502`) |

  - Masks travel at **a quarter of the frame's size**: the model reads them at an eighth (the latent), and full-size
    PNGs cost the page about 2 s a run (`app.js:3170-3176`).
- **Lessons** **[observed: `docs/LESSONS.md:30-31, 54-63`; `pc/README.md:405-443`]**:
  - Area words alone are weak and destructive. With only "boob" in its area, the picture got extra breasts, a third
    hand and a fading face. With the prompt in front, same-word areas merged and strength 1.5, it was fixed on 3 seeds.
  - `ConditioningSetMask` **replaces** masks; it does not intersect them. Set over a combined prompt, two areas' words
    spread over the whole picture and came to nothing. To restrict a part further, multiply its own mask
    (`MaskComposite` multiply) and copy the part (`graph.js:427-476`).
  - Area words lose to the prompt's own colour words: "red hair" in an area against "white hair" in the prompt was red
    at step 4 of 8 and white at the end. Put the area's words first and drop the clashing colour.
  - Two girls drawn in red and blue lines and described separately "kept their own features". With both descriptions
    in one prompt, "both girls got horns and the hair mixed".
  - **A line guide over blank paper means "keep this blank".** A redo of white paper with the guide on stayed white.
    Released there, the model can add things.
- **Cost.** Each region costs a model pass per step:
  - preview: 1.05 s with no tags, 2.9 s with 6 tags, 2.0 s merged to 4;
  - refine: 1.8 s with no areas, 3.3-4 s with two (one free). **[measured: `pc/README.md:421, 439`]**

### 3.7 Inpainting

#### 3.7.1 Redo an area of the picture: the PC page since 2026-11-13, the one to reuse

The user found the older Fix useless (3.7.2). Redo repaints the **picture** instead, with the picture's whole graph
(`fix.js:119-141`; `app.js:1690-1914`; `pc/README.md:410-421`):

1. **Crop** (`app.js:1787-1792`, then `fixBox` in `fix.js:28-40`):
   - start from the area's bounds plus 12 px;
   - pad by `max(48, 0.6 × the larger side)`;
   - make each side at least 256 px;
   - give it the aspect of the nearest SDXL bucket;
   - keep it on the canvas when it fits.
   - It is sent at the bucket's size, so a 256 px crop is enlarged about 4 times.
2. **Inputs** (`app.js:1793-1818`):
   - the picture's pixels in the crop, as JPEG 0.95 (only the masked part is used);
   - the drawing's lines in the crop, as PNG, for the line guide;
   - the area's soft mask (above), sent at a quarter of the crop's size.
3. **Graph** (`app.js:1819-1835`):
   - `buildGraph('refine', …)` with `start = {crop, denoise: Change}`. So the prompt, LoRAs, Sketch look, line guide,
     steps and CFG are the picture's own.
   - The prompt is **only this area's words**, weighted 1.2, then the main prompt with clashing colours removed
     (`areaPrompt`).
   - `guideFree` applies the line guide only around the lines when the area is mostly empty.
   - Then `redoGraph` adds:
     - `ETN_LoadMaskBase64` (9050);
     - `RepeatLatentBatch` (9051, the number of versions);
     - `SetLatentNoiseMask` (9052);
     - `DifferentialDiffusion` (9053);
     - JPEG versions over the websocket.
   - Seed: the run's seed + 104729 × (round + 1) (`FIX_SEED_STEP`, `app.js:1832`).
4. **Defaults** **[decided: `index.html:198-200`; `pc/README.md:411`]**:

   | Setting | Default | Range | Note |
   |---|---|---|---|
   | Versions | 2 | 1-4 | |
   | Change (denoise) | **1** | 0.3-1 | "around 0.6 tidies a part without changing what it is" |
   | Follow my lines (line hold) | **0.65** | | "lower lets the AI fix a rough hand instead of copying it" |

5. **Stitch** (`app.js:1836-1881`):
   - each version is drawn at the picture's own resolution into its box;
   - it is cut by the soft mask as alpha (`destination-in`);
   - it is drawn over the original picture, so `out = picture × (1 − a) + version × a`, as in `blendFix`,
     `fix.js:145-153`.
6. **Results** on the user's bust drawing with Soft colour and "white hair" in the prompt **[measured / observed:
   `pc/README.md:417-421`, `docs/STATUS.md:784-802`]**:
   - "Each version blended in with no seam and 0 change outside the area."
   - "red hair" over the hair: 30% red pixels in the area after the Redo, 0.2% before.
   - "long hair" over white paper beside the shoulder stayed white with the guide everywhere, and grew hair with the
     guide limited to the lines.
   - A hand with lines: seamless.
   - Time on a 4090, wall clock through the tunnel, 2 versions: **2.2 s** for an area around drawn lines, **3.9 s** for
     a free one. It was 3.4, 5.1 and 8.1 s before only the area's own regions were sent. One version halves it.
   - On 2026-11-19: "2 versions in 7.5 s" (`docs/STATUS.md:11-12`).
7. **Lesson** **[observed: `docs/LESSONS.md:64-66`]**: "Inpainting a picture with the drawing graph: start from the
   picture's pixels, keep the latent outside a soft mask (`SetLatentNoiseMask` + `DifferentialDiffusion`) and blend back
   at the picture's resolution: seamless, 0 change outside. Redrawing the user's lines in a crop of the rough sketch
   instead looked pasted in."

#### 3.7.2 Fix on the drawing: the native app and the first PC version, which failed

- **Graph** (`fix.js:69-118`; `Fix.kt:81-127`; graph-cases `fix.graphs`, 5 cases). Only the loaders are taken from
  the workflow, not the whole drawing graph:
  - the crop through `ETN_LoadImageBase64` and the mask through `ETN_LoadMaskBase64`;
  - the area's words, then the prompt, then for a sketch the sketch tags;
  - the negative plus "keep out" words, plus colour and shading words for a sketch;
  - `DifferentialDiffusion` (with the IP-Adapter for a colour fix);
  - `VAEEncode` → `RepeatLatentBatch` → `SetLatentNoiseMask`;
  - an optional scribble ControlNet at "follow my lines" until 0.7;
  - `KSampler` with the turbo or full steps and CFG, denoise "change".
- **Defaults** **[decided: `fix.js:23`]**: mask brush 48 px, 2 versions, change **0.9**, follow my lines 0 (off),
  style "auto". Sketch or colour is decided by whether at least 15% of the marks are light, saturated fills
  (`fix.js:41-53`).
- **The soft mask** **[decided: `fix.js:17-19`; `Fix.kt:142-147`]**: the painted mask blurred 8 px (sigma 8) and
  brightened 1.8 times, "a soft edge reaching a little past what was painted".
- **Outcome.** "Its lines were the model's own, from a crop of rough lines with no other context, and looked pasted
  in." Erasing a part to get something new there gave paper. **[observed: `fix.js:119-121`; `docs/STATUS.md:792-802`]**
  - **Transferable lesson:** never inpaint from a context-poor input. Give the region pass the full picture crop and
    the full prompt, LoRA and guide context. **[inferred]**

#### 3.7.3 The masked redraw after a warp: a template for a seam band

- **Mask** (`limbMask`, `proportion.js:253-281`): around each moved bone, 1 within **0.45 heads**, then a cosine fade
  to 0 over **0.3 heads** more. It is multiplied by the run's Change, which caps how much any pixel may change
  (`healMask`, `app.js:4064-4072`).
- **Graph** (`addHeal`, `proportion.js:296-320`): the refine graph built on the moved picture, then
  `ETN_LoadMaskBase64` → `SetLatentNoiseMask` → `DifferentialDiffusion`, at denoise 1. An optional OpenPose ControlNet
  on the corrected skeleton runs at **0.8 until 0.8**.
- **Measured** on an RTX 3090, seed 424242. The figures are mean differences from the moved picture, out of 255
  **[measured: `docs/GENERATION.md:228-238`; the picture `docs/design/proportions-redraw-arms-2026-11-16.png`]**:

  | Arm | Outside the mask | Inside | Face |
  |---|---|---|---|
  | A: the whole moved picture redrawn at 0.7 | 5.4 | 21.2 | **52** (face and hair repainted) |
  | B: masked | **1.8** (encoding noise) | 14.4 | kept |
  | C: masked + OpenPose | 1.8 | 14.7 | kept (the pose ControlNet added nothing, since the lines already held the limbs) |

  - On the page with the real GPU: 2.5 outside the mask, colours within 0.3 levels.
  - B and C both cleaned up the warp's marks at the elbows.
- **What failed on the way** **[observed: `docs/GENERATION.md:239-245`]**:
  - A mask taken from the warp's own stretch covered 98% of the canvas, because holding the feet moved the whole
    figure.
  - Pixels from past the canvas edge came in as a white wave.
  - A resampled line record made cells read as "erased", and the picture came back paler.
  - **Transferable lesson:** derive seam masks from geometry (the seam line), not from a difference image; and never
    sample outside the image. **[inferred]**

### 3.8 Detail passes: faces and hands (`pc/web/detail.js`)

- **Graph.** One `FaceDetailer` per kind, chained after the refine's decode and before the sender (`addDetailers`,
  `detail.js:89-101`), or on a picture that already exists (`detailGraph`, `detail.js:107-129`).
  - It uses the picture's own model: the LoRA chain, Turbo or not, the IP-Adapter.
  - It uses the picture's seed, steps, CFG, sampler and scheduler.
  - The prompt is the picture's own plus words for the part.
- **`FaceDetailer` inputs** (`detail.js:54-72`) **[decided; every input checked against `/object_info` on 2026-11-15]**:
  - `guide_size 768`, `guide_size_for true`, `max_size 1024`;
  - `denoise` **0.4 for faces, 0.5 for hands** (faces: "keeps who it is and sharpens it"; hands "allowed to change
    more");
  - `feather 5`, `noise_mask true`, `force_inpaint true`, `noise_mask_feather 20`;
  - `bbox_threshold 0.5`, `bbox_dilation 10`, `bbox_crop_factor 3`, `drop_size 10`;
  - SAM not wired: `sam_detection_hint center-1`, `sam_threshold 0.93`;
  - `inpaint_model false`, `cycle 1`, `tiled_encode false`, `tiled_decode false`.
- **Words.**

  | Part | Detector | Added to the prompt | Added to the negative |
  |---|---|---|---|
  | Face | `bbox/face_yolov8m.pt` | `detailed face, detailed eyes, beautiful face` | `blurry face, deformed face` |
  | Hand | `bbox/hand_yolov8s.pt` | `detailed hands, five fingers, perfect hands` | `bad hands, extra fingers, fused fingers, missing fingers, deformed hands`, plus `embedding:SmoothNegative_Hands-neg` when the GPU has it |

- **Measured** on a 4090, Turbo at 8 steps, GPU time **[measured: `docs/GENERATION.md:185-193`]**:

  | Run | GPU time |
  |---|---|
  | The refine | 4.0 s |
  | A face | 1.9 s |
  | Two hands | 3.7 s |
  | Faces and hands | 5.6 s |
  | With the hands LoRA | 10.6 s |

  - Switching the LoRA's weights on and off cost about 5 s a run, "and the hands didn't come out clearer", so it is
    off.
  - The size of the redraw isn't the cost: a hand's crop is capped at 1024 either way, and guide 512 or 768 both took
    3.7 s.
  - Wall clock through a Bulgaria tunnel: Faces 8 s, Hands 10 s.
- **Quality** **[observed: `docs/design/detailers-2026-11-15.png`]**:
  - A garbled eye was made whole.
  - Hands got a small cleanup: smudged palm shading went away.
  - **One seed added a yellow dot to a palm** (gone on other seeds). That is the "invented small detail" failure, from
    a 0.5 pass with generic words.
- "FaceDetailer hands the picture back as it was when it finds none: no way to tell" (`app.js:4548`) **[observed]**.
  For automation, check how many detections there were, or compare the picture before and after. **[inferred]**

### 3.9 Style: LoRAs, look words, IP-Adapter, tagger words

- **Style LoRAs** (`graph.js:153-196`; `Graph.kt:155-209`; `docs/GENERATION.md:137-162`):
  - At most 3 `LoraLoader` nodes (ids 9201-9203) chained after the checkpoint, model and CLIP at the same strength.
  - Everything that took the checkpoint's model or CLIP takes the end of the chain: DMD2, the Turbo switch, the
    prompts, area prompts, IP-Adapter, Fix, detailers. The VAE stays the checkpoint's.
  - A strength of 0, a blank slot, or a name matching `dmd2` is left out.
  - Each LoRA's trigger words are added after the prompt, once (`loraWords`).
  - Strength defaults to 0.8 (range −1 to 1.5, `index.html:253`). A newly picked LoRA starts at the midpoint of its
    catalog range, rounded to 0.05 (`comfortable.js:239-243`). **[decided]**
  - Run on the 4090 with seed 424242, Turbo and canny 0.65 **[measured / observed: `docs/GENERATION.md:158-162`;
    `docs/design/lora-styles-2026-11-15.png`]**:
    - no style;
    - Fantasy Graphite Sketch at 0.9 with "graphite (medium), sketch, monochrome";
    - Flat Color at 0.9 with "flat color".
    - Each took 3-4 s warm, and "the pose held in all three".
    - Seen in the picture: the look changed completely (red pencil on paper; pale, flat, transparent colour), the
      figure stayed, and the dress, hair colour and accessories were all **reinvented**, because there was no colour
      input.
- **Sketch looks: styles from word sets** (`app.js:4165-4185`; `docs/SKETCH-LOOK.md`):

  | Look | Added to the prompt | Added to the negative | Guide | CFG / steps |
  |---|---|---|---|---|
  | Digital | `lineart, rough sketch, unfinished, detailed face, detailed eyes, thick outlines, thin lines, black lines` | `traditional media, graphite (medium), pencil (medium), paper texture, scan, shading, gradient, cel shading, 3d, realistic, render, glossy, painting, screentone, dark background` | Lineart 0.7 until **0.5** | 2 / 8 |
  | Graphite | `lineart, rough sketch, pencil sketch, traditional media, graphite (medium), unfinished, sketch lines` | `shading, gradient, cel shading, colored, 3d, realistic, render, glossy, shiny skin, painting, screentone, dark background` | Lineart 0.7 until 0.7 | 1.5 / 8 |
  | Soft colour | `flat color, pale colors, light blush` | `colored pencil (medium), hatching (texture), traditional media, anime coloring, shiny skin, 3d, realistic` | Canny 0.65 until 0.7 | 1.5 / 6 |

  - **Measured:** "the prompt matters most". The sketch tags and the no-render negative alone took fill from 27% to 7%,
    and the winner reached paper 89%, ink 5-6%, fill 5% on three seeds (`SKETCH-LOOK.md:30-34, 62-108`).
  - **Observed word traps** (`SKETCH-LOOK.md:177, 184-194`; `docs/LESSONS.md:32-33`):
    - `pastel colors` brings coloured-pencil hatching;
    - `watercolor (medium)` gives blotches and a paper tint;
    - `partially colored` gives messy hatching;
    - `clean lineart` whitens the picture;
    - an 8-step refine laid colour on as hatching until `colored pencil (medium), hatching (texture), traditional
      media` went into the negative.
  - **The research's tag check** (Danbooru API): `soft shading`, `cel shading`, `light colors`, `soft colors` and
    `no shading` have **0 posts**, so they work only as plain English. The cel-shading tag is `anime coloring` (61k
    posts). **[observed: `SKETCH-LOOK.md:196-203`]**
- **IP-Adapter colour reference** (`ref.js:29-42`; `pc/README.md:387-401`):
  - `IPAdapterModelLoader(noob_ipa_mark1)` + `CLIPVisionLoader(bigG)` + `ETN_LoadImageBase64` → `IPAdapterAdvanced`;
  - weight **0.6**, `weight_type linear`, `combine_embeds concat`, `start_at 0`, `end_at 1`, `embeds_scaling V only`;
  - on every sampler that uses the checkpoint's model;
  - the reference is at most 1024 px a side, JPEG 0.92.
  - **Tested** on a mannequin sketch with no colour words and a reference with pink hair, a red jacket, a yellow top
    and skirt and black thighhighs **[observed: `pc/README.md:392-399`; `ref.js:11-15`]**:
    - "linear 0.6 put each colour on its part and kept the sketch's pose";
    - **"'Style transfer' mixed colours across parts (yellow trousers)"**;
    - 0.8 "copies more of the reference's look";
    - with colour words too, the pose "drifted toward the reference's".
  - **Cost:** +0.15 s a preview. The CLIP-vision encode is cached while the reference stays the same; the first run
    with a new reference paid 4.2 s. **[measured: `docs/MODEL-SPEED.md:67-68`]**
- **Colour words from a reference** (`ref.js:52-68`):
  - `WD14Tagger|pysssss` with `wd-eva02-large-tagger-v3`, threshold **0.35**, character threshold 0.85;
  - keeps colour tags only (hair, eyes, skin, the rest), with no names, backgrounds or brackets;
  - about 13 s a read, because the node loads the model every run.
  - The small `wd-vit-tagger-v3` (2.6 s) "missed or misread the eyes". **[measured / observed: `pc/README.md:396-400`]**

### 3.10 Several variants and agreement (line suggestions)

- **How it works.** Variants go in one batch (`RepeatLatentBatch`) from the sketch at 0.75. A line counts as agreed
  when at least `max(2, round(3 × count / 8))` variants drew it within 6 px (`suggest.js:214-328`).
- **Results** **[measured: `RESULTS.md:133-151`]**:

  | Setup | Recall | Precision |
  |---|---|---|
  | One variant, guide held | 14.7% | 55.3% |
  | 8 variants, at least 3 agree, guide held | 23.1% | 75.7% |
  | 8 variants, at least 3 agree, guide released where nothing is drawn | 62.0% | 56.0% |

  - Batching saves under 10% per picture (0.709 → 0.639 s at batch 4). **[measured: `RESULTS.md:104`]**
- **For the pipeline.** Agreement across seeds is a usable confidence signal, and a held line guide strongly
  suppresses new strokes in empty areas. **[inferred]**

### 3.11 Prompt building rules

- **The prompt is "exactly the prompt box".** The Look and Detail menus that added hidden style words were removed;
  "what you type is what the model gets" (`graph.js:14-21`). Sketch looks came back as visible words added at the end.
  **[decided]**
- **The negative.** The built-in list always goes first, then the user's words, without repeats and ignoring case.
  Once, an emptied box dropped all the built-in terms and gave fake captions and screenshots (`graph.js:23-36`).
  **[observed]**
- **Close-up words** (`pussy, anus, penis, …, close-up`) are held back while the drawing is small. "With 'pussy' in
  the prompt, a lone head circle came back as a crotch close-up even on the whole canvas and at full hold"
  (`graph.js:8-12`). **[observed]**
- **CFG 1 ignores the negative.** At CFG 1.5 the negative is already weak: a "red …" negative cut red pixels by only
  21% (0.071 against 0.090). **[measured: `MODEL-SPEED.md:93-96`; `docs/LESSONS.md:29`]**

---

## 4. Numbers

### 4.1 Speed

| What | GPU | Number | Source | Label |
|---|---|---|---|---|
| Normal sampling: 28 steps, CFG 6, one ControlNet, 1 MP | 4090 (Poland, $0.435/h) | 4.35 s | `RESULTS.md:31` | measured |
| | 5090 (South Korea, $0.556/h), PyTorch attention + `--highvram` | 3.38 s (1.25×) | `RESULTS.md:92-98` | measured |
| DMD2 refine, 8 steps | 4090 / 5090 | 1.45 s / 1.15 s | `RESULTS.md:33, 96` | measured |
| Preview, 4 steps, tiny VAE | 4090 / 5090 | 0.72 s / 0.60 s | `RESULTS.md:35, 96` | measured |
| Per UNet step (CFG batch of 2) and per ControlNet step | 4090, 1 MP | about 105 ms + about 50 ms | `RESULTS.md:44-47` | measured |
| A ControlNet, an IP-Adapter, the negative half of CFG | 4090, a preview | about 0.15 s, +0.15 s, about 0.10 s | `MODEL-SPEED.md:65-68` | measured |
| One regional prompt | 4090 | one more model pass per step (see 3.6) | `pc/README.md:421, 439` | measured |
| Redo, 2 versions | 4090, through the tunnel | 2.2 s (lines) / 3.9 s (free) | `pc/README.md:414` | measured |
| FaceDetailer | 4090, 8 steps | a face 1.9 s, two hands 3.7 s | `docs/GENERATION.md:189-191` | measured |
| A LoRA's weights going on and off (`--highvram`) | 4090 | about +5 s a run | `docs/GENERATION.md:191-192` | measured |
| Model reload when a side run lacked the loaders | | 13.7 s instead of 2.5 s | `docs/GENERATION.md:58-61` | measured |
| First run after an instance starts | | 30-80 s | `docs/GPU.md:30` | measured |
| `--fast autotune` at each new image size | | about 2.5 s the first time | `docs/LESSONS.md:36` | measured |
| `torch.compile` | 4090 | 3-5% faster; 140-228 s warm-up per size | `MODEL-SPEED.md:86` | measured |
| WD14 EVA02-large / ViT tagger | | about 13 s / 2.6 s | `pc/README.md:396, 400` | measured |
| SDPose pose read | 4090 | 1.5 s | `docs/GENERATION.md:206` | measured |
| Cost of one 28-step picture at those prices | | about $0.0005 | (4.35 s × $0.435/h; 3.38 s × $0.556/h) | inferred |

### 4.2 Fidelity and quality

**Line recall and look** (XDoG lines of the output against the sketch's skeleton, within 4 px). With the guide at 0.7
until 0.7: 95.0-99.2%. With no guide: 55.0%. T2I-Adapter in place of the ControlNet: 81.7%. Guide ending at 0.5: 95.7%.
**[measured: `RESULTS.md:29-35, 56-70`]**

**Tiny VAE.**
- Decode: LPIPS 0.023 and SSIM 0.962 against the full decoder; SSIM 0.992 and ΔE 0.78 in the speed tests.
- Encode and decode: SSIM 0.977, ΔE 1.87, and "**the picture changes**".
- **[measured: `RESULTS.md:43`; `MODEL-SPEED.md:81-82`]**

**Instance fixes did not change the pictures:** SSIM 0.989, ΔE 0.61 against the setup as rented. **[measured:
`MODEL-SPEED.md:52-53`]**

**Inpainting fidelity:**
- Redo: 0 change outside the mask, by pixel composite.
- Seam band: 1.8/255 outside the mask, which is VAE noise without a composite.
- Redrawing the whole picture at 0.7 instead: 5.4/255 outside and 52/255 on the face.
- **[measured: 3.7.1, 3.7.3]**

**Steadiness.**
- A redraw at 0.7 of the model's own picture moved LPIPS 0.083.
- Within a take: 0.017 against 0.033 from scratch.
- **[measured: `RESULTS.md:117-121`]**

**There are no pass rates in cosketch.** Nothing was judged keep or reject per picture. The quality evidence is the
measures above, the paper/ink/fill score, and sheets looked at by eye. **[observed]**

### 4.3 Instance setup: the biggest speed lever (`docs/GPU.md:71-92`; `MODEL-SPEED.md:40-53`; `RESULTS.md:75-100`)

**Malaysia 4090, as rented: 6.2 s a preview.** PyTorch ran 255 threads in a container limited to 17.5 CPUs, so about
70% of the scheduler periods were throttled. **[measured]**

| Setup | Preview | Refine |
|---|---|---|
| As rented | 6.2 s | |
| `OMP_NUM_THREADS=16` | 1.50 s | 2.07 s |
| + `--highvram` | 0.91 s | 1.46 s |
| + PyTorch SDPA in place of `--use-ck-attention` | 0.85 s | 1.37 s |

- **`--highvram`** turns off ComfyUI 0.44's dynamic VRAM, which re-staged the models and re-attached DMD2's 788
  patches on every run.

**Poland 4090.**
- The thread cap did nothing there (no throttling).
- `--highvram` took 0.96 → 0.69 s.
- SDPA gained only 2%.
- **[measured]**

**5090.**
- As rented (ck attention) it was slower than the 4090: 1.150 s.
- With `--highvram`: 0.694 s.
- With PyTorch attention: 0.597 s.
- **[measured]**

**Keep** `--fast fp16_accumulation autotune`: 12-13% faster. **[measured]**

**Write `COMFYUI_ARGS` quoted** in `/workspace/.env`. A broken quote silently started ComfyUI with the template's
defaults. Check `/system_stats` → `argv` after every restart. **[observed: `docs/LESSONS.md:376-379`]**

---

## 5. Lessons cosketch recorded that bear on the pipeline

| Lesson | Source | For the LoRA pipeline [inferred] |
|---|---|---|
| A redraw from noise held by a line ControlNet keeps structure. img2img alone either keeps the source's look or loses the structure | `LESSONS.md:12-13`; `pc/README.md:506`; `SKETCH-LOOK.md:99-100` | Test a denoise-1 restyle (with colour hold) against img2img 0.55-0.7 from the beauty render |
| Build on flat paint, not on a rendered picture: 0.7 redraws drift hue (blue → teal) | `pc/README.md:314` | Start from the flat-colour pass; check hue per piece |
| Low-denoise whole-picture tidies (0.35-0.5) turned the colours greener and grainier | `GENERATION.md:256-262` | Harmonise with masked Differential Diffusion only, never with a global low-denoise pass |
| Inpaint with the full graph and the picture's pixels, then composite back: seamless, zero outside | `LESSONS.md:64-66` | The region-pass and seam templates should do the same |
| A context-poor crop redrawn from rough lines "looked pasted in" | `fix.js:119-121` | Region passes need the stylised crop and the full prompt, LoRA and guide context |
| A line guide over blank paper means "keep this blank" | `LESSONS.md:54-57`; `RESULTS.md:144-148` | A held line-art guide should suppress invented pins and gems where the render has no lines, but may also flatten painterly texture |
| Regional words must lead, and clashing global colour words must go | `LESSONS.md:61-63` | Global prompt without piece colours; piece words only inside piece masks |
| `ConditioningSetMask` replaces masks; intersect with `MaskComposite` multiply | `LESSONS.md:58-60` | Template-building rule |
| Each region costs a pass per step | `pc/README.md:421, 439` | Prefer cropped region passes to many regions in the global pass |
| Explicit anatomy words pull the composition even at full hold | `graph.js:8-12` | Nude renders: explicit tags only when visible, ideally only inside their region |
| A detailer at 0.5 with generic words can invent a detail (yellow dot on a palm) | `docs/design/detailers-2026-11-15.png` | Piece passes: the piece's own tags, a lower denoise, line art held firmly; reject by colour outside masks |
| AnyTest draws whatever is in the guide (fake frames, toolbars) | `CONTROLNET-RESEARCH.md:91-93, 151-152` | Only lines in the guide image, no borders |
| Keep sizes to a few buckets (autotune) | `LESSONS.md:36` | Fixed render sizes and fixed crop targets |
| Side runs must carry the loaders, or models reload | `GENERATION.md:58-61` | A runner mixing templates includes every template's loaders |
| Time nodes on the GPU host, not over the tunnel | `LESSONS.md:41-43, 386-387` | Run the batch runner on the instance |
| Which instance fix matters depends on the host | `LESSONS.md:370-375` | Time a reference graph on every new instance |
| Holds tuned at 4 steps don't carry over to 8 (or to 28) | `CONTROLNET-RESEARCH.md:31-32, 220-221` | Re-tune line and depth strengths for W1's step count |

---

## 6. For the LoRA pipeline

### 6.1 W1 restyle: a template assembled from cosketch's parts [inferred]

The report's W1 is "Amanatsu img2img from the render at denoise 0.55-0.7 + line-art-anime and depth ControlNets".
cosketch supports most of it, and suggests one more arm.

**Shared by both arms:**
- `CheckpointLoaderSimple amanatsuIllustrious_v11.safetensors` (pin sha256 `0842c2a1…`).
- `LoraLoader` style chain, 0.6-0.9, at most 3, trigger words added once (`graph.js:153-196`).
- The renderer's **line pass, inverted to white on black**, into `noob_sdxl_controlnet_lineart_anime.fp16`,
  `ControlNetApplyAdvanced` 0.65-0.7.
- Then a second `ControlNetApplyAdvanced` for depth, using cosketch's 3D convention: white at the nearest point, black
  behind. Start at 0.3-0.5. This order is cosketch's `threeDGuide`, after the line guide.
- The prompt from the visibility record. Per-piece regional prompts only if few pieces are visible, because each one
  costs a pass per step. The built-in negative plus the "no-render" words (`3d, realistic, render, glossy`).
- euler / simple, as all of cosketch's graphs use.
- Output through `ETN_SendImageWebSocket` as PNG. Never the tiny VAE.

**Arm A: the report's img2img.**
- Start from the beauty or flat-colour render at denoise 0.55-0.7.
- Mind section 6.2: the ControlNet windows shrink inside img2img.
- The real denoise is `steps / int(steps / denoise)` (`suggest.js:336-345`).

**Arm B: cosketch's colour hold.**
- Start from the **flat-colour pass**.
- `SetLatentNoiseMask` with 204 grey (hold 0.2) inside the character's alpha and 255 on the background, Gaussian
  4 px, then `DifferentialDiffusion`, then denoise 1 (`graph.js:667-694`).
- The style can then redraw everything, but the hue of each piece starts from the true flats.
- Faces painted flat blank out at holds of 0.3 and up. So lower the hold on the face or skin, or leave the face to a
  detail pass.

**Steps and CFG.**
- cosketch's measured options: 28 steps at CFG 6 (4.35 s on a 4090, 3.38 s on a 5090) or DMD2 at 8 steps, CFG 1.5
  (1.45 s / 1.15 s), with line recall 95.9% / 99.2%.
- DMD2 is a cheap arm to test. Its negative is weak at CFG 1.5, so it must not rely on negatives listing absent
  accessories.

**Cost.** With two ControlNets and img2img the per-picture GPU time should stay near the 28-step figure, plus one pass
per step per regional prompt. That is in line with the report's estimate of 10-20 s per finished picture once region
passes are counted.

### 6.2 The ControlNet window inside img2img [inferred: computed with ComfyUI's rules as `CONTROLNET-RESEARCH.md:156-180` documents them]

How many of the steps actually run carry a ControlNet that ends at E, with the `simple` scheduler. KSampler runs the
last `steps` of `int(steps / denoise)` steps, and the ControlNet is on while `t >= (1 − E) × 999`:

| Steps | Denoise | First timestep | E = 0.5 | E = 0.6 | E = 0.7 | E = 0.75 |
|---|---|---|---|---|---|---|
| 28 | 1.0 | 999 | 14/28 | 17/28 | 20/28 | 21/28 |
| 28 | 0.7 | 699 | 8/28 | 12/28 | 16/28 | 18/28 |
| 28 | 0.65 | 651 | 7/28 | 11/28 | 16/28 | 18/28 |
| 28 | 0.6 | 608 | **5/28** | **10/28** | 15/28 | **17/28** |
| 28 | 0.55 | 559 | 3/28 | 8/28 | 13/28 | 16/28 |
| 8 | 0.6 | 615 | 2/8 | 3/8 | 5/8 | 5/8 |
| 8 | 0.7 | 727 | 3/8 | 4/8 | 5/8 | 6/8 |

- Checks against cosketch's own numbers: 8 steps at 0.7 with E 0.7 gives 5/8, and 4 steps at 0.7 with E 0.5 / 0.7
  gives 2/4 / 3/4.
- So the report's settings at denoise 0.6 (line art ending at 0.6-0.75, depth ending at 0.5) would hold the lines for
  36-61% of the steps actually run, and depth for 18%.
- Either express the ends relative to the img2img start (end ≈ 1 − denoise + E × denoise), or tune them on the
  real schedule.
- Karras and other schedulers space the steps differently, so recompute for those.
- `DifferentialDiffusion`'s per-pixel threshold, by contrast, is measured on the run's own steps.

### 6.3 Region passes per accessory: Redo, adapted [inferred]

1. **Crop** with `fixBox`: the piece's ID-mask bounds, padded by `max(48, 0.6 × side)`, at least 256 px a side,
   snapped to a bucket aspect, scaled to that bucket (about 1 MP).
   - For tiny pieces (the earrings are about 18 px), cosketch's minimum context means about 4 times enlargement, so the
     piece is still small.
   - FaceDetailer-style crops (crop factor 3, short side 768, at most 1024) enlarge more.
   - Pick per piece size and log the factor.
2. **Mask**: the piece's ID mask grown about 12 px, Gaussian about 6 px (cosketch's area mask). Send it at the crop
   size or smaller; the model reads it at an eighth.
3. **Graph**: W1's own graph on the crop:
   - start = the stylised crop;
   - the line guide from the render's line-pass crop, held everywhere (no `guideFree`), at 0.65 (Redo's default) up
     to the report's 0.85-1.0 for accessories;
   - prompt = the piece's words first (weighted 1.2), then the view's prompt without clashing colours;
   - `SetLatentNoiseMask` + `DifferentialDiffusion`;
   - `RepeatLatentBatch` 2-4 versions;
   - denoise 1 to redraw, about 0.6 to tidy.
4. **Stitch** at full resolution through the same soft mask: `out = img × (1 − a) + version × a`. Pixels outside stay
   exactly as they were. That is what Inpaint Crop and Stitch does inside the graph; cosketch does it in its client.
5. **Choose among the versions** with the pixel checks: signature colour outside the mask, edge agreement inside it.
   Agreement across versions is the cosketch-style confidence (3.10).

### 6.4 Seam inpainting where the fitted body meets the character [inferred]

- **Mask**: a band along the seam line from the renderer: 1 within r of the seam, then a cosine fade over another
  0.7 r (cosketch: 0.45 and 0.3 heads), times a maximum change of 0.6-0.7.
- **Graph**: `addHeal`: the W1 graph on the stylised picture → `SetLatentNoiseMask` → `DifferentialDiffusion` →
  denoise 1. Optionally the depth guide (cosketch's OpenPose ControlNet at 0.8 until 0.8 added nothing when the lines
  held).
- Then composite back through the band, so outside is exact. Without the composite it is about 1.8/255 of VAE noise.
- **Derive the band from geometry**, not from a difference image. cosketch's stretch-based mask covered 98% of the
  canvas.
- The NoobAI inpaint ControlNet (`noob-inpaint` in the catalog) was never tried by cosketch. Test it as a second arm
  only if the band repaint shows edges.

### 6.5 Automatic checks [inferred, on measured tools]

- **From `tools/research/metrics.py`:**
  - `xdog` (sigma 0.9, k 1.6, tau 0.985, phi 200) with `skeletonize` and a distance transform gives `rec2`, `rec4`,
    `rec8`, `prec4` and chamfer distance. Use them **inside each piece mask** against the render's line pass, for edge
    agreement.
  - `lab` and a mean ΔE per mask, for per-piece colour.
  - `lpips_d` (AlexNet) and `ssim`, for "unchanged outside the mask" after region and seam passes. Expect about 0 with
    a composite, and about 1.8/255 mean without.
  - CLIP-T and the LAION aesthetic score, as finish-level tripwires only.
- **The tagger:** `tagGraph` (EVA02-large v3, 0.35) plus `colourTags`, the same tagger the report's tripwires use.
- **Trace in** (`app.js:1930-1974`, luma against a 4 px blur, 12 levels to start, 50 more for full ink) extracts lines
  from colour pictures without filling hair. It is an alternative line extractor to XDoG for stylised outputs.
  **[observed]**
- **Agreement across k seeds or versions** as a hallucination signal: a piece or a colour that only one version draws
  is suspect. **[inferred from 3.10]**

### 6.6 The runner and frozen templates [inferred]

- **Lift `tools/research/runner.py`:**
  - frozen API JSON with placeholders: `@RENDER@`, `@LINES@`, `@DEPTH@`, `@MASK@`, `@START@`;
  - fill them, set the seed, stamp a fresh `resend` on every sender, POST with a `client_id`;
  - collect the binary frames;
  - log the time per node.
  - Run it on the Vast box itself.
- **Build the templates in code** from one base, with titled nodes and reserved id ranges (2.2).
  - Keep a golden JSON per template, rebuilt and diffed in tests, as `graph-cases.json` is.
  - Validate every node's inputs against the instance's `/object_info` before a batch, as `pc-checks.mjs` does for
    `FaceDetailer`.
  - Keep download links on the loaders, so Comfortable's `fix/plan` can install a template.
- **Write provenance into each PNG:** the API graph plus a JSON of seed, prompt, LoRAs, view id and template version,
  as Keep does.
- **Group jobs by checkpoint and LoRA set**, to avoid the ~5 s weight patching. Include every template's loaders in each
  prompt (`keepLoaded`). `/free` between ControlNet families. Keep the sizes to buckets.
- **Instance setup before any timing:** `--highvram`, PyTorch attention on a 5090, `--fast fp16_accumulation autotune`,
  and an `OMP_NUM_THREADS` cap when `cpu.stat` shows throttling.

### 6.7 What should not transfer

1. **The live-canvas logic:** takes, anchors, settle, `REDRAW_AT`, erased-hole blanking, framing to the ink,
   close-up hold-back, warm-up runs, Live scheduling, seeds and suggestions UI, proportion warps, Head to Rough, Trace
   in as a feature. Renders have exact cameras and no live drawing.
2. **The tiny VAE (TAESDXL), and JPEG transport, for anything that becomes training data.** The tiny decoder changes
   the picture (LPIPS 0.023); the tiny encoder changes it more. cosketch's JPEG 95 versions are fine only because only
   the masked part is kept.
3. **Scribble (PiDiNet) and canny on renders.** Scribble reinvents below 0.75; canny makes heavy marker lines and
   copies everything. **AnyTest** draws frames and UI. **Softedge** copies hatching and is very faint. Use lineart-anime
   on the renderer's clean line pass.
4. **The older Fix on drawings** (3.7.2), the **OpenPose "final pass"** (over-detailed, lost poses), **SAM 3D Body**
   (misread anime arms), and **SDPose as a ruler for pictures** (it failed on line art).
5. **The hands LoRA** (+5 s for no visible gain), **NAG** (no faster, aesthetic 5.09 against 6.01), the **T2I-Adapter**
   (no faster, line recall 81.7%), **`torch.compile`** (3-5% for minutes of warm-up per size), **2-step LoRAs** (lose
   0.2-0.5 aesthetic), **CFG on the first step only** (the negative keeps about 40% of its effect).
6. **Whole-picture low-denoise "tidy" passes**, and img2img chained from the previous output (colour drift).
7. **The IP-Adapter "style transfer" weight type** for colour-critical designs (it mixed colours across parts).
   **Any reference that shows pieces the current view hides**, which is the v2 transplanting failure. An IP-Adapter
   reference, if used at all, should be the current view's render.
8. **Area words without the prompt in front** (weak and destructive), and `ConditioningSetMask` over a combined prompt.
9. **cosketch's numbers as final settings.** They were tuned on sketches, at DMD2 8 steps and CFG 1.5, on one user's
   drawings. Holds and denoise values need re-tuning for 3D renders and for 28 steps at CFG 6.

---

## 7. Open questions

1. **Which Amanatsu does the user mean by "V2"?** The repository `Unzanezx/ananmatsu_v2` contains v1.1. The author's
   real v2, "more sensitive to artist tags", was never run by cosketch, and its file and licence aren't on record.
   Confirm with the user before freezing templates. Amanatsu's licence is unknown on the mirror.
2. **Line-art-anime on render line passes.** Does it hold at 0.65-0.7 as it does on hand sketches and XDoG lines? And
   does a held guide suppress invented accessories as much as it suppresses new strokes (14.7% against 39.1% recall of
   hidden strokes)? Not tested.
3. **Depth.** No depth or normal ControlNet was ever run in cosketch. The convention (near white, background black)
   and the hold (0.5 until 0.6) are untested. Is NoobAI's normal ControlNet trained on view-space normals with the same
   axes?
4. **Arm B.** Colour hold was tuned on hand-painted flats, at DMD2 8 steps, on one sheet. Is 0.2 right on rendered flat
   colours, at 28 steps CFG 6, and for painterly styles that should change values and texture?
5. **Redo on tiny pieces.** Redo was measured on hair, a hand and an empty stomach in sketch-style pictures. It was
   never measured on 18-128 px accessories, at the 4 times enlargement its minimum crop gives, or with versions chosen
   automatically.
6. **DMD2 and style LoRAs.** Only two style LoRAs were run, with DMD2 at 0.9. Do artist and painterly LoRAs keep their
   look at CFG 1.5 and 8 steps? If not, the DMD2 arm only fits flat styles.
7. **The ControlNet windows in 6.2** are computed, not observed. A dozen renders at denoise 0.6 with ends 0.6 / 0.75 /
   0.9 would settle it.
8. **Speed for the real templates.** cosketch never timed a 1 MP picture with two ControlNets, img2img and three
   LoRAs, or a FaceDetailer at full steps, on a 5090. Measure them with the runner on the first pipeline instance.
9. **FaceDetailer on stylised render faces.** It was tried on sketch pictures only. The report's v2 failures include
   heads; the hand pass invented a detail once.
10. **The NoobAI inpaint ControlNet and the Fooocus inpaint patch** as alternatives to plain Differential Diffusion for
    seams. Neither was tried. Fooocus's README says distilled merges don't work, so it is untested with DMD2.

---

## 8. Sources

**cosketch documents** (`D:\Projects\Apps\cosketch-native\docs\`):
- `GENERATION.md`: 9-28 (workflow), 30-45 (ids), 47-61 (runs and caching), 63-82 (inputs), 84-119 (takes, colour,
  rough), 121-135 (timing, requirements), 137-195 (style LoRAs, detailers), 197-268 (proportion fixer), 270-301
  (clients and builder), 386-411 (regions), 413-456 (suggestions), 458-498 (fix, reference).
- `MODELS.md`: 82-99 (the 3D layer for the AI).
- `CONTROLNET-RESEARCH.md`: 12-44, 64-122, 124-152, 156-221.
- `SKETCH-LOOK.md`: 12-56, 58-146, 160-208.
- `MODEL-SPEED.md`: 26-117, 408-426.
- `LESSONS.md`: 6-66, 331-338, 368-399.
- `GPU.md`: 35-92.
- `DECISIONS.md`: D19 232-243, D35 448-460, D68 909-943.
- `STATUS.md`: 8-20, 147-185, 768-868.
- `research/RESULTS.md` (all of it); `research/README.md`: 15-63.
- `research/sources/control.md`: 717-826; `backbones.md`: 49-78; `eval-device.md`: 1038-1045.
- Pictures in `design/`: `lora-styles-2026-11-15.png`, `detailers-2026-11-15.png`,
  `proportions-redraw-arms-2026-11-16.png`.

**cosketch code:**

| File | Lines | What |
|---|---|---|
| `pc/web/graph.js` | 1-768 | `buildGraph` 219-302, LoRAs 153-196, regions 304-492, settle 597-618, colour 667-694, guides 695-721, rough 723-747, 3D 749-767 |
| `pc/web/fix.js` | 1-153 | |
| `pc/web/detail.js` | 1-129 | |
| `pc/web/suggest.js` | 1-395 | |
| `pc/web/proportion.js` | 253-320 | |
| `pc/web/ref.js` | 1-73 | |
| `pc/web/comfortable.js` | 9-42, 136-246, 540-622 | |
| `pc/web/app.js` | 1690-1974, 3148-3341, 3560-3562, 4064-4072, 4165-4185, 4328-4352, 4383-4411, 4503-4515, 4638-4692 | |
| `pc/web/index.html` | 198-200, 253, 291-333, 355-371, 424-426, 557-558, 585 | defaults |
| `pc/workflows/poser-loop.api.json` | | the base workflow |
| `pc/README.md` | 155-182, 311-316, 387-444, 499-506 | |
| `android/app/src/main/java/app/cosketch/gen/Graph.kt` | 117-146, 155-209, 282-372, 393-547 | |
| `android/app/src/main/java/app/cosketch/gen/Fix.kt` | 14-181 | |
| `android/app/src/main/java/app/cosketch/gen/Comfy.kt` | 92-219 | |
| `android/app/src/main/java/app/cosketch/gen/Generator.kt` | 98, 281, 330-342, 503-504 | |
| `android/app/src/test/resources/graph-cases.json` | | `graphs` 0-31 (e.g. 5 "built on the last picture", 13 "lineart guide", 16 "colour layers", 20 "reference", 22 "a 3D depth guide", 25 "style loras, refine", 28 "areas and people"); `fix.graphs` 0-4 |
| `tools/research/runner.py` | 1-189 | |
| `tools/research/metrics.py` | 1-240 | |
| `tools/research/jobs.mjs` | 26-163 | |
| `tools/research/testset.py` | 36-67 | the evaluation text-to-image graph: euler_ancestral / normal, 28 steps, CFG 6 |
| `tools/gen-speed/guides.mjs` | 1-45 | |

**The pipeline's own files:**
- The Comfortable catalog, `E:\Projects\comfortable-vastai\catalog\catalog.json`: entries `dmd2-sdxl`,
  `noob-controlnets`, `noob-openpose`, `noob-inpaint`, `ipadapter-sdxl`, `face-detailer-kit`, `hands-illustrious`,
  `smooth-negative-hands`, `style-flat-color-style-illustrious`, `style-fantasy-graphite-sketch-illustrious`; no
  Amanatsu entry.
- The draft report, `E:\Projects\comfortable-vastai\reports\Automatic character LoRA pipeline.md`: 311-348.
- Note `03_stylisation.md`: 411-515.

**Outside:**
- Hugging Face API, `https://huggingface.co/api/models/Unzanezx/ananmatsu_v2` (and `?blobs=true`), read 2026-11-26:
  - files: `amanatsuIllustrious_v11.safetensors`, `anima_baseV10.safetensors`, `IFL_v1.0_IL.safetensors`, three pixel
    and hair LoRAs, `README.md`;
  - licence "unknown"; created 2026-04-19, modified 2026-09-06.
- Amanatsu (Illustrious) on CivArchive: https://civarchive.com/models/1325426
