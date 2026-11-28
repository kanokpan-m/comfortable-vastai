# 03 Stylisation: Seedream 5.5 and its alternatives for turning 3D renders into artwork

Researcher 3 of 7. State as of 2026-11-26. Question: what should replace or complement Seedream 5.5 for
turning the 3D renders into stylised artwork without changing design details, nude renders included?

Evidence labels: **[paper]** arXiv or conference paper; **[official]** the maker's own docs, model card,
licence, release notes or blog; **[repo]** source code or README; **[benchmark]** a public leaderboard or
benchmark table; **[community]** an individual tester, blog or forum post; **[vendor]** a reseller or
platform writing about someone else's model, or a marketing claim without data; **[local]** the user's
own files and my measurements on them; **[inference]** my reasoning. "(earlier notes)" marks facts carried
over from `research_notes/Few image character LoRA detail fidelity/*.md` (2026-11-22); the original link is
given again.

Limits of this pass: the web-search budget shared by the seven researchers ran out part-way through. After
that I only opened pages whose address I already had (model cards, official docs, GitHub repositories via
`gh`). What I could not check is listed in section 8. I paraphrase sources rather than quote them.

---

## 0. The answer in brief

- Seedream 5.5 (model `dola-seedream-5-5-261028`, announced 9 Nov 2026) is a better *editor* than 5.0
  (unedited regions kept pixel-stable over long edit chains, RGBA, 99-layer decomposition), but nothing in
  it addresses what broke v2: the model redraws the whole picture during a restyle and paints in pieces it
  knows the design has. Its API has no seed, no mask, no negative prompt and no geometry control; region
  hints are text tokens (`<bbox>`, `<point>`). It refuses sexual content by policy. **[official]**
- v2's own numbers say the same: 110 of 194 Seedream restyles (57%) were rejected; in a keyword tally of
  the rejection reasons, 55% of rejects painted a piece the base render hides, 44% moved or added the hip
  cord's cyan gem, 29% changed composition or camera, 28% reshaped the X hairpin. **[local]**
- The replacement that fits this project is a **local, render-locked SDXL/Illustrious restyle**
  (Amanatsu v1.1 + line-art and depth ControlNets fed by the renderer's own passes + img2img from the render
  + per-accessory region passes driven by per-piece ID masks), with an **Anima + LLLite** variant for
  more styles. Both draw nudity natively, both are already in the Comfortable catalog, and on an RTX 5090
  they cost well under a cent per picture. Geometry comes from the render, so the model has nothing to
  invent; that is the property v2 lacked. **[inference from local + official sources]**
- In-context edit models (Qwen-Image 2.1 with up to 10 references and masks; Qwen-Image-Edit-2511,
  Apache-2.0; FLUX 3 Image Klein) are best used as a **second, per-region detail-repair pass** from render
  close-ups, one piece per edit, not as the restyler. Watch licences: FLUX 3 Klein's licence forbids using
  outputs to improve similar models, FLUX.1 Kontext dev's forbids training a competing model on outputs,
  Qwen-Image 2.1 is research/non-commercial with a "Built with Qwen" notice when outputs train a model.
  **[official]**
- Hosted alternatives (GPT-Image-2.5/2.6, Nano Banana 2.1 / Pro, FLUX 3 Image, Qwen-Image-3.0, Kling) all
  ban sexual content and none offers geometry locking; GPT-Image-2.5 Sunburst leads the Arena edit
  leaderboard and Nano Banana 2.1 has a half-price Batch API. NovelAI V5 (anime, Precise Reference with a
  new Outfit mode since 24 Nov 2026) is the only hosted anime service found that tolerates NSFW. **[official,
  benchmark]**
- Seedream stays useful for SFW extras only (styles no local LoRA covers, backgrounds and relighting around
  an already-correct figure, small jobs with no GPU rented), and only if every style it adds is also produced
  for the nude and partly dressed subsets by the local route; otherwise style and clothing state become
  confounded in the training set. **[inference]**

---

## 1. Seedream 5.5 itself

### 1.1 Versions on BytePlus ModelArk

| Model ID | Released | References | Output size | Several outputs per call | Output price | Input image price |
|---|---|---|---|---|---|---|
| `seedream-4-0-250828` | Aug 2025 | up to 14 | 0.92-16.7 MP (4K) | yes (refs + outputs <= 15) | $0.03 | free |
| `seedream-4-5-251128` | Nov 2025 | up to 14 | 3.68-16.7 MP | yes | $0.04 | free |
| `seedream-5-0-lite-260128` | Jan 2026 | up to 14 | from 3.68 MP; web search | yes | $0.035 | free |
| `dola-seedream-5-0-pro-260628` | Jun-Jul 2026 | up to 10 | 0.92-4.62 MP; 16 layers; point / box editing | no | $0.045 (<= 2.61 MP), $0.09 above | first free, then $0.003 |
| `dola-seedream-5-0-flash-260915` | Sep 2026 | up to 10 | 0.92-4.62 MP; 16 layers | no | $0.018 | free |
| `dola-seedream-5-5-261028` | announced 9 Nov 2026 | up to 10 | 0.92-4.62 MP (1K / 1.5K / 2K presets); RGBA; up to 99 layers | no | $0.020 (<= 2.60 MP), $0.035 (<= 4.62 MP) | **$0.008 each** |

Sources: ModelArk pricing page **[official]**; ModelArk image generation API reference and model list
(read through a daily Markdown mirror of the BytePlus docs on GitHub) **[official]**; size limits of the
4.x models from ComfyUI's ByteDance node code **[repo]**. Release month of 5.0 Pro: the date code says
28 Jun, third-party pages say 8 Jul **[vendor]**.

### 1.2 What 5.5 changes

- Multi-turn editing: unedited regions are kept unchanged at pixel level, colour shift there is removed and
  detail loss across successive edits reduced; the launch demo ran 100 successive edits on one image,
  including small objects such as rings and eyeglass frames. **[official, Seed blog 9 Nov 2026]**
- Native RGBA output (full and partial transparency), now also with up to 10 references (5.0 Pro / Flash:
  one PNG reference only); layer decomposition into a base image plus up to 99 layers with rich-text OCR.
  **[official]**
- More realistic lighting, materials and skin; better dense small text (severe text corruption 0.4%, minor
  1.7%); "good / same / bad" preference gains over 5.0 Pro in all six use cases (largest: +55.62% realism in
  image-to-image); claimed lead over GPT Image 2.5 Sunburst and Nano Banana 2.1 in text structure, no
  margins given. A 5.5 Pro is announced without a date. **[official, vendor-style claims without public data]**
- Nothing official about anime or illustration styles, character sheets or accessory fidelity. **[official,
  absence]**
- Prompt optimisation has only the `standard` mode on 5.5 (5.0 Pro also has `fast`). **[official]**

### 1.3 Inputs and controls (what the API lets an automated pipeline control)

- Up to 10 reference images; each input up to 36 MP and 30 MB, sides over 14 px; formats jpeg, png, webp,
  bmp, tiff, gif, heic, heif; URL or base64 data URL. **[official]**
- Output: `size` as a preset (`1K`, `1.5K`, `2K`, default `2K`; for 2:3 that is 832x1248, 1248x1872,
  1664x2496) or as `WIDTHxHEIGHT` within 921,600-4,624,220 pixels and aspect 1/16-16. Inputs under 0.92 MP
  must be scaled up first. **[official]**
- Request fields for 5.5: `model`, `prompt`, `image`, `size`, `optimize_prompt_options`, `output_format`
  (png default), `background` (auto / transparent / opaque), `response_format` (url valid 24 h, or
  b64_json), `watermark` (**default true**: an "AI generated" mark in the lower right), `safety_identifier`,
  and the layer options. **No seed, no negative prompt, no guidance scale, no mask input; no sequential
  generation and no streaming** on 5.0 Pro / Flash / 5.5. **[official]** ComfyUI's node sends a `seed` field
  anyway; whether the service honours it on 5.5 is undocumented. **[repo]**
- Region control is by text. For 5.0 Pro / Flash the docs describe `<bbox>x1 y1 x2 y2</bbox>` and
  `<point>x y</point>` tokens in 0-999 normalised coordinates of a named input ("Image 1"), with two tips that
  matter here: name the target object when a box holds several things, and box the areas that must stay
  unchanged and say so. The 5.5 tutorial says interactive editing uses the same workflow as 5.0 Pro / Flash.
  **[official]** That bbox tokens behave the same on 5.5 is likely but untested. **[inference]**
- For multi-turn edits the 5.5 docs recommend RGB inputs with `background: opaque` and feeding the previous
  output back as `image`. **[official]**
- The Seedream 4.x-5.0 prompt guide: concise edit instructions, no vague pronouns, state explicitly what must
  stay unchanged; with several inputs say what to take from each ("the character in Image 1", "the style of
  Image 2"); arrows, boxes or doodles drawn onto the input can mark regions. **[official]**

### 1.4 Consistency: claims against tests

- Official: pixel-level preservation of unedited regions over long chains; a designer reused one set of
  character assets in new settings and poses. **[official]**
- Segmind's hands-on test (11 Nov 2026, 36 billed generations, $1.70): in a 12-round edit chain no
  background pixel moved by more than 32 levels, but the whole frame darkened steadily (mean shift 0.5 levels
  at round 3, 5.1 at round 12); a key-art edit gained an unrequested hanging sign and extra fireflies; one
  shoe became a pair and the camera angle changed; lettering on a thin pull loop led to the loop being redrawn
  as a wider part; latency 18-31 s per image (about 24 s mean), edits 19-30 s. **[community]**
- Arena image-edit leaderboard (16 Nov 2026): GPT-Image-2.5 Sunburst 1519 (#1), Flare 1484, GPT-Image-2.6
  Sunburst 1481, MAI-Image-2.7 1475, Grok Imagine Image 2.0 1437, Nano Banana 2.1 1427 (#9), Krea 3 Ultra
  1412, Meta Muse Image 1400, Seedream 5.0 Pro 1392 (#14); Seedream 5.5 not yet listed; Qwen-Image-2.1 is the
  best open model at about 90% of the top score. These are preference votes on general edits, not detail
  fidelity. **[benchmark]**
- Earlier benchmarks (earlier notes): on MultiCom-Bench with 4-6 references Seedream 4.0 scored 0.4739,
  Nano Banana 0.4082, Qwen-Image-Edit-2509 0.1089, Qwen-Image-Edit-2511 0.0271 (UniRef-Image-Edit paper);
  in IMG.LY's three-scene character-consistency test Seedream 5.0 Pro was best (4.86 of 5) and every model
  drifted somewhere. **[paper, vendor]**
- The project's own v2 run (194 Seedream restyles of Blender renders, 10 styles, a vision-model check per
  design element with a second "skeptic" pass): **[local]**
  - kept 84, rejected 110 (57%);
  - by style: guofeng 44%, watercolor 45%, anime cel 47%, retro anime 55%, flat bold 56%, sketch colour 56%,
    splash art 60%, thick paint 62%, semi-real 65%, pixiv soft 75% rejected;
  - by framing: cowboy 22%, upper 53%, full 54%, hip 55%, portrait 58%, head 67%, hair-top 67%,
    eye close-up 86% rejected;
  - keyword tally over the rejection reasons (one picture can fall in several groups): a piece painted where
    the base render hides it 61 (55% of rejects; mostly the front X pin drawn on side and back views);
    the cyan gem moved or added (chest, sleeve, wrist, shoulder, a new arm band) 48 (44%); composition,
    pose or camera changed 32 (29%); X pin reshaped into a plain cross or star 31 (28%); hair colour drift 9;
    doubled braid 8;
  - structured fields over all 194: front X ornament "wrong" 46, extra hair accessories 43, braid count 2 in
    6 pictures.
- Reading **[inference]**: 5.5's improvement is about keeping *unedited* regions stable. In a restyle the
  whole picture is the edited region, and the v2 errors are the model applying its knowledge of the design
  (it knows the X pin and the gem exist) rather than copying the input view. 5.5 should not be expected to
  fix that by itself. The framing numbers also show that the close views of head and hair, where the small
  ornaments are large enough to matter, are where it fails most.

### 1.5 Price

- 5.5: $0.020 per output image up to 2.60 MP, $0.035 up to 4.62 MP, plus $0.008 per input image; images
  blocked by moderation are not billed; no batch discount is listed for image models. **[official]**
- Worked out **[inference from official prices]**: render in, 1.5K out (1248x1872, 2.34 MP) = $0.028;
  render + 3 close-ups = $0.052; 2K out (1664x2496, 4.15 MP) with the render only = $0.043. At v2's 43%
  acceptance that is about $0.065-0.12 per kept picture, and rejected pictures still cost money.
- Segmind (a reseller) billed $0.0212 (1K / 1.5K), $0.037 (2K) and $0.0085 per reference. **[community]**
- ComfyUI partner node: 6.03 credits (1K), 10.56 (2K), plus 2.41 per connected reference; the pricing page
  gives no credit-to-dollar rate. **[official]**
- For comparison, the local restyle in section 5 at about 10-20 s per picture on a $0.6/h RTX 5090 is about
  $0.002-0.004 per picture before retries. **[inference]**

### 1.6 Content policy (nudity)

- ModelArk's content filter is enabled by default when an endpoint is created and can be switched on or off
  per custom endpoint; its categories include minor safety and nudity, sexual and graphic content. With the
  filter off the service still keeps baseline safety policies, and the BytePlus GenAI Acceptable Use Policy
  applies either way. **[official]**
- The GenAI Acceptable Use Policy lists sexually explicit content among prohibited uses (seen in search
  excerpts; I could not open the policy body). **[official, excerpt only]**
- Error codes: `SensitiveContentDetected`, `InputImageSensitiveContentDetected`,
  `OutputImageSensitiveContentDetected`, and `InputImageSensitiveContentDetected.PolicyViolation`, the last
  for input images that may be under copyright restrictions. **[official]** Renders of a commercial game's
  characters could trigger the copyright variant; v2 does not record whether it happened. **[inference]**
- Some resellers advertise "uncensored" Seedream 5.x; that contradicts the policy and is no basis for a
  pipeline. **[vendor]**
- Consequence: nude renders cannot go through Seedream; partly dressed and revealing pictures may be
  blocked unpredictably. **[inference]**

### 1.7 Automation

- One synchronous endpoint: `POST https://ark.ap-southeast.bytepluses.com/api/v3/images/generations`;
  rate limit 500 images per minute per model per account; ModelArk's batch inference is documented in token
  terms for the chat-style APIs and does not mention image models; C2PA content credentials are embedded by
  default in supported image outputs (the list names 4.0, 4.5, 5.0 Pro and 5.0 Lite). **[official]**
- Inside ComfyUI: Seedream 5.5 was added to the partner node "ByteDance Seedream 4.5, 5.0 & 5.5"
  (`ByteDanceSeedreamNodeV3`; PR #17631, merged 10 Nov 2026; ComfyUI 0.45.0 or later); batch and sequential
  generation are not exposed for 5.5. Headless runs authenticate by putting the Comfy account key in
  `extra_data.api_key_comfy_org` of the `/prompt` payload. **[official, repo]**
- With about 24 s latency, 10 parallel requests give about 25 pictures a minute, far under the rate limit.
  **[inference]**

---

## 2. Hosted alternatives

### 2.1 Comparison

| Service (date) | References | Output | Price per picture | Region control | Evidence on keeping details | Sexual content |
|---|---|---|---|---|---|---|
| **Nano Banana 2.1** `gemini-nano-banana-2.1` (Oct 2026) | up to 14 (<= 10 objects + <= 4 characters) | 1K / 2K / 4K | $0.0336 / $0.0504 / $0.113; **Batch API half price** ($0.0168 at 1K) | text only; multi-turn chat recommended | Arena edit 1427 (#9) | prohibited |
| **Nano Banana Pro** `gemini-3-pro-image` | 6 objects + 5 characters + 3 style references | 1K-4K | $0.134 (1K/2K), $0.24 (4K); no batch listed | text; built-in thinking | Arena edit #19; MultiBanana single/two/multi 7.817 / 4.891 / 4.453 for the first Nano Banana (earlier notes) | prohibited |
| **GPT-Image-2.5** Sunburst / Flare (8 Sep 2026); 2.6 Flare / Sunburst (Nov 2026) | several (no maximum stated) | sides multiple of 16, edge <= 3840, 0.66-8.3 MP | token-priced ($8 per M image-input tokens, $30 per M output); Arena P50 about $0.05 | prompt-based masks (the docs warn the exact mask shape may not be followed); a "markup" annotation layer | **Arena edit #1 (1519)**; docs list keeping recurring characters consistent as a limitation | filtered; `moderation: low` is only less strict |
| **FLUX 3 Image** (hosted, 1 Oct 2026) | up to 10 | 768sq / 1k / 2k / 4k, custom sizes, `match_input` | $0.041 / $0.048 / $0.10 / $0.607 | pixel-exact local edits on several elements per request (release notes) | no character claim | moderated |
| FLUX 3 Image Klein API (15 Oct 2026) | up to 10 | 768sq-4k | $0.009 (1k) - $0.014 (2k) | as above | - | moderated |
| FLUX.2 pro / max / flex; Kontext pro / max | 8-10 | to 4 MP+ | partner-node credits | - | Kontext ranks #55-58 on Arena edit | moderated |
| **Qwen-Image-3.0** (Jul-Aug 2026, no weights) | 1-3 | to 2048x2048 | partner node 9.05 credits + 0.91 per reference | - | none published | not checked |
| HunyuanImage 3.0-Instruct (Jan 2026) | edit + multi-image fusion | - | hosted by third parties | - | - | not checked |
| Kling Image 3.0 / O1 | yes | 1K-4K | about $0.028 (1K-2K) | - | none found | not checked |
| Midjourney V8 | up to 4 (reported) | - | subscription | inpaint | - | no; official API still limited (May 2026) |
| **NovelAI Diffusion V5** (Precise Reference for V5 since 24 Nov 2026) | Character, Style and new **Outfit** reference, as many as wanted, 5 Anlas each | - | subscription + Anlas | no inpainting with references yet | none published | NSFW does not lead to denied service (FAQ) |
| Grok Imagine Image 2.0 | edit node in ComfyUI | 1K | partner credits | - | Arena edit 1437 | partial nudity of fictional adults reported; sexualised edits of real people blocked since Jan 2026 |

Sources: Gemini API model and pricing pages **[official]**; OpenAI image generation guide and the
GPT Images 2.5 announcement **[official]**; BFL release notes **[official]**; Comfy partner-node pricing
**[official]**; Arena image-edit leaderboard **[benchmark]**; Qwen-Image-3.0, Kling and Midjourney details
**[vendor/secondary]**; HunyuanImage 3.0 repo and an NF4 card **[repo, community]**; NovelAI journal and FAQ
**[official]**; Grok **[community]**.

### 2.2 Notes per service

- **GPT-Image-2.5 / 2.6** is the strongest general editor by preference; the announcement promises details
  that stay consistent across several edits, while its docs still name recurring-character consistency and
  precise placement as limitations; masks are guidance, not hard limits; image inputs are always processed at
  high fidelity on `gpt-image-2` (no `input_fidelity` switch). Use may require API organisation verification.
  **[official]**
- **Nano Banana 2.1** is the cheapest frontier option, the only one with a documented 50% batch tier, and
  accepts the most references; Google's prohibited-use policy bans sexually explicit content, with
  exceptions at Google's discretion for artistic or educational reasons; all outputs carry SynthID.
  **[official]**
- **FLUX 3 Image** (hosted) is the only hosted model whose release notes claim pixel-exact local edits on
  several elements in one request; same family as the open Klein. **[official]**
- **HunyuanImage 3.0-Instruct** has open weights but the card recommends 8 x 80 GB GPUs; a community NF4 build
  needs a 48 GB card, so not a single RTX 5090. **[repo, community]**
- **NovelAI V5** is the one hosted anime service found where NSFW is tolerated, and its new Outfit Reference
  is aimed exactly at keeping one outfit across new pictures; no evidence on accessory-level fidelity, references
  push generation to the slowest effort level, and automation terms were not checked. Worth a small test only
  if the local route disappoints on style. **[official, inference]**
- Policy summary: Google, OpenAI, BytePlus and BFL all exclude sexual content from their hosted image APIs
  (OpenAI's announced adult mode is reported to cover text only, per a March 2026 press report **[community]**).
  So the nude subset must be stylised locally whatever is chosen for the dressed subset. **[official, inference]**

### 2.3 What hosted models cannot offer this pipeline **[inference]**

None of them accepts a line-art, depth or normal pass as a hard geometry condition, none accepts an exact
pixel mask with a guarantee (GPT-Image says its masks are guidance; Seedream and Nano Banana take text or
boxes), and none except NovelAI can process the nude subset. Their strength is breadth of style and
scene-making, which is not what failed in v2.

---

## 3. Local ComfyUI options

### 3.1 Summary table

Speeds are for one picture on an RTX 5090 unless stated. Nudity column: "native" = draws it without add-ons.

| Model / route | Geometry lock from the render | References | Masks | Speed (RTX 5090) | Licence (model) | Nudity |
|---|---|---|---|---|---|---|
| **SDXL / Illustrious** (Amanatsu v1.1, WAI-Illustrious v17) + ControlNets | yes: NoobAI line-art-anime, depth, canny (Eugeoter); Xinsir Union ProMax (line art, anime line art, depth, **normal**, segment, tile, inpaint) | none native (IP-Adapter Plus, CLIP-based) | yes (inpaint ControlNet, crop and stitch, Differential Diffusion) | 25 steps at 1024x1024: 6.2 s single, 3.8 s each in a batch of 4 (with refiner) **[vendor]**; my estimate for restyle + 3-5 region passes: 10-20 s **[inference]** | per checkpoint (Illustrious / NoobAI licences); ControlNets Apache-2.0 (Xinsir) and fair-ai-public-license (Eugeoter) | **native** |
| **Anima 2B** + LLLite any-control / inpaint | yes: LLLite follows line art, sketch, canny or depth | SnapRef (1-2 images; `char` mode), Anima Reference Adapter, AnimaRefLora, Role-Ref-KV (1 each) | LLLite inpainting v2 | 832x1216, 28 steps on an A100: 7.72 s base, 8.95 s with SnapRef **[secondary]**; 8 steps with the turbo LoRA | CircleStone non-commercial (outputs unrestricted) | **native** |
| **Qwen-Image 2.1** (7B; Turbo int8 in the catalog) | partly: Fun ControlNet Union patch (pose, depth, canny, inpaint), untested in edit mode | **up to 10** (VAE latents) | yes: local edits by circles, painted annotations or separate masks | 1024x1024, 25 steps int8: 14.6 s generation, 20.3 s edit **[community]**; another tester: 5.5 s for a 768x1024 edit and 32.7 s for 1536x2048 at 40 steps int8 **[community]** (the two disagree) | Qwen Research Licence (research or evaluation only; outputs may train models with a "Built with Qwen" notice) | soft only; explicit with NSFW LoRAs (NSFW LORA v2, Unlocked) or the Noct Q finetune |
| **Qwen-Image-Edit-2511** (20B, int8 + 4-step Lightning) | edge / depth / keypoint maps as inputs (2509 card) | 1-3 recommended; collapses at 4-6 (0.0271 on MultiCom) | via crop and stitch | no measurement found | **Apache-2.0** | needs the SNOFS LoRA |
| **FLUX 3 Image Klein** (5.6B, Oct 2026) | bounding-box placement | **up to 10**, native 4K | - | 1024x1024 int8, 16 steps: 6.3 s generation, 14.0 s edit **[community]**; about 4 s per MP distilled int8 **[official]** | FLUX Kommunity: commercial outputs under $5M revenue, filter-or-review duty, **outputs may not be used to improve similar models** | not documented; the card names CSAM / NCII mitigations, the reference code has an optional NSFW classifier, and the licence requires filtering or review; the catalog leaves BFL models out as safety-filtered **[official, local]** |
| FLUX.2 klein 4B / 9B (Jan 2026) | - | multi-reference (count not stated) | - | sub-second claimed **[official]** | 4B Apache-2.0; 9B non-commercial | NSFW-filtered pre-training **[official]** |
| FLUX.2 dev (32B) | - | up to 10 | - | heavy (fp8 + offload) | non-commercial | filtered |
| FLUX.1 Kontext dev (12B) | - | 1 | - | FLUX.1-dev fp8 at 20 steps is about 9 s; Kontext adds the reference tokens **[community, inference]** | non-commercial; **outputs may not train a model competitive with FLUX.1 dev / Kontext** | filtered |
| **MOSS-Image 5B** + official edit LoRA | - | 1-4 | - | 1024x1024 int8: 22.3 s generation (25 steps), 32.2 s edit (30 steps) **[community]** | **Apache-2.0** | **native** (turn its prompt enhancer off) |
| Z-Image Turbo (6B) + Fun ControlNet Union | yes: canny, depth, pose | none | - | 8 steps bf16: 2.5 s **[community]** | Apache-2.0 | nudity native, sex needs finetunes; photoreal leaning |
| Z-Image-Edit | - | - | - | - | - | **not released**: still "to be released" in the official README |

Sources: local catalog (`catalog/catalog.json`, `docs/model-research-2026-11.md`) **[local]**; Xinsir Union
card **[official]**; Eugeoter card **[official]**; Qwen-Image-2.1 card and licence **[official]**; FLUX 3
Klein licence **[official]**; FLUX.2 klein 4B card **[official]**; FLUX.1 Kontext dev licence **[official]**;
Z-Image README **[repo]**; timings from Alexander Harte's November 2026 tests, ai-muninn and databasemart
**[community, vendor]**; SnapRef page on ComfyUI Wiki **[secondary]**; MultiCom-Bench (earlier notes)
**[paper]**.

### 3.2 SDXL / Illustrious with the renderer's own passes

What exists, all in the Comfortable catalog **[local]**:
- `noob-controlnets`: Eugeoter's NoobAI depth, canny and line-art-anime ControlNets (2.5 GB each; trained
  from NoobAI early access; the line-art card states no preprocessor or strength **[official]**).
- `controlnet-union-sdxl`: Xinsir ControlNet Union ProMax, one file covering open pose, depth, canny,
  line art, anime line art, MLSD, scribble, HED, soft edge, segment and **normal**, plus tile deblur, tile
  variation, tile super-resolution, inpaint and outpaint; multi-condition use is trained in; Apache-2.0.
  **[official]**
- `noob-inpaint` (NoobAI inpainting ControlNet), `ipadapter-sdxl` (IP-Adapter Plus, maintenance-only),
  Impact Pack detailers, Inpaint Crop and Stitch, SeedVR2 and 2x-AnimeSharpV4 upscalers, 24 artist LoRAs and
  20 native Illustrious artist tags, style LoRAs (flat colour, screencap, semi-real, retro 90s, line art).
  **[local]**

What the evidence says about using them on renders:
- Low-weight restyling of 3D renders is documented (Canny or line art at 0.2-0.5 ending at 0.5; weight 1
  made the style change harder; reference-only caused heavy style bleed; colours needed cherry-picking).
  **[community, 2023, earlier notes]** This is for the whole picture; the region passes below can use a much
  higher weight because there the goal is the shape, not the style. **[inference]**
- 3D-DST (ICLR 2024) restyled renders through edge maps and ControlNet and found generation fails for
  uncommon viewpoints, which here means from-below and high views. **[paper, earlier notes]**
- Low img2img strength copies the render's look, high strength loses pose and detail; a depth map exported
  from the 3D scene was suggested as the fix. **[community, earlier notes]**
- Distilling through a first LoRA worked (images from the first LoRA at about 0.5 weight, hand-picked,
  retrained) but was laborious; ControlNet reduced the effort. **[community, 2023, earlier notes]**
- Region re-render at about 1024 px with the LoRA loaded fixed face details in this project's own test, and
  could not fix what the LoRA had never learned (sash knot). **[local, report addendum 2026-11-23]**
- Tile ControlNet only sharpens what the first pass drew; users of the NoobAI tile ControlNet report worse
  results than a plain low-denoise pass. **[community, earlier report]**
- IP-Adapter on SDXL brings colour and cut, but not a recognisably identical garment, at weights that keep the
  character.
  **[community, earlier notes]** Its use here is limited to an optional style source (InstantStyle-type
  style-block injection exists to limit content leaks **[paper, earlier notes]**).

Why this route suits the job **[inference]**: (1) line art and depth from the renderer fix the silhouette,
camera, framing and the outline of every visible piece, which removes the composition drift and most of
the "invented piece" room that sank v2; (2) Illustrious-family checkpoints draw nudity natively, so one
route covers every clothing state; (3) a LoRA learns the difference between what its base draws and the
training pictures, so pictures drawn by the same model family carry less foreign rendering style for the
final LoRA to absorb (the mechanism the 2023 guide gives for the 3D look being learned, earlier notes); (4)
it is the cheapest option by an order of magnitude.

The "bootstrap" variant: train a first LoRA on the renders only (they are exact by construction; captions
carry `3d, blender (medium)`), then use it at 0.6-0.8 inside the restyle so the model knows the pieces'
materials and colours while ControlNets pin their geometry. Expected gain: fewer generic substitutes in
region passes. Expected risk: the render look bleeds back; counter with the `3d` tag absent from the restyle
prompt, a style LoRA or artist tag, and an A/B test against the same workflow without it. No source tests
this exact combination. **[inference]**

### 3.3 Anima with LLLite and reference adapters

- Anima base v1.0 with the `anima-lllite-any-test-like-v2` patch (20 MB; follows line art, sketch, canny or
  depth) and `anima-lllite-inpainting-v2` (70 MB), both core ComfyUI; settings 30 steps CFG 4, or 8 steps
  CFG 1 with the turbo LoRA; Anima knows artists natively as `@name` (one artist per prompt). **[local]**
- SnapRef v1a/v1b: one or two reference images, `cs` copies character and style, `char` copies only the
  character so artist tags set the style; euler or er_sde, simple scheduler, 28-30 steps, CFG 4.5; about 15%
  slower than plain generation; small details such as earrings and fine patterns can be simplified; a scene
  prompt can override the outfit. **[secondary]** The other Anima adapters (Reference Adapter, AnimaRefLora,
  Role-Ref-KV) take one reference and also report lost small details. **[earlier notes]**
- Role here: a second local restyler for styles Anima does better (it covers watercolor, sumi-e, impasto,
  90s retro, coloured pencil and more as catalog looks), with the same render-locked design: LLLite from the
  render's line art or depth, region passes with LLLite inpainting. Reference adapters are optional and
  should get only the current view's render, never a design sheet. **[inference]**

### 3.4 In-context edit models as restylers or repairers

- **Qwen-Image 2.1**: 10 references as VAE latents in one 7B model; local edits by masks; native 2048
  resolution; the catalog's Turbo starter uses 8 manual sigmas at CFG 1. In the one anime test of it, the
  hair accessory was the weak point and was put at the centre back of the head in both profile views, and the
  reference's cel shading and pose carried over; another tester kept a wooden hairpin and a mole through eight
  outfit edits once the output canvas matched the reference size (7 of 23 edits rerolled). **[official,
  community, earlier notes]** The few-step distillations warn of identity drift on complicated edits, so use
  full steps for repair passes. **[community, earlier notes]**
- **Qwen-Image-Edit-2511**: Apache-2.0, best with 1-3 inputs, takes edge, depth or keypoint maps as inputs
  (inherited from 2509), the base for community edit LoRAs (SNOFS for nudity). **[official, earlier notes]**
- **FLUX 3 Image Klein**: up to 10 references, native 4K, bounding-box placement, 8 GB in int8, LoRA-trainable
  base. **[official, earlier notes]** But its licence (section 4.b) forbids using outputs or results to
  improve any other AI model with a similar function, and models trained on its synthetic outputs count as
  derivatives; using its pictures as LoRA training data sits badly with that. **[official]**
- **MOSS-Image edit**: Apache-2.0 and uncensored, 1-4 references, but scoped to attribute and scene edits,
  not a general-purpose editor. **[earlier notes]**
- **JoyAI-Image-Edit-Plus** (Apache-2.0, 1-6 references, ComfyUI native since June 2026) is not in the
  catalog; nudity behaviour unknown. **[secondary, earlier notes]**
- Shared weakness: all references share one pixel budget, so a full-body reference gives an ornament a few
  dozen pixels; copy-paste and pose lock are documented; multi-reference quality falls as references are
  added. **[paper, earlier notes]** Use them on crops, one piece at a time, with the matching render crop as
  the reference. **[inference]**

### 3.5 Licence check for using the outputs as training data

| Source of the stylised pictures | May the outputs train a LoRA? |
|---|---|
| Illustrious / NoobAI / Amanatsu, Anima, MOSS-Image, Z-Image, Qwen-Image-Edit-2511 | no output restriction found (Anima's licence restricts the model, not outputs) **[official / earlier notes]** |
| Qwen-Image 2.1 | yes, non-commercial, with a "Built with Qwen" or "Improved using Qwen" notice in the documentation **[official]** |
| FLUX.1 Kontext dev | not to train a model competitive with FLUX.1 dev or Kontext dev **[official]** |
| FLUX 3 Image Klein | not to improve any other AI model with a similar function **[official]** |
| Hosted APIs (BytePlus, Google, OpenAI, BFL) | terms not checked in this pass (open question) |

---

## 4. Techniques against v2's failures

### 4.1 Mechanism of the failure **[local + inference]**

v2 asked a free-form editor to redraw a whole render in a new style and checked afterwards. The editor kept
the gist and redrew the parts it "knew": a front hairpin on a back view, the hip cord's gem on a sleeve or
the chest, a cross instead of a double-X lattice. Every one of these is the model filling in from its idea of
the design instead of from the pixels of this view. The countermeasures below remove the model's freedom
where the design lives, in order of strength:

1. pixels copied from the render (exact, but in the render's look);
2. geometry conditions (line art, depth, normals) at high weight in the accessory regions;
3. masks that keep the model away from regions it must not change;
4. references showing the piece (approximate);
5. words (weakest; can prime the very piece that is not there).

### 4.2 Prompt only what this view shows

- `visibility.jsonl` already gives, per shot, the visible fraction and projected pixel size of every piece
  and the list of hidden ones (e.g. `idle_full_az90_el0`: hair clasp visible at 0.989 and 70 px; X
  ornament, braid cuff, earrings, rope and gem hidden). **[local]**
- Rule: a piece enters the restyle prompt (and the training caption) only above a visibility threshold
  (e.g. fraction >= 0.3 and size >= 24 px; to be tuned); hidden pieces are never named in the positive
  prompt; for SDXL, generic tags of absent accessory types (`hair ornament`, `gem`, `braid`) go into the
  negative for that shot only. For instruction editors, test "list only what is visible" against "list
  visible + say what is absent"; negation can prime. **[inference]**
- References follow the same rule: the current view's render, plus at most close-ups of pieces visible in
  this view; never the full design sheet or official art that shows hidden pieces. **[inference, supported
  by the v2 tally]**
- The edit-model docs agree on explicit "what to keep" statements (Seedream, Nano Banana) and naming each
  input's role (Seedream, BFL). **[official]**

### 4.3 Lock accessory regions with per-piece ID masks

- Renderer side: rig-roster already knows which part and piece every pixel shows (its line pass is drawn
  from depth and piece IDs) and has a "normals" and a "flat colours" look; the Blender v3 build already
  ray-casts visibility per piece. Exporting per shot a piece-ID image (or one mask per piece), depth, normals
  and the line pass on white is a small addition to either. **[local + inference]**
- ComfyUI side (all existing nodes):
  - Impact Pack: build SEGS from masks, then `ControlNetApply (SEGS)` with a `control_image` (the render's
    line art, cropped per segment automatically) and a Detailer per segment. **[repo]**
  - Inpaint Crop and Stitch (lquesada, GPL-3.0, updated Oct 2026): crop around a mask with a context factor,
    resize to the model's size (1024 for SDXL), sample, stitch back without touching unmasked pixels (not even
    a VAE round trip), with mask growth and blend controls. **[repo]**
  - Differential Diffusion (core): per-pixel change strength from a soft mask, inference-only (Levin and
    Fried, 2023). **[paper, repo]**
  - Qwen-Image 2.1 accepts separate masks for local edits. **[official]**
- Two ways to use the masks **[inference]**: (a) *protect*: inpaint everything except the accessories at
  normal strength, then restyle the accessories in their own pass at high line-art weight; (b) *repair*:
  restyle the whole picture, then redo each accessory region.

### 4.4 Paste back from the render, then harmonise

For styles close to the render's toon look (anime cel, flat bold, retro anime), composite the render's
accessory pixels into the stylised picture with the piece mask (`ImageCompositeMasked`, core), then run a
Differential Diffusion pass at low strength (about 0.2-0.3) with a mask feathered by 8-16 px, so line weight
and shading match while shape and count stay. For painterly styles the paste is too far from the target look;
use the region re-render with line-art lock instead. No source measures this for accessories. **[inference]**

### 4.5 Style first, detail-restoring pass second

The earlier notes found no method that keeps embroidery-level detail through a strong style change and
proposed style first, detail correction last; this project's own test confirmed region re-rendering for
faces. **[earlier notes, local]** Recommended order: global restyle (locked geometry, moderate line-art
weight) -> per-piece region passes at about 1024 px (high line-art weight, the piece's tags only) -> optional
edit-model repair from the render close-up for pieces that still fail the checks.

### 4.6 One change per edit, few rounds

Seedream's guide asks for concise single instructions and explicit "keep" statements; Gemini recommends
multi-turn iteration; FLUX.1 Kontext's paper reports artefacts after excessive multi-turn editing; Segmind
measured a slow global darkening over 12 Seedream 5.5 rounds. **[official, paper, community]** So: one change
per edit (restyle, then one piece per repair), at most two or three rounds per picture, and re-check after
each. **[inference]**

### 4.7 Automatic checks before anything reaches the human

- **Geometry**: silhouette IoU between the output (BiRefNet cut-out, in the catalog) and the render's alpha;
  edge agreement (chamfer distance) between the output's line art and the render's inside each piece mask.
  Catches the 29% composition changes. **[inference]**
- **Signature colours outside their masks**: cyan / turquoise outside the dilated gem mask, gold outside the
  dilated ornament masks, a second red tie, etc. Catches the moved gem and added pins that made up most of
  v2's rejects, without a model. **[inference]**
- **Per-piece colour**: mean Lab colour inside each visible piece's mask against the render's, with a
  tolerance per style (hair colour drift). **[inference]**
- **VLM checklist** only for what remains (count and shape of braid, X lattice, knot), render and output side
  by side, as v2 did with its skeptic pass. **[local]**
- Do not use CLIP-I or DINO similarity as the pass criterion: they reward copying and tolerate local
  structural errors. **[paper, earlier notes]**

### 4.8 Two constraints from the rest of the pipeline **[inference]**

- **Cross style with clothing state.** If the dressed pictures come in styles A-J and the nude ones in the
  render look or in a different model's look, the LoRA learns "style X means dressed". Every style bucket
  needs dressed, partly dressed and nude pictures in similar shares, which means the nude-capable local
  route has to produce every style used; a Seedream-only style cannot be crossed with nudity.
- **Adult gate.** The stylisation driver refuses any nude or partly dressed job unless the hero's roster entry
  says adult *and* adult-looking (set once per hero when the 3D library is prepared, with an automatic VLM
  appearance check on the render as a second guard; uncertain means no nude shots for that hero). Nude
  prompts carry adult descriptors (`mature female` or equivalent) and youth tags in the negative; the human
  review step sees every nude picture before training.

---

## 5. Recommended workflow set

All local workflows run on the user's Vast.ai ComfyUI (one RTX 5090). Model and node-pack names are those in
the Comfortable catalog where they exist.

### W0. Renderer outputs per shot (rig-roster `snapshot --round` or Blender)

Beauty (toon, plain studio background), flat colours, line pass on white, depth, normals, piece-ID image or
per-piece masks, alpha, `visibility.jsonl` row (fraction and pixel size per piece), camera and pose. Nude
shots add `--bare` / `--borrow` and the hero's adult flag. **[local + inference]**

### W1. Render-locked restyle, SDXL / Illustrious (the workhorse, every clothing state)

- Models: Amanatsu v1.1 (or WAI-Illustrious v17); optional bootstrap render LoRA at 0.6-0.8; one style source
  per style bucket (a native artist tag, an artist or style LoRA at 0.6-0.9, or IP-Adapter Plus from a style
  picture, restricted to style if the node pack's style weight type is used; not re-checked in this pass).
- Init: img2img from the render (beauty or flat colours) at denoise 0.55-0.7.
- ControlNets (`ControlNetApplyAdvanced`, chained): NoobAI line-art-anime from the renderer's line pass,
  strength 0.5-0.7, end 0.6-0.75; NoobAI depth or Union ProMax depth / normal from the renderer, strength
  0.3-0.5, end 0.5. Match the line polarity each ControlNet expects.
- Sampling: 832x1216 or 1024x1536 (Illustrious 1.0+ was trained up to 1536), Euler a or DPM++ 2M Karras,
  25-28 steps, CFG 5-6.
- Prompt: built from the visibility row (section 4.2) + style tags + adult descriptor; negatives: quality,
  absent accessory types, youth tags on nude shots.
- Region passes: for each visible accessory, Impact Pack detailer from the piece mask (grow 24-48 px, crop
  factor 2-3, guide size 1024) with `ControlNetApply (SEGS)` on the render's line art at 0.85-1.0, denoise
  0.35-0.5, that piece's tags only; or Inpaint Crop and Stitch (context factor 1.5-2, target 1024, blend
  16-32 px).
- Optional paste-back + Differential Diffusion harmonise (section 4.4) for cel-like styles.
- Node packs: core, ComfyUI-Impact-Pack (+ Inspire Pack for its preprocessor provider if used),
  ComfyUI-Inpaint-CropAndStitch, ComfyUI_IPAdapter_plus (optional).
- Expected: about 10-20 s per picture, roughly $0.002-0.004. All settings above are starting points to tune
  on a fixed test set, not measured values. **[inference]**

### W2. Render-locked restyle, Anima (second style family, every clothing state)

Anima base v1.0 + `anima-lllite-any-test-like-v2` from the renderer's line pass or depth; artist via `@name`
or an Anima style LoRA; optional SnapRef v1b in `char` mode with the current view's render; region passes with
`anima-lllite-inpainting-v2` through crop and stitch. 28-30 steps CFG 4-4.5 for finals, turbo LoRA (8 steps,
CFG 1) for drafts. **[local + inference]**

### W3. Detail repair from render close-ups (after W1 / W2 / W5, only for pieces that failed a check)

Crop and stitch around the piece (context factor 2-3, target 1024). Image 1 = the stylised crop; image 2 =
the render crop of the same region from the same camera, same size. Instruction: redraw only that piece so its
shape, count and position match image 2, keeping image 1's drawing style and everything else. Model:
Qwen-Image 2.1 full steps (non-commercial) or Qwen-Image-Edit-2511 (Apache-2.0); FLUX 3 Klein only if its
licence terms are acceptable for training data. Fallback without an edit model: an SDXL region re-render with
line-art weight 1.0. One piece per edit, at most two rounds. **[inference from official capabilities]**

### W4. Reference-locked restyle with Qwen-Image 2.1 (optional, SFW and soft nudity)

For looks the SDXL and Anima checkpoints do not reach. Image 1 = render, canvas matched to image 1; at most
2-3 references, each a 1024-px crop of a piece visible in this view; optional style picture last; prompt lists
the visible pieces and says to add nothing else; try the Qwen 2.1 Fun ControlNet Union (canny / depth from the
renderer) as a geometry lock (untested in edit mode). Explicit content only through the Qwen 2.1 NSFW LoRAs,
untested on anime. **[inference]**

### W5. Seedream 5.5 (optional, SFW only)

Partner node or direct API; size preset matching the render's aspect (1.5K for 2:3 = 1248x1872); `background:
opaque`; **`watermark: false`**; png. Inputs: the current view's render only, optionally one visible-piece
close-up. Prompt: the style instruction; the visible pieces, each anchored with a `<bbox>` from its ID mask;
"no other hair ornaments, gems or braids"; keep camera, pose and framing of Image 1. Every output goes through
the section 4.7 checks; failures go to W3 instead of re-rolling Seedream. **[official parameters + inference]**

### W6. Checks and manifest

The section 4.7 checks, run as a Python step after each job (BiRefNet from the catalog for cut-outs, OpenCV
for edges and colours, a VLM for the checklist), writing a sidecar JSON per picture (source shot, workflow,
seed, settings, check scores, retries) that the human review program reads. **[inference]**

### Test plan before scaling to 50 heroes **[inference]**

Take 20 fixed Yue shots (front to back, portrait to full body, dressed and nude), run W1 with and without the
bootstrap LoRA, W2, and W5 for the dressed ones, and compare check pass rates per piece. Keep a route only if
it beats v2's 43% acceptance by a clear margin on the head and hair close-ups, where v2 failed most.

---

## 6. Automating the workflows through the ComfyUI API

- Keep each workflow in API format with a control map (the catalog already stores `*.api.json` with
  `controls` entries: node id, input name, label). **[local]**
- Per job: `POST /upload/image` for the render, line pass, depth, normals and the piece masks (as PNGs, read
  with `LoadImageMask`; `/upload/mask` exists for masks attached to an uploaded image) -> patch the inputs by
  node id -> `POST /prompt` with `prompt`, `client_id` and `extra_data` (the Comfy key in
  `api_key_comfy_org` when a partner node is in the graph) -> listen on `/ws?clientId=...` for
  `execution_start`, `executing`, `progress`, `executed`, then `execution_success`, `execution_error` or
  `execution_interrupted` -> `GET /history/{prompt_id}` -> `GET /view?filename=...&subfolder=...&type=output`.
  `/object_info` lists node inputs for validation, `/free` unloads models, `/interrupt` stops a run.
  **[official, repo]**
- Keep node ids fixed between jobs so ComfyUI re-uses loaded models and unchanged encodings (the Comfortable
  "Serene" builder already does this; "Instance speed" keeps models on the GPU). One GPU runs one prompt at a
  time, so queue many and let throughput equal per-picture time. **[local]**
- Retry policy, one variable at a time: new seed -> +0.1 line-art weight in the failing region -> -0.05
  denoise -> W3 repair -> mark "needs human" in the manifest. Cap at three automatic tries. **[inference]**
- Setup through the Comfortable MCP: `find_setups` / `plan_install` / `install_setups` for `noob-controlnets`,
  `controlnet-union-sdxl`, `ipadapter-sdxl`, `anima-lllite-control`, `anima-lllite-inpaint`,
  `qwen21-edit-turbo`, `qwen21-controlnet`, `qwen-edit-2511`, `remove-background`; `check_workflow` /
  `fix_workflow` for each new workflow; the 30-minute auto-stop means the driver should keep the queue fed or
  accept a cold start. **[local]**
- As an LLM skill, the stylisation stage needs little judgement: prompts are templates filled from the
  visibility data (an LLM writing free text is how hidden pieces get named), settings come from a per-style
  table, and the model's only role is triage of check failures and the VLM checklist. **[inference]**

---

## 7. When Seedream is still the better tool **[inference unless marked]**

- SFW pictures in a style that no local checkpoint, artist tag or style LoRA reaches, provided the same style
  is also produced for the partly dressed and nude subsets some other way (or the style is dropped).
- Scenes, backgrounds and relighting around a figure that is already correct: generate, then composite the
  checked figure back with its mask.
- Small jobs with no GPU rented: at about $0.028 per picture against $0.6 per GPU hour plus boot time, Seedream
  is cheaper below roughly 20-40 pictures per session.
- RGBA cut-outs, layer decomposition and text in images (official strengths), none of which this pipeline
  needs.
- Not for: nude or revealing pictures (policy); head and hair close-ups and side or back views (v2: 58-86%
  rejected); anything that needs the exact camera and framing of the render (no geometry control, no seed).

---

## 8. Gaps, unverified items, open questions

- Seedream 5.5 detail fidelity on stylised character restyles is untested by anyone I found; Arena has no
  5.5 score yet; whether `<bbox>` tokens work on 5.5 and whether the service honours a `seed` are
  undocumented.
- I could not open the body of the BytePlus GenAI Acceptable Use Policy; the "sexually explicit content"
  prohibition is from search excerpts.
- The v2 tally is a keyword count over free-text rejection reasons; categories overlap and a few matches may
  be wrong. The prompts and references v2 sent to Seedream are not stored in the dataset folder.
- No RTX 5090 timing found for Qwen-Image-Edit-2511 with the Lightning LoRA, for FLUX.1 Kontext dev, or for
  the full W1 chain; the two Qwen-Image 2.1 timings disagree by about four times.
- Untested: Qwen-Image 2.1 Fun ControlNet in edit mode; the bootstrap LoRA; paste-back + Differential
  Diffusion on accessories; NovelAI V5 Outfit Reference on renders; JoyAI-Image-Edit-Plus nudity.
- Hosted providers' terms on using outputs to train models were not checked (Google, OpenAI, BytePlus, BFL).
- Not opened after the search budget ran out: Blender's passes manual (403), the Eugeoter ControlNet
  collection list, Laxhar's NoobAI normal ControlNet, Kling's and Alibaba's official pages, Midjourney's docs,
  xAI's policy.
- Amanatsu v1.1's licence and native resolution were not checked.

---

## Sources

Seedream / BytePlus
- Seed blog, Introducing Seedream 5.5 (9 Nov 2026): https://seed.bytedance.com/en/blog/more-realistic-images-more-stable-editing-across-100-rounds-introducing-seedream-5-5
- ModelArk Seedream 5.5 tutorial: https://ai.byteplus.com/ark/region:ap-southeast-1/docs/seedream-5-5
- ModelArk pricing: https://ai.byteplus.com/ark/region:ap-southeast-1/docs/model-pricing
- ModelArk image generation API: https://docs.byteplus.com/en/docs/ModelArk/1541523
- BytePlus docs mirror used for the API reference, model list, error codes, content pre-filter, batch inference, Seedream 5.0 Pro editing guide, Seedream 4.x-5.0 prompt guide and C2PA guide: https://github.com/razmser/byteplus-docs
- BytePlus GenAI Acceptable Use Policy (body not opened): https://docs.byteplus.com/en/docs/legal/acceptable_use_policy_byteplus_genai
- Segmind hands-on test of Seedream 5.5 (11 Nov 2026): https://blog.segmind.com/seedream-5-5-is-here-edit-in-rounds-transparent-pngs-and-layers/
- ComfyUI Seedream 5.5 partner node: https://docs.comfy.org/tutorials/partner-nodes/bytedance/seedream-5-5 ; PR https://github.com/Comfy-Org/ComfyUI/pull/17631 ; node code https://github.com/comfyanonymous/ComfyUI/blob/master/comfy_api_nodes/nodes_bytedance.py
- Comfy partner node pricing: https://docs.comfy.org/tutorials/partner-nodes/pricing

Hosted alternatives
- Gemini image models: https://aistudio.google.com/docs/image-generation ; Nano Banana 2.1: https://aistudio.google.com/docs/models/gemini-nano-banana-2.1 ; pricing: https://aistudio.google.com/docs/pricing
- Google Generative AI Prohibited Use Policy: https://policies.google.com/terms/generative-ai/use-policy
- OpenAI image generation guide: https://developers.openai.com/api/docs/guides/image-generation ; GPT Images 2.5 announcement: https://community.openai.com/t/introducing-gpt-images-2-5-in-the-api-and-chatgpt/1395897
- BFL release notes: https://docs.bfl.ml/release-notes ; pricing: https://bfl.ai/pricing
- Arena image-edit leaderboard (16 Nov 2026): https://arena.ai/leaderboard/image-edit
- Qwen-Image-3.0 (secondary): https://www.unite.ai/alibaba-launches-qwen-image-3-0-without-benchmarks-or-weights/ ; https://aiwiki.ai/wiki/qwen_image_3
- HunyuanImage 3.0: https://github.com/Tencent-Hunyuan/HunyuanImage-3.0 ; NF4 build: https://huggingface.co/EricRollei/HunyuanImage-3.0-Instruct-NF4
- Kling pricing (secondary): https://chinamodelapi.com/news/kling-3-0-api
- Midjourney V8 (secondary): https://www.cometapi.com/what-is-midjourney-v8-when-will-it-be-released/
- NovelAI Precise Reference for V5 (24 Nov 2026): https://journal.novelai.net/precise-reference-v5/ ; FAQ: https://docs.novelai.net/faq.html
- Grok Imagine policy (community): https://apidog.com/blog/grok-imagine-no-restrictions/
- OpenAI adult mode limited to text (press): https://www.techbuzz.ai/articles/openai-limits-adult-mode-to-text-drawing-line-at-images

Local models and nodes
- Qwen-Image-2.1 card: https://huggingface.co/Qwen/Qwen-Image-2.1 ; licence: https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE
- FLUX 3 Image Klein licence: https://huggingface.co/black-forest-labs/flux-3-image-klein/blob/main/LICENSE.md ; reference code: https://github.com/black-forest-labs/flux-3-image-klein ; blog: https://bfl.ai/blog/flux-3-image-klein
- FLUX.2 klein 4B card: https://huggingface.co/black-forest-labs/FLUX.2-klein-4B
- FLUX.1 Kontext dev licence: https://huggingface.co/black-forest-labs/FLUX.1-Kontext-dev/blob/main/LICENSE.md
- Z-Image README: https://github.com/Tongyi-MAI/Z-Image
- Xinsir ControlNet Union SDXL: https://huggingface.co/xinsir/controlnet-union-sdxl-1.0
- Eugeoter NoobAI line-art ControlNet: https://huggingface.co/Eugeoter/noob-sdxl-controlnet-lineart_anime
- SnapRef (secondary): https://comfyui-wiki.com/en/news/2026-11-03-snapref-anima-reference-adapter
- Timings: https://www.alexanderharte.com/best-comfyui-models/ ; https://www.databasemart.com/blog/stable-diffusion-benchmark-in-comfyui-on-rtx5090 ; https://ai-muninn.com/en/blog/qwen-image-21-same-face-8-outfits-rtx-5090
- Inpaint Crop and Stitch: https://github.com/lquesada/ComfyUI-Inpaint-CropAndStitch
- Impact Pack: https://github.com/ltdrdata/ComfyUI-Impact-Pack
- Differential Diffusion paper: https://arxiv.org/abs/2306.00950
- ComfyUI server routes: https://docs.comfy.org/development/comfyui-server/comms_routes ; partner-node key: https://docs.comfy.org/development/comfyui-server/api-key-integration ; websocket events in https://github.com/comfyanonymous/ComfyUI/blob/master/execution.py

Earlier notes reused (with their original sources inside)
- `research_notes/Few image character LoRA detail fidelity/reference_methods.md` and `data_bootstrapping.md`; report `reports/Few image character LoRA detail fidelity.md` (addendum of 2026-11-23).

Local files read
- `E:\Database\Yue\yue_aov_v2\check_results.json`, `design_spec.md`, `caption_guide.md`, `dropped.txt`
- `E:\Database\Yue\yue_aov_v3\visibility.jsonl`, `yuekit.py`
- `E:\Projects\comfortable-vastai\catalog\catalog.json`, `catalog\workflows\*.api.json`, `docs\model-research-2026-11.md`, `README.md`
- `D:\Projects\Apps\rig-roster\README.md`
