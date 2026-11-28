# 15 · cosketch: ControlNet and structure-fidelity research, read for the character-LoRA pipeline

Compiled 2026-11-26 from the user's cosketch repo, read only. Source of truth: `D:\Projects\Apps\cosketch-native\docs\`
(`docs/STATUS.md` is the running log). The older copy `E:\Projects\cosketch` is an empty folder today. Nothing in
cosketch was built, run, started or changed, and no GPU was rented. The one computation done for these notes is the
schedule table in section 7. It re-implements ComfyUI's scheduling arithmetic in a few lines of NumPy (the code is in
section 7) and reproduces cosketch's own table exactly before it is applied to W1's settings.

**Marks**, as cosketch uses them:
- **measured**: numbers from a run with a stated protocol;
- **observed**: seen on pictures by the user or an agent, without a metric;
- **decided**: a setting or rule the project chose;
- **inferred**: reasoning, web research that was never run in cosketch, or my transfer to the LoRA pipeline.

Paths are relative to `D:\Projects\Apps\cosketch-native\` unless they are absolute. `file:N` means line N, `file:N-M` a
range.

---

## 0. The short version

1. **The checkpoint behind every number is Amanatsu Illustrious v1.1**, `amanatsuIllustrious_v11.safetensors` (6.9 GB,
   Civitai 1325426, by Ikena). The user's "ananmatsu SDXL V2" is the name of the Hugging Face mirror it was downloaded
   from (`Unzanezx/ananmatsu_v2`), not the model version. A real Amanatsu v2 exists ("more sensitive to artist tags", per
   its author) and cosketch never ran it. (observed: `docs/GPU.md:53`, `docs/USER.md:6-7`, `pc/README.md:566`,
   `pc/tools/build-workflow.mjs:59`; v2's behaviour is web research, `docs/research/sources/backbones.md:62-64`.)
2. **Fidelity was measured ControlNet++-style.** The same extractor that made the input lines (XDoG) re-extracts lines
   from the output. The skeletonised input lines are then compared with distance transforms: recall within 2, 4 and 8 px,
   precision within 4 px, and Chamfer distance. The code is `tools/research/metrics.py:86-114`. (measured, as a method)
3. **The NoobAI lineart_anime ControlNet at strength 0.7, ending at 0.7 of the schedule, kept 98.9–99.2% of the lines
   within 4 px** (95.7–96.4% within 2 px) with DMD2 at 4–8 steps and CFG 1.5. Normal 28-step sampling at CFG 6 with the
   same guide kept 95.9% (90.6% within 2 px). (measured, RTX 4090, 15 sketches × 2 seeds)
4. **Three ablations of the guide:**
   - no guide: 55.0% recall, Chamfer 11 px;
   - the T2I-Adapter sketch SDXL in its place: 81.7% (64.7% within 2 px), and no faster;
   - ending the guide one step earlier (0.5 instead of 0.7 at 4 steps): 95.7% (88.1% within 2 px).
   (measured)
5. **The guides on the user's own sketches** (observed):
   - Canny copies literally, placeholders included.
   - Lineart keeps the strokes closest.
   - Softedge copies the hatching.
   - Scribble (PiDiNet) reinvents the most.
   - AnyTest v4 is faithful and clean, but draws whatever is in the guide image: a fake app toolbar, a panel border.
6. **A line guide over a blank area means "keep this blank".** It is an instruction, not a gap. When the model should
   invent somewhere, mask the guided conditioning to that region (`guideFree`). (observed, plus measured in the
   completion test)
7. **Depth and normal ControlNets with Amanatsu were built into the app and never run on a GPU.** The only depth
   evidence comes from the archived 3D mannequin, where the depth map "pushes toward the doll's shape" (observed). An
   OpenPose skeleton alone never carried an unusual pose: 56 runs on 4 checkpoints (measured).
8. **ComfyUI's ControlNet start and end percent are fractions of the full noise schedule, not of the steps an img2img
   run executes.** With W1's denoise of 0.55–0.7 and the draft's end values, the ControlNets hold far fewer steps than
   the numbers suggest:
   - depth ending at 0.5 holds 3–8 of 28 steps;
   - in a region pass at denoise 0.35–0.5, a line-art end of 0.5 holds 0 steps (0.6 also holds 0 at denoise 0.35), and
     only an end of 1.0 holds every step.
   (inferred from ComfyUI's code, which cosketch documented; section 7)
9. **A masked Differential Diffusion redraw left the outside at the VAE's noise level**: a mean difference of 1.8 of 255,
   against 5.4 for a whole-picture redraw at the same strength. Adding an OpenPose ControlNet changed nothing, because the
   lines already held the limbs. (measured, 1 sketch, RTX 3090)
10. **How ComfyUI was started changed the speed 1.4–7×.** A 28-step, CFG-6, 1 MP picture with one ControlNet took 4.35 s
    on a 4090 and 3.38 s on a 5090 (with PyTorch attention). Batching saved under 10% a picture. (measured)

---

## 1. The setup every number rests on

| Item | Value | Mark | Source |
|---|---|---|---|
| Checkpoint | `amanatsuIllustrious_v11.safetensors` (Amanatsu Illustrious V1.1, an Illustrious-XL finetune) from the third-party HF mirror `Unzanezx/ananmatsu_v2` (created 2026-04-19, no licence metadata) | observed | `docs/research/README.md:20-23`, `docs/research/sources/eval-device.md:1037-1045`, `pc/README.md:566` |
| Amanatsu v2 | Exists. The author says it is "more sensitive to artist tags". Recommended 832×1216, "signature" in the negative, character tags such as rem_(re:zero) pruned. Never tested in cosketch. | inferred (web research) | `docs/research/sources/backbones.md:62-64` |
| Speed LoRA | `dmd2_sdxl_4step_lora.safetensors` at 0.8 (CC BY-NC-SA). Previews 4 steps (3 on the PC page since 2026-11-18), refine 8, CFG 1.5, euler/simple | decided | `docs/research/paper/paper.tex:298-305`, `docs/GENERATION.md:47-56`, `docs/DECISIONS.md:909-943` |
| Line ControlNets | Eugeoter NoobAI-XL (eps, trained on NoobAI-XL EarlyAccess, FAIPL-1.0-SD): `noob_sdxl_controlnet_lineart_anime.fp16`, `…_canny.fp16`, `…_scribble_pidinet.fp16`, `…_softedge_hed.fp16` (2.5 GB each); `CN-anytest4_illustrious2_A` (2vXpSwA7/iroiro-lora, CreativeML OpenRAIL-M) | observed | `docs/GENERATION.md:17-18`, `pc/web/graph.js:699-703`, `docs/CONTROLNET-RESEARCH.md:64-70`, `docs/research/sources/eval-device.md:1020-1025` |
| Research GPUs | RTX 4090 (Vast, Poland, $0.435/h, 6-CPU quota); RTX 5090 (South Korea, $0.556/h). ComfyUI 0.44, PyTorch 2.10, CUDA 12.8. `--highvram`, PyTorch SDPA, `--fast fp16_accumulation autotune fp8_matrix_mult`, CPU threads capped at the quota | measured setup | `docs/research/RESULTS.md:8-16`, `docs/research/paper/results.tex:5-12` |
| Resolution | About 1 MP in one of seven SDXL buckets (768×1344 … 1344×768) | decided | `docs/GENERATION.md:75-78`, `docs/research/paper/paper.tex:243-250` |
| Research model setup | Amanatsu v1.1 + DMD2 0.8 + lineart_anime at λ = 0.7, end e = 0.7 unless stated, TAESDXL for previews | decided | `docs/research/paper/results.tex:14-19` |

---

## 2. Which structure-control methods were tried

### 2a. Run on a GPU with Amanatsu v1.1 (or other Illustrious / NoobAI checkpoints)

| Method (file) | How it was tested | Result | Mark | Source |
|---|---|---|---|---|
| **NoobAI lineart_anime** (`noob_sdxl_controlnet_lineart_anime.fp16`), lines inverted (white on black) | The research ladder: 15 sketches × 2 seeds, every rung; the sketch-look rounds; the user's sketches | 98.9% recall within 4 px (preview), 99.2% (refine); "kept closest to the bold strokes, with their motion lines"; with sketch words: "a sketch over the rough" | measured + observed | `docs/research/data/tables.md:3-11`; `pc/README.md:118`; `docs/SKETCH-LOOK.md:73-84` |
| **NoobAI canny** (`…_canny.fp16`) | The user's sessions; the sketch-look round 2 | "Holds every edge exactly, placeholders included"; "a box head with a smiley came out as a mask or a sign"; thick strokes become "black outlines over a flat or nearly empty figure"; "often leaves the figure as uncolored line art". The user's default since 2026-11-13: 0.65 | observed, decided | `pc/README.md:116`, `:120-123`, `:515-519`; `docs/SKETCH-LOOK.md:77-78` |
| **NoobAI scribble_pidinet** (`…_scribble_pidinet.fp16`) | Five-guide comparison (2026-11-09); the user's sessions | Best of five on 2026-11-09 at 0.7 ("kept the pose, turned placeholders into real parts, colored the figure"). Below 0.75 it reinvents ("the picture becomes something else"); at 0.5 it loses poses; "scribble doesn't hold empty paper empty" | observed | `pc/README.md:117`, `:125`, `:520-533` |
| **NoobAI softedge_hed** (`…_softedge_hed.fp16`), inverted and blurred (`ImageBlur` radius 3, sigma 1.5) | The user's sketches; the sketch-look round 2 | "Faithful but copied the hatching (unfinished-looking)"; 0.75 gave "very faint, grey" | observed | `pc/README.md:118`; `pc/web/graph.js:705`; `docs/SKETCH-LOOK.md:82` |
| **NoobAI scribble_hed**, PiDiNet at 0.5 | Five-guide comparison (2026-11-09) | "HED and PiDiNet at 0.5 drifted off the pose. Lineart behaved like canny." | observed | `pc/README.md:520-523` |
| **AnyTest v4, Illustrious, A** (`CN-anytest4_illustrious2_A`), plain lines | The user's sketches; the sketch-look rounds | Faithful with clean lines, "once drew a fake app toolbar across the top"; "clean comic inks, a fake panel border at the edge" (0.7); closer at 0.9 until 1.0 | observed | `pc/README.md:118`; `docs/SKETCH-LOOK.md:83-84`, `:133` |
| **T2I-Adapter sketch SDXL** (`t2i_adapter_sketch_sdxl.fp16.safetensors`, through `ControlNetLoader`) | Research ablation D4t_t2i at **strength 0.9, end 0.5** | 81.7% recall within 4 px, 64.7% within 2 px, Chamfer 2.6 px; 0.735 s against 0.718 s: not faster | measured | `tools/research/jobs.mjs:46`, `:110`; `docs/research/data/tables.md:23`; `docs/LESSONS.md:382` |
| **No line guide** (hold 0) | Research ablation D4t_nocn | 55.0% recall, Chamfer 11.0 px, LPIPS to the refine 0.376 | measured | `docs/research/data/tables.md:22` |
| **A second, weak, early guide** ("Rough": the same ControlNet at 0.35, ending at 0.5) | The construction sketch | "As Lines, the knee circles came out as smiley knee pads… As Rough (0.35 or 0.5), none of that, with the same stance" | observed, decided | `pc/README.md:322-326`; `docs/GENERATION.md:116-118`; `docs/LESSONS.md:49-50` |
| **A region-masked guide** (`guideFree`: the guided prompt masked to where lines are, a plain copy elsewhere) | Completion test (lower 40% of each drawing hidden; 8 variants) | Recall of hidden strokes 62.0% at 56% precision released, against 23.1% at 76% held | measured | `docs/research/RESULTS.md:128-151`; `pc/web/graph.js:427-475` |
| **OpenPose skeleton**: NoobAI OpenPose; xinsir SDXL OpenPose | Raised-hand test, 56 runs, on Amanatsu v1.1, NoobAI-XL 1.1, WAI-NSFW-illustrious v17 and Illustrious-XL 2.0, pose strength 0.8–1.5 | Never better than 0.31 (wrist distance as a share of image height; 0.3 = chest, 0.5 = floor). xinsir's was worse: "no lift, and burned colours at 1.3". Moving the limb's own lines plus "arm up": **0.01** | measured | `pc/README.md:538-551`; `pc/archive/3d-pose/README.md:25-26` |
| **NoobAI depth** (`noob_sdxl_controlnet_depth.fp16`, mannequin depth, strength slider default 0, end 0.6) | The archived poser loop | "It pushes toward the doll's shape"; "The mannequin's depth made it worse" (with a mis-read pose) | observed | `pc/archive/3d-pose/app-pose-parts.js:10`, `:338-343`; `pc/archive/3d-pose/readme-section.md:24`; `pc/README.md:526` |
| **The 3D layer's depth, normal and OpenPose guides** (renderer passes, Hold 0.5, end 0.6) | Built and unit-tested only | "Not checked on a real GPU yet (no ControlNet for these on the instance)" | decided (untested) | `docs/MODELS.md:82-98`; `docs/DECISIONS.md:448-460`; `docs/STATUS.md:1146-1153`; `docs/GENERATION.md:65-67` |
| **IP-Adapter** `noob_ipa_mark1` + CLIP-ViT-bigG (`IPAdapterAdvanced`: linear, concat, V only, start 0, end 1) | `pc/tools/test-ipadapter.py` (weights 0.4/0.6/0.8; linear and style transfer) | "Linear 0.6 put each colour on its part and kept the sketch's pose. 'Style transfer' mixed colours across parts. 0.8 copies more of the reference's look." +150 ms a preview; the first CLIP encode 4.2 s | observed, measured (time) | `pc/README.md:386-401`; `pc/web/ref.js:34-37`; `pc/tools/test-ipadapter.py:103-111`; `docs/MODEL-SPEED.md:66-68` |
| **Style LoRAs with the guide** (Fantasy Graphite Sketch 0.9, Flat Color 0.9, with DMD2 and canny 0.65) | One sketch, 4090 | "The pose held in all three", 3–4 s warm | observed | `docs/GENERATION.md:158-162` |

### 2b. Researched on the web only (never run in cosketch)

All inferred. File names and settings are from `docs/CONTROLNET-RESEARCH.md` unless noted.

| Candidate | What cosketch recorded | Fit for the render lock | Source |
|---|---|---|---|
| NoobAI depth, depth_midas-v1-1, normal, openpose, tile, blur, manga_line, scribble_hed, lineart_realistic (Eugeoter) | Model cards are empty. tile is "Krita's blur/unblur model"; a Civitai user got worse results with it, and the author says it "depends on parameters". blur (4.66 GB) "destroys details through blurring and reconstructs them" | The depth (and normal) files are the first ones to test for W1. tile or blur on the render could hold colour and layout loosely | `docs/CONTROLNET-RESEARCH.md:72-83` |
| Chenkin Illustrious-XL Lineart Anime (Civitai 1020431, `illustriousXLLineart_v10`, 4.66 GB) | Trained on Illustrious-XL itself. A user: other lineart ControlNets "yellowed the colours", this one didn't. The same set has canny, depth, softedge, tile, shuffle and openpose | A lineart candidate against NoobAI's | `docs/CONTROLNET-RESEARCH.md:84` |
| MIC-Lab Illustrious XL v1.1 ControlNets (canny, depth_midas; fp16 2.5 GB) | Trained on Illustrious v1.1, the version Amanatsu v1.1 is named for; unverified that it is the base | A depth candidate matched to the base | `docs/CONTROLNET-RESEARCH.md:86` |
| Chenkin-UniControl-XL (2026-04-10) | NoobAI lineage. A Fuse mode merges 2–3 conditions in one ControlNet pass. Needs the `chinoll/ComfyUI-Advanced-ControlNet` fork. No published settings | Lineart plus depth in one pass, at the cost of a custom node pack | `docs/CONTROLNET-RESEARCH.md:21`, `:87` |
| xinsir union / union promax | SDXL base; types set by `SetUnionControlNetType`. "A user reports it works on Illustrious/NoobAI" (unverified) | The draft's alternative for depth or normal; at risk of not fitting (next row) | `docs/CONTROLNET-RESEARCH.md:57` |
| Every SDXL-base ControlNet (xinsir, MistoLine, control-LoRA, T2I-Adapters) | Krita AI Diffusion uses NoobAI's own models for Illustrious because "weights have diverged significantly enough to require their own set of control models" | Prefer NoobAI- or Illustrious-trained models for Amanatsu | `docs/CONTROLNET-RESEARCH.md:40-42`; `docs/research/paper/paper.tex:125-126` |
| kohya ControlNet-LLLite (anime canny and fake scribble, 921 training images), bdsqlsz LLLite (Kohaku-XL; lineart_anime_denoise) | "Highly experimental"; the smallest SDXL control that can be trained | A per-project control could be trained on the renders' (line, picture) pairs (`docs/research/MAP.md:176-177`) | `docs/CONTROLNET-RESEARCH.md:61-62`; `docs/research/sources/control.md:124-131` |
| Reference-only (Advanced-ControlNet reference nodes) | Unclear at CFG 1.5 with DMD2; Krita uses IP-Adapter instead. Low priority | Low | `docs/CONTROLNET-RESEARCH.md:117`; `docs/research/sources/control.md:418-425` |
| InstantStyle (block-targeted IP-Adapter), InstantStyle-Plus (tile ControlNet plus inversion), Ctrl-X, Plug-and-Play features, StyleAligned | InstantStyle: inject style blocks only, so content does not leak (try-next). Ctrl-X on SDXL: 10.91 s against 6.21 s for ControlNet + IP-Adapter on an H100 | Style from a reference without its shapes; never tested | `docs/research/sources/control.md:355-490` |
| ControlNet++ reward fine-tune | +13.4% SSIM on line art over ControlNet | Training; a later option | `docs/research/sources/control.md:88-95` |
| Anima + Anima-LLLite any-test-like v2 / inpainting v2 | The arms of a settling experiment were defined but not run | See section 8.6 | `docs/research/sources/backbones.md:148-212`, `:1097-1130` |
| Qwen-Image ControlNets and edit models; FLUX.2 klein 4B | Too heavy for previews. Qwen-Image-Edit 2509 accepts depth, edge, keypoint and sketch maps natively. FLUX.2 klein 4B is Apache-2.0, 4 steps, about 13 GB | See section 8.6 | `docs/research/sources/control.md:207-224`, `:845-861` |

---

## 3. How fidelity to the input structure was measured

**The rule:** "one ruler for both". The input lines and the output's lines are found by the same extractor, following
ControlNet++'s controllability measure, which re-extracts the condition from the output.
(decided: `docs/research/paper/results.tex:36-43`; `docs/research/sources/eval-device.md:17-26`)

**The test set** (`tools/research/testset.py:1-11`, `:36-67`; `docs/research/paper/results.tex:21-27`):
- 3 construction sketches by the user (one figure, 3 framings);
- 12 pseudo-sketches. These are pictures made by the same checkpoint (28 steps, CFG 6, euler_ancestral/normal, no
  control, SFW prompts, adult characters), turned into lines by XDoG: σ 0.9, k 1.6, τ 0.985, φ 200, ε 0, with
  components under 40 px removed.

**The metrics** (`tools/research/metrics.py:1-13`, `:86-149`):
- The output's lines: `xdog(out_rgb) < 0.5`, with the same parameters.
- The input's lines: ink is luma below 200 in any channel, then `skeletonize`.
- `rec{2,4,8}`: the share of the input's skeleton pixels that have an output line within t px (`distance_transform_edt`
  of the output's lines).
- `prec4`: the share of the output's skeleton pixels within 4 px of an input line. This catches added lines.
- `chamfer`: the mean distance from the input's centre lines to the output's lines, capped at 50 px.
- All computed at the input's own size, so pictures made at other sizes meet the same ruler.
- Also measured: LPIPS (alex) and SSIM (Gaussian σ 1.5) against reference configurations; mean ΔE in CIE Lab
  (`de_<R>`); CLIP-T (OpenAI ViT-L/14, cosine × 100); the LAION aesthetic MLP (`sac+logos+ava1-l14-linearMSE.pth`);
  `lpips_gt` against the pseudo-sketch's source picture.

**The protocol** (`docs/research/paper/results.tex:29-34`; `tools/research/runner.py:1-6`, `:46-60`):
- one warm-up run, three timed runs and one picture per seed (11 and 777);
- each timed run perturbs the fit node by a millionth of a megapixel, so every node that depends on the sketch runs
  again while the text encodings stay cached, as after a real stroke;
- medians over 45 timed runs per configuration;
- quality as means with 95% bootstrap intervals over 30 sketch–seed pairs, and paired differences for the main
  comparisons.

**Planned but not used:** Holm correction across metrics and the artist's blind pairwise choices. (decided:
`docs/research/MAP.md:296-312`)

**Limitations the project recorded** (`docs/research/paper/discussion.tex:26-44`):
- The pseudo-sketches come from the same checkpoint, which favours it.
- The line metric "measures agreement with one ruler, not perceived fidelity".
- CLIP-T and the LAION aesthetic were not built for anime line art and are reported as secondary.
- No human judgement was collected.
- One backbone, one LoRA, one guide.
- "The negative results for the T2I-Adapter and the built-in NAG node are about these implementations, not the
  methods."

**Also on record:**
- "SDPose as a ruler for the results didn't work on these line-art pictures (legs not found, a forearm read as 3
  heads)." (observed, `docs/GENERATION.md:246-247`)
- A strength-matched comparison was not run for the T2I-Adapter. It ran at 0.9 until 0.5 (2 of 4 steps), against the
  ControlNet's 0.7 until 0.7 (3 of 4 steps): `tools/research/jobs.mjs:110`. Ending the ControlNet at 0.5 by itself cost
  3.2 points, so the T2I gap of 17 points stands, but it is partly confounded. (inferred from the job file)

---

## 4. Measured results

### 4.1 The ladder: from normal diffusion to the shipped preview (RTX 4090, 1 MP, lineart 0.7 until 0.7)

All measured. Recall within 2 px, precision within 4 px and `lpips_gt` are read from
`docs/research/data/summary.json` (`quality.ladder`). The rest is from `docs/research/data/tables.md:3-11` and
`docs/research/RESULTS.md:27-52`.

| Config | Steps / CFG | GPU s | Recall ≤2 px | Recall ≤4 px | Precision ≤4 px | Chamfer px | Aesthetic | CLIP-T | LPIPS to source picture |
|---|---|---|---|---|---|---|---|---|---|
| N28: normal sampling, same guide | 28 / 6 | 4.346 | 90.6% | 95.9 [95.0, 96.8] | 84.2% | 0.9 | 5.99 | 24.3 | 0.133 |
| N20c7: the app's Turbo-off refine | 20 / 7 | 3.293 | 89.1% | 95.0 | 83.2% | 1.0 | 5.98 | 24.2 | 0.130 |
| D8: refine, DMD2 | 8 / 1.5 | 1.450 | 96.4% | 99.2 [98.9, 99.4] | 77.1% | 0.4 | 6.06 | 23.8 | 0.166 |
| D4: 4 steps, full VAE | 4 / 1.5 | 0.850 | 95.4% | 98.7 | 77.2% | 0.5 | 5.99 | 23.9 | 0.161 |
| D4t: preview as shipped | 4 / 1.5 | 0.718 | 95.7% | 98.9 [98.6, 99.1] | 76.2% | 0.5 | 6.01 | 23.6 | 0.166 |

- **Paired** (`summary.json` `paired`): preview − N28 recall within 4 px = **+3.0 points [2.2, 3.8]**; refine − N28 =
  +3.2 [2.4, 4.1]. Aesthetic difference +0.02 [−0.06, 0.10] (no change). CLIP-T −0.7 [−1.1, −0.3]. (measured)
- **The distilled pictures are "different pictures, not degraded copies"**: LPIPS about 0.12 to the normal-sampling
  picture of the same seed, against 0.03 between the two non-distilled settings. (measured,
  `docs/research/paper/ladder_quality.tex:6-8`)
- **"On the construction sketch the refine keeps the mannequin's joint circles as drawn"**: a literal hold copies
  construction strokes. (observed, `docs/research/RESULTS.md:41-42`)
- **Precision is lower with DMD2** (76–77% against 84%): it draws more lines away from the input. Part of this may be
  the test-set bias, since the pseudo-sketches are XDoG lines of 28-step CFG-6 pictures. (measured; the reason is
  inferred)

### 4.2 The step sweep (the "pareto" figure)

Measured: `docs/research/data/tables.md:31-46`; `docs/research/paper/pareto_text.tex:3-19`.

- **The same price per step:** 4 steps cost 0.83 s without DMD2 and 0.85 s with it; 8 steps 1.42 against 1.44 s.
- **Different value per step:**
  - normal sampling: 88.1% at 4 steps, 94.9% at 8, 95.4–95.9% at 20–28 (aesthetic 5.49 → 5.99); it never passed 96%;
  - DMD2: 93.7% at 1 step, 99.6% at 2, 99.8% at 3, 98.7% at 4, 99.4% at 6, 99.2% at 8 and 12 (aesthetic 4.78 at 1
    step, 5.91 at 3, 5.99 at 4, 6.06 at 8).
- **The verdict:** "DMD2 kept the lines at every step count from two up, while normal sampling never passed 96%."
  (`docs/research/paper/fidelity_verdict.tex:4-5`)

### 4.3 Ablations that concern the guide (the preview, RTX 4090)

Measured: `docs/research/data/tables.md:13-29` and `summary.json`.

| Variant | GPU s | Recall ≤2 / ≤4 / ≤8 px | Precision ≤4 | Chamfer | Aesthetic | LPIPS to refine |
|---|---|---|---|---|---|---|
| As shipped (lineart 0.7 until 0.7 = 3 of 4 steps) | 0.718 | 95.7 / 98.9 / 99.8 | 76.2 | 0.5 | 6.01 | 0.065 |
| **Guide ends at 0.5 (2 of 4 steps)** | 0.665 | **88.1** / 95.7 / 99.0 | 71.7 | 0.9 | **6.11** | 0.091 |
| **No guide** | 0.570 | 42.1 / 55.0 / 66.6 | 34.5 | 11.0 | 6.14 | 0.376 |
| **T2I-Adapter (0.9 until 0.5)** | 0.735 | 64.7 / 81.7 / 93.9 | 64.4 | 2.6 | 5.82 | 0.184 |
| CFG 1 (no negative) | 0.505 | 96.0 / 99.0 | 80.5 | 0.5 | 5.94 | 0.068 |
| CFG 1 + core `NAGuidance` (scale 5, α 0.5, τ 1.5) | 0.721 | 89.7 / 96.6 | 70.6 | 0.9 | **5.09** | 0.251 |
| 0.5 MP | 0.463 | 90.1 / 97.3 | 76.3 | 0.8 | 5.99 | 0.152 |
| 3 DMD2 steps | 0.601 | 99.0 / 99.9 | 80.9 | 0.2 | 5.89 | 0.083 |

Lessons from the table (the marks are as stated):
- A **longer hold** buys exactness; letting go earlier buys "finish". With the end one step earlier, recall within
  2 px fell 7.6 points and the aesthetic score rose 0.10. (measured)
- **The guide is about 20% of a preview's time**: about 50 ms on each active step at the guidance batch of two. On
  another host the measurement was 129–139 ms a step with it and 108 ms without. (measured:
  `docs/research/paper/ablations_text.tex:15-20`; `docs/MODEL-SPEED.md:61-65`)
- **Half the pixels blur small faces and hands.** (observed, `docs/research/paper/discussion.tex:18`; LPIPS measured)
- **The core NAG node at its defaults** saves no time and hurts the picture. (measured, `docs/LESSONS.md:380-381`)

### 4.4 The fidelity verdict (`docs/research/paper/fidelity_verdict.tex:1-6`)

"The distilled preview kept more of the sketch's lines than 28-step sampling … One plausible reason is the guidance
scale rather than the step count: at CFG 6 the model adds shading and texture that can displace lines, while the
distilled sampler at CFG 1.5 draws close to the sketch … The measures say nothing about the look the artist chose the
model for." The numbers are measured; the CFG explanation is inferred and was not isolated by an experiment.

### 4.5 The steadiness verdict (takes: img2img from an anchor at 0.7 with the guide)

Measured on 15 drawings revealed stroke by stroke over 6 frames, at refine settings:
`docs/research/data/tables.md:95-107`, `docs/research/paper/steady_text.tex`, `docs/research/paper/steady_verdict.tex`.

| Comparison | Built on the anchor | From scratch, same seed |
|---|---|---|
| All transitions: LPIPS to the previous picture | 0.042 | 0.038 |
| **Within a take** (n = 55) | **0.017** | 0.033 |
| **The first picture built on the anchor** (n = 16) | **0.083** | 0.018 |
| Line recall within 4 px | 99.0% (Chamfer 0.54) | 99.4% (Chamfer 0.39) |

- **This is cosketch's only measurement of img2img plus ControlNet fidelity**: denoise 0.7 from the anchor, lineart
  0.7 until 0.7, DMD2 8 steps. The start image costs about 0.4 points of recall and 0.15 px of Chamfer against a fresh
  redraw. (measured)
- **The verdict:** "takes do what they are for once a take is under way, but each new take pays for it with one
  visible jump." Redrawing an image at 0.7 moves it about 0.08 LPIPS even when the lines barely changed. (measured)
- **Chaining on the previous output drifts**: "blonde to orange over 30 updates". It also locked onto early guesses (36
  updates built on a head circle read as a diving helmet). Hence "build on the anchor, not the previous picture".
  (observed, `docs/LESSONS.md:27-28`)
- **A fix was built:** `settleFirst` redraws the first picture once at the same strength (`pc/web/graph.js:597-616`).
  It has not been measured. (decided)

### 4.6 The guides on the user's own sketches

Observed:
- **2026-11-09, five guides on three sketches.** Scribble PiDiNet at 0.7 was the best; HED and PiDiNet at 0.5 drifted
  off the pose; "Lineart behaved like canny". Canny was "too literal": placeholders became masks or signs, scribbles
  became "drips, squiggles or text signs", about ten runs stayed uncoloured line art, and loosening it (0.45, released
  at 50%) "looked great but lost the pose". (`pc/README.md:515-523`)
- **2026-11-13, the user's latest sketch** (`tools/gen-speed/guides.mjs`, sheet in `tools/test/out/guides`, not in git):
  lineart closest, softedge copies hatching, AnyTest faithful and clean with one fake toolbar, scribble reinvents the
  most. (`pc/README.md:118`)
- **The user's own numbers:** canny works best at 0.65; scribble needs 0.75 or more. (`docs/STATUS.md:888-893`;
  `pc/README.md:116-117`, `:125`)
- **Framing:** the model fills its frame with the figure. A figure drawn in the lower half was stretched to fill the
  frame; scribble at 0.9 mostly fixed it, canny made it worse, and cropping to the drawing fixed it.
  (`pc/README.md:528-533`)
- **Plain img2img** (RTX 3090, 2026-11-09): "At denoise 0.55 a line sketch stays line art, and at 0.8 the pose is lost.
  A ControlNet-held full redraw fixed this." (`pc/README.md:506`; `docs/LESSONS.md:12-13`)

### 4.7 The sketch-look rounds: what each guide does to a picture's "look"

Measured by a pixel score on one sketch: paper is luma ≥ 225, ink < 90, fill in between (`docs/SKETCH-LOOK.md:12-15`).
Round 2, with the sketch prompt, 8 steps, CFG 1.5 (`docs/SKETCH-LOOK.md:73-84`):

| Guide | Paper / ink / fill % | Look |
|---|---|---|
| Canny 0.55 | 79.2 / 15.7 / 5.1 | "the user's strokes as heavy marker lines" |
| Canny 0.75 | 83.8 / 12.8 / 3.4 | "the same, stiffer" |
| Scribble 0.75 | 85.6 / 8.0 / 6.4 | redraws the arm, hair and top |
| **Lineart 0.7** | 87.9 / 6.7 / 5.4 | "the user's lines kept, fine pencil drawing added" |
| Lineart 0.9 until 1.0 | 90.8 / 4.6 / 4.6 | "lighter, less added" |
| Softedge 0.75 | 92.2 / 1.6 / 6.2 | "very faint, grey" |
| AnyTest 0.7 | 81.0 / 14.1 / 4.9 | "clean comic inks, a fake panel border at the edge" |

Lessons for style:
- **The prompt matters most.** Sketch tags and a no-render negative alone took fill from 27% to 7%.
  (`docs/SKETCH-LOOK.md:34-37`)
- **The guide decides how the source lines are kept.** (observed)
- **Hold until 0.5 against 0.7**, for the "digital sketch": "let go earlier: the model sets its own line weight in the
  later steps", with CFG 2. (`docs/SKETCH-LOOK.md:120-122`)
- **Starting from the sketch** (img2img at 0.7–0.85) "only cleans what is drawn; nothing added below them".
  (`docs/SKETCH-LOOK.md:86-100`)
- **Words that trade fidelity for look:** "clean lineart" whitens the picture (`docs/LESSONS.md:32-33`). For soft
  colour, `anime coloring` is the Danbooru negative for cel shading (`docs/SKETCH-LOOK.md:196-205`).

### 4.8 Masked redraws (the proportion fixer's "heal")

Measured on one sketch, RTX 3090, seed 424242: `docs/GENERATION.md:231-245`. The number is the mean absolute
difference from the moved picture, 0–255.

| Way | Outside the mask | Inside | Face |
|---|---|---|---|
| A: building on the whole moved picture | 5.4 | 21.2 | 52 (face and hair repainted) |
| **B: masked** (`SetLatentNoiseMask` + `DifferentialDiffusion`) | **1.8** (encoding noise) | 14.4 | kept |
| C: B + the OpenPose ControlNet on the corrected skeleton | 1.8 | 14.7 | kept: "the lines already hold the limbs, so it's off" |

- **On the page with the GPU:** "outside the mask 2.5, colours within 0.3 levels". (measured)
- **The same graph pattern** (start from the picture's pixels, keep the latent outside a soft mask, blend back at the
  picture's resolution) is "seamless, 0 change outside" for area redos. Redrawing lines in a crop of the rough sketch
  instead "looked pasted in". (observed, `docs/LESSONS.md:64-66`; `pc/web/fix.js:112-120`)
- **A light img2img over a warped picture** (0.35 and 0.5) kept the proportions but "turned the colours greener and
  grainier". (observed, `docs/GENERATION.md:256-260`)

### 4.9 Colour holds

- **Colour layers through Differential Diffusion** (mask = 1 − hold where painted, blurred 4 px): "**Colour hold 0.2**:
  at 0.3+ the face blanked where skin was painted flat; at 0.1 the green jacket went teal." (observed, decided;
  `docs/GENERATION.md:110-113`; `pc/web/graph.js:670-692`)
- **Built on the picture's own colours, a 0.7 redraw drifted blue hair to teal, even with a mask.** (observed,
  `docs/LESSONS.md:46-48`)
- **IP-Adapter plus WD14 colour words:** "the yellow top and skirt came back; on the bare mannequin sketch the pose then
  drifted toward the reference's, so raise Hold your lines." (observed, `pc/README.md:399`)

### 4.10 Speed, instance and cost numbers worth carrying over

All measured:

| What | Number | Source |
|---|---|---|
| 28 steps, CFG 6, 1 MP, one ControlNet on 70% of the steps, RTX 4090 | 4.35 s GPU (about 157 ms a step) | `docs/research/data/tables.md:7`; `docs/research/paper/numbers.tex:99-101` |
| The same on an RTX 5090 with PyTorch attention | 3.38 s (1.25×); as rented 5.42 s | `docs/research/data/tables.md:60-74` |
| DMD2 refine, 8 steps, CFG 1.5 | 1.45 s (4090), 1.15 s (5090) | `docs/research/data/tables.md:9`, `:74` |
| Batching on a 4090 at 1 MP with CFG | 0.709 → 0.639 s a picture at batch 4: under 10% saved | `docs/research/data/tables.md:78-85` |
| Instance setup | 1.4× on one host (`--highvram` 0.96 → 0.69 s), 7× on another (a thread cap: 6.2 → 1.5 s); the best attention kernel flipped between hosts | `docs/research/paper/flags_text.tex:1-14`; `docs/LESSONS.md:370-379` |
| `--fast autotune` | about 2.5 s the first time at each image size: keep fixed buckets | `docs/LESSONS.md:36` |
| ControlNet VRAM | two 2.5 GB fp16 ControlNets fit beside the checkpoint on 24 GB; five at once ran out of memory under `--highvram`; `/free` when switching | `docs/CONTROLNET-RESEARCH.md:208-209`; `pc/README.md:118` |
| FaceDetailer, DMD2 8 steps | a face 1.9 s, two hands 3.7 s, the hands LoRA +5 s a run (weight switching); guide 512 or 768 both 3.7 s | `docs/GENERATION.md:185-193` |
| A side run without the checkpoint's loader | the next run reloads the model: 13.7 s against 2.5 s | `docs/GENERATION.md:58-61`; `docs/LESSONS.md:34-35` |
| Price per picture (my arithmetic) | 4.35 s × $0.435/h ≈ **$0.0005 per 28-step base pass** on a 4090, against about $0.065 per kept Seedream picture in the draft report | inferred |

---

## 5. The settings cosketch uses

These are tuned for rough hand sketches on Amanatsu v1.1. Each row says whether it transfers.

| Setting | Value | Mark | Source | Transfers? |
|---|---|---|---|---|
| Line guide input | NoobAI lineart_anime: lines white on black (`ImageInvert`); softedge: inverted and blurred (r 3, σ 1.5); AnyTest: plain dark-on-white | decided (checked on the 4090) | `pc/web/graph.js:695-712` | Yes: polarity per model |
| Hold, research default | lineart 0.7, `start_percent` 0, `end_percent` 0.7 (3 of 4 / 6 of 8 steps from noise) | decided, measured | `docs/research/paper/paper.tex:307-317` | As a start for txt2img only; see section 7 for img2img |
| Holds per guide (the user's) | Canny 0.65; Scribble 0.75 (and up); Lineart 0.7; Softedge 0.75; AnyTest 0.7 | decided | `pc/README.md:116-125` | Guide choice yes; numbers are sketch-tuned |
| Hold until for a looser look | 0.5 (the digital sketch, with CFG 2) | observed | `docs/SKETCH-LOOK.md:116-135` | As an end for style |
| Second, weak guide | the same ControlNet at 0.35, ending at 0.5: places things without copying their lines | decided | `pc/web/graph.js:723-747`; `docs/GENERATION.md:116-118` | Yes: depth or pose as a weak early guide |
| 3D-layer guide | its own ControlNet after the line guides, Hold 0.5, end 0.6; depth by default; the file found by name (`depth`, `openpose`/`pose`, `normal`, an SDXL-looking name first) | decided, **untested** | `pc/web/model3d.js:533-534`, `:597-603`; `pc/web/graph.js:749-770` | The structure, not the numbers |
| Depth image convention | white at the model's nearest point, 0.2 grey at its farthest, black behind, per view over the model's own depth range ("MiDaS-like") | decided | `docs/DECISIONS.md:454-458`; `pc/web/model3d.js:613-623` | Yes |
| Normal image convention | view-space normal × 0.5 + 0.5 (+X red, +Y green, toward the camera blue), background (0.5, 0.5, 1) | decided; whether it matches what NoobAI's normal model learned is not checked | `docs/MODELS.md:84-87`; `pc/web/model3d.js:613-623` | Check before use |
| Sampler for the measurements | euler / simple; DMD2 8 steps CFG 1.5 (refine) | decided | `docs/SKETCH-LOOK.md:49-55` | Mapping of end to steps depends on it (section 7) |
| Regional prompt | the whole prompt plus the area's words, the area's words first, strength 1.5 (tags) or 1.2 (areas), the prompt's other colour for the same thing dropped; the main prompt masked to outside the areas | decided, observed | `pc/web/graph.js:304-310`, `:413-503`; `docs/LESSONS.md:30-31`, `:58-63` | Yes, for per-piece prompts |
| Region-released guide | `guideFree`: each masked prompt keeps its mask × "not free" and gets a copy with its mask × "free" that skips the guides (`MaskComposite` multiply, not `ConditioningSetMask` over a combined prompt) | decided, measured | `pc/web/graph.js:427-475`; `docs/LESSONS.md:58-60` | Yes (section 8.1) |
| Released-guide reach | 48 px from the lines, Gaussian 8 px | measured | `tools/research/runner.py:33-44`; `docs/DECISIONS.md:920` | As a starting band |
| Fix (inpaint) crop | the mask plus 60% of its size (at least 48 px), at least 256 px a side, the nearest standard shape | decided | `pc/web/fix.js:11-35` | Yes, for seams |
| Fix soft mask | the painted mask blurred 8 px, brightened 1.8×; Differential Diffusion; denoise ("change") 0.9; 2 versions; seed + 104729 per round; optional scribble at hold, ending at 0.7 | decided | `pc/web/fix.js:17-23`, `:65-110` | Yes |
| Erased holes in a start image | 4 px cells grown by 6 cells (24 px) | decided | `pc/web/graph.js:539-546` | As a mask-growth default |
| FaceDetailer | `guide_size` 768, `max_size` 1024, `bbox_crop_factor` 3, `bbox_dilation` 10, `feather` 5, `noise_mask` true, `noise_mask_feather` 20, `force_inpaint` true; denoise 0.4 for faces, 0.5 for hands; the picture's model, prompt, seed, steps and CFG plus words for the part | decided, observed | `pc/web/detail.js:22-24`, `:55-71`; `docs/GENERATION.md:164-195` | Yes, as the region-pass base |
| IP-Adapter | `noob_ipa_mark1` + `CLIP-ViT-bigG-14-laion2B-39B-b160k`, `IPAdapterAdvanced` linear 0.6, concat, V only, 0–1 | decided | `pc/web/ref.js:34-37` | Only for colour or style references |
| WD14 tagger | `wd-eva02-large-tagger-v3`, threshold 0.35 (the small vit-v3 misread the eyes) | decided, observed | `docs/GENERATION.md:56`; `pc/README.md:400` | Yes, for QA |

---

## 6. Failures and lessons the project recorded

1. **Plain img2img fails on line art**: low denoise stays line art, high denoise loses the pose. The fix was a full
   redraw held by a ControlNet. (observed: `docs/LESSONS.md:12-13`; `pc/README.md:506`)
2. **Canny is too literal.** Placeholders become objects ("a box head with a smiley came out as a mask"), and thick
   strokes become black outlines. Loosening it loses the pose. (observed: `pc/README.md:515-519`)
3. **Scribble reinvents.** Below 0.75 the picture "becomes something else", and it "doesn't hold empty paper empty".
   (observed: `pc/README.md:117`, `:528-531`)
4. **Softedge copies hatching.** (observed: `pc/README.md:118`)
5. **AnyTest draws whatever is in the guide image**: a fake app toolbar, a panel border. The rule: "Nothing but lines in
   the guide". (observed: `pc/README.md:118`; `docs/SKETCH-LOOK.md:83`; `docs/CONTROLNET-RESEARCH.md:151-152`)
6. **A line guide over blank paper means "keep this blank".** Erasing gave paper, and a redo of white paper with the
   guide on stayed white. Holding the guide only around the lines grew hair there. (observed: `docs/LESSONS.md:54-57`;
   `pc/web/graph.js:495-502`)
7. **Construction lines in a strict guide are drawn in**: knee circles became knee pads, a box head became "a tape" on
   the face. They belong in a weak early guide. (observed: `pc/README.md:326`; `docs/GENERATION.md:248-255`)
8. **The 3D model's proportions leak in.** "With its thin limb drawn into the lines, the picture copied it"; the user
   called it "off-proportion, which denies the point of AI-guided sketching". Depth "pushes toward the doll's shape".
   (observed: `pc/archive/3d-pose/README.md:27`; `pc/archive/3d-pose/readme-section.md:24`)
9. **An OpenPose skeleton alone does not carry an unusual pose**: never better than 0.31 in 56 runs, and xinsir's model
   was worse. (measured: `pc/README.md:538-551`)
10. **The T2I-Adapter holds lines far less well and is not faster in ComfyUI.** (measured: `docs/LESSONS.md:382`)
11. **Chained img2img drifts** (colour, early guesses); build every pass on the anchor. (observed:
    `docs/LESSONS.md:27-28`)
12. **Each img2img redraw at 0.7 jumps about 0.08 LPIPS** even when the structure did not change. (measured:
    `docs/research/RESULTS.md:119-121`)
13. **`ConditioningSetMask` replaces masks; it does not intersect them.** Set over a combined prompt, it gave every part
    the same mask, and two areas' words spread over the picture and came to nothing. Multiply each part's own mask
    instead. (observed: `docs/LESSONS.md:58-60`)
14. **Area words alone are weak and destructive** ("boob" in its area gave extra breasts and a lost face). Area colour
    words lose to the main prompt's colour words, so put the area's words first. (observed: `docs/LESSONS.md:30-31`,
    `:61-63`)
15. **Pose detectors are not rulers for stylised pictures** (SDPose on line art). (observed: `docs/GENERATION.md:246-247`)
16. **Several ControlNets fill VRAM**: five at once ran out of memory. (observed: `pc/README.md:118`)
17. **The instance, not the model, can be the bottleneck.** Check `system_stats` argv and the CPU quota, and time a
    picture on every new host. Quote `COMFYUI_ARGS`. (measured, observed: `docs/LESSONS.md:36-43`, `:370-388`)
18. **Comfortable stops an idle instance after 30 minutes**, even with its shell in use; set `auto_stop_minutes` for a
    long batch. (observed: `docs/LESSONS.md:388-390`)
19. **Not tried, and still open in cosketch:** two ControlNets at once (lineart early plus AnyTest loose), the AnyTest B
    and v3 files, and the depth, normal and pose ControlNets on a GPU. (decided as next steps:
    `docs/SKETCH-LOOK.md:210-215`; `docs/MODELS.md:97-98`)

---

## 7. What start and end percent mean in an img2img run (the trap in W1's settings)

cosketch read ComfyUI's code for its 4- and 8-step previews (`docs/CONTROLNET-RESEARCH.md:156-180`; observed in the
code):
- A ControlNet runs on a step only when that step's sigma lies between `percent_to_sigma(start)` and
  `percent_to_sigma(end)` (`comfy/controlnet.py` `get_control`).
- `percent_to_sigma(p)` is sigma at timestep `(1 − p) × 999` (`comfy/model_sampling.py`).
- With denoise d < 1, `KSampler` builds a schedule of `int(steps / d)` steps and runs only its last `steps`
  (`comfy/samplers.py` `KSampler.set_steps`).

So the window is a fraction of the **whole** noise schedule. An img2img run that starts at timestep ≈ d × 999 skips
the early part of every window. cosketch's own example: "With Build on last (denoise 0.7) … end 0.7 holds 3 of 4 and
end 0.5 holds 2" (`docs/CONTROLNET-RESEARCH.md:178-179`). Steps outside the window skip the ControlNet entirely.

The code below re-implements this for SDXL (eps; scaled-linear betas from 0.00085 to 0.012 over 1000 steps). It
reproduces cosketch's table exactly:
- from noise: end 0.25 → 1 of 4 and 2 of 8, end 0.5 → 2 and 4, end 0.7 → 3 and 6, end 0.8 → 4 and 7;
- at denoise 0.7: end 0.7 → 3 of 4, end 0.5 → 2 of 4, and 5 of 8 at 8 steps.

Applied to the draft report's W1 (28 steps, start 0). The cells are steps held out of 28. "Starts at t" is the first
timestep the img2img run executes. (**inferred**: computed, not run on a GPU)

| Scheduler | Denoise (starts at t) | end 0.5 | 0.6 | 0.7 | 0.75 | 0.8 | 0.9 |
|---|---|---|---|---|---|---|---|
| simple | 0.55 (559) | 3 | 8 | 13 | 16 | 18 | 23 |
| simple | 0.6 (608) | 5 | 10 | 15 | 17 | 19 | 24 |
| simple | 0.7 (699) | 8 | 12 | 16 | 18 | 20 | 24 |
| simple | 1.0 (999) | 14 | 17 | 20 | 21 | 23 | 26 |
| normal | 0.55 / 0.6 / 0.7 | 3 / 5 / 8 | 8 / 10 / 12 | 13 / 14 / 16 | 15 / 16 / 18 | 18 / 19 / 20 | 23 / 23 / 24 |
| karras | 0.55 (516) | 1 | 4 | 6 | 8 | 9 | 13 |
| karras | 0.6 (594) | 3 | 6 | 8 | 9 | 11 | 14 |
| karras | 0.7 (720) | 6 | 9 | 11 | 12 | 13 | 16 |
| karras | 1.0 (999) | 13 | 14 | 16 | 17 | 18 | 20 |

Region passes at denoise 0.35–0.5, 28 steps (steps held out of 28):

| Scheduler | Denoise | end 0.5 | 0.6 | 0.7 | 0.8 | 0.9 | 1.0 |
|---|---|---|---|---|---|---|---|
| simple / normal | 0.35 | 0 | 0 | 4 | 12 | 20 | 28 |
| simple / normal | 0.5 | 0 | 6 | 11–12 | 17 | 22–23 | 28 |
| karras | 0.35 | 0 | 0 | 0 | 0 | 4 | 28 |
| karras | 0.5 | 0 | 1 | 4 | 7 | 11 | 28 |

What it means for W1 as drafted:
- **The global pass.** "Depth 0.3–0.5 ending at 0.5" holds depth for only 3–8 of 28 steps (1–6 with karras): the very
  first steps, where most of the composition already comes from the start image. "Line art ending at 0.6–0.75" holds 8–18
  of 28 steps at denoise 0.55–0.7, so the last 10–20 steps, where small parts are drawn, run without the line guide.
- **The region passes.** A line-art hold of 0.85–1.0 at denoise 0.35–0.5 holds few or no steps unless the end is near
  1.0: end 0.8 holds 12–17 of 28 steps with simple or normal, and 0–7 with karras.
  Impact Pack's `ControlNetApply (SEGS)` has no start or end, so it holds the whole run; if the Advanced SEGS variant is
  used, set its end to 1.0. (The node details are my reading, not cosketch's.)
- **What to state instead.** Give each ControlNet's window as the steps it actually holds, and compute the end from the
  denoise and the scheduler. For the region passes, use end 1.0. In the global pass, choose the end for the late steps
  where pieces are drawn, not for the share of the run.

```python
# Steps a ControlNet (start 0, end e) is active on, ComfyUI, SDXL eps. Reproduces docs/CONTROLNET-RESEARCH.md:163-179.
import numpy as np
b = np.linspace(0.00085**.5, 0.012**.5, 1000)**2; ac = np.cumprod(1-b); sig = ((1-ac)/ac)**.5; ls = np.log(sig)
def s_at(t): t=min(max(t,0),999); lo,hi=int(np.floor(t)),int(np.ceil(t)); w=t-lo; return float(np.exp((1-w)*ls[lo]+w*ls[hi]))
def p2s(p): return 1e9 if p<=0 else 0.0 if p>=1 else s_at((1-p)*999)
def simple(n): return [float(sig[-(1+int(x*1000/n))]) for x in range(n)]+[0.0]
def normal(n): return [s_at(t) for t in np.linspace(999,0,n)]+[0.0]
def karras(n,r=7.): mn,mx=sig[0]**(1/r),sig[-1]**(1/r); return list((mx+np.linspace(0,1,n)*(mn-mx))**r)+[0.0]
def held(sched, steps, denoise, end, start=0.0):
    s = sched(steps) if denoise>=.9999 else sched(int(steps/denoise))[-(steps+1):]
    return sum(p2s(end) <= x <= p2s(start) for x in s[:-1])
```

---

## 8. What this means for the character-LoRA pipeline

### 8.1 Locking a restyle to the render's own line art and depth while the style changes

1. **Use NoobAI- or Illustrious-trained control models for Amanatsu.**
   - NoobAI lineart_anime worked with Amanatsu and DMD2 at 98.9–99.2% recall (measured).
   - xinsir's SDXL OpenPose was worse than NoobAI's (measured).
   - Krita uses NoobAI's models for Illustrious because the weights diverged (web research).
   - Treat Xinsir Union ProMax depth and normal as a fallback to A/B, not the default. The first depth candidates are
     NoobAI depth (`Eugeoter/noob-sdxl-controlnet-depth`, `depth_midas-v1-1`) and MIC-Lab's Illustrious v1.1 depth.
   (inferred)
2. **Feed each ControlNet the kind of image it was trained on.**
   - lineart_anime learned from the `lineart_anime` preprocessor's thin, clean, white-on-black lines.
   - "Feeding it that kind matters more than the model's name." (`docs/CONTROLNET-RESEARCH.md:124-135`)
   - So run `AnimeLineArtPreprocessor` (or Manga Lineart) on a flat or toon render pass, or make the renderer's line pass
     look like that: thin, anti-aliased, white on black.
   - Keep everything that is not a design line out of the guide image: floor and grid lines, frame edges, captions, UI.
     AnyTest drew a toolbar; frames became panel borders.
   (observed in cosketch; the transfer is inferred)
3. **Whatever sits in a strict line guide is drawn in.** That is the property that keeps accessories: their outlines
   will be copied. It also copies render artefacts: UV seams, shadow-terminator edges, outline-shader breaks, and the
   seam where a fitted body meets the character. Clean the line pass, or move doubtful lines into a weak early guide
   (cosketch's Rough role: 0.35, ending at 0.5). (observed: lessons 6–8; transfer inferred)
4. **Blank in the guide means "keep blank".**
   - Good: the guide forbids invented pins, extra jewellery and invented clothing on nude renders.
   - Bad: it also forbids the line work a style wants, such as hatching, hair strands and cloth folds, so many styles
     will look "held".
   - cosketch's tool is region-masked guidance (`guideFree`, `pc/web/graph.js:427-475`). Hold the line guide at full
     strength inside the dilated masks of the face, accessories and design-critical pieces; weaken or release it over
     large flat regions and the background. Multiply masks, do not set them (lesson 13).
   - The released band can start at cosketch's measured 48 px with 8 px blur.
   (observed + measured in cosketch; transfer inferred)
5. **Hold late for exactness, release late for style.** Ending the guide one step earlier cost 7.6 points of recall
   within 2 px and gained 0.10 aesthetic (measured). The "digital sketch" ended at 0.5 so that "the model sets its own
   line weight in the later steps" (observed). A per-region schedule follows:
   - the global pass ends earlier, so the style draws the surfaces;
   - the accessory and face regions hold to the end (1.0).
   Section 7 gives the arithmetic for img2img. (inferred)
6. **Test a full redraw arm beside the img2img arm.** cosketch's first measured finding was that img2img from a line
   source either stays the source (0.55) or loses the structure (0.8). Its answer was denoise 1 with a ControlNet.
   Starting from the source at 0.7–0.85 "only cleans what is drawn" (observed).
   - The analogy to the render: at 0.55–0.7 the 3D shading, the thing W1 should remove, may survive.
   - Add a W1 arm at denoise 0.85–1.0 that takes structure only from lineart (end 0.9–1.0) and depth.
   - In that arm, take colour from the render either through cosketch's Differential-Diffusion colour layer (hold 0.2:
     faces blanked at 0.3 and above, colours drifted at 0.1) or through a low-weight IP-Adapter (linear 0.6 kept colours
     on their parts; style transfer mixed them).
   (inferred)
7. **CFG and fidelity.**
   - At CFG 6 and 28 steps, recall within 2 px was 90.6%, against 96.4% for DMD2 at CFG 1.5 (measured).
   - The project's guess, unproven, is that CFG 6's shading displaces lines (inferred).
   - For 18-px accessories that gap matters. Put CFG 3–4.5 into the Yue A/B, and possibly a DMD2 8-step, CFG 1.5 pass.
   - DMD2 gives "different pictures" (LPIPS 0.12) at the same aesthetic score (measured). Its effect on the range of
     artist-tag styles is untested; style LoRAs plus DMD2 plus canny "held the pose" on one sketch (observed). It is
     CC BY-NC-SA.
8. **Depth will carry the 3D model's exact silhouette and proportions** ("pushes toward the doll's shape"). That is right
   for a faithful character, but:
   - styles that change proportions (chibi, elongated fashion art) will fight it; lower the depth hold for those
     buckets, or drop such styles;
   - on nude renders, fitting errors of the body become drawn shape.
   - Use cosketch's MiDaS-like depth: near white, the farthest point 0.2 grey, black background, per view over the
     character's own range (`pc/web/model3d.js:613-623`).
   - Before using normals, check that NoobAI's normal model expects cosketch's convention (view space, +X red, +Y green,
     toward the camera blue).
   (observed / decided in cosketch; transfer inferred)
9. **Leave OpenPose out of W1.** It added nothing where the lines held (heal test C = B) and alone never carried an
   unusual pose (measured). (inferred decision)
10. **Two ControlNets at once are untested in cosketch.** cosketch's caution: keep the summed strength of the overlapping
    steps near what one guide needed; at CFG 1.5, 0.7 + 0.4 was judged likely too strong (inferred,
    `docs/CONTROLNET-RESEARCH.md:206-207`). Two 2.5 GB ControlNets fit on 24 GB; five did not (observed). Chenkin
    UniControl's Fuse mode would do both in one pass (web research only).
11. **Never chain passes.** Every retry, style variant and region pass starts from the render (the anchor), never from
    the last output. Chaining drifted colour and locked onto early guesses (observed); each 0.7 redraw moves a picture
    about 0.08 LPIPS (measured).

### 8.2 Keeping small accessories intact

1. **One megapixel cannot carry 18-px pieces.**
   - cosketch: faces in a full-body drawing get "a few dozen pixels, and a hand fewer: they come out soft or melted"
     (observed, `docs/GENERATION.md:166-168`).
   - Half the pixels blur them further (LPIPS to the refine 0.15 against 0.07; measured).
   - Region passes at about 1024 px are needed, as the draft plans.
2. **Start region passes from cosketch's FaceDetailer inputs**, which were checked against `/object_info` (section 5).
   Change three things:
   - build the SEGS from the renderer's ID masks, not from YOLO boxes;
   - add the render crop's line art (lineart_anime, inverted) at 0.85–1.0 with **end 1.0**;
   - use a prompt of the whole prompt plus the piece's words, piece words first, colour conflicts removed, weight
     1.2–1.5, because cosketch found "area words alone are weak and destructive".
   cosketch's costs: a face 1.9 s at 8 DMD2 steps; the crop size is not the cost (measured). (inferred)
3. **Hold the piece's colour from the render.** Give the piece's own pixels to Differential Diffusion with a low change
   inside the mask (colour hold of about 0.2 is cosketch's tested value for painted colours), or paste the render's
   pixels and harmonise only the rim. A 0.7 redraw drifted blue to teal, and a 0.35–0.5 refine turned colours greener
   and grainier (observed). (inferred)
4. **Measure each piece, not the picture.** Whole-picture recall of 96–99% says nothing about an 18-px earring, because
   it is a tiny share of the line pixels. Run cosketch's `lines_metrics` (`tools/research/metrics.py:103-114`) inside
   each dilated ID mask, on the upscaled crop (an 18-px piece in a 1024-px crop is about 0.5 px a pixel). Report three
   numbers:
   - recall within 1–2 crop px: was the piece drawn where the render has it;
   - precision within 2 px inside the mask: extra lines, an extra pin;
   - mean ΔE in Lab inside the mask: colour (`metrics.py:78-84`, `de_<R>`).
   Calibrate thresholds on render-against-render pairs (two lights, two skins) before trusting them. (inferred)
5. **Use one ruler on both sides.** XDoG worked in cosketch because both sides were line drawings. On a shaded 3D render
   it will pick up shading boundaries. Use one anime line extractor for both the render's toon or flat pass and the
   output (lineart_anime, Manga Lineart / MangaLineExtraction, AniLines; `docs/research/sources/lines.md:119-144`), or
   build the reference lines from the renderer's geometry and validate the extractor on renders first. (inferred)

### 8.3 Seams and paste-back

- **Masked Differential Diffusion is the proven pattern** (`SetLatentNoiseMask` + `DifferentialDiffusion`, start from
  the picture's pixels, blend back at full resolution). Measured outside the mask: 1.8–2.5 of 255, which is the VAE
  round trip; composite the original pixels outside the mask to get exactly zero.
- **Mask defaults to start from:**
  - Fix: blur 8 px, brightened 1.8×, so the soft edge reaches a little past the painted mask;
  - the colour layer: blur 4 px;
  - holes in a start image: grown 24 px;
  - the released guide: 48 px with 8 px blur;
  - the crop: +60%, at least 256 px a side.
  (`pc/web/fix.js:12-19`; `pc/web/graph.js:539-546`, `:670-692`)
- **Inside the seam band, release the line guide** (`guideFree`). A held guide would redraw the mesh seam as a line, or
  keep the band blank where the model should blend. (inferred from lessons 6–7)

### 8.4 Automatic checks: what cosketch's harness gives

| Piece | What it gives | Source |
|---|---|---|
| `lines_metrics` (XDoG → skeletonize → distance transform → `rec2/4/8`, `prec4`, `chamfer`) | Per-mask piece fidelity once restricted to a mask | `tools/research/metrics.py:86-114` |
| `lab()`, `de_<R>` | Mean ΔE per mask for signature colours | `tools/research/metrics.py:78-84`, `:139-145` |
| LPIPS (alex), SSIM | Drift between attempts; render-to-restyle change in un-styled areas | `tools/research/metrics.py:57-76` |
| CLIP-T and the LAION aesthetic MLP | Secondary only (not built for anime) | `tools/research/metrics.py:27-55` |
| Bootstrap 95% intervals and paired differences | Report A/B arms honestly | `tools/research/analyze.py`; `docs/research/paper/results.tex:31-34` |
| `imgutils` (deepghs): `ccip` character similarity, `lineart_anime`, aesthetic and validators | Identity and line maps in one package (validator accuracy "unverified: spot-check") | `docs/research/sources/eval-device.md:344-351` |
| WD EVA02-Large v3 at 0.35 | Tag recall and leak tripwires (about 13 s a call in the app, as logged; what that includes was not broken down) | `docs/GENERATION.md:56`; `docs/research/sources/eval-device.md:250-257` |
| DreamSim | Layout and pose drift | `docs/research/sources/eval-device.md:147-154` |

### 8.5 Runner and template patterns worth reusing

All observed or decided in cosketch.
- **Graphs built in code from a frozen API-format workflow**, nodes found by class and title
  (`pc/web/graph.js:115-148`; `pc/workflows/poser-loop.api.json`). Each experiment is "the app's graph plus the one
  edit it is about" (`tools/research/jobs.mjs:1-57`).
- **Placeholders (`@SKETCH@`, `@START@`, `@FREE@`) filled on the GPU host.** Runs are timed with ComfyUI's own
  `execution_start` → `execution_success`, on the host itself; over the tunnel node times come in about 90 ms steps.
  (`tools/research/runner.py:1-60`; `docs/LESSONS.md:41-43`)
- **Cache busting.** Jitter the fit node by 1e-6 MP for timing. Give the websocket sender a new `resend` value, or a
  repeated identical run sends nothing. (`tools/research/runner.py:55-59`; `pc/web/graph.js:265-273`)
- **`ETN_LoadImageBase64` / `ETN_SendImageWebSocket`** (comfyui-tooling-nodes, installed by GitHub URL) avoid uploads.
  (`docs/GPU.md:64-66`)
- **Keep the loader nodes in side runs** so models stay loaded (`pc/web/graph.js:532`), and call `/free` before switching
  ControlNets.
- **Warm every bucket once** (`--fast autotune`). Check `system_stats` argv after every restart. Set
  `auto_stop_minutes` for long batches.

### 8.6 W2 (Anima plus LLLite) and W3 (Qwen edit) in cosketch's research

All inferred: web research, never run.
- **Anima and its LLLite** (`docs/research/sources/backbones.md:180-186`, `:1097-1130`):
  - kohya's Anima-LLLite for Anima-Base v1.0 is two files: **any-test-like v2** (RGB; trained on HED and PiDiNet
    scribbles, greyscale A and B, and lineart from AniLines and MangaLineExtraction; 4,000 targets × 5 conditions,
    about 20k steps) and **inpainting v2**;
  - lineart, depth and pose LLLites exist only as preview3-era **v1** weights, so W2's "LLLite control from depth" may
    have no v1.0-trained model;
  - Turbo compatibility is not stated; Anima is bf16 only ("overflows in fp16"); the ComfyUI node
    `kohya-ss/ComfyUI-Anima-LLLite` takes strength and start/end percent. If those percents work like ComfyUI's
    ControlNet ones (fractions of the full schedule), section 7's trap applies too, with different numbers because Anima
    uses a flow-model schedule (inferred, not checked in the node's code);
  - cosketch's settling experiment for Anima (any-test-like v2 at 0.6 / 0.8 / 1.0, end 0.5–1.0; Chamfer and edge IoU;
    WD-tagger recall; 20 blind pairs; move only on at least 60% of wins) was designed and never run.
- **Qwen-Image-Edit 2509 / 2511** (`docs/research/sources/control.md:854-861`):
  - 2509 takes depth, edge, keypoint and sketch maps natively;
  - 2511 "reduces drift, improves character consistency";
  - card settings: 40 steps, true CFG 4; the Lightning 4-step LoRA claims about 10×;
  - cosketch's judgement: "a possible SFW-only 'fix this hand' tool, not a backbone" (`backbones.md:1095`).
- **FLUX.2 [klein] 4B** (Apache-2.0, 4 steps, about 13 GB, multi-reference editing; `control.md:845-852`) is the
  open-licence fast editor cosketch flagged. Its anime and NSFW quality are unknown. It is a different model from the
  "FLUX 3 Image Klein" whose licence the draft report rules out for training data.

---

## 9. Reuse, change, avoid

| Action | Item |
|---|---|
| **Reuse** | NoobAI lineart_anime (inverted) as the line lock; the ControlNet++-style per-mask fidelity metric (`metrics.py`); `guideFree` region-masked guidance; masked Differential Diffusion with paste-back; the Fix crop and mask defaults; the FaceDetailer input set; build every pass on the anchor; the instance checklist; fixed buckets and warm-up; the runner patterns; the MiDaS-like depth convention |
| **Change** | Compute ControlNet ends from denoise and scheduler (section 7), with end 1.0 in region passes; put a denoise 0.85–1.0 arm and a CFG 3–4.5 arm into the Yue A/B; try Amanatsu **v2** against v1.1 for artist-tag styles; use an anime line extractor (not XDoG) for render-against-output checks; give piece prompts the whole prompt plus the piece's words first; measure fidelity per mask on upscaled crops |
| **Avoid** | T2I-Adapters for the lock; OpenPose as the pose carrier; scribble or AnyTest as the strict lock (they reinvent or draw non-line content); chaining img2img on outputs; the core `NAGuidance` node; more than two or three 2.5 GB ControlNets at once on 24 GB; SDPose (or any pose reader) as a ruler on stylised pictures; trusting whole-picture recall or CLIP similarity for accessories |

---

## 10. What should not transfer

1. **The sketch-tuned numbers:** Canny 0.65, Scribble 0.75 and up, Hold until 0.5 for the "digital sketch", the
   sketch-look words. They answer rough hand strokes on a live canvas.
2. **The latency features:** 3–4-step previews, TAESD decoding, streamed first glimpses, the take and settle rules,
   `REDRAW_AT` 0.5, frame-growth rules.
3. **DMD2 as a default.** It was chosen for sub-second previews. It changes the look (LPIPS 0.12), may narrow style
   range, and is CC BY-NC-SA. Use it only if an A/B shows it helps fidelity without costing style.
4. **The pseudo-sketch test set** (XDoG lines of the checkpoint's own pictures). It favours the checkpoint. The LoRA
   pipeline has true ground truth (renders, ID masks, depth) and should use it.
5. **XDoG as the extractor for 3D renders.** It detects shading boundaries on shaded pictures.
6. **The 3D layer's Hold 0.5 / end 0.6 defaults.** They were decided and never tested.
7. **The suggestion, consensus and completion-test machinery.** It is a different task, though agreement across seeds as
   a confidence could be reused for checks.
8. **"Area words alone" or an IP-Adapter of the render itself as the style source.** An IP-Adapter of the render would
   likely pull the 3D look back in (inferred). cosketch used IP-Adapter for colour from a separate reference.

---

## 11. Open questions

1. **Depth and normal ControlNets on Amanatsu.** Which file (NoobAI depth, depth_midas-v1-1, MIC-Lab Illustrious v1.1
   depth, Xinsir Union ProMax)? Which strength, and which end in held steps? Never run in cosketch.
2. **How much a strict render line guide suppresses each target style's own line work**, and whether `guideFree`-style
   masking (strict inside accessory and face masks, loose elsewhere) recovers it. This needs a Pareto chart of
   per-mask fidelity against a style-adherence score.
3. **Amanatsu v2 against v1.1** under ControlNet holds, for the artist-tag styles the pipeline needs.
4. **img2img at 0.55–0.7 against a full redraw at 0.85–1.0** with the same holds: which removes the 3D look while
   keeping the pieces?
5. **The fidelity cost of CFG** at 5–6 against 3–4.5, measured per mask, at the same holds.
6. **Two ControlNets (lineart plus depth)**: summed strengths and windows at CFG 4–6; never measured in cosketch.
7. **Renderer-native line pass against `AnimeLineArtPreprocessor` on a toon pass** as the lineart_anime input.
8. **A line extractor that reads both 3D renders and anime pictures alike**, for one-ruler checks: AniLines,
   MangaLineExtraction, lineart_anime or TEED.
9. **Whether NoobAI's normal ControlNet matches cosketch's normal convention.**
10. **W2: whether any Anima-Base-v1.0 LLLite takes depth**, or only any-test-like v2 and inpainting v2.
11. **Licence.** FAIPL-1.0-SD says "the output of this software is not covered by this license", so the stylised pictures
    are free. Character LoRAs trained on an Amanatsu (Illustrious-derivative) base carry FAIPL obligations if shared or
    served (`docs/research/sources/eval-device.md:1029-1036`). Amanatsu's own licence was never located.
