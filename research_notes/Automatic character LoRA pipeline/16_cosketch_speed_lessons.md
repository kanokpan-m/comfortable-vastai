# 16 · cosketch: speed on Vast GPUs, GPU setup and lessons

What the second project (one character LoRA per Arena of Valor hero; report section 5 W1–W3, section 10 runner,
section 11 cost) can reuse, change or avoid from the user's cosketch project. Read-only study, 2026-11-26: nothing in
cosketch was run, built or changed, no GPU was rented, no paid API was called.

**Where it comes from.** `D:\Projects\Apps\cosketch-native` (its `docs/` is the source of truth; last entries
2026-11-18/19). `E:\Projects\cosketch`, the older copy, is an empty folder now. Paths below are relative to
`D:\Projects\Apps\cosketch-native` unless they start with a drive. Where Comfortable's own code is cited, the path
starts with `E:\Projects\comfortable-vastai`.

**Tags** (the cosketch docs' own convention):
- **[measured]**: a tool timed or scored it, and the number is in the doc.
- **[observed]**: seen in a run or a picture, with no number or from a single case.
- **[decided]**: a choice the project made.
- **[inferred]**: my derivation for this pipeline from cosketch's numbers. Not measured anywhere.

---

## 0. Which checkpoint "Amanatsu SDXL v2" is

- **The file cosketch uses is Amanatsu (Illustrious) V1.1 by Ikena:** `amanatsuIllustrious_v11.safetensors`, 6.9 GB,
  Civitai 1325426 [observed].
- **"v2" is the name of the user's Hugging Face copy,** `Unzanezx/ananmatsu_v2`, which holds the V1.1 weights. Sources:
  `pc/README.md:566` ("Unzanezx/ananmatsu_v2, which is Amanatsu (Illustrious) V1.1 by Ikena"), `docs/USER.md:6-7`,
  `docs/GPU.md:53`, `docs/research/README.md:21`.
- **A real Amanatsu v2 exists but was never used.** `docs/research/sources/backbones.md:62-65`: "V1.1 is the one in use,
  a v2 is out (the author: more sensitive to artist tags); recommended 832x1216; 'signature' in the negative prompt;
  character tags such as rem_(re:zero) pruned". The same entry says the author answered a request for an Anima version
  with "amanatsu is hard to get" [observed].
- **So the pipeline's "Amanatsu v1.1" (report W1, `01_base_models.md`) is the model cosketch tuned everything on.**
  Every number below is for those weights. The newer Amanatsu v2 is untested.

---

## 1. Measured speed

Unless a row says otherwise: ComfyUI 0.44, PyTorch 2.10, CUDA 12.8, about 1 MP in one of the 7 SDXL buckets, sampler
`euler` / scheduler `simple`. Production flags were `--highvram`, threads capped at the CPU quota and
`--fast fp16_accumulation autotune` (`docs/research/RESULTS.md:8-25`).

Times are ComfyUI's own start-to-finish, taken on the GPU host after a warm-up. The research's line guide is the NoobAI
`lineart_anime` ControlNet at 0.7, ending at 0.7 (`tools/research/jobs.mjs:33`). The 2026-11-13 bench used Scribble at
0.7 (`tools/gen-speed/bench.mjs:87`).

### 1.1 From normal sampling to cosketch's preview (RTX 4090, Vast Poland, $0.435/h) [measured]

Source: `docs/research/data/tables.md:3-11` and `docs/research/RESULTS.md:27-52`. Quality is over 30 sketch–seed pairs
(15 sketches, seeds 11 and 777), as the mean [95% CI].

| Config | Steps / CFG | GPU s, median (IQR) | encode / sample / decode ms | Line recall @4 px | Chamfer px | Aesthetic | LPIPS vs N28 |
|---|---|---|---|---|---|---|---|
| N28: normal sampling | 28 / 6 | **4.346** (4.25–4.38) | 81 / 4064 / 159 | 95.9% [95.0, 96.8] | 0.9 | 5.99 | – |
| N20c7: the app's Turbo-off refine | 20 / 7 | 3.293 | 81 / 3010 / 164 | 95.0% | 1.0 | 5.98 | 0.032 |
| D8: DMD2 LoRA 0.8, the refine | 8 / 1.5 | **1.450** (1.43–1.49) | 81 / 1168 / 163 | **99.2%** | 0.4 | 6.06 | 0.115 |
| D4: DMD2 | 4 / 1.5 | 0.850 | 81 / 571 / 157 | 98.7% | 0.5 | 5.99 | 0.115 |
| D4t: preview, TAESDXL decode, JPEG | 4 / 1.5 | 0.718 | 82 / 575 / 18 | 98.9% | 0.5 | 6.01 | 0.119 |

- **N28 is the sampling budget the report plans for W1** (25–28 steps, CFG 5–6). On a tuned 4090 at 1 MP, with one
  ControlNet on 70% of the steps, it measured **4.35 s per picture**.
- **The distilled pictures held the lines better, not worse.** D8 kept 99.2% of the sketch's lines against 95.9% for
  N28. The preview gained a paired +3.0 points (95% CI 2.2–3.8), with the same aesthetic score and CLIP-T 0.7 lower.
- **The paper's explanation:** "at CFG 6 the model adds shading and texture that can displace lines" (an explanation,
  not a test). Source: `docs/research/paper/fidelity_verdict.tex:1-6`.
- **DMD2 pictures are different pictures, not degraded copies:** LPIPS about 0.12 to N28 (`RESULTS.md:37-42`).

### 1.2 Step sweeps (RTX 4090, full VAE) [measured]

Source: `docs/research/data/tables.md:31-46`.

| | 1 | 2 | 3 | 4 | 6 | 8 | 12 | 20 | 28 |
|---|---|---|---|---|---|---|---|---|---|
| DMD2, CFG 1.5: GPU s | 0.420 | 0.575 | 0.739 | 0.847 | 1.175 | 1.442 | 2.052 | – | – |
| DMD2: line recall / aesthetic | 93.7 / 4.78 | 99.6 / 5.67 | 99.8 / 5.91 | 98.7 / 5.99 | 99.4 / 6.01 | 99.2 / 6.06 | 99.2 / 6.03 | – | – |
| Normal, CFG 6: GPU s | – | – | – | 0.834 | – | 1.420 | 2.028 | 3.176 | 4.393 |
| Normal: line recall / aesthetic | – | – | – | 88.1 / 5.49 | – | 94.9 / 5.85 | 95.7 / 5.92 | 95.4 / 5.97 | 95.9 / 5.99 |

- **A step costs the same with or without DMD2:** 4 steps 0.83 vs 0.85 s, 8 steps 1.42 vs 1.44 s. The LoRA is merged
  into the weights (`docs/research/paper/pareto_text.tex:3-5`).
- **Planning rule [inferred]:** about 0.145 s per step at 1 MP with CFG and one ControlNet on a tuned 4090, plus about
  0.25 s fixed for encode, decode and the rest.

### 1.3 One change at a time, around the 4-step preview (RTX 4090) [measured]

Source: `docs/research/data/tables.md:13-29`, `RESULTS.md:54-73`, `docs/research/paper/ablations_text.tex`.

| Change | GPU s | Line recall | Aesthetic | LPIPS to the refine | Note |
|---|---|---|---|---|---|
| As shipped (D4t) | 0.718 | 98.9% | 6.01 | 0.065 | |
| CFG 1 | 0.505 | 99.0% | 5.94 | 0.068 | The guidance batch of two costs 1.5× one evaluation. **The negative prompt is off.** |
| CFG 1.5 on step 1 only | 0.568 | 99.0% | 5.99 | 0.064 | Keeps only about 40% of the negative's effect. |
| CFG 1 + ComfyUI's built-in `NAGuidance` | 0.721 | 96.6% | **5.09** | **0.251** | No saving, and a worse picture. |
| ControlNet ends at 0.5 | 0.665 | 95.7% | 6.11 | 0.091 | A looser hold. |
| No ControlNet | 0.570 | **55.0%** | 6.14 | 0.376 | The ControlNet costs about 0.15 s. |
| T2I-Adapter in place of the ControlNet | 0.735 | 81.7% | 5.82 | 0.184 | Not faster, and a much weaker hold. |
| 0.5 MP | 0.463 | 97.3% | 5.99 | 0.152 | Moves away from the full-size refine. |
| 3 DMD2 steps | 0.601 | 99.9% | 5.89 | 0.083 | The PC page's default since 2026-11-18 (D68). |
| 2 DMD2 steps | 0.450 | 99.6% | 5.69 | 0.110 | |
| SDXL-Lightning, 2 steps, CFG 1 | 0.348 | 99.6% | 5.48 | 0.140 | |
| Hyper-SDXL, 2 steps, CFG 1 | 0.345 | 99.4% | 5.80 | 0.122 | |
| Hyper-SDXL, 1 step, CFG 1 | 0.251 | 94.1% | 4.96 | 0.210 | |

### 1.4 Where the time goes, per node and per step [measured]

Sources: Malaysia 4090, `docs/MODEL-SPEED.md:55-74`; Poland 4090, `RESULTS.md:44-47` and
`docs/research/paper/discussion.tex:10-14`.

- **`ResizeImageMaskNode`** (lanczos to about 1 MP, on the CPU): 34–38 ms.
- **`VAEEncode` at 1 MP:** 81–84 ms.
- **`VAEDecode` at 1 MP:** full VAE 153–159 ms; TAESDXL 18 ms.
- **`KSampler`, per step at the guidance batch of two:**
  - Poland: about 105 ms, plus about 50 ms on each step with the ControlNet.
  - Malaysia: 100–113 ms without the ControlNet, 126–143 ms with it.
- **The guidance (CFG ≠ 1):** ComfyUI skips the negative half only at exactly CFG 1. At 1.5, every step and every
  ControlNet call runs twice, in one batch of two (`MODEL-SPEED.md:162-166`). That costs about 1.5× one evaluation on
  a 4090 (`ablations_text.tex:4-5`); a step at batch 1 costs 75–85% of one at batch 2 (`MODEL-SPEED.md:66`).
- **IP-Adapter** (noob_ipa_mark1 + CLIP-ViT-bigG): +150 ms a run. The first run with a new reference pays 4.2 s for the
  CLIP encode, which is cached after that (`MODEL-SPEED.md:67-68`).
- **Sending the picture** (`ETN_SendImageWebSocket`): JPEG 25 ms, PNG 75 ms.
- **Fewer pixels:** at 0.5 MP the VAE halves (encode 83→40 ms, decode 154→73 ms), but a UNet step falls only about 12%
  (137→123 ms). At 1 MP or less and batch 2 or less, a 4090 is only about 70% busy during a step (launch overhead and
  small kernels) (`MODEL-SPEED.md:69-74`).
- **A latent preview of every step** (`preview_method: taesd`) costs about 30 ms a step (`RESULTS.md:106-110`).

### 1.5 RTX 4090 against RTX 5090 [measured]

Production setup, the 3 construction sketches (`tables.md:68-76`, `RESULTS.md:87-100`,
`docs/research/paper/gpus_text.tex:21-29`).

| Config | 4090 (Poland, $0.435/h) | 5090 (South Korea, $0.556/h) | Speed-up |
|---|---|---|---|
| N28 (28 steps, CFG 6) | 4.224 s | 3.385 s | 1.25× |
| N20c7 | 3.257 s | 2.472 s | 1.32× |
| D8 | 1.455 s | 1.154 s | 1.26× |
| D4 | 0.853 s | 0.695 s | 1.23× |
| D4t | 0.712 s | 0.599 s | 1.19× |

- **Per picture, at these prices** [inferred from the measured rows]:
  - N28: 4090 about 852 pictures/h, **$0.00051** a picture; 5090 about 1,064/h, **$0.00052** a picture.
  - The cost per picture is the same. The 5090 only finishes about 25% sooner.
  - The project's own conclusion for previews: "the 4090 gives slightly more previews per dollar".
- **As rented, the 5090 was slower than the 4090** (1.150 s against 0.956 s a preview). It won only after `--highvram`
  plus PyTorch attention (section 2).

### 1.6 Batching [measured]

`RepeatLatentBatch` at preview settings (`tables.md:78-85`).

| Batch | GPU s a run | GPU s a picture |
|---|---|---|
| 1 | 0.709 | 0.709 |
| 2 | 1.303 | 0.651 |
| 4 | 2.558 | 0.639 |
| 8 | 5.293 | 0.662 |

- **Batching saves under 10% a picture.** "Guidance already doubles the batch, and at an effective batch of two the
  4090 is saturated at 1 MP" (`gpus_text.tex:1-6`). Decided: "Batching was not changed (it saves under 10% a
  picture)" (`docs/DECISIONS.md:939`).

### 1.7 Inpainting, detailers, regions, LoRAs and other passes cosketch timed

| Pass | Hardware / settings | Time | Source |
|---|---|---|---|
| **FaceDetailer, one face** (Impact Pack, `face_yolov8m.pt`, guide 768, max 1024, denoise 0.4) | 4090, instance 60763492 (Bulgaria), DMD2 Turbo 8 steps | **1.9 s** GPU | `docs/GENERATION.md:185-193` [measured] |
| FaceDetailer, two hands (`hand_yolov8s.pt`, denoise 0.5) | same | **3.7 s**; guide 512 and 768 gave the same 3.7 s (the crop is capped at 1024) | same [measured] |
| Faces and hands in one run | same | 5.6 s | same [measured] |
| The same with the hands LoRA in the hand pass | same | **10.6 s**: switching its weights on and off the model costs about 5 s a run, and the hands were no clearer | same [measured] |
| The refine on that host | same | 4.0 s, about 2.8× the tuned 1.45 s; whether its speed flags were set isn't recorded | same [observed] |
| Faces / Hands as the page waited for them | the same host through a 0.5 s-per-request tunnel | 8 s / 10 s, wall clock | same [measured] |
| **Area Redo** (inpaint a crop of the picture: `SetLatentNoiseMask` + `DifferentialDiffusion`, 2 versions in one batch) | 4090 Malaysia | **2.2 s** for an area around drawn lines; 3.9 s for a "free" area (its free part is one more pass a step) | `pc/README.md:414`, `docs/STATUS.md:770-774` [measured] |
| Area Redo before the prompt was cut to the area's own words | same | 3.4 / 5.1 / **8.1 s** (a hand's Redo paid for two hair areas: 6.5 s GPU) | same [measured] |
| Area Redo, 2 versions | 4090 Poland, 2026-11-19 | 7.5 s (said "checked on the GPU"; wall or GPU not stated) | `docs/STATUS.md:11-12` [observed] |
| Fix (the older drawing inpaint), 2 versions | 4090 | 2.4–4 s | `docs/STATUS.md:799-802` [measured] |
| **Regional prompts** (`ConditioningSetMask` + `ConditioningCombine`, one pass per region per step) | 4090 preview | 1.05 s with no tags, **2.9 s with 6 tags**, 2.0 s with them merged to 4 | `pc/README.md:439` [measured] |
| Regional prompts on a refine | 4090 | GPU 2.7 s with two areas (one free) against 1.2 s with none | `pc/README.md:421` [measured] |
| **Style LoRA** (Fantasy Graphite Sketch 0.9 / Flat Color 0.9, with Turbo, Canny 0.65) | 4090, 2026-11-15 | 3–4 s a refine, warm; the pose held in all three | `docs/GENERATION.md:158-162` [measured / observed] |
| Suggestions: 2 variants + 2 "judges" at 0.4 MP | 4090 | 2.8–3.0 s; 3.1–3.5 s without the judges. **The judges at full size had doubled it, to 6.6–7.0 s.** | `pc/README.md:222` [measured] |
| 8 suggestion variants; 8 with the guide released | 4090 | 8.26 s; 11.13 s | `RESULTS.md:133-141` [measured] |
| A take's settle pass (redraw at 0.7) | 4090, 3-step preview | about 0.6 s | `pc/README.md:175` [measured] |
| A take's first preview (two passes), through the tunnel from Thailand | 4090 Poland 61277695 | 1.7–2.1 s, 1.3 s of it GPU; a refine 2.7 s | `docs/GPU.md:42` [measured] |
| SDPose whole-body keypoints | 4090 | 1.5 s once loaded | `docs/GENERATION.md:206` [measured] |
| WD14 tagger `wd-eva02-large-tagger-v3` (threshold 0.35) | 4090 | about 13 s. The small `wd-vit-tagger-v3` (2.6 s) misread the eyes. | `docs/GENERATION.md:56`, `pc/README.md:400` [measured] |
| Older pipeline (clean-up + skeleton + final pass) | RTX 3090 capped at 350 W, Croatia | 6.2 s GPU; preview 1.9 s GPU; refine 4.1–4.4 s wall | `pc/README.md:72, 479-485, 512-513` [measured] |

### 1.8 The fixed costs that hit a batch [measured]

- **First run after an instance start:** 30–80 s (model load, plus `--fast autotune` at each new size)
  (`docs/GPU.md:30`, `docs/GENERATION.md:125`).
- **First run after a ComfyUI restart:** about 17 s on the 3090 (models loading) (`pc/README.md:485`).
- **`--fast autotune` costs about 2.5 s the first time at each new image size** (`docs/LESSONS.md:36`,
  `pc/README.md:130`). In the user's runs: 2.2 s against 0.87–0.92 s, so about 1.3 s extra
  (`docs/STATUS.md:881-882`, `pc/web/app.js:4857-4858`). **The tuning is forgotten on a restart.**
- **A side run whose graph lacks the main loaders unloads the model:** the next preview took 13.7 s against 2.5 s
  (`docs/GENERATION.md:58-61`, `docs/LESSONS.md:34-35`).
- **Dynamic VRAM (ComfyUI 0.44's default, without `--highvram`)** re-stages the models and re-attaches the DMD2 LoRA's
  788 patches every run:
  - about 0.3 s on each sampler's first step, and about 0.6 s a preview (`MODEL-SPEED.md:48`, `docs/GPU.md:78-79`);
  - it also "slowed even the VAE encoder by a quarter" (`docs/research/paper/flags_text.tex:4-5`).
- **A LoRA switched on and off within a run:** about 5 s a run (the hands LoRA above).
- **`torch.compile` (`TorchCompileModel`):** 140–228 s of warm-up per image size, and a second size started a dynamic
  recompile still running after 5 min (`MODEL-SPEED.md:86`).

---

## 2. Instance setup: what helped and what broke

### 2.1 The same graph on three hosts [measured]

| Host | As rented | + threads capped at the CPU quota | + `--highvram` | + PyTorch SDPA in place of ck attention | Template flags, no `--fast` |
|---|---|---|---|---|---|
| 4090 Malaysia, 17.5-CPU quota, 255 host threads. Preview / refine GPU s (`MODEL-SPEED.md:42-50`) | **6.2** / – | 1.50 / 2.07 | 0.91 / 1.46 | **0.85 / 1.37** | – |
| 4090 Poland, 6-CPU quota, never throttled. Preview / N28 s (`tables.md:48-58`) | 0.956 / 4.55 | 0.962 / 4.51 | **0.691 / 4.14** | 0.705 / 4.31 (SDPA 2% slower here) | 1.051 / 5.51 |
| 5090 South Korea, no CPU quota. Preview / N28 s (`tables.md:60-66`) | 1.150 / 5.42 | – | 0.694 / 4.05 | **0.597 / 3.38** | – |

- **"As rented"** was Comfortable's tuned flags: `--use-ck-attention --fast fp16_accumulation autotune
  fp8_matrix_mult` (`MODEL-SPEED.md:46`). The research's rung arguments are in `tools/research/flagstep.sh:9-15`.
- **On the Malaysia host the GPU was only 5–10% busy.** PyTorch started 255 CPU threads in a container limited to 17.5
  CPUs. The cgroup throttled about 70% of scheduler periods, so even `ImageInvert` took 185 ms (`MODEL-SPEED.md:46`).
- **`--fast fp16_accumulation`, on against off:** preview 0.86 vs 0.97 s, refine 1.39 vs 1.58 s (1.13–1.14×). SSIM
  0.997, the same as two runs of one setup (`MODEL-SPEED.md:85`) [measured].
- **comfy-kitchen's int8 attention** (the tuner's pick) was slower in the whole SDXL run, made a CFG 1 step cost the
  same as a CFG 1.5 step, and broke `torch.compile` (`MODEL-SPEED.md:49`) [measured / observed].
- **The pictures don't change with the flags:** fixed against as rented, SSIM median 0.989, mean ΔE 0.61
  (`MODEL-SPEED.md:52-53`) [measured].
- **The project's conclusion** (`flags_text.tex:9-14`, `docs/LESSONS.md:370-375`, `docs/GPU.md:82-90`) [decided]: "the
  instance setup was worth between 1.4× and 7×, and the fix that mattered was host-specific". So: keep `--highvram`
  and the `--fast` flags everywhere, cap the threads when `cpu.stat` shows throttling, and pick the attention on the
  host. Time a preview on every new instance before trusting anything else.

### 2.2 Tried, and no help [measured or decided]

| Idea | Result | Source |
|---|---|---|
| ComfyUI's built-in `NAGuidance` | No time saved (0.721 vs 0.705/0.718 s); worse at its defaults (scale 5, alpha 0.5, tau 1.5). The ComfyUI-NAG pack doesn't import on 0.44. | `LESSONS.md:380-381`, `jobs.mjs:107` |
| T2I-Adapter in place of the ControlNet | 0.735 s; line recall 81.7% | `LESSONS.md:382` |
| `torch.compile` | 3–5%, minutes of compile per size, recompiles on size changes, fails with ck attention | `MODEL-SPEED.md:86, 112` |
| TensorRT | No ControlNet or LoRA support in ComfyUI's nodes | `MODEL-SPEED.md:156-157, 289, 299` |
| Nunchaku / SVDQuant for SDXL | Unmerged PR; breaks with ControlNet and Lightning LoRAs | `MODEL-SPEED.md:318-324` |
| DeepCache, FBCache, TeaCache, ToCa | Made for 20–50 steps, not few-step samplers (estimate) | `MODEL-SPEED.md:367-374` |
| FP8 weights | Not VRAM-bound on 24 GB; slightly slower without the fast path; loses fine detail (community) | `MODEL-SPEED.md:305-310` |
| CFG on the first step only | Saved 0.05 s; the negative kept about 40% of its effect | `MODEL-SPEED.md:83, 93-96, 109-110` |
| Lower resolution | Faster, but moves away from the full-size refine; blurs small faces and hands | `RESULTS.md:65`, `discussion.tex:15-20` |

### 2.3 Where Comfortable stands now (cosketch's findings went back into the stack) [observed in code]

- **The thread cap is automatic now.** `E:\Projects\comfortable-vastai\lib\boost.sh:33-47` writes `OMP_NUM_THREADS` and
  `MKL_NUM_THREADS` at the cgroup quota. Its comment quotes cosketch's 6.2 → 1.5 s.
- **`--highvram` is opt-in.** It is added only with `COMFORTABLE_HIGHVRAM=1` or the file
  `/workspace/.comfortable/highvram` (Serene's "keep models on the GPU") (`lib/boost.sh:58-62`). **A batch runner must
  turn it on.**
- **The attention pick still leans away from SDXL.** `lib/tune.py:37-45` benchmarks attention alone at three shapes:
  `sdxl` weighted 1.0, `dit_image` 2.0, `video` 2.0, and leaves PyTorch only for a ≥3% weighted gain. On an SDXL-only
  batch it can still pick ck attention, which cosketch measured slower in the whole SDXL run on two of three hosts. Set
  `COMFORTABLE_ATTENTION=pytorch` for SDXL batches, or time both on the host [inferred].
- **`--fast` features are written only when `COMFY_FAST` is set** (`lib/boost.sh:55`, `lib/tune.py:160-167`;
  `fp8_matrix_mult` is added on Ada or newer). The instances cosketch rented had them; the template's value wasn't
  checked here. Read `system_stats` → `argv` [observed].
- **The tuner writes `COMFYUI_ARGS=%q`,** a backslash-escaped value (`lib/boost.sh:64`). Hand edits must keep the
  escaping or quote the value (section 5.6).

---

## 3. What a Vast session costs in practice

| Instance | GPU | Where | Price | What happened | Source |
|---|---|---|---|---|---|
| 60191243 | 4090 | France | about $0.49/h | Gone by 2026-11-13 | `docs/GPU.md:39` |
| 60069454 | 4090 | Poland | $0.47/h | Stopped and couldn't restart | `docs/GPU.md:40` |
| 60449937 | 4090 | Malaysia | $0.45–0.47/h | The speed tests; for about 10 min it wouldn't start (its GPU had been rented meanwhile) | `docs/GPU.md:41`, `docs/STATUS.md:845-846` |
| 60763492 | 4090 | Bulgaria | not recorded | Vast stopped it when its GPU was taken; stays stopped with its disk | `docs/STATUS.md:161-162` |
| 60784986 | 4090 | France | $0.43/h | Proportion work | same |
| 61277695 | 4090 | Poland | $0.42/h | The user's instance since 2026-11-18, `--highvram` added | `docs/GPU.md:42` |
| research | 4090 | Poland | $0.435/h, about 2.7 h | Destroyed after | `docs/STATUS.md:100-103` |
| research | 5090 | South Korea | $0.556/h, about 1.7 h | Auto-stopped when idle; Vast then refused the restart | same |
| research | 3080 | – | – | Only to compile the PDF | same |

- **The whole research session cost about $2.2:** about 4.4 GPU-hours, the full ladder, the flags ladder on two cards
  and 1,590 pictures [measured].
- **Disk:**
  - A stopped instance still bills for its disk.
  - Destroying an instance loses about 25 GB of setup (`docs/GPU.md:12`).
  - An 80 GB disk is enough (`docs/GPU.md:46`).
  - The live canvas needs 13.1 GB of models (`pc/README.md:575`); the ControlNets are 2.5 GB each.
- **Renting:**
  - Offers vanish between search and rent: three in a row went within a minute (`docs/LESSONS.md:383-385`).
  - No 5090 near the user could be rented on 2026-11-18. The Thailand host that was rented never created its
    container (destroyed) (`docs/GPU.md:44`).
  - Comfortable's `rent_gpu` re-check sometimes calls an offer "gone" that Vast still lists, because it re-ranks the
    whole search. So: `find_gpu`, then rent at once.
  - Hosts charging over $10/TB are hidden.
- **Round trips from Thailand** (`docs/LESSONS.md:386-387`, `docs/research/paper/discussion.tex:36-38`,
  `pc/README.md:469, 594`): Malaysia about 90 ms, South Korea 102 ms, Poland 213 ms, Croatia 290 ms; the Bulgaria
  tunnel about 0.5 s a request.

---

## 4. How cosketch rents, connects and keeps the GPU busy through Comfortable

### 4.1 Renting and connecting

- **Money rules** (`docs/GPU.md:8-14`) [decided]:
  - Renting, starting, stopping and destroying each need the user's yes. Show the exact offer and price first.
  - Never restart ComfyUI while a job runs.
  - **The user often generates in their own tab at the same time: keep GPU tests short, and don't queue long batches.**
  - The app never rents or starts a GPU itself (D16, `docs/DECISIONS.md:194-202`). The PC page's GPU panel never
    rents, starts, stops or destroys (D69, `docs/DECISIONS.md:968-969`).
- **Each session** (`docs/GPU.md:16-33`):
  - `mcp__comfortable__status` / `list_instances`, then `connect(instance_id)`.
  - The MCP server's SSH tunnel takes the first free ports from 17990: the dashboard on 17990, ComfyUI on **17991**.
    Without an MCP session, `python E:\Projects\comfortable-vastai\tools\comfortable.py tunnel` keeps its own tunnel:
    17890 and **17891**.
- **After a start:**
  - `wait_for_instance` may wrongly say "never started" (it counts from the original rental) and mark the machine bad.
    Don't destroy it. Poll until `actual_status` is "running", then `connect`. Clear the false mark with
    `comfortable.py hosts --forget <machine_id>`.
  - "Required resources are currently unavailable" means someone else rented that GPU. Stop the queued start so it
    can't come up later and double-bill.
- **Setup** (`docs/GPU.md:48-92`):
  - `check_workflow` / `fix_workflow` on the workflow. Every loader carries its download link, so Comfortable's fixer
    fetches what's missing (`pc/README.md:577`).
  - Node packs: `comfyui-tooling-nodes` **by GitHub URL** (the registry id didn't install), `comfyui_ipadapter_plus`,
    `comfyui-wd14-tagger`, then `restart_comfyui`.
  - Check `curl …/object_info/ETN_LoadImageBase64` before relying on inline images.
  - Then the speed flags (section 2).

### 4.2 Talking to ComfyUI

- **As few round trips as possible** (`pc/README.md:469-472`) [decided]:
  - The image goes inside the prompt (`ETN_LoadImageBase64`, masks with `ETN_LoadMaskBase64`).
  - Pictures come back over the websocket (`ETN_SendImageWebSocket`: JPEG for previews, PNG otherwise), not by `/view`.
  - Uploads, as a fallback, go as lossless WebP (a third of the PNG).
- **One message handler** (`pc/web/app.js` `onSocketData`; `android/.../gen/Comfy.kt:25-82` `RunTracker`):
  - Messages that arrive before `/prompt` answers are kept and replayed.
  - Other prompts' messages are ignored.
  - A binary frame of type 1 is a picture (format 1 JPEG, 2 PNG) from the node running then.
  - A run settles once, on `execution_success` (with the GPU time from the timestamps), `executing: null`,
    `execution_error` (with ComfyUI's message) or `execution_interrupted`.
- **Cancelling:** `/interrupt`, and `/queue` delete for a prompt that hasn't started (`docs/GENERATION.md:270-279`).
  Cancels get their own thread, because "a cancel can't wait in the queue of the work it cancels"
  (`docs/LESSONS.md:184-185`).
- **What the GPU can do is asked at load and on every reconnect** (`pc/web/app.js:4764-4825`):
  - It asks `/object_info` for the nodes, the files in each loader's list, `/embeddings` and `/system_stats`.
  - A page loaded while the tunnel was down had kept "can't" for good (uploads, fetches, every update a new take).

### 4.3 Keeping the GPU busy and warm

- **Warm-up on every connect** (`pc/web/app.js:4856-4882`): all 7 buckets × preview and refine, at 1 step each, last in
  line and only while the pen is up. It fills `--fast autotune`'s per-size cache, which a restart forgets.
- **One run at a time, by priority** (`gen/Schedule.kt`; the page's `pump`, `docs/STATUS.md:823-825`): previews, then
  seed tries, then warm-ups. A stroke cancels a run that would be stale.
- **Models stay resident:**
  - `--highvram`.
  - **Side runs carry the main graph's loader nodes, unwired** (`keepLoaded`, `pc/web/app.js:4405-4410`;
    `G.loaderNodes`, `pc/web/graph.js:533`). Otherwise ComfyUI forgets the models with their loaders.
  - **Switching to another ControlNet first calls `/free`** (`{unload_models: true, free_memory: true}`,
    `pc/web/app.js:3577`, `tools/gen-speed/sketchlook.mjs:89`): with `--highvram`, five 2.5 GB ControlNets loaded at
    once filled the 24 GB and a run failed out of memory (`pc/README.md:118`, `docs/STATUS.md:848-856`).
- **Auto-stop** (`docs/LESSONS.md:388-391`, `E:\Projects\comfortable-vastai\dashboard\comfortable\autostop.py:1-8,
  39-44`):
  - Comfortable stops an instance idle for 30 minutes.
  - Idle means no running or queued prompt, no downloads, no backup or benchmark, and GPU load under 10%. "Even while
    you use its shell."
  - Postpone it with Keep running or `POST /comfortable/api/autostop/snooze`, or set `auto_stop_minutes`.
- **Kept pictures go to `output/cosketch/`** through ComfyUI's upload (type output), as PNGs that carry ComfyUI's
  `prompt` chunk and cosketch's own (words, seed, styles, frame) (D69, `docs/DECISIONS.md:965-967`). Live results are
  never saved to the output folder (`pc/README.md:477`).
- **Research runs ran on the GPU box itself** (`docs/research/README.md:15-53`):
  - `tools/research/jobs.mjs` builds the jobs on the PC from the app's own graph builder.
  - `runner.py` runs them on the instance and writes `runs.jsonl` with node, step and throttling times, plus PNGs.
  - `all.sh` runs every experiment in order, logging and carrying on past a failed one.
  - `metrics.py` scores on the GPU, and `pack.sh` packs JPEG copies and a tar for the PC.
  - `flagstep.sh` changes the instance setup and restarts ComfyUI. Research instance only, never the user's.

---

## 5. Lessons for batch stylisation and inpainting of thousands of training pictures

### 5.1 Throughput, caching and model residency

1. **Time the instance before tuning anything** [measured, decided].
   - What: the same graph ran 1.4× to 7× slower depending on how the host started ComfyUI, for a different reason on
     each host. Check `/system_stats` → `argv`, the CPU quota and `cpu.stat` throttling.
   - Sources: `flags_text.tex:9-14`, `LESSONS.md:37-40, 370-375`, `GPU.md:71-92`.
   - For the pipeline: the runner's first job on a new instance is a timing probe, logged with the host id.
     `runner.py:20-31`'s `cpu_stat()` already records throttling per run.
2. **Keep models on the GPU and keep the loaders identical** [measured].
   - What: `--highvram`. Every template carries byte-identical loader nodes (checkpoint, LoRAs, ControlNets, VAE),
     even where they aren't wired. A graph without them unloads the model: 13.7 s against 2.5 s.
   - Sources: `GENERATION.md:58-61`, `app.js:4405-4410`.
   - For the pipeline: W1 base, region and paste-back templates share one loader block. Group jobs by template
     family.
3. **Changing LoRAs costs seconds** [measured; inferred for the pipeline].
   - What: putting a LoRA's weights on and off the model in one run cost about 5 s (the hands LoRA). Dynamic VRAM
     re-attached the DMD2 LoRA's 788 patches every run.
   - Sources: `GENERATION.md:189-191`, `MODEL-SPEED.md:48`.
   - For the pipeline: with many style LoRAs, sort the queue by LoRA stack (style, strength). Give the base pass and
     the region passes of one picture the same stack, or each picture pays the switch twice.
4. **Fix the image sizes** [measured].
   - What: `--fast autotune` tunes per shape (about 1.3–2.5 s the first time) and forgets on restart.
   - Sources: `LESSONS.md:36`, `STATUS.md:879-886`.
   - For the pipeline: render at the SDXL buckets (832×1216 is Amanatsu's recommended size) and snap region crops to
     a few bucket sizes. Each new crop shape is a new autotune, and `fixBox` already snaps crops to the nearest bucket
     aspect. Warm every size after each restart (`app.js:4856-4882`).
5. **Batching barely helps** [measured]: under 10% a picture at 1 MP with CFG on a 4090 (`tables.md:78-85`). Prefer one
   picture per prompt with its own seed (reproducible, section 5.3), and keep 2–3 prompts in the queue so the GPU
   never waits on the client [inferred].
6. **Denoise doesn't buy time in ComfyUI** [observed in ComfyUI's code, recorded by cosketch].
   - What: "KSampler runs the last `steps` of `int(steps / denoise)` steps" (`pc/web/suggest.js:336-345`,
     `pc/README.md:203`). A 25-step region pass at denoise 0.4 runs 25 evaluations.
   - The same formula quantises denoise at few steps: at 6 steps, 0.7 is really 0.75 and 0.9 is really 1.
   - For the pipeline: lower the steps with the denoise (12 steps at 0.4 is the step density of a 30-step full run),
     and compute the real denoise as `steps / int(steps / denoise)` [inferred].
7. **The ControlNet's end is a share of the full noise schedule, not of the steps that run** [observed in ComfyUI's
   code].
   - What: with Build on last (denoise 0.7), 4 steps land at timesteps 799, 599, 399 and 199. So end 0.7 holds 3 of 4
     and end 0.5 holds 2. Steps outside the range skip the ControlNet, so a lower end is also faster.
   - Source: `docs/CONTROLNET-RESEARCH.md:160-180`.
   - For W1's img2img (denoise 0.55–0.7) [inferred]:
     - The sampled steps start near timestep `999 × denoise`.
     - So a guide ending at `e` holds only about `(denoise − (1 − e)) / denoise` of them.
     - Depth "0.3–0.5 ending at 0.5" at denoise 0.55 holds about 9% of the steps (2–3 of 28).
     - Line art ending at 0.6 holds about 27% at denoise 0.55.
     - To hold a share `f` of the steps, set `end = 1 − denoise + f × denoise` (0.82 for f = 0.7 at denoise 0.6).
8. **Regional conditioning costs a model pass per region per step** [measured].
   - What: a preview took 1.05 s with no tags and 2.9 s with 6 tags (`pc/README.md:439`).
   - For the pipeline: per-accessory fidelity is cheaper as separate crop passes than as many `ConditioningSetMask`
     regions in the base pass [inferred]. Merge same-word regions if you use them.
9. **Send masks small** [measured].
   - What: masks go at a quarter of the frame, since the model reads them at an eighth. At full size the page spent
     2 s a run on them (`pc/README.md:421`).
   - For the pipeline: ID masks for region passes can go at 1/4 size, or be cropped first.
10. **Run auxiliary passes small** [measured].
    - What: the suggestion "judges" at 0.4 MP cost about nothing; at full size they doubled the run (6.6–7.0 s against
      2.8–3.0 s) (`pc/README.md:222`).
    - For the pipeline: QA-only generations (re-renders for a check, voting variants) at 0.4 MP where the check
      allows.
11. **ComfyUI caches every node whose inputs didn't change** [observed].
    - What: a resubmitted identical prompt runs nothing, and a cached websocket sender sends nothing. So the senders
      get a fresh `resend` nonce (`graph.js:265-273`, `pc/README.md:232, 467`, `LESSONS.md:397-399`).
    - Timing must change something upstream. cosketch multiplies the fit node's megapixels by 1 + 1e-6
      (`bench.mjs:93-95`, `runner.py:55-56`).
    - For the pipeline: put a per-job nonce on each output node, or a crash-retry gets no picture. Record outputs in
      the manifest, not in ComfyUI's in-memory history.
12. **One queue, shared with the user** [decided].
    - What: the live canvas needs an empty queue for its 1 s previews. Rule: "don't queue long batches" on the user's
      instance (`GPU.md:13-14`).
    - For the pipeline: rent a separate instance for batch runs, or schedule them when the canvas isn't in use.

### 5.2 VAE, colour shift and drift

1. **Use the full SDXL VAE for anything that becomes training data** [measured].
   - The tiny decoder: SSIM 0.962, LPIPS 0.023 against the full decoder on the same latents (`RESULTS.md:43`). An
     earlier measure: SSIM 0.992, ΔE 0.78, "a little softer" (`MODEL-SPEED.md:81`).
   - **The tiny encoder changes the picture:** SSIM 0.977, ΔE 1.87, "the standing figure got a skin-tone fill"
     (`MODEL-SPEED.md:82`). Never for img2img from renders.
2. **A VAE round trip changes pixels outside the mask** [measured].
   - What: a masked redraw changed 1.8/255 on average outside the mask ("encoding noise"); 2.5 on the page, with
     colours within 0.3 levels (`GENERATION.md:233-238`, 3090).
   - cosketch's Redo blends each version back at the picture's resolution through the same soft mask (`fix.js:143-153`
     `blendFix`): "no seam and 0 change outside the area" (`pc/README.md:410, 420`).
   - For the pipeline: every region pass and seam inpaint composites pixels through its soft mask. The paste-back of
     render pixels inside accessory masks is the same idea.
3. **Start every pass from the source, never from the previous output** [observed].
   - What: pictures chained on the one before drifted, blonde to orange within about 10 updates (`pc/README.md:159`;
     "over 30" in `LESSONS.md:27-28`). Built on the anchor, each update changed half as much (3.6 against 7.6 grey
     levels).
   - Repainting on the picture's own colours drifted blue hair to teal at 0.7, even with a mask (`LESSONS.md:46-48`,
     `GENERATION.md:112-113`).
   - For the pipeline: W1 base, region and harmonisation passes all start from the render or the W1 base, never as a
     chain of re-encodes.
4. **A light refine shifted colours** [observed].
   - What: a warped picture refined at denoise 0.35 and 0.5 (DMD2 Turbo) kept its proportions, but "the refine
     turned the colours greener and grainier, and the warp alone looked cleaner" (`GENERATION.md:256-260`).
   - For the pipeline: measure ΔE against the render inside each accessory mask after any low-denoise harmonisation
     (Differential Diffusion paste-back), and reject on a ΔE limit.
5. **A per-pixel change map holds colours** [measured, decided].
   - What: colour layers go in as the start image with `SetLatentNoiseMask` and a mask of `1 − hold` where painted
     (blurred 4 px), through `DifferentialDiffusion` at denoise 1. **Colour hold 0.2:** at 0.3 and above, faces
     painted flat came out blank; at 0.1 a green jacket went teal (`GENERATION.md:110-113`, `graph.js:671-694`
     `addColour`).
   - For the pipeline [inferred]: an alternative to separate region passes. Keep accessories and their colours with a
     low change value in one base pass.

### 5.3 Seeds and reproducibility

1. **Two runs of one setup are not bit-exact** [measured]: SSIM 0.997–0.998, ΔE 0.2–0.3 at a fixed seed on the same
   instance (`MODEL-SPEED.md:52-53`). Expect tiny differences on a rerun. Store outputs; don't rely on regenerating
   them.
2. **A picture made in a batch can't be remade alone** [decided].
   - What: Try seeds gives each seed its own clean-up sampler with the seed written in (nodes 95k0–95k2), so each
     picture can be remade from its seed alone. The locked seed's preview came out as the tile showed
     (`GENERATION.md:369-374`, `pc/README.md:54`).
   - Versions made with `RepeatLatentBatch` (Fix, Redo, suggestions) depend on their batch index.
   - For the pipeline: one sampler per seed, or batch 1.
3. **Seed bookkeeping** [decided]: versions move by `seed + 104729 × round` (Fix, `fix.js:20, 101`) and suggestions by
   `+7919` a round. The test seeds were 11 and 777 (research), and 123456789, 424242 and 777 (bench).
4. **At denoise 1 the start latent still nudges the picture** [cosketch's research estimate, not measured]: ComfyUI
   adds the latent to the starting noise at about 1/15 of the noise's size (`MODEL-SPEED.md:167-169`). From a render at
   denoise 1, the render's colours leak in slightly.

### 5.4 Control, prompts and quality traps

1. **Which line guide** [observed, on the user's sketches].
   - Lineart (NoobAI `lineart_anime`, lines white on black) kept the lines as drawn (`SKETCH-LOOK.md:34-37, 75-84`).
   - Canny copies lines literally: a box head with a smiley became a mask, and rough strokes became black outlines
     (`LESSONS.md:12-13`, `pc/README.md:116-123`).
   - **Scribble reinvents:** "on one sketch it turned drawn sunglasses into a hair ornament" (`pc/README.md:592`).
   - AnyTest drew a fake panel border and once a fake app toolbar (`SKETCH-LOOK.md:83`, `pc/README.md:118`).
   - For accessories that mustn't change: Lineart, or canny of the render. **Never Scribble.**
2. **Plain img2img doesn't restyle and hold together** [observed].
   - On a line sketch: at denoise 0.55 it stays line art, and at 0.8 the pose is lost (`pc/README.md:506`).
   - With the Lineart guide, starting from the sketch at 0.7–0.85 "only cleans up what's drawn; nothing added". From
     noise (denoise 1) with the guide, the whole figure is restyled (`SKETCH-LOOK.md:86-100`).
   - For W1 [inferred]: A/B denoise 1.0 + line art + depth against img2img at 0.55–0.7. The latter may keep too much of
     the 3D look.
3. **A line guide over blank paper means "keep this blank"** [measured].
   - What: no edges is an instruction, not a gap. Erasing a part gave paper. Releasing the guide where nothing is
     drawn let suggestions complete a drawing: 62% of the hidden strokes against 23% (`LESSONS.md:54-57, 395-396`).
   - How: put the guided positive inside a mask and the plain positive elsewhere (`ConditioningSetMask`, `graph.js`
     `guideFree`).
   - For the pipeline: renders on flat backgrounds give "keep it blank" backgrounds. Release the guide outside the
     character mask if a style needs scenery.
4. **`ConditioningSetMask` replaces masks; it doesn't intersect them** [observed]. Set over a combined prompt, it gave
   every part the same mask. Multiply masks with `MaskComposite` and copy each part (`LESSONS.md:58-60`).
5. **Region words lose to the main prompt's colour words** [observed].
   - What: "red hair" in an area with "white hair" in the prompt was red at step 4 of 8 and white at the end. Put the
     area's words first and drop the main prompt's clashing colour inside it (`LESSONS.md:61-63`, `graph.js:481-493`
     `areaPrompt`).
   - Area text alone is weak and destructive ("boob" gave extra breasts and a lost face). Use the whole prompt plus the
     area's words, at strength 1.5 (`LESSONS.md:30-31`, `pc/README.md:433-438`).
6. **CFG and the negative prompt** [measured].
   - CFG 1 ignores the negative.
   - At CFG 1.5 the negative is weak: −21% red pixels against CFG 1 on the "keep red out" test, 8 seeds
     (`MODEL-SPEED.md:93-96`).
   - "On a nude seen from behind, CFG 1 previews drew the genitals that the negative prompt kept out at 1.5"
     (`pc/README.md:75`).
   - For W1 at CFG 5–6 the negative works. Any distilled variant at CFG ≤ 1.5 needs the negative check rerun.
7. **ControlNet strength depends on the step count** [observed in the literature cosketch read].
   - "At 4 steps each step carries a quarter of the picture, so a strength tuned at 30 steps is usually too strong"
     (`CONTROLNET-RESEARCH.md:220-221`).
   - "Keep the total hold near what one guide needed … Sum the strengths of the overlapping steps"
     (`CONTROLNET-RESEARCH.md:206-207`).
   - Two 2.5 GB ControlNets fit on a 4090 beside the checkpoint (`CONTROLNET-RESEARCH.md:208`).
   - Chaining one ControlNet in `ControlNetApplyAdvanced` ranges makes a strength ramp; the weights load once
     (`CONTROLNET-RESEARCH.md:188-191`).
8. **Prompt traps** [measured with the sketch-look score, or observed].
   - "clean lineart" whitens the picture (`LESSONS.md:32-33`).
   - `pastel colors` brings coloured-pencil hatching at 8 steps, `watercolor (medium)` blotches and a paper tint, and
     `partially colored` messy hatching (`SKETCH-LOOK.md:177`).
   - `pale colors` alone warms everything to cream: name the hair and eye colours (`SKETCH-LOOK.md:179-180`).
   - The negative for cel shading is `anime coloring` (61k Danbooru posts).
   - Many style words aren't Danbooru tags at all (`soft shading`, `cel shading`, `soft colors`: 0 posts)
     (`SKETCH-LOOK.md:196-203`).
   - "pussy" in the prompt turned a lone head circle into a crotch close-up (`LESSONS.md:25-26`). Explicit tags pull
     the framing.
9. **Detailers** [measured / observed] (`GENERATION.md:164-193`, `pc/web/detail.js:20-71`).
   - A face at denoise 0.4 "keeps who it is and sharpens it"; hands at 0.5.
   - The hands LoRA gave no visible gain for about 5 s more a run.
   - Once a seed put a yellow dot on a palm.
   - The redraw size isn't the cost: the crop is capped at 1024 px.
10. **Over-detailing** [observed]. The SDPose → OpenPose final pass at img2img 0.6 "over-detailed and lost poses"; the
    user prefers the clean-up look, "not over-detailed" (`LESSONS.md:14-15`). An extra img2img pass at about 0.6 can
    add details the source never had. That is exactly the "invented details" risk.

### 5.5 Inpainting and region passes (what cosketch built and checked)

- **Redo an area of a picture** (`pc/web/fix.js:119-141` `redoGraph`, `pc/README.md:410-421`) [decided, measured]:
  - It is the picture's own refine graph on a crop: the area plus 60%, at least 256 px, scaled up to the nearest SDXL
    size.
  - It starts from the picture's pixels: `RepeatLatentBatch` → `SetLatentNoiseMask` (the area's soft mask) →
    `KSampler` with its model through `DifferentialDiffusion`.
  - Defaults: Versions 2 (1–4), Change 1 ("around 0.6 tidies a part without changing what it is"), Follow my lines
    0.65.
  - The area's words come first, then the prompt with clashing colours dropped. The versions come back as JPEG 95.
  - Each version is blended back through the same mask: 0 change outside, no seam.
- **Fix** (the drawing version, `fix.js:12-118`):
  - The crop pad is 0.6 × the mask's longer side, at least 48 px; the smallest crop side is 256; the aspect is the
    nearest bucket's.
  - **The soft mask is the painted mask blurred 8 px and brightened 1.8×** (`FIX_BLUR`, `FIX_BRIGHT`): a soft edge
    reaching a little past what was painted.
  - Change 0.9, 2 versions. With Follow my lines on, a scribble ControlNet at that hold, ending at 0.7.
- **The masked heal after a warp** (`GENERATION.md:228-245`, 3090, seed 424242), as mean difference from the moved
  picture (0–255):

  | Variant | Outside the mask | Inside | Face |
  |---|---|---|---|
  | A: the whole moved picture redrawn at Change | 5.4 | 21.2 | 52 (repainted the face and hair) |
  | B: masked (Differential Diffusion through the limb mask) | 1.8 | 14.4 | kept |
  | C: B plus the OpenPose ControlNet | 1.8 | 14.7 | kept; no gain, so off |

  The mask was within 0.45 heads of each changed bone, fading over 0.3 more. A mask taken from the warp's own stretch
  covered 98% of the canvas and was dropped. Lesson [observed]: confine edits to the smallest region that changed.
- **FaceDetailer inputs used** (`detail.js:54-71`) [decided]:
  - `guide_size` 768, `guide_size_for` true, `max_size` 1024.
  - `feather` 5, `noise_mask` true, `force_inpaint` true.
  - `bbox_threshold` 0.5, `bbox_dilation` 10, `bbox_crop_factor` 3, `drop_size` 10.
  - `sam_detection_hint` center-1, `sam_threshold` 0.93, `noise_mask_feather` 20, `cycle` 1.
  - `tiled_encode` and `tiled_decode` false.
  - The picture's own model, LoRAs, seed, steps, CFG, sampler and scheduler. Detectors `bbox/face_yolov8m.pt` and
    `bbox/hand_yolov8s.pt` (Comfortable's `face-detailer-kit`).
  - For accessory passes driven by the renderer's ID masks, the detector part is replaced by the mask; the sampling
    settings carry over [inferred].
- **Region masks** (`GENERATION.md:394-399`) [decided]:
  - An area mask is filled, grown 12 px with round joins and blurred σ 6.
  - A person mask is cells grown 32 px and shrunk 16 px, then blurred σ 8.
  - The guide lets go more than 2.5% of the frame's width from any line (`LINE_REACH` 0.025). A mostly empty area
    (ink under 5%) is free by default (`AREA_FREE_BELOW`).
- **Not built or measured in cosketch:** Inpaint Crop and Stitch nodes, seam inpainting of fitted bodies, Union
  ProMax, Anima LLLite inpainting, Qwen-Image editing.

### 5.6 Failure recovery and operations

1. **ComfyUI can start silently with the template's defaults** [observed].
   - What: a `sed` put an unescaped space into the backslash-escaped `COMFYUI_ARGS`, and bash ran the rest as a
     command. A "slower with `--highvram`" result was really "without `--fast`".
   - Keep the value quoted (`COMFYUI_ARGS='--a --b'`), and check `/system_stats` → `argv` after every restart
     (`LESSONS.md:376-379`, `GPU.md:91-92`).
2. **Validate the template against the GPU before queueing** [observed].
   - What: a graph whose node or model was missing failed every run with a bare "400" (the IP-Adapter, 2026-11-18,
     `app.js:4775-4777`).
   - cosketch asks `/object_info/<Node>` and each loader's file list, and drops or disables features the GPU lacks
     (`app.js:4768-4825`).
3. **Auto-stop during a gap** [observed].
   - What: the research 5090 was auto-stopped between its benchmark and the paper's compile. Vast then refused the
     restart and queued it (`LESSONS.md:388-391`).
   - For the pipeline: keep the queue non-empty, snooze through the dashboard API, or finish what needs the box
     before it goes idle. Stop a queued start at once.
4. **Stopped is not safe** [observed]. A stopped instance can lose its GPU to another renter: Bulgaria was stopped by
   Vast, Poland couldn't restart, Malaysia came back only after about 10 min. Plan to destroy after a backup, or keep
   a bundle that rebuilds the instance [inferred].
5. **"Offline" has three causes** [observed]: the SSH tunnel dropped (`connect` again), the client stopped, or the
   instance auto-stopped (`GPU.md:94-97`). A runner on the GPU host avoids the first.
6. **Measure node times on the host** [observed]. Over the tunnel, websocket messages arrive in bursts a round trip
   apart, so node times taken on the PC are rounded to about 90 ms. The totals from ComfyUI's own timestamps are fine
   (`LESSONS.md:41-43`).
7. **Every background thread catches; a file write flushes before the rename** [decided] (`LESSONS.md:186-187`). The
   research runner appends and flushes `runs.jsonl` per job, so the logs survive a crash (`runner.py:138, 162`).
   - But `runner.py` stops the whole experiment on the first `execution_error` (`raise SystemExit`, lines 72-73,
     108-111). `all.sh` only logs `FAILED <experiment>`.
   - A thousands-of-pictures runner needs per-job catch and retry [inferred].
8. **A test helper with a fixed lifetime ends the test** [observed]: the stand-in ComfyUI's `--seconds`
   (`LESSONS.md:227-229, 235-236, 357-358`). Long batch helpers need explicit stops, not timers.
9. **Content rules carry over** [decided] (`CLAUDE.md:66-68`, `docs/research/README.md:57-60`): adult content is
   fine; never real people's likeness, minors or child-like characters, or Krea 2 filter-bypass LoRAs. Test pictures
   use SFW prompts with adult characters.

### 5.7 How cosketch measures (the method to copy)

- **"A check is a program that prints PASS or FAIL with numbers; look at a picture only when a check fails, once
  when a golden is made, and once at the end"** (`docs/TESTING.md:9-22`) [decided].
- **Comparisons, strongest first** (`TESTING.md:80-102`):
  - invariants;
  - a CPU reference;
  - goldens with SSIM on luminance (8×8 windows, ≥ 0.995 for "unchanged"), mean ΔE (Lab) over ink pixels, and
    geometry (bounding box, centroid, area);
  - colour probes at named points.
- **A known-failures list** keeps a failing check visible without failing the run (`TESTING.md:192-193`, D3).
- **Speed method** (`MODEL-SPEED.md:174-190`, `bench.mjs:1-11`): medians of warm runs after a warm-up per size, each
  timed run jittered so every node really runs; per-node and per-step times from the websocket. The quality side:
  SSIM and mean ΔE against the baseline, plus a "keep this out" count over 8 seeds (`bench.mjs:210-224`,
  `compare.py:31-42`).
- **Picture metrics** (`tools/research/metrics.py:1-13`):
  - CLIP-T (ViT-L/14) and the LAION aesthetic score;
  - **line recall at 2/4/8 px, precision at 4 px and Chamfer distance**, from the XDoG lines of the source and the
    output with one ruler;
  - paper / ink / fill / saturation;
  - LPIPS, SSIM and ΔE against a reference config.
- **Its own limits:** CLIP-T and the aesthetic predictor "were not built for anime line art"; XDoG pseudo-sketches
  favour the checkpoint that made them (`discussion.tex:26-35`).
- **For the pipeline** [inferred]: a render-to-restyle line-recall score inside each accessory mask (render XDoG
  lines found again within 4 px) is an automatic "nothing moved or dropped" check. It costs CPU milliseconds.

---

## 6. Reusable assets

| What | Where | Use in the LoRA pipeline | State |
|---|---|---|---|
| On-box runner: warm, timed and picture protocol, `@SKETCH@`/`@START@`/`@FREE@` placeholders filled on the GPU box, per-node and per-step times, first-glimpse and queue times, cgroup throttling, a `resend` nonce, PNG out | `tools/research/runner.py` (189 lines) | The skeleton of `comfy_batch`: frozen API templates with whitelisted placeholders, run next to ComfyUI. Add per-job catch and retry, uuid5 job ids, a manifest. | Worked for 1,590 pictures, 2026-11-18 |
| Job builder: frozen graphs from one builder; `prune()` keeps only what the outputs need; `cfgFirst`, NAG, batch and T2I edits | `tools/research/jobs.mjs` (163 lines) | Template generation and hashing: one builder emits the templates, and `prune()` strips editor-only branches before hashing. | Working |
| Shell drivers | `tools/research/all.sh`, `flagstep.sh`, `pack.sh`, `post.sh` | `all.sh`: sequential stages with a log. `flagstep.sh`: the instance-setup ladder (cgroup quota, args, restart, wait for `system_stats`, thread count). `pack.sh`: JPEG copies and a tar for download. | Working, on a research box only |
| Metrics on the GPU | `tools/research/metrics.py` (240 lines) | Line recall, Chamfer, SSIM, Lab ΔE, LPIPS, CLIP-T, aesthetic, look score. Run per accessory crop and mask for detail-fidelity checks. | Working |
| Bench over the tunnel | `tools/gen-speed/bench.mjs` (247 lines), `node_timer.py`, `summarize.mjs` | Template timing on each new instance (medians, per node and step); `--dump` writes graphs for the on-box timer. | Working (2026-11-13) |
| Picture comparison | `tools/gen-speed/compare.py` | SSIM (Gaussian σ 1.5) and CIE76 ΔE mean and p95 against a baseline, side-by-side sheets, the red-share "negative works" test. | Working |
| Prompt and setting sweeps with a look score | `tools/gen-speed/sketchlook.mjs`, `experiments/r1…r10*.json` | Style-bucket sweeps (prompt, guide, CFG, steps) with paper/ink/fill/saturation scoring and numbered sheets; calls `/free` between ControlNets. | Working |
| Graph builder (pure functions, also ported to Kotlin with byte-identical tests) | `pc/web/graph.js` (`buildGraph` 219-302, `addColour` 681-694, `settleFirst` 606-618, `GUIDES` 699-703, `loaderNodes` 533, `BUCKETS` 44) | Patterns: inline base64 inputs, websocket senders with a nonce, the tiny VAE only for previews, a Differential Diffusion change map, loader keep-alive. | Working |
| Inpaint and redo | `pc/web/fix.js` (`fixBox`, `fixGraph`, `redoGraph`, `blendFix`) | Region-pass templates: a bucket-snapped crop with 60% context, a soft mask (blur 8, ×1.8), `SetLatentNoiseMask` + `DifferentialDiffusion`, pixel blend-back with 0 change outside. | Working |
| Detailer passes | `pc/web/detail.js` | FaceDetailer inputs for face and eye clean-up on restyles; the same sampler settings as the main pass. | Working; checked against `/object_info` |
| ComfyUI client and message tracker | `android/app/src/main/java/app/cosketch/gen/Comfy.kt:25-82` (`RunTracker`); `pc/web/app.js` `onSocketData` | A robust websocket protocol: early messages kept, others' prompts ignored, binary pictures, settle once; `/interrupt` and `/queue` delete. | Working, with JVM tests |
| Stand-in ComfyUI | `tools/test/mock-comfy.mjs` (871 lines; `--batches`, `--comfortable`) | Test the batch runner and its Comfortable calls (auto-stop, gallery, fixer) without a GPU or money. | Working |
| Capability probe and warm-up | `pc/web/app.js:4764-4825` (`detectCaps`), `4856-4882` (`warmUp` / `warmGraph`) | Before each batch: check nodes and files on the GPU; warm each bucket and crop size once per ComfyUI start. | Working |
| Comfortable boost and auto-stop | `E:\Projects\comfortable-vastai\lib\boost.sh:33-66`, `lib\tune.py`, `dashboard\comfortable\autostop.py` | Thread cap (automatic), `COMFORTABLE_HIGHVRAM=1`, `COMFORTABLE_ATTENTION=pytorch` for SDXL, the snooze API. | In the stack |
| Measured tables and paper | `docs/research/data/tables.md`, `summary.json`, `paper/paper.pdf` | The speed and fidelity baselines to calibrate section 11's budget. | 2026-11-18 |

---

## 7. Settings to start from, mapped to W1

| Setting | cosketch value | Status | W1 use |
|---|---|---|---|
| Checkpoint | `amanatsuIllustrious_v11.safetensors` (from the user's `ananmatsu_v2` repo) | decided | The W1 model; Amanatsu v2 untested |
| Sampler / scheduler | `euler` / `simple` | decided | Fine for restyles. The `simple` schedule is what the ControlNet-end analysis used |
| Normal sampling | 28 steps, CFG 6: 4.35 s on a 4090 (3.39 s on a 5090) at 1 MP | measured | The W1 base pass budget |
| Distilled alternative | DMD2 LoRA (`dmd2_sdxl_4step_lora.safetensors`) at 0.8, 8 steps, CFG 1.5: 1.45 s / 1.15 s; line recall 99.2% | measured | A/B as "W1-fast": 3× faster with a tighter line hold, but a different look and a weak negative |
| Line-art ControlNet | `noob_sdxl_controlnet_lineart_anime.fp16.safetensors`, lines white on black (`ImageInvert`), 0.7 until 0.7 (0.5 for the digital look) | decided / measured | W1 line art; recompute the end for img2img (5.1 item 7) |
| Canny ControlNet | `noob_sdxl_controlnet_canny.fp16.safetensors` 0.65 until 0.7; Scribble 0.75 (never below for pose) | decided | Canny of the render is an option for rigid accessories |
| Rough or second guide | Same ControlNet, 0.35 until 0.5, chained after the first | decided | Pattern for the depth guide as a second apply |
| 3D depth guide | Depth near white to 0.2 grey at the far end, black behind; Hold 0.5 until 0.6; picked by file name | decided, **not tuned on a GPU** | The renderer's depth pass convention (`docs/MODELS.md:84-95`, D35) |
| Region inpaint | Crop +60% (≥256), bucket aspect; soft mask blur 8 ×1.8; `SetLatentNoiseMask` + `DifferentialDiffusion`; 2 versions; change 0.6 tidies, 1 redraws; follow lines 0.65 | decided / observed | Accessory passes; blend back in pixels |
| Detailer | FaceDetailer, guide 768, max 1024, crop factor 3, feather 5, noise_mask_feather 20, face 0.4, hands 0.5 | decided / measured | Face and eye passes |
| Colour hold | 0.2 (each painted pixel may change 80%), mask blurred 4 px | measured | A Differential Diffusion change map keeping render colours |
| IP-Adapter | `noob_ipa_mark1` + CLIP-ViT-bigG, `IPAdapterAdvanced` linear 0.6 | decided | If a colour reference is wanted; +150 ms a run |
| Style LoRAs | Up to 3, strength 0.8 to start (range −1 to 1.5), trigger words appended once, chained before DMD2 | decided | Style buckets; sort the queue by stack |
| Sizes | 7 buckets: 768×1344, 832×1216, 896×1152, 1024², 1152×896, 1216×832, 1344×768 | decided | Render and crop sizes |
| Launch flags | `--highvram --use-pytorch-cross-attention --fast fp16_accumulation autotune [fp8_matrix_mult]`, `OMP/MKL_NUM_THREADS` at the quota | measured | Every batch instance |

---

## 8. Calibrating the report's estimates [inferred from the measured numbers above]

All per-picture times below are at 1 MP. Treat them as estimates until the pilot measures W1 itself.

- **The W1 base pass.**
  - N28 with one ControlNet on 70% of the steps measured 4.22–4.35 s (4090) and 3.39 s (5090).
  - A second ControlNet (depth) costs about 50 ms on each step it runs (cosketch's per-step ControlNet cost at the
    guidance batch of two). Ending at 0.5 of a 28-step from-noise run, that is about +0.7 s.
  - So **about 5.0 s on a 4090 and 4.0 s on a 5090**.
  - At img2img 0.55–0.7, ComfyUI still runs all 28 steps. Only the ControlNet ranges shrink (5.1 items 6–7).
- **A region pass** at a 1024² crop, 25 steps, CFG 5–6, with line art on about 90% of the steps.
  - That is 25 × about 0.15 s, plus about 0.25 s for encode and decode, plus the crop and paste.
  - So **about 4.0–4.3 s on a 4090**.
  - At 12 steps for denoise 0.4 (the same step density), **about 2 s**.
  - FaceDetailer at 8 Turbo steps measured 1.9 s a face, on a host whose refine was 2.8× slower than tuned.
- **A picture with 3 region passes:** about 18 s on a 4090 and 14 s on a 5090; with 5 passes, about 26 s and 21 s.
  The report's "10–20 s a picture" holds for a 5090 with up to about 3 passes at 25 steps. It is optimistic for more,
  unless the steps drop with the denoise.
- **Per hero** (150 attempts at 3 passes): about 0.75 GPU-hour on a 4090 and 0.6 on a 5090, inside the report's 0.5–1.
- **Library** (49 × 150 = 7,350 attempts): about 37 GPU-hours on a 4090 (about $16 at $0.435/h) or 29 on a 5090
  (about $16 at $0.556/h; $17.5 at the report's $0.60/h). **The cost per picture is the same on both cards** (1.5).
- **The DMD2 "W1-fast" variant:** base about 1.65 s plus 3 × about 1.8 s, so about 7 s a picture, about 2.5× faster.
- **What can blow the budget, all measured in cosketch:**
  - an unthrottled thread pool: 4× (6.2 against 1.5 s);
  - dynamic VRAM without `--highvram`: about 1.4×;
  - LoRA switching inside a picture: about 5 s each;
  - model reloads from loaders missing in a side template: about 11 s each;
  - autotune on every new crop shape: 1.3–2.5 s each;
  - regional conditioning: about +0.3 s per region per preview, more at 28 steps.

---

## 9. What should not transfer

- **The live-preview machinery:**
  - the TAESDXL decode;
  - JPEG previews, 3- or 4-step previews and first-glimpse streaming;
  - takes, settle-first, Build on last's anchor at 0.7;
  - pen-up interrupts and warm-ups gated on the pen.

  They trade fidelity for latency. Training data needs the full VAE, PNG output and full-quality passes.
- **The TAESDXL encoder, anywhere.** It changes the picture.
- **Scribble/PiDiNet as the guide for accessories.** It reinterprets shapes (sunglasses became a hair ornament). Canny
  on rough strokes and AnyTest's fake frames are also traps.
- **CFG 1 or 2-step LoRAs (Lightning, Hyper) for training pictures:** no negative, lower aesthetic score (−0.2 to
  −0.5), and pictures further from the full pass.
- **The cosketch speed dead ends:** NAG (built in), T2I-Adapter, `torch.compile`, TensorRT, Nunchaku, step caching,
  FP8 weights, half resolution.
- **The 3D-pose loop** (SAM 3D Body misread anime arm poses; SDPose often found no hips or wrists). Using SDPose as a
  ruler on line-art pictures also failed (legs not found, a forearm read as 3 heads) (`GENERATION.md:246-247`).
- **The 3D layer's depth settings (Hold 0.5 until 0.6) as if validated.** They were never tuned on a real GPU.
- **Comfortable's attention pick as is for SDXL.** Measure, or force PyTorch.
- **The research's quality scores as the decider.** CLIP-T and the aesthetic score don't suit anime line art, and the
  pseudo-sketches favour the checkpoint. The user's eye (blind A/B) was the primary measure, still uncollected.
- **Running batches on the user's live instance:** "don't queue long batches" there.
- **Per-region `ConditioningSetMask` prompting in the base pass for many accessories** (one pass per region per step),
  in place of crop passes.
- **Licences that cosketch never had to check:**
  - DMD2 is CC BY-NC-SA (`backbones.md:697`);
  - the NoobAI ControlNets and IP-Adapter come from the fair-ai, non-commercial lineage;
  - Amanatsu's licence isn't stated.

  Fine for a private library; check before any training data leaves it.

---

## 10. Open questions

1. **Did the user mean the V1.1 weights in their `ananmatsu_v2` repo** (what cosketch uses), or the newer Amanatsu v2?
   Nothing in cosketch tests v2.
2. **No cosketch measurement covers the W1-specific parts:**
   - img2img from full-colour renders;
   - two different ControlNets stacked (line art + depth) on a real GPU;
   - Union ProMax, Inpaint Crop and Stitch, or seam inpainting;
   - non-distilled region passes at 25–28 steps, or LoRA-stack switching across style buckets;
   - Anima (only literature estimates: Turbo 8 steps 1.4–2.1 s a picture, Base 30 steps 10–14 s);
   - Qwen-Image-Edit (estimate 8–12 s at 4 Lightning steps, with one input image, on a 4090).

   Sources: `backbones.md:702-710`, estimates only.
3. **Is W1's ControlNet range set for img2img?** At denoise 0.55, depth "ending at 0.5" holds about 2 of 28 steps
   (5.1 item 7). The report's numbers may have been chosen with denoise-1 runs in mind.
4. **Run-to-run nondeterminism** (SSIM 0.997–0.998 at a fixed seed): from autotune's kernel choices,
   `fp16_accumulation`, or something else? It matters if the runner tries to regenerate pictures instead of storing
   them.
5. **The cause of the "greener and grainier" shift** after low-denoise refines (DMD2 at 0.35–0.5): the sampler, the
   distillation or the VAE? Untested at 25 steps CFG 5–6.
6. **Whether DMD2 at 0.8 plus style LoRAs keeps the style buckets distinct.** cosketch saw two style LoRAs hold the
   pose (one sketch), but not style diversity across many styles.
7. **A pipelined queue (2–3 prompts ahead) against one at a time** was not measured. Nor was the per-region cost when
   ID masks replace the YOLO detector in FaceDetailer.
8. **Whether Comfortable's template sets `COMFY_FAST`** (the `--fast` flags), and whether `COMFORTABLE_HIGHVRAM` should
   default on for single-model batch instances, as cosketch recommended (`MODEL-SPEED.md:100-105`).
