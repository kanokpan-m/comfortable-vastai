# 05: Automatic detail checks and LoRA evaluation (QA stack and evaluation harness)

Researcher 5 of 7, written 2026-11-26. The question: how can detail checks on training pictures and the evaluation
of trained LoRAs be automated so that a person reviews only once, at the dataset review before training?

Evidence labels: **[paper]** peer-reviewed or arXiv paper; **[official]** documentation, pricing or policy from the
maker; **[repo]** code, README or model card of an open project; **[benchmark]** a third-party benchmark paper;
**[community]** forums, blogs, third-party listings; **[vendor]** a maker's claim about its own product
(self-reported scores); **[local]** measured today from the user's files; **[inference]** my reasoning, not verified.

The shared web-search budget ran out late in this work. Everything after that point was checked only by opening
known primary pages directly. The claims I could not confirm are listed in section 8.

---

## Summary

1. **Put scene data first and keep the model as a fallback.** The renders come with exact ground truth: which piece
   is visible, its size in pixels, the camera angle and the pose. Use that ground truth to (a) caption, (b) plan
   shots so that no render fails, and (c) *calibrate every automatic checker* (VLM, tagger, SAM 3, CCIP, view
   classifier) before trusting it on stylised pictures or LoRA outputs. [inference]
2. **Do not ask "what is different?"** In 2026 benchmarks, open-ended difference listing finds at most 41% of real
   changes (DiffSpot). Closed multiple-choice questions reach 84-89% (VDiff-Bench). Ask one closed question per design
   element, with location options that include "elsewhere" and "not visible", ask for counts and boxes, and ask
   about crops. [benchmark + inference]
3. **Use targeted non-LLM detectors for the two failure modes that caused most v2 rejections:** cyan pixels outside
   the gem mask (the gem moved) and gold pixels in the hair outside the ornament masks (an extra pin). Use silhouette
   IoU to catch composition changes. [local + inference]
4. **Calibrate against the one human step.** Pass the confident cases through automatically. Send the uncertain
   band, plus a small random audit sample of automatic decisions, to the review program. Feed the person's verdicts
   back as labels to retune the thresholds. [inference]
5. **Run the LoRA evaluation fully automatically.** Generate a pairwise prompt grid (views x framings x outfit
   conditions, including nude for characters that pass the adult gate) for every saved checkpoint. Score identity
   (CCIP), per-element recall, outfit and ornament leakage, adherence, 3D-look rate, quality and drift from the base
   model's priors. Hard gates first, then an objective, then the earliest checkpoint within one standard error of the
   best. Precedent: deepghs' CyberHarem auto-tests about 1,060 images per LoRA and picks the step automatically.
   [repo + inference]
6. **Keep nude pictures local.** They go only to local models (Qwen3.5/3.8 VLMs, taggers, CCIP). The orchestrating
   Claude agents receive paths and numbers for nude items, never the pixels. [official + inference]

---

## 0. Starting point: what the v2 check and the v3 data say about checking

### 0.1 The v2 check (`E:\Database\Yue\yue_aov_v2\check_results.json`)

- [local] 409 records: 215 renders (203 kept) and 194 Seedream restyles (84 kept). Fields: `name, keep, reason,
  braid_count, front_x_ornament, back_clasp, extra_hair_accessories, issues[], caption, kind`. Restyles also have
  `skeptic_reject, skeptic_reason`, a second pass.
- [local, computed today] **The two passes agree on 73.7% of the restyles; Cohen's kappa is about 0.47 (moderate).**
  Both kept 84, both rejected 59, only the first pass rejected 38, only the skeptic rejected 13. A restyle was kept
  only when neither pass rejected it, so 51 of 194 verdicts (26%) rest on one pass that the other contradicts. With
  no human labels, nobody knows which pass was right.
- [local] Per-element fields across all 409: front X ornament correct 223 / not visible 140 / wrong 46; back clasp
  271 / 130 / 8; braid count 1: 319, not visible (-1): 84, 2: 6. Only three elements had fixed fields. Everything
  else went into free-text `issues`, which cannot be scored or counted reliably.
- [local] **All 12 rejected renders were planning failures:** 10 shots had the target out of frame or hidden (feet,
  hands, an empty background), 1 had a geometry glitch (holes in a skirt panel) and 1 was a near duplicate. All of
  these can be detected from scene data before rendering. v3's visibility data already makes that possible.
- [local] Restyle failure modes, from my sentence-level keyword count over the reasons of the 110 rejections
  (approximate; `00_local_evidence.md` gives a similar count): extra or reshaped gold hair piece ~59%, cyan gem or red
  cord invented or moved ~45%, composition changed ~22%, hair colour drift ~8%, braid doubled ~7%, extra head or face
  ~2%. Keep rate by framing: cowboy 14/18, eye close-ups 0/7 (`00_local_evidence.md`).

### 0.2 How big the small pieces are, compared with what a checker can see

- [local] Median projected size of each piece in v3 (`visibility.jsonl`, longest side of the visible extent) in
  **full-body** shots 1024 px wide: earrings 18 px, braid cuff 18, hair tie 18, eyes 24, chinese knot 49, X
  ornament 61, hair clasp 73, braid 99. In portraits: earrings 47, chinese knot 137, X ornament 194, hair clasp 185.
- [official] Claude bills an image as `ceil(w/28) x ceil(h/28)` visual tokens. The high-resolution tier (Claude 4.7
  and later) allows up to 2,576 px on the long edge and 4,784 tokens; the standard tier allows 1,568 px and 1,568
  tokens. A 1024x1536 picture costs 2,035 tokens. The docs warn about hallucination on very small images (under
  200 px), approximate counts and approximate coordinates.
  [Claude vision docs](https://platform.claude.com/docs/en/build-with-claude/vision)
- [official] Gemini 3 and 4 use a fixed budget per image: 1,120 tokens at `high` (the default), 280 low, 560 medium,
  and 2,240 `ultra_high` set per part. A larger picture therefore gets fewer tokens per piece.
  [Gemini media resolution](https://ai.google.dev/gemini-api/docs/media-resolution)
- [inference] An 18-px earring is smaller than one 28-px Claude patch. In an SDXL output it covers about 2 latent
  cells. In full-body pictures neither the checker nor the generator can resolve the smallest pieces. Two
  consequences: (1) check each element only when its expected size is at least `min_px`, and check small elements on
  enlarged crops; (2) in the LoRA evaluation, score small-detail recall per framing (portrait, upper body), never on
  full-body shots alone.

---

## 1. Vision-language checkers for per-element compliance

### 1.1 Models available in November 2026

| Model | Kind | Price per MTok in / out (batch) | Image tokens | Nude pictures |
|---|---|---|---|---|
| Claude Opus 5.5 | hosted | $4 / $20 ($2 / $10) | ceil(w/28) x ceil(h/28), max 4,784 | no (see 1.4) |
| Claude Sonnet 5.5 | hosted | $2 / $10 ($1 / $5) | same | no |
| Claude Haiku 5.5 | hosted | $0.10 / $0.50 ($0.05 / $0.25) for prompts up to 100k | same (assumed high-res tier) | no |
| Gemini 3.1 Pro Preview | hosted | $2 / $12 for prompts up to 200k ($1 / $6) | 1,120 at high | filters adjustable; risky |
| Gemini 3.8 Flash / 3.6 Flash | hosted | $0.75 / $3.75 until 2026-12-31, then $1.50 / $7.50 (batch half) | 1,120 | same |
| Gemini 4 Hydrogen | hosted | $1.50 / $7.50 ($0.75 / $3.75) | 1,120 | same |
| Gemini 4 Argon / Carbon | hosted | $2 / $10, rising to $4 / $20 on 2026-12-01 | 1,120 | same |
| Qwen3.5-27B / 35B-A3B (Feb 2026) | open, Apache-2.0 | GPU time | native | yes (local) |
| Qwen3.8-27B (Aug 2026) | open, Apache-2.0 | GPU time | native | yes (local) |

- [official] Claude prices and batch rates: [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing).
  Gemini prices, including Gemini 4 and the scheduled 3.8 Flash and Gemini 4 Argon/Carbon increases:
  [Gemini pricing](https://aistudio.google.com/docs/pricing) (the old ai.google.dev URL redirects there).
- [community] GPT-5.5 launched 23-24 April 2026 (Thinking and Pro, API 24 April).
  [Wikipedia](https://en.wikipedia.org/wiki/GPT-5.5). I could not verify its API price.
- [vendor] Qwen3.5-27B model card (Feb 2026): V* 93.7 with CI / 89.0 without, CountBench 97.8, HallusionBench 70.0,
  RefCOCO average 90.9, MMStar 81.0, RealWorldQA 83.7. Qwen3.5-35B-A3B: V* 92.7 / 89.5, CountBench 97.8,
  HallusionBench 67.9. In the same table Claude Sonnet 4.5 has V* 58.6 and CountBench 90.0, and GPT-5-mini has V*
  71.7. "CI" is not defined; it probably means a code interpreter, i.e. crop and zoom tools.
  [Qwen3.5-27B](https://huggingface.co/Qwen/Qwen3.5-27B)
- [official] Qwen3.5 sizes: dense 0.8B, 2B, 4B, 9B, 27B; MoE 35B-A3B, 122B-A10B, 397B-A17B.
  [NVIDIA Megatron Bridge](https://docs.nvidia.com/nemo/megatron-bridge/nightly/models/vlm/qwen35-vl.html),
  [Alibaba blog](https://www.alibabacloud.com/blog/602894)
- [vendor] Qwen3.8-27B (on the Hub 2026-08-14): Apache-2.0, 262k context (1M with YaRN), native VL, reasoning effort
  xhigh/medium/low. Its table compares against Opus 4.6 Max: RealWorldQA 85.9 vs 73.9, BabyVision 65.7 vs 12.6. No
  V*, POPE or counting scores. [Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B),
  [GitHub](https://github.com/QwenLM/Qwen3.8)
- [paper] Qwen3-VL-235B with tools: V* 93.7, HRBench-4k 85.3, HRBench-8k 82.3; tools add about 5 points on V*.
  [Qwen3-VL report](https://arxiv.org/abs/2511.21631)
- [local] ComfyUI's core already runs a small VLM in a graph: the catalog's `prompt-from-image` starter uses
  `TextGenerateV2` with `qwen3vl_4b_fp8_scaled` (`catalog/workflows/prompt-from-image.api.json`). It is good for
  cheap in-graph questions, but a 4B model is weaker on fine detail than the 27-35B models above. [inference]

### 1.2 What the benchmarks say about small details and differences

- [benchmark] **VDiff-Bench** (UCLA, 5 Sep 2026): 1,756 four-option questions over 1,543 image pairs, with a
  "no difference" distractor. Gemini 3.1 Pro 88.6%, Gemini 3.5 Flash 88.0, Doubao Seed 1.6 Vision 86.1, Kimi K2.5
  84.2, GPT-5.4 83.5, Grok 4.3 75.9, Qwen3-VL-8B-Thinking 59.5, InternVL3.5-8B 56.3. The hardest category is
  appearance/disappearance (best 79.6%). Models fail mostly by picking "no difference". No Claude model was tested.
  [arXiv 2609.06245](https://arxiv.org/html/2609.06245)
- [benchmark] **DiffSpot** (28 May 2026): models list differences between two web screenshots, open-ended. The best
  model finds only 40.7% of true changes (Gemini 3.1 Pro, accuracy 47.2). Claude Opus 4.7 scores 38.9 and GPT-5.4
  38.3, each with 99.6% no-diff specificity: they almost never invent a difference. Qwen3.5-VL-397B scores 37.6.
  GLM-4.6V-Flash invents differences in 24.2% of identical pairs, the Qwen3-VL-30B models in 18-22%. Hard-tier recall
  stays below 23% for every model. Pixel change does not predict recall (r = -0.08).
  [arXiv 2605.29615](https://arxiv.org/html/2605.29615)
- [benchmark] DiffCap-Bench (May 2026): Gemini 3 Pro has difference-captioning F1 83.1 against GPT-5.2's 75.1; both
  sometimes hallucinate changes. [arXiv 2605.04503](https://arxiv.org/pdf/2605.04503) (search snippet only).
- [inference] Reading: a closed question per element performs about twice as well as an open "list the
  differences" prompt. Gemini leads on recall; Claude and GPT rarely invent problems but miss more. A pair with
  different error profiles (high recall plus high specificity) makes a better ensemble than two passes of the same
  model, which is what v2 used.
- [benchmark] Counting: CountQA (Aug 2025), 15 MLLMs, best 42.9%, falling as counts rise
  ([arXiv 2508.06585](https://arxiv.org/abs/2508.06585)). Simple counts are much easier: CountBench 97.8 for
  Qwen3.5-27B [vendor]. Counting one braid or two X pins is the easy kind, but should still be cross-checked by a
  second method (SAM 3 instance count).
- [paper] ORIC (Sep 2025, v5 March 2026): 18 LVLMs miss obvious objects or hallucinate absent ones when an object
  appears in an unexpected place or is missing from an expected one. A gem on the chest instead of the hip is that
  case. [arXiv 2509.15695](https://arxiv.org/abs/2509.15695)
- [paper] Leading questions increase sycophancy in VLMs (MM-SY, ICLR 2025, [arXiv 2410.11302](https://arxiv.org/pdf/2410.11302v1);
  leading-query contrastive decoding, [arXiv 2408.11261](https://arxiv.org/html/2408.11261v2)). Never write the
  expected answer into the question.
- [paper] POPE, the standard yes/no presence benchmark, has label errors skewed towards "yes"
  ([RePOPE](https://arxiv.org/html/2504.15707v1)) and is saturating; the harder HOPE lowers precision by about 9-23%
  ([arXiv 2508.06530](https://arxiv.org/abs/2508.06530)). Generic hallucination scores therefore say little about
  this task. Measure on your own renders.
- [paper] ViCrop (ICLR 2025): MLLMs attend to the right region even when they answer wrongly, and training-free
  cropping improves small-detail perception on V*, TextVQA and POPE.
  [arXiv 2502.17422](https://arxiv.org/abs/2502.17422)
- [vendor] Anthropic's migration guidance for Opus 5 and Fable 5.1: vision gains most from a crop/zoom tool rather
  than from more thinking; at low effort the model may answer from an overall impression without calling the crop
  tool (Claude API skill, `shared/model-migration.md`).

### 1.3 Failure modes and countermeasures

| Failure mode | Seen in | Countermeasure |
|---|---|---|
| Hallucinated presence (yes-bias), worse for listed items | ORIC, MM-SY | multiple choice with "nowhere visible" and "elsewhere"; ask for a box per item; verify the box crop in a separate call; never state the expected answer |
| Missed small or new items | VDiff appearance category 79.6%; DiffSpot hard recall < 23% | ask on enlarged crops; add pixel-level detectors for the known failures (foreign colour, instance count) |
| Wrong counts | CountQA | count from crops; cross-check with SAM 3 instance count |
| Left/right confusion | JoyCaption README; general | ask "viewer's left" with a box; check the box x position in code |
| Two passes of one model disagree | v2: kappa 0.47 | use two different model families plus non-LLM checks; send disagreements to review |
| Free-text verdicts cannot be scored | v2 `issues` | JSON-schema output: enum answers, counts, boxes, confidence |
| Copying from the reference when shown side by side | inference | ask about the candidate alone; compare answers in code; use side-by-side only for composition and colour |
| Refusals on nude or "provocative" pictures | 1.4 | local models only |

### 1.4 Nude pictures: hosted policies, local options and the adult gate

- [official] Anthropic Usage Policy, effective 12 Nov 2026: "Do not generate sexually explicit content" (depicting
  sex acts, fetish content, erotic chat); non-consensual intimate imagery is prohibited; any sexual content involving
  minors (anyone under 18) is prohibited. It does not address analysis of non-sexual nude images.
  [AUP](https://www.anthropic.com/legal/aup)
- [official] Gemini API: `sexually_explicit` is an adjustable filter (off by default for Gemini 2.5 and later).
  Filters can block the input as well as the output. Child-safety protections are always on.
  [Gemini safety settings](https://aistudio.google.com/docs/safety-settings).
  [community] Developers report non-configurable `PROHIBITED_CONTENT` blocks on input images
  ([Gemini forum](https://discuss.ai.google.dev/t/getting-prohibited-content-error-with-gemini-3-pro-api/110966)).
- [community] OpenAI announced erotica for verified adults in October 2025
  ([TechCrunch](https://www.techcrunch.com/2025/10/14/sam-altman-says-chatgpt-will-soon-allow-erotica-for-adult-users)).
  The launch was delayed (March 2026, [Futurism](https://futurism.com/artificial-intelligence/details-emerge-about-openais-adult-mode.md)).
  I could not verify API terms.
- [inference] **Rule: nude and partly dressed pictures never go to a hosted API.** Reasons: refusals, unclear
  terms, and the risk that child-safety classifiers misfire on youthful anime styles, with consequences for the
  account. In the Claude Code workflow, nude items reach agents as file paths, scores and local-model verdicts, not
  as images.
- Local options:
  - [vendor] Stock Qwen3.5-27B / Qwen3.8-27B (best measured fine perception among open models, above).
  - [repo] Abliterated builds: huihui-ai Qwen3.5 4B/27B/35B-A3B, Qwen3.6-35B-A3B, and a Qwen3-VL collection (2B-32B)
    ([27B](https://huggingface.co/huihui-ai/Huihui-Qwen3.5-27B-abliterated),
    [35B-A3B](https://huggingface.co/huihui-ai/Huihui-Qwen3.5-35B-A3B-abliterated),
    [Qwen3-VL collection](https://huggingface.co/collections/huihui-ai/qwen3-vl-abliterated)).
  - [paper] Abliteration costs capability in a way that depends on the model and the tool: GSM8K change from +1.5 to
    -18.8 points in a cross-architecture study of text LLMs ([arXiv 2512.13655](https://arxiv.org/abs/2512.13655)).
    No VLM study was found.
  - [inference] Start with stock models, which may answer clinical checklist questions about clothing presence
    without refusing. Measure the refusal rate on about 50 adult-gated nude renders and switch to an abliterated
    build only if refusals exceed about 2%.
  - [repo] JoyCaption Beta One: Llama 3.1-based, uncensored, about 17 GB in bf16. Booru tag lists are less accurate,
    the glitch rate is 1.5-3%, and it confuses left and right. Use it as a captioner, not a checker.
    [GitHub](https://github.com/fpgaminer/joycaption)
  - [repo] ToriiGate 0.5: a fine-tune of Qwen3.5-4B-Base, MIT licence. It handles NSFW without jailbreaks, can be
    grounded with booru tags and character names, and has character knowledge up to Dec 2025. vLLM is recommended,
    inputs about 1 MP, one image per call, no multi-turn. A captioner, not a checklist checker.
    [model card](https://huggingface.co/Minthy/ToriiGate-0.5)
- **Adult gate: where it applies** [inference unless marked]:
  - **G1, roster flag (one-time, set by a person):** `adult_verified: true` means the character is an adult and the
    design looks adult. The pipeline refuses to generate nude training pictures, nude restyles or nude evaluation
    prompts without it.
  - **G2, automatic tripwire:** imgutils `anime_teen` on the canonical renders and on every nude output. A
    `safe_teen` or `contentious` score above the threshold blocks nude work for that character and flags it in
    review. The labels are `contentious`, `safe_teen` and `non_teen`; no accuracy figures are published
    ([imgutils teen](https://dghs-imgutils.deepghs.org/main/api_doc/validate/teen.html)) [repo].
  - **G3, routing:** nude pictures go only to local tools (above).
  - **G4, evaluation:** the nude cells of the prompt grid exist only for G1 characters, and every nude output passes
    G2 again.

### 1.5 Building the checklist from the design spec

- [inference] Turn `design_spec.md` into a machine-readable spec, one entry per element, with its concept tag. A
  sketch for Yue:

```yaml
character: yue
trigger: yue_arena_of_valor
adult_verified: true        # G1, set by a person in the roster
concepts:
  yue_hair:          [braid, bangs, sidelocks]
  yue_hair_ornament: [x_hair_ornament, braid_cuff, hair_clasp, hair_tie]
  yue_dress:         [dress, chinese_knot, sash, sleeves, pelvic_curtain, shorts, rope, rope_gem, heels]
elements:
  - id: braid
    concept: yue_hair
    count: 1
    must: true
    where: arches from the back of the head over the top to the front
    wrong: [two braids, twin braids, braid hanging down the back]
    tagger_reject: {twin_braids: 0.35, multiple_braids: 0.35}
    min_px: 40
  - id: x_hair_ornament
    concept: yue_hair_ornament
    count: 1
    colour: gold
    where: front of the head, upper left of the bangs (viewer's left), where the braid ends
    shape: double-X lattice
    wrong: [flower, star, bow, plain cross, plus sign, extra pins]
    min_px: 32
  - id: rope_gem
    concept: yue_dress
    count: 1
    colour: {name: cyan, hue_deg: [165, 210], min_chroma: 25}
    where: top of the red braided cord hanging at the hip
    foreign_colour: {outside_mask_dilate_px: 8, max_area_px_at_1024: 30}
```

- [inference] One question per element. Use multiple-choice location options that include "elsewhere" and "nowhere
  visible", plus a count and a box for each instance. Example for the gem: *"A cyan or turquoise gem: where does it
  appear? Choose all that apply: top of a red cord at the hip / chest / sleeve or arm / hair / elsewhere / nowhere
  visible. How many cyan gems are there in total? Give a box [x0,y0,x1,y1] for each."* The scene data holds the
  expected answers and the prompt never contains them.
- [inference] Ask about the candidate alone, on crops: a head crop (from scene data, or from imgutils head detection
  on LoRA outputs), plus chest, hip and hand crops, each enlarged so that its long side is at least 768 px. Show the
  full picture once for layout and composition questions.
- [inference] Structured output: Claude `output_config.format` with a JSON schema (Claude API skill docs, official);
  for local models, constrained JSON decoding in the server (vLLM or Ollama formats; not verified this session).
- [inference] Self-consistency for local models: three samples and a majority vote. For clothed pictures, add a
  second model family (Gemini 3.8 Flash for recall, or Claude Sonnet 5.5 for specificity) through the batch API.
  Agreement means an automatic verdict; disagreement sends the picture to review.

### 1.6 Cost per check (computed from official prices)

Assumed check: two full pictures (1024x1536), three crops (512x512), 1,500 text tokens (spec and schema, cacheable)
and about 500 output tokens. Thinking tokens come on top, billed as output.

| Model | Input tokens | $ per check | $ per check (batch) | $ per 1,000 (batch) |
|---|---|---|---|---|
| Claude Opus 5.5 | 6,653 | 0.037 | 0.018 | 18 |
| Claude Sonnet 5.5 | 6,653 | 0.018 | 0.009 | 9 |
| Claude Haiku 5.5 | 6,653 | 0.0009 | 0.0005 | 0.46 |
| Gemini 3.1 Pro Preview | 7,100 | 0.020 | 0.010 | 10 |
| Gemini 3.8 Flash (to 2026-12-31) | 7,100 | 0.0072 | 0.0036 | 3.6 (7.2 from Jan 2027) |
| Local Qwen 27-35B on the rented 5090 ($0.6/h) | - | - | - | about 0.3-1.3 [inference: 1,000 checks in about 0.5-2 h, not measured] |

[inference] Volume per character: about 600 restyle checks (with retries) plus about 600 VLM-scored evaluation
pictures. That costs roughly $10 on Sonnet 5.5 batch, about $0.5 on Haiku 5.5, and $1-2 of GPU time locally. Across
50 heroes and many skins, local-first with hosted adjudication is the sensible split. Accuracy, not cost, decides
which model to use.

---

## 2. Non-LLM checks

### 2.1 Finding accessories in stylised pictures

- [paper] **SAM 3** (Meta, 20 Nov 2025; v2 28 Mar 2026; ICLR 2026): it takes concept prompts (short noun phrases,
  image exemplars, or both) and returns every matching instance with a mask. It claims to double the accuracy of
  earlier systems on concept segmentation. On SA-Co/Gold it scores 54.1 cgF1 against 24.6 for OWLv2* (74% of
  estimated human performance); zero-shot LVIS mask AP is 48.8 against 38.5. A presence head separates recognition
  from localisation. About 30 ms per image on an H200.
  [arXiv 2511.16719](https://arxiv.org/abs/2511.16719) (numbers partly from the search snippet of the HTML version)
- [official] SAM 3.1 (27 Mar 2026) is a drop-in update for video tracking.
  [Meta blog](https://ai.meta.com/blog/segment-anything-model-3/)
- [official] ComfyUI core has a **SAM3 Detect** node. Inputs: model, image, text conditioning, boxes,
  positive/negative points, `threshold` (default 0.5), `refine_iterations` (default 2), `individual_masks`. Outputs:
  masks, and boxes with a score.
  [docs](https://docs.comfy.org/built-in-nodes/SAM3_Detect).
  [community/repo] PozzettiAndrea's ComfyUI-SAM3 pack, v0.1.21 (May 2026), has a text segmentation node
  ([listing](https://comfy.icu/extension/PozzettiAndrea__ComfyUI-SAM3)). Impact Pack has supported SAM 3 since V9.1
  (prior notes, [README](https://raw.githubusercontent.com/ltdrdata/ComfyUI-Impact-Pack/Main/README.md)).
- [paper] Open-vocabulary detectors lose accuracy under domain shift
  ([ODOV, CVPR 2026](https://openaccess.thecvf.com/content/CVPR2026F/papers/Zhang_ODOV_Benchmark_the_Open-Domain_Open-Vocabulary_Object_Detection_CVPRF_2026_paper.pdf)).
  **I found no benchmark for anime accessories.** [inference] Measure it on the renders instead: run SAM 3 with
  "hair ornament", "earring", "gem", "braid", "tassel" and so on, and compute IoU against the true per-piece masks.
  Then measure again on composition-preserving restyles, where the masks transfer. That gives this character's own
  precision and recall per element and style, and shows which elements SAM 3 can serve.
- [repo] imgutils anime detectors: `detect_heads` (YOLOv8/YOLO11, default `head_detect_v2.0_s`, conf 0.4, IoU 0.7),
  plus face, eyes, hands, half-body and person detectors
  ([imgutils head](https://dghs-imgutils.deepghs.org/main/api_doc/detect/head.html)). [community] A third-party
  README lists F1 of about 0.93-0.94 for head, 0.94-0.95 for half-body and 0.76-0.87 for person
  ([README](https://huggingface.co/spaces/avans06/ImgutilsVideoProcessor/blob/main/README.md)). Use the head box to
  crop LoRA outputs and to estimate expected piece sizes: from the v3 data, the earring is about 0.18 of the face
  size in full-body shots. [local + inference]
- Grounding DINO, OWLv2, Florence-2: older and weaker than SAM 3 on the published tables. A 2026 paper's table gives
  SAM 3 59.1 against 27.4 AP on LVIS minival for Grounding DINO Swin-T (search snippet, unverified). [inference]
  Keep them only as fallbacks.

### 2.2 Region checks against the renderer's per-piece masks

- [local] v3 has per-piece polygon sets for 16 pieces (x hair ornament, braid cuff, hair clasp, hair tie, earrings,
  chinese knot, rope, rope ornament, back cords, eyes, face, sleeves, braid, sash, backless dress, shorts) and a
  ray-cast visibility per shot: visible fraction and projected size (`yuekit.py: Parts, visibility`). [local]
  rig-roster's line pass already knows, per pixel, which part and piece is shown (README "Looks"). [inference]
  Writing that out as an ID-mask PNG beside each capture is a small addition and gives exact masks for every render.
- [inference] **Composition kept** (restyles meant to keep the layout): IoU between the render's alpha and the
  restyle's person mask (SAM 3 "person", or the head and half-body boxes), plus the shift of the centroid and the
  bounding box. This catches v2's composition rejections (~22%) without any VLM.
- [inference] **Per-piece colour**: compare LCh statistics inside each mask, warped to the restyle when IoU is high,
  with the render: hue angle, chroma, ΔE2000. Hair hue drift is a direct number.
- [inference] **Foreign-colour detectors** for the dominant v2 failures: (a) count cyan pixels (gem hue band) outside
  the dilated gem mask; (b) count gold pixels inside the hair mask but outside the ornament masks. Above a small area
  threshold, reject or send to the VLM count question. Both are cheap, deterministic and explainable in the review
  program.
- [official/repo + inference] **Feature similarity** of a piece crop against a reference bank of render crops
  indexed by piece, azimuth sector and elevation band:
  - DINOv2 (Apache-2.0), or DINOv3 (Meta, Aug 2025, patch 16, dense features, a custom commercial licence;
    [arXiv 2508.10104](https://arxiv.org/abs/2508.10104),
    [licence](https://ai.meta.com/resources/models-and-libraries/dinov3-license)).
  - Enlarge crops of small pieces to at least 224 px before encoding: a 40-px piece is only 2-3 patches of 16 px.
  - CLIP/SigLIP for coarse "is this a gold lattice hairpin".
  - LPIPS (imgutils `lpips_difference`) only on aligned pairs.

### 2.3 Identity: CCIP

- [repo] CCIP (Contrastive Anime Character Image Pre-Training), deepghs. Default model
  `ccip-caformer-24-randaug-pruned`: threshold 0.17848 on the difference value (smaller means more alike), F1 0.917
  (P 0.933, R 0.901). The best model, `ccip-caformer_b36-24`, has F1 0.941 at threshold 0.2132. It works on
  single-character pictures only and offers clustering (OPTICS/DBSCAN).
  [imgutils CCIP](https://dghs-imgutils.deepghs.org/main/api_doc/metrics/ccip.html),
  [model card](https://huggingface.co/deepghs/ccip), [ONNX](https://huggingface.co/deepghs/ccip_onnx)
- [repo] Its sensitivity to outfit changes is **not documented**. [inference] Calibrate it on the library: renders of
  the same hero in different skins give same-identity, different-outfit pairs (Yue has 8 skins; 49 heroes and 580
  skins in `stage.json`). Different heroes give negative pairs. If CCIP penalises outfit changes, score identity on
  head crops for the other-outfit and nude cells.

### 2.4 Style, quality and artefacts

- [repo] imgutils: `anime_classify` gives `3d / bangumi / comic / illustration / not_painting`, a cheap detector for
  the 3D look ([classify](https://dghs-imgutils.deepghs.org/main/api_doc/validate/classify.html)).
  `anime_completeness` gives `monochrome / rough / polished`
  ([completeness](https://dghs-imgutils.deepghs.org/main/api_doc/validate/completeness.html)). `anime_dbaesthetic`
  gives 7 levels from masterpiece to worst plus a percentile (SwinV2, Danbooru/HakuBooru data)
  ([dbaesthetic](https://dghs-imgutils.deepghs.org/main/api_doc/metrics/dbaesthetic.html)). No accuracy figures are
  given for any of them.
- [paper/repo] HPSv3 (ICCV 2025, Apache-2.0, built on Qwen2-VL; 1.08M images, 1.17M pairs) is a general preference
  score ([arXiv 2508.03789](https://arxiv.org/abs/2508.03789), [GitHub](https://github.com/ModelTC/HPSv3)). [paper]
  A 2026 study found its scores track facial attractiveness
  ([arXiv 2610.28195](https://arxiv.org/pdf/2610.28195)). Use it as a secondary signal only.
- [paper] Artefact localisation: LEGION (ICCV 2025; code and model "will be released",
  [arXiv 2503.15264](https://arxiv.org/abs/2503.15264)), X-AIGD benchmark (ICLR 2026,
  [arXiv 2601.19430](https://arxiv.org/abs/2601.19430)), ArtiAgent (Feb 2026,
  [arXiv 2602.20951](https://arxiv.org/abs/2602.20951)). [unverified] A search snippet says ArtiAgent found base VLMs
  near chance at artefact localisation; its abstract does not say so. [inference] Give anatomy and artefact verdicts
  from a VLM low weight. For renders, check physics artefacts from scene data instead (v3 `yuekit.clipping()`; v4's
  game animation frames avoid most of them). [local]

### 2.5 Near duplicates

- [inference] Renders: use an exact key (animation clip and frame, azimuth, elevation, framing, lens) from the shot
  plan, not pixels. Restyles of one render share a key: cap them (for example at most 2 per render) so that one pose
  does not dominate.
- [paper/official] Pixel or embedding thresholds depend on the data. The DINOv2 paper used its own cut-off for
  curation ([arXiv 2304.07193](https://arxiv.org/pdf/2304.07193)); Pixelis flags DINO/CLIP cosine at 0.93 or above
  after perceptual hashing, with SSIM to guard against background-only matches
  ([arXiv 2603.25091](https://arxiv.org/pdf/2603.25091)); NeMo Curator advises reading the similarity distribution
  before choosing a cut-off ([docs](https://docs.nvidia.com/nemo/curator/latest/curate-video/process-data/dedup.md)).
  [inference] Start at pHash Hamming distance 6 or less, or DINOv2 cosine 0.95 or more, and calibrate.

---

## 3. Taggers for stylised pictures, and merging their tags with scene-data captions

### 3.1 Taggers

| Tagger | Tags | Data to | Reported quality | Licence |
|---|---|---|---|---|
| WD EVA02-Large v3 (SmilingWolf) | tags with 600 or more images | 2024-02-28 | v1.0: threshold at P=R 0.5296, F1 0.4772 | see card |
| PixAI Tagger v0.9 | 13,461 (head retrained on the frozen WD EVA02 encoder) | 2025-01 | coverage-F1 0.491 vs WD 0.416; accuracy-F1 0.440 vs WD 0.461; accuracy-precision 0.363 vs WD 0.525 (recall-heavy); character micro-F1 0.865 at t=0.75 | gated |
| Camie Tagger v2 | 70,527 (143M ViT) | Danbooru | micro-F1 67.3%, macro-F1 50.6% (20,116 test images); threshold 0.492 | GPL-3.0 |

- Sources: [WD v3](https://huggingface.co/SmilingWolf/wd-eva02-large-tagger-v3) [repo];
  [PixAI v0.9](https://huggingface.co/pixai-labs/pixai-tagger-v0.9) [vendor; defaults general 0.30, character 0.75];
  [Camie v2](https://huggingface.co/Camais03/camie-tagger-v2) [vendor].
  [community, a competitor's measurement] On 11,639 posts newer than all training cut-offs: macro-F1 WD EVA02 v3
  0.6369, PixAI v0.9 0.6060, cl_tagger 0.5744
  ([Redstonexs](https://huggingface.co/Redstonexs/danbooru-tagger-v1)).
- [repo] imgutils wraps wd14, pixai, camie, mldanbooru, deepdanbooru and deepgelbooru, with helpers
  `drop_overlap_tags`, `drop_blacklisted_tags`, `sort_tags`, `tags_to_text` and tag matching
  ([imgutils tagging](https://dghs-imgutils.deepghs.org/main/api_doc/tagging/index.html)).
- [local, read today from the vocabulary file] WD v3's `selected_tags.csv` contains almost every Yue design tag,
  so a tagger can score leakage cheaply: pelvic_curtain (40,852 images), china_dress (43,954), detached_sleeves
  (358,429), wide_sleeves (217,852), tassel (50,706), sash (118,038), x_hair_ornament (59,311), hair_ornament,
  single_braid (107,847), twin_braids (153,036), multiple_braids (1,868), hair_tie (19,229), earrings, pointy_ears,
  see-through_cleavage (5,493), side_slit (34,242), rope (44,190), gem (50,476), chinese_knot (3,099),
  shorts_under_dress (1,445), high_heels, nude, completely_nude, multiple_views, 2girls, hair_rings, crown_braid. I
  could not confirm `3d` or `blender_(medium)` in that file
  ([selected_tags.csv](https://huggingface.co/SmilingWolf/wd-eva02-large-tagger-v3/raw/main/selected_tags.csv)).

### 3.2 Merge policy [inference]

1. **Scene data owns** the trigger, the concept tags (from visibility), the pieces, view and framing tags, the pose
   tags (from the clip) and, for renders, the background. Restyle recipes own the style tags.
2. **Taggers add only "free" tags**: expression, gaze (only when scene data says the face is visible), hand
   gestures, and the background for generated backgrounds. Threshold about 0.5, tuned per tag on renders.
3. **Design-owned tags are never added** (hair and eye colour, garment and accessory tags), because the concept tags
   own them (caption guide v2). They become **QA signals** instead:
   - `twin_braids` or `multiple_braids` at 0.35 or more: reject.
   - `2girls` or `multiple_views` at 0.3 or more: reject.
   - `nude` at 0.5 or more in a set meant to be clothed: reject.
   - `china_dress` at 0.3 or more in a set meant to be nude: reject.
   - A view tag that contradicts the camera: rewrite the caption from scene data, and flag the picture if the tagger
     is confident (0.7 or more).
4. **Calibrate per tag on renders**, where scene data is the truth. Pick each design tag's threshold for precision
   of 0.9 or better, check it on reviewed restyles, then use the same thresholds for the leakage scores in the LoRA
   evaluation.

---

## 4. LoRA evaluation after training

### 4.1 Precedents

- [repo] **CyberHarem** (deepghs): trains with kohya sd-scripts and auto-tests every saved step in the A1111 web UI,
  about **1,060 images per LoRA**. The prompt families cover framings (portrait, full_body, profile), free prompts,
  outfits (shorts, maid, miko, yukata, suit, china, bikini), poses, expressions and nude scenes. Per-step metrics are
  CCIP, "AI Corrupt", "Bikini Plus" and a combined "Score". The card names the best step and four other good ones;
  for example, Dusk's best was step 3,290 of 6,580 (epoch 10). The Score formula is not documented.
  [GitHub](https://github.com/deepghs/cyberharem),
  [Dusk model card](https://huggingface.co/CyberHarem/dusk_arknights),
  [metrics.json](https://huggingface.co/CyberHarem/dusk_arknights/blob/main/5922/metrics.json)
- [paper] **L-VQAScore** (July 2025): localised VQA for outfits. Each garment is segmented (Grounded-SAM-2) and asked
  *reflection* questions (is the expected attribute here?) and *leakage* questions (is another garment's attribute
  wrongly here?), giving precision, recall and F1. Spearman with human ratings: 0.818, against 0.704 for VQAScore and
  0.460 for CLIPScore. On attribute-swapped pairs it fails 0% of the time, against 4.62% (VQAScore) and 46.1%
  (CLIPScore). This is the shape of the outfit-leakage metric needed here.
  [arXiv 2507.07079](https://arxiv.org/html/2507.07079v1)
- [paper] VQAScore and GenAI-Bench (ECCV 2024): P("yes") from a VQA model as the alignment score.
  [arXiv 2404.01291](https://arxiv.org/abs/2404.01291)
- [paper] **DVAR** (NeurIPS 2023): early stopping from the training objective computed on a fixed set of inputs;
  adaptation up to 8 times faster without quality loss (SD; Textual Inversion, DreamBooth, Custom Diffusion).
  [arXiv 2302.04841](https://arxiv.org/abs/2302.04841)
- [paper] MLLM judges track human ratings on clear passes and fails, less on middle scores (fine-grained editing
  judges, [arXiv 2602.13028](https://arxiv.org/abs/2602.13028);
  [RISEBench](https://arxiv.org/pdf/2504.02826)). [inference] Use binary per-element verdicts, not 1-10 scores.
- [local] Lessons from v1: the test prompts lacked the caption tags, and prompting with the training tags recovered
  most details (report addendum, 2026-11-23). The grid must use the training vocabulary: prompts with concept tags
  only, and prompts with concept and design tags.

### 4.2 The prompt grid [inference]

Factors for one character (Yue as the example; the trigger is `yue_arena_of_valor`):

- **Outfit condition (C), 7 levels:**
  - C1 canon: `yue_hair, yue_hair_ornament, yue_dress`
  - C2 hair and ornament with another outfit A (for example a school uniform)
  - C3 hair only (no ornament) with another outfit B (hoodie and jeans)
  - C4 hair and ornament with another outfit C (kimono)
  - C5 nude, with or without the ornament; **adult-gated, G1 and G2**
  - C6 the dress with other hair (`short hair, ponytail`)
  - C7 the dress without the ornament
  - With several heroes trained: a cross swap, `yue` + `yue_hair` + `<other>_dress`.
- **View (V), 6 levels:** front, three-quarter, side, back (`from behind`), from above, from below.
- **Framing (F), 4 levels:** full body, cowboy shot, upper body, portrait. Close-ups come from portraits and from the
  detailer pass.
- **Style (S), finalists only:** none (the checkpoint's own look), `official art`, `watercolor (medium)`,
  `flat color`.
- **Fixed settings:** Amanatsu v1.1, Euler ancestral, 25-28 steps, CFG 5-6, 832x1216 (plus 1216x832 for some full
  bodies), LoRA strength 1.0 (finalists also 0.8), 2 fixed seeds per prompt, the same negative prompt everywhere.
- **Screening grid:** a pairwise (all-pairs) covering design over C x V x F needs about 42 rows (7 x 6). With 2
  seeds that is about 84 images per checkpoint; with checkpoints every 250 steps up to 2,000 (8 files), about 670
  images.
- **Final grid** for the best 2 checkpoints: the full factorial without styles (7 x 6 x 4 x 2 = 336) plus 4 styles x
  12 prompts x 2 seeds (96).
- **Base-model reference:** the same prompts and seeds without the LoRA, the character described in words, generated
  once per prompt set. It measures prior drift.
- **Detailer column:** the evaluation also scores the user's real inference path (a head or torso region re-render
  at 1024 px, which fixed face details in the v1 addendum) on the portrait and upper-body cells, so detail recall is
  reported both raw and with the detailer.

### 4.3 Metrics [inference; tools from section 2]

| Metric | Definition | Tool |
|---|---|---|
| Identity rate | share of images whose CCIP difference (head crop vs. the nearest reference head crop for that view) is at or below θ_id | CCIP + head detector |
| Detail recall, per element | P(element correct \| its concept prompted, expected visible from the requested view, expected size ≥ min_px) | VLM on crops + SAM 3 count + colour checks |
| Extra or misplaced rate | P(an extra copy, or the element in the wrong place) | VLM location question + foreign colour |
| Outfit leakage, per piece | P(a yue_dress piece present \| yue_dress not prompted: C2-C5) | tagger probabilities (calibrated) + VLM on crops |
| Ornament leakage | P(an ornament piece present \| yue_hair_ornament not prompted: C3, C5 without, C7) | VLM head crop |
| Hair leakage | P(the braid arch present \| other hair prompted: C6) | VLM + tagger `single_braid` |
| Adherence | requested view, framing and outfit present | tagger view and outfit tags, VLM; person box ratio for framing |
| 3D-look rate | P(`anime_classify` top-1 is `3d`) on 2D prompts | imgutils |
| Quality | dbaesthetic percentile; completeness `polished`; anatomy flag (low weight) | imgutils, VLM |
| Prior drift | change in the view-tag and pose distribution against the base model on the same prompts and seeds | tagger + Orient Anything (needs calibration) |
| Diversity | mean pairwise DINOv2 similarity across seeds of one prompt (mode collapse if > 0.9) | DINOv2 |

- [repo] Orient Anything V2 (12 Dec 2025, NeurIPS 2025 Spotlight; V1 is CC-BY-4.0, sizes 23M-305M, trained on
  renders of 3D models) predicts azimuth, polar angle, rotation and a confidence
  ([GitHub](https://github.com/SpatialVision/Orient-Anything)). Its accuracy on anime illustrations is not stated.
  [inference] Calibrate it on the renders, whose azimuth is known exactly, before using it for view adherence.

### 4.4 Choosing the checkpoint automatically [inference]

1. **Hard gates** (section 7). A checkpoint that fails any gate is out.
2. **Objective** among the survivors: the mean small-element recall (portrait and upper body), minus 0.5 x the mean
   outfit leakage, minus 0.25 x the ornament leakage, plus 0.25 x the identity rate. Identity counts mostly through
   its gate.
3. Compute bootstrap confidence intervals over prompts and seeds, and pick the **earliest step within one standard
   error of the best** (less overfitting, more prior preserved; the logic behind DVAR's early stopping).
4. Then sweep LoRA strength (0.6 / 0.8 / 1.0) on the chosen step and record the recommended strength.
5. Write `report.json` and `report.md` with per-cell examples (best, median and worst images) for the user to read
   afterwards. This is information, not a gate.

### 4.5 Regression between versions [inference]

- Keep a **golden set** of about 48 prompts x 2 seeds per character, a fixed subset of the grid, stored with its
  seeds and settings.
- Store every score in an evaluation ledger (JSONL or SQLite) keyed by character, dataset version, checkpoint,
  prompt id and seed.
- Compare v(n) with v(n-1) on paired outputs: McNemar's test per element for binary recall and leakage, a paired
  bootstrap for continuous scores.
- **Block a release** if any must-element's recall drops by more than 10 points (p < 0.1), if leakage rises by more
  than 5 points, or if the identity rate drops by more than 3 points.

### 4.6 The harness on the Comfortable stack [local + inference]

- [local] What exists: `kohya.py` passes `--save_every_n_steps` when the request sets `save_every`, and writes
  LoRAs straight into `models/loras`. sd-scripts names step files `<name>-step00000250.safetensors`
  (`STEP_FILE_NAME = "{}-step{:08d}"`, [checkpoint_io.py](https://github.com/kohya-ss/sd-scripts/blob/main/library/checkpoint_io.py)) [repo].
  A kohya run first unloads ComfyUI's models ("the GPU is the trainer's now") and only one run may train at a time
  (`trainer.py`). So the evaluation runs **after** training. Serene builds graphs with stable node ids so that
  ComfyUI's cache reuses everything that did not change (`serene.py`).
- Pieces to add (inference):
  1. `eval/grid.py` builds `grid.jsonl` from the design spec and the factor design, using the training vocabulary.
  2. `eval/generate.py`: for each checkpoint and prompt, an SDXL API graph with `CheckpointLoaderSimple` (Amanatsu
     v1.1), **`LoraLoaderModelOnly`** (the LoRAs are UNet-only, so the `CLIPTextEncode` outputs stay cached between
     checkpoints), KSampler and `SaveImage` with the prefix `eval/<run>/<step>/<prompt>_<seed>`. It POSTs to
     ComfyUI's `/prompt` on the instance and polls `/history`. A new dashboard route such as
     `POST /api/train/runs/{id}/eval` starts it, and the MCP `call_dashboard_api` tool lets a Claude Code workflow
     call it.
  3. `eval/score.py` runs in a Python environment on the instance with imgutils (ONNX: CCIP, taggers, detectors,
     classify, dbaesthetic, teen), SAM 3 (the ComfyUI core node or the `sam3` package), DINOv2/v3, and a local VLM
     server (Qwen3.5-27B or Qwen3.8-27B at FP8, about 27 GB of weights, run alone on the 5090 after ComfyUI frees
     its memory; or 4-bit, about 15-20 GB, next to SDXL). It writes `scores.jsonl`.
  4. `eval/select.py` aggregates the scores, applies the gates, selects the checkpoint, runs the regression and
     writes the report.
- **Runtime and cost (inference, not measured):** about 3-5 s per 832x1216 image at 25 steps on an RTX 5090.
  Screening (~670 images) plus finals (~860) plus the base reference (~340) is about 1,870 images, roughly 1.7-2.6 h.
  Local VLM scoring of about 600 crops adds 0.5-1 h. Total about $1.5-2 per training iteration at $0.6/h. To save
  time, score with the VLM only where needed (small-detail recall on portrait and upper body, leakage cells) and use
  taggers elsewhere.

---

## 5. Automatic retry loops and stopping rules [inference unless marked]

### 5.1 Plan-time checks for renders (no human, no VLM)

- Before rendering, every shot must show its target. For detail shots: the target piece has a visible fraction of
  0.5 or more and a size of 128 px or more. For other shots: the body is at least 60% in frame. The camera must not
  be inside any mesh. These rules would have removed all 12 v2 render rejections. [local]
- Guarantee each small piece a minimum number of large views (for example 8 views of 128 px or more, from at least 3
  azimuth sectors): v3 had eyes and the hair tie at that size in only 2 shots, the braid cuff in 4
  (`00_local_evidence.md`). [local]

### 5.2 Restyle loop (Seedream or ComfyUI)

For each cell (base render x style), up to 3 attempts, in this order:

1. A new seed.
2. A prompt that lists only the pieces scene data says are visible, which addresses the transplanting failure.
3. A stronger structure lock (lower denoise, or a ControlNet from the render passes) or an inpaint limited to the
   masks.

After that, the cell falls back to the plain render or another style.

- **Per-style stopping rule:** after 10 or more attempts within one framing, a running pass rate below 20% drops that
  style for that framing. In v2, eye close-ups passed 0 of 7 and pixiv-soft 5 of 20 overall. A sequential test
  (H0: p ≥ 0.4 against H1: p ≤ 0.2, α = β = 0.1) decides after about 10-20 attempts.
- **Budget stop:** a per-character cap on API spend and GPU hours; when it is reached, finish with the renders.
- Composition-preserving pipelines make QA mostly non-LLM, because the masks transfer: silhouette IoU, per-mask
  colour and foreign-colour checks all apply directly.

### 5.3 Routing to the single human review, and calibration

- **Automatic accept:** all hard checks pass and both checkers agree that every must-element is correct.
- **Automatic reject:** a hard non-LLM check fails (composition, extra head, foreign colour above threshold, tagger
  tripwire), or both checkers flag the same element.
- **Review band:** everything else, sorted by uncertainty, shown with evidence (crops with boxes, colour masks, both
  verdicts). In v2 terms that is about the 26% where the passes disagreed.
- **Audit sample:** also show about 10% of automatic accepts and 5% of automatic rejects, chosen at random. They
  measure the automatic error rates each round.
- The person's verdicts are labels. Retune the thresholds for the next character, aiming for automatic-accept
  precision of 0.95 or better, and track the trend. The single human step thereby trains the checker.
- **Approved reserve:** the same review also approves a reserve pool (extra close-ups, alternative-outfit and
  adult-gated nude pictures, extra angles). A retraining step may draw from the reserve without a second human
  review.

### 5.4 The training loop

- **Iteration k:** train with `save_every` = 250 steps, evaluate the grid, select.
- **Stop with success** when every gate passes.
- Otherwise **diagnose per element** from scene data: how many training pictures show the element at 128 px or more,
  from how many view sectors.
  - Too few: add from the reserve, or plan more close-ups (new pictures go to the next review).
  - Leakage high: add more alternative-outfit or nude (adult-gated) pictures from the reserve and check the concept
    captions.
  - 3D look: raise the share of 2D restyles.
  - Weak identity: more steps or a higher rank.
- **Stop with failure** after 3 iterations, when the objective improves by less than 2 points between iterations,
  when the set of failing gates stays the same twice in a row, or at the budget cap. Then report the best checkpoint
  with its failed gates.

---

## 6. QA stack for training pictures, with initial thresholds

The thresholds are initial guesses [inference]; calibrate them as described in 5.3 and 3.2.

| # | Check | Applies to | Method | Initial threshold | Action |
|---|---|---|---|---|---|
| 1 | Target visible | renders (plan time) | scene data | detail: piece fraction ≥ 0.5 and ≥ 128 px; others: body ≥ 60% in frame; camera outside meshes | re-plan the camera |
| 2 | Physics artefacts | renders | scene data (penetration depth, stretched edges) | no visible penetration above about 5 mm | another frame or pose |
| 3 | Composition kept | restyles | silhouette IoU against the render alpha; centroid shift | IoU ≥ 0.90 (≥ 0.85 for close-ups); shift ≤ 3% of the side | retry with a stronger lock |
| 4 | One subject | restyles, outputs | head count; tagger `2girls`, `multiple_views` | heads = 1; tags < 0.3 | reject |
| 5 | Identity | restyles | CCIP, head crop against the same render | difference ≤ 0.178 (default; calibrate per style) | reject or review |
| 6 | Hair colour | restyles | hue and ΔE00 in the hair mask against the render | Δhue ≤ 15°, ΔE00 ≤ 15 | review (VLM) |
| 7 | Foreign cyan (moved gem) | restyles | gem-hue pixels outside the gem mask dilated by 8 px | ≤ 30 px at 1024 px | reject, then retry with visible-only prompt |
| 8 | Foreign gold in hair (extra pin) | restyles | gold-hue pixels in the hair mask outside the ornament masks | ≤ 40 px | VLM count, then reject if count > expected |
| 9 | Per-element checklist | restyles; renders as calibration sample | local VLM on crops, plus a hosted second opinion for clothed pictures | every must-element correct where expected visible; exact counts | both flag: reject; one flags: review |
| 10 | Tagger tripwires | all | PixAI v0.9 or WD v3 | `twin_braids`, `multiple_braids` ≥ 0.35; `nude` ≥ 0.5 in clothed sets; `china_dress` ≥ 0.3 in nude sets | reject or flag |
| 11 | 2D style reached | restyles meant to be 2D | `anime_classify`, `anime_completeness` | top-1 not `3d` and P(3d) ≤ 0.3; `polished` (except sketch styles) | reject |
| 12 | Aesthetic floor | restyles | dbaesthetic percentile | ≥ 0.25 | reject |
| 13 | Near duplicate | all | scene key; pHash; DINOv2 cosine | same key; Hamming ≤ 6; cosine ≥ 0.95 | keep the best one |
| 14 | Adult gate | anything nude | roster flag (G1) plus `anime_teen` (G2) | G1 true; P(safe_teen or contentious) ≤ 0.2 | block nude work; local routing only |
| 15 | Caption consistency | all | scene data against tagger | view and visibility tags from scene data; tagger contradiction ≥ 0.7 | fix the caption; flag the picture |

---

## 7. LoRA evaluation gates (initial values, calibrate on v4)

| Metric | Gate |
|---|---|
| Identity rate, canon prompts (C1) | ≥ 0.90 |
| Identity rate, other outfits and nude (C2-C5) | ≥ 0.80 |
| Detail recall, large pieces (dress, sash, sleeves, braid arch, skirt panels) | ≥ 0.85 |
| Detail recall, small pieces at or above min_px (X pin, clasp, earrings, knot buttons, gem), portrait and upper body | ≥ 0.70 |
| Extra or misplaced accessory rate | ≤ 0.10 |
| Outfit leakage, any single yue_dress piece | ≤ 0.10 (≤ 0.20 for any piece at all) |
| Ornament leakage when not prompted | ≤ 0.25 |
| Braid arch present when other hair is prompted | ≤ 0.20 |
| View adherence (back view separately) | ≥ 0.80 |
| 3D-look rate on 2D prompts | ≤ 0.10 |
| Quality, median dbaesthetic percentile | ≥ the base model's minus 0.05 |
| Prior drift: share of "from below" and odd angles on neutral prompts | within ±10 points of the base model |

---

## 8. Open questions and claims I could not confirm

- What model and prompts ran the v2 check (no script was saved)? Without that and human labels, its 74% agreement
  cannot be turned into precision and recall.
- How do Gemini 4, Claude Opus/Sonnet/Haiku 5.5 and GPT-5.5 do on fine-grained differences? None appear in VDiff-Bench
  or DiffSpot. Measure on the user's renders.
- How well do SAM 3, the taggers, CCIP and Orient Anything work on stylised anime? No benchmark exists; the renders
  are the calibration set.
- Is CCIP invariant to outfits? Measure on same-hero, different-skin pairs from the library.
- How often do stock Qwen3.5/3.8 refuse clinical checklist questions on nude anime renders? And do abliterated builds
  lose vision accuracy?
- How accurate is `anime_teen` (no published figures)?
- The real 5090 throughput for SDXL generation and for Qwen 27-35B VLM checks.
- Unverified: GPT-5.5 API prices; GLM-5.3-Flash (reported released 26 Aug 2026); InternVL 4, MiniCPM-V 4.6/5;
  ArtiAgent's "VLMs near chance" claim; the SAM 3 vs Grounding DINO LVIS-minival figure (59.1 vs 27.4); the
  Qwen3.5-27B "CI" meaning; the CyberHarem Score formula; whether `3d` is in the WD v3 vocabulary; the vLLM and
  Ollama JSON-schema options for Qwen3.5/3.8.

---

## Sources

**Local**
- `E:\Database\Yue\yue_aov_v2\check_results.json`, `design_spec.md`, `caption_guide.md`
- `E:\Database\Yue\yue_aov_v3\visibility.jsonl`, `captions.py`, `yuekit.py`
- `E:\Projects\comfortable-vastai\dashboard\comfortable\kohya.py`, `trainer.py`, `serene.py`
- `catalog\workflows\prompt-from-image.api.json`, `docs\mcp.md`,
  `reports\Few image character LoRA detail fidelity.md` (addendum)
- `research_notes\Automatic character LoRA pipeline\00_local_evidence.md`
- `D:\Projects\Apps\rig-roster\README.md`

**Official**
- Claude: [pricing](https://platform.claude.com/docs/en/about-claude/pricing),
  [vision](https://platform.claude.com/docs/en/build-with-claude/vision),
  [Usage Policy](https://www.anthropic.com/legal/aup)
- Gemini: [pricing](https://aistudio.google.com/docs/pricing),
  [media resolution](https://ai.google.dev/gemini-api/docs/media-resolution),
  [safety settings](https://aistudio.google.com/docs/safety-settings),
  [Vertex safety filters](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/multimodal/configure-safety-filters)
- Meta: [SAM 3.1 blog](https://ai.meta.com/blog/segment-anything-model-3/),
  [DINOv3 licence](https://ai.meta.com/resources/models-and-libraries/dinov3-license)
- ComfyUI: [SAM3 Detect node](https://docs.comfy.org/built-in-nodes/SAM3_Detect)
- NVIDIA: [Qwen3.5 VL in Megatron Bridge](https://docs.nvidia.com/nemo/megatron-bridge/nightly/models/vlm/qwen35-vl.html),
  [NeMo Curator dedup](https://docs.nvidia.com/nemo/curator/latest/curate-video/process-data/dedup.md)
- Alibaba: [Qwen3.5 blog](https://www.alibabacloud.com/blog/602894)

**Model cards and repositories**
- Qwen: [Qwen3.5-27B](https://huggingface.co/Qwen/Qwen3.5-27B), [Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B),
  [Qwen3.8 GitHub](https://github.com/QwenLM/Qwen3.8)
- huihui-ai abliterated builds: [Qwen3.5-27B](https://huggingface.co/huihui-ai/Huihui-Qwen3.5-27B-abliterated),
  [Qwen3.5-35B-A3B](https://huggingface.co/huihui-ai/Huihui-Qwen3.5-35B-A3B-abliterated),
  [Qwen3-VL collection](https://huggingface.co/collections/huihui-ai/qwen3-vl-abliterated)
- Captioners: [JoyCaption](https://github.com/fpgaminer/joycaption), [ToriiGate 0.5](https://huggingface.co/Minthy/ToriiGate-0.5)
- CCIP: [imgutils CCIP](https://dghs-imgutils.deepghs.org/main/api_doc/metrics/ccip.html),
  [model card](https://huggingface.co/deepghs/ccip), [ONNX models](https://huggingface.co/deepghs/ccip_onnx)
- imgutils: [validate](https://dghs-imgutils.deepghs.org/main/api_doc/validate/index.html),
  [teen](https://dghs-imgutils.deepghs.org/main/api_doc/validate/teen.html),
  [classify](https://dghs-imgutils.deepghs.org/main/api_doc/validate/classify.html),
  [completeness](https://dghs-imgutils.deepghs.org/main/api_doc/validate/completeness.html),
  [metrics](https://dghs-imgutils.deepghs.org/main/api_doc/metrics/index.html),
  [dbaesthetic](https://dghs-imgutils.deepghs.org/main/api_doc/metrics/dbaesthetic.html),
  [tagging](https://dghs-imgutils.deepghs.org/main/api_doc/tagging/index.html),
  [head detection](https://dghs-imgutils.deepghs.org/main/api_doc/detect/head.html)
- Taggers: [WD EVA02-Large v3](https://huggingface.co/SmilingWolf/wd-eva02-large-tagger-v3) and its
  [selected_tags.csv](https://huggingface.co/SmilingWolf/wd-eva02-large-tagger-v3/raw/main/selected_tags.csv),
  [PixAI v0.9](https://huggingface.co/pixai-labs/pixai-tagger-v0.9), [Camie v2](https://huggingface.co/Camais03/camie-tagger-v2)
- CyberHarem: [GitHub](https://github.com/deepghs/cyberharem), [Dusk card](https://huggingface.co/CyberHarem/dusk_arknights),
  [metrics.json](https://huggingface.co/CyberHarem/dusk_arknights/blob/main/5922/metrics.json)
- Other: [ComfyUI-SAM3](https://comfy.icu/extension/PozzettiAndrea__ComfyUI-SAM3),
  [Impact Pack README](https://raw.githubusercontent.com/ltdrdata/ComfyUI-Impact-Pack/Main/README.md),
  [Orient Anything](https://github.com/SpatialVision/Orient-Anything), [HPSv3](https://github.com/ModelTC/HPSv3),
  [sd-scripts checkpoint_io.py](https://github.com/kohya-ss/sd-scripts/blob/main/library/checkpoint_io.py)

**Papers and benchmarks**
- Qwen and detection or segmentation: [Qwen3-VL report](https://arxiv.org/abs/2511.21631),
  [SAM 3](https://arxiv.org/abs/2511.16719), [DINOv3](https://arxiv.org/abs/2508.10104),
  [DINOv2](https://arxiv.org/pdf/2304.07193),
  [ODOV (CVPR 2026)](https://openaccess.thecvf.com/content/CVPR2026F/papers/Zhang_ODOV_Benchmark_the_Open-Domain_Open-Vocabulary_Object_Detection_CVPRF_2026_paper.pdf)
- Differences, counting, hallucination and sycophancy: [VDiff-Bench](https://arxiv.org/html/2609.06245),
  [DiffSpot](https://arxiv.org/html/2605.29615), [DiffCap-Bench](https://arxiv.org/pdf/2605.04503),
  [CountQA](https://arxiv.org/abs/2508.06585), [ORIC](https://arxiv.org/abs/2509.15695),
  [MM-SY](https://arxiv.org/pdf/2410.11302v1), [LQCD](https://arxiv.org/html/2408.11261v2),
  [RePOPE](https://arxiv.org/html/2504.15707v1), [HOPE](https://arxiv.org/abs/2508.06530),
  [ViCrop](https://arxiv.org/abs/2502.17422)
- Abliteration: [arXiv 2512.13655](https://arxiv.org/abs/2512.13655)
- Evaluation metrics and judges: [L-VQAScore](https://arxiv.org/html/2507.07079v1),
  [VQAScore](https://arxiv.org/abs/2404.01291), [DVAR](https://arxiv.org/abs/2302.04841),
  [MLLM editing judges](https://arxiv.org/abs/2602.13028), [RISEBench](https://arxiv.org/pdf/2504.02826)
- Preference and artefacts: [HPSv3](https://arxiv.org/abs/2508.03789),
  [attractiveness bias](https://arxiv.org/pdf/2610.28195), [LEGION](https://arxiv.org/abs/2503.15264),
  [X-AIGD](https://arxiv.org/abs/2601.19430), [ArtiAgent](https://arxiv.org/abs/2602.20951),
  [Pixelis](https://arxiv.org/pdf/2603.25091)

**Community and news**
- [GPT-5.5 (Wikipedia)](https://en.wikipedia.org/wiki/GPT-5.5)
- [OpenAI adult content (TechCrunch)](https://www.techcrunch.com/2025/10/14/sam-altman-says-chatgpt-will-soon-allow-erotica-for-adult-users),
  [delay (Futurism)](https://futurism.com/artificial-intelligence/details-emerge-about-openais-adult-mode.md)
- [Gemini PROHIBITED_CONTENT forum thread](https://discuss.ai.google.dev/t/getting-prohibited-content-error-with-gemini-3-pro-api/110966)
- [imgutils detector F1 table (third-party README)](https://huggingface.co/spaces/avans06/ImgutilsVideoProcessor/blob/main/README.md)
- [Redstonexs tagger comparison](https://huggingface.co/Redstonexs/danbooru-tagger-v1)
