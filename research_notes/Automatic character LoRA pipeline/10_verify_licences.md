# 10 Verify: licence and terms ledger

Verifier's notes for the "Automatic character LoRA pipeline" research, 2026-11-26. Task: a ledger of every model,
tool and service the pipeline would use, built from the licence texts themselves, with verdicts on the licence
claims in notes 00-07. This is the **second pass** (about 18:00 local time): every licence text and terms page
behind the ledger was fetched again, and the first pass's open items (written 14:53 the same day) were worked.
This file replaces the first-pass version; section 6 lists what changed.

Evidence labels: **[official]** licence text, model card or terms page published by the maker; **[mirror]** a
third-party copy of an official text that is gated at its source; **[api]** machine-readable metadata from the
publisher's platform (Hugging Face API, Civitai API); **[repo]** code, README or LICENSE file in the project's
repository; **[secondary]** an article about someone else's licence; **[local]** files on this PC;
**[inference]** my reading. Licence texts are paraphrased; the only verbatim strings are short notices a licence
requires and Civitai's own permission labels.

Method and limits:
- Read on 2026-11-26: Hugging Face raw model cards and LICENSE files, the HF API (`/api/models/<id>` and the
  discussions API); GitHub through `gh api` and raw.githubusercontent.com; the Civitai REST API
  (`/api/v1/models/<id>`) plus Civitai's own source for what the permission fields mean and how base models map to
  licences; BytePlus legal pages as Markdown (`https://docs.byteplus.com/docs/en/legal/<slug>.md`) and the page body
  embedded in the HTML of the GenAI AUP link; BytePlus ModelArk product docs through the daily mirror
  `razmser/byteplus-docs` (last push 2026-11-25); Anthropic legal pages, two archived Usage Policy versions and the
  Claude vision docs (Markdown); vendor pages at bfl.ai, nvidia.com, comfy.org, vast.ai, arenaofvalor.com,
  mocap.cs.cmu.edu, ianxmason.com and makehumancommunity.org.
- Gated, so not read at the source: the FLUX 3 Image Klein `LICENSE.md` and `NOTICE.md` (HTTP 401), read instead
  from five re-uploads whose files are byte-identical; the FLUX.1 Kontext dev `LICENSE.md` (modified 2026-11-19),
  read from two re-uploads (v1.1.1) and from BFL's site (v2.0); the NVIDIA Cosmos-Predict2 card (only API metadata
  and its gate text); `facebook/sam3` and `facebook/sam3.1` (manual approval; the LICENSE was read on GitHub).
- Local, read only: notes 00-07 (licence passages), `catalog/catalog.json` (it has no licence fields),
  `dashboard/comfortable/kohya.py`, `backup.py`, `config.py`, `lib/kohya-setup.sh`, `tools/comfortable_mcp.py`, the
  AoV project memory file, and `E:\Database\Yue\yue_aov_v2\` (`check_results.json`, `caption_guide.md`, the
  `seedream` folder; one Seedream picture inspected for a visible mark and for metadata).
- Nothing was downloaded into a project, trained, bought or applied for. Scratch copies sit in the session
  scratchpad only.
- I am not a lawyer. "Fine" below means "the text permits it"; grey zones are called grey.

---

## 0. The answer in brief

1. **For a private, non-commercial LoRA library that is never shared, the planned core chain is licence-clean.**
   Illustrious-XL v0.1 (FAIPL-1.0-SD), Amanatsu v1.1 and WAI-Illustrious v17 (Civitai permissions on an FAIPL
   base), Xinsir Union ProMax (Apache-2.0), the Eugeoter NoobAI ControlNets (FAIPL), Real-ESRGAN (BSD-3), SeedVR2
   (Apache-2.0), 2x-AnimeSharpV4 (CC BY-NC-SA 4.0), SAM 3 (SAM License), Qwen3.5-27B / Qwen3.8-27B (Apache-2.0),
   WD EVA02 (Apache-2.0), imgutils and `anime_teen` (MIT), MPFB2 core assets (CC0), Anny (Apache-2.0 + CC0), CMU
   mocap (free for all uses) and 100STYLE (CC BY 4.0) all allow private use and put no limit on using their outputs
   as training pictures. Their duties (licence copy, notices, source or weights, same licence) start when a model or
   file is **given to others or offered over a network**, which the project boundary rules out. [official; inference]
2. **Outputs that should not become LoRA training data:**
   - **FLUX 3 Image Klein: no.** FLUX Kommunity License v1.0 §4(b) bars using the model, derivatives or any output
     to improve another AI model with a similar function, and §1(a)(iii) makes a model trained on its synthetic
     outputs a Derivative. Read from five byte-identical re-uploads (the official file is gated). [mirror]
   - **FLUX.1 Kontext dev: avoid.** Its licence (v1.1.1 in the re-uploads, v2.0 dated 2025-11-25 on bfl.ai) lets
     outputs be used for anything except training, fine-tuning or distilling a model *competitive with* a FLUX
     [dev] model. Unlike Kommunity, the [dev] licence does not count output-trained models as Derivatives, so the
     only question is whether a private SDXL character LoRA "competes" (undefined). [official; mirror]
   - **Qwen-Image 2.1: allowed, with a scope problem.** §4(b) allows training on outputs and asks for "Built with
     Qwen" or "Improved using Qwen" only if the trained model is distributed or made available; a private LoRA owes
     nothing. But the whole grant is for "Non-Commercial" use, defined as research or evaluation only (§1(i),
     §2(a)), which a hobby production pipeline does not plainly fit. [official]
   - **Seedream 5.5: grey.** The customer owns outputs, but the BytePlus AUP bans using outputs to train or
     fine-tune models that compete "directly or indirectly" with BytePlus, naming dataset construction. The Yue v2
     dataset already trained on 84 Seedream 5.5 pictures. [official; local]
3. **Claude: its outputs may not train an AI model without Anthropic's prior authorisation** (Usage Policy effective
   2026-11-12, "Do Not Abuse Our Platform"; the rule has been in the policy since at least June 2024 as "model
   scraping"). Keep captions script-made (06:489); Claude-written tag text, concept maps or captions copied into
   `.txt` training files is the risky part, accept/reject verdicts the grey part. The policy bans sexually explicit
   generation and any sexualisation of minors, fiction included; it does not mention analysing non-sexual adult
   nudity; the vision docs say Claude does not process explicit images that violate the policy. Keep nude pictures
   local (05:38-39). [official]
4. **BytePlus content rules:** obscene and sexually explicit content is banned, bypassing content filters is banned,
   and deleting or concealing the AI labels in outputs is banned. The "BytePlus GenAI Acceptable Use Policy" link
   now serves the general BytePlus AUP (same body, effective 2026-09-30), so the policy body the earlier notes could
   not open has now been read in full. Nude or partly dressed renders cannot go to Seedream. [official]
5. **Derivative terms that clash with private LoRAs:** the Illustrious v0.1 card says derived models "must" be
   published openly with dataset details, and NoobAI's added terms say LoRAs and products based on NoobAI must be
   open-sourced. The FAIPL text itself only attaches duties to giving copies or network access. OnomaAI's own
   reply on Hugging Face (2025-04-21) says v0.1 is not restricted to non-commercial use, that it does not
   actively enforce the open-sourcing request, and that Illustrious is now redistributed under CreativeML Open
   RAIL. The game assets may not be redistributed, so these LoRAs stay private either way; do not train on NoobAI
   itself. [official; inference]
6. **Anima: yes, LoRAs are Derivatives** (CircleStone Non-Commercial License v1.2 §1(a) names LoRAs and textual
   inversions). Private non-commercial use is fine; outputs may even be used commercially. New: the NVIDIA Open
   Model License (2025-10-24) asks for "Built on NVIDIA Cosmos" in the related documentation whenever a Cosmos
   model or its outputs are used to train a model; for a private LoRA, writing it into the LoRA's own README costs
   nothing. [official]
7. **Cross-cutting [inference]:** FAIPL and OpenRAIL-M (unlawful use), CircleStone §4(a)(ii) and FLUX §4(a)(v)
   (third parties' rights), the BytePlus AUP (IP infringement) and the Anthropic AUP (line 63, IP infringement) all
   bar infringing uses. So the game-IP question is not only the publisher's; it is imported into nearly every model
   licence. The project boundary (personal, non-commercial, never shared) is the risk limit for all of them.

---

## 1. Ledger

Columns: **Personal NC** = may the user use it privately and non-commercially; **Outputs -> LoRA** = may its outputs
be used as LoRA training pictures or text; **LoRA / derivative** = does a model trained on or from it carry its
terms; **Sharing and notices** = limits and notices if anything is ever given to others. "Private: none" means the
text imposes no duty while nothing is shared.

### 1.1 Base models and checkpoints

| Item | Licence (version, date) | Personal NC | Outputs -> LoRA | LoRA / derivative | Sharing and notices | Source |
|---|---|---|---|---|---|---|
| **Illustrious-XL v0.1** (training base) | Fair AI Public License 1.0-SD (FAIPL) + card policies + `TERM_OF_USE` | yes; FAIPL has no NC limit (OnomaAI confirmed this on 2025-04-21); Prohibited Uses bind the model and every derived model | yes: FAIPL leaves output outside the licence; `TERM_OF_USE` assigns output to the user; card does not restrict spreading results | **yes**: a "derived model" is any model based on it, and "modify" includes training | FAIPL: recipients get the licence text and corresponding source (models count, datasets do not); a modified model reachable over a network must offer its source. Card goes further ("must" publish derivatives with dataset and merge-recipe details; no monetising closed fine-tunes). Private: none under FAIPL; the card's demand is the clash point | HF card (raw README:197-263), FAIPL page, `TERM_OF_USE`, HF discussion #1 on v2.0 |
| Illustrious-XL v1.0 / v1.1 (not in the plan) | `sdxl-license` = CreativeML Open RAIL++-M (link to SDXL base LICENSE.md) | yes | yes (licensor claims no rights in output) | yes, incl. models trained on its synthetic data to perform similarly | licence copy, use restrictions passed on | HF API + card front matter |
| **Illustrious-XL v2.0 "STABLE"** | CreativeML OpenRAIL-M (HF tag; card has no licence text; whether RAIL++-M was meant is an unanswered question in discussion #4) | yes; no NC limit; Attachment A use restrictions | yes (§6), but no use of output may contravene the licence | yes: §1 counts models trained on its synthetic data "to perform similarly" | on distribution: licence copy, keep notices, mark changed files, pass on use restrictions (§4-5); §7 lets the licensor restrict use remotely. Private: none | HF API, OpenRAIL-M text |
| NoobAI-XL eps 1.1 / v-pred 1.0 (not a training base) | FAIPL-1.0-SD **plus NoobAI terms**: I usage limits, II no commercialisation of model, derivatives or "model-generated products", III open-source derivative models, merges, LoRAs and products, share prompts and workflows, IV disclaimer | yes (non-commercial) | FAIPL: output uncovered; II/III reach "model-generated products"; private unsold pictures: no conflict, publication duty unclear | yes, and III says such LoRAs must be open-sourced: the strictest term in the ledger | Civitai 833294: creator credit required; generation on Civitai only; no selling images; merges allowed with different permissions | HF cards (1.1 README:118-142; v-pred README:217-254), Civitai API |
| **Amanatsu (Illustrious) v1.1** (Ikena; Civitai 1325426 / version 1496755, published 2025-03-12) | Civitai permissions + base "Illustrious", which Civitai maps to "Illustrious License" = FAIPL-1.0-SD link | yes; NSFW generation allowed | yes: "Sell images they generate" allowed; FAIPL leaves output uncovered | a LoRA trained on v0.1 and only *used* on Amanatsu is not an Amanatsu derivative; a pilot trained directly on Amanatsu would be | labels: creator credit required; sell images yes; run on services that generate for money yes; run on Civitai yes; share merges yes; same permissions required on merges; sell model or merges no. Private: none | Civitai API, `PermissionIndicator.tsx`, `basemodel.constants.ts` |
| Hassaku XL (Illustrious) (Amanatsu's parent; Civitai 140272) | same permissions as Amanatsu | yes | yes | n/a | lineage note below (WAI-NSFW merge; a Pony-model "soft treatment" in the Style V1 that Amanatsu back-merges) | Civitai API version notes |
| **WAI-Illustrious-SDXL v17** (WAI0731; Civitai 827184 / 2883731, published 2026-04-23) | Civitai permissions + FAIPL base | yes; NSFW allowed | yes: sell images allowed | only if trained on it (plan: use, not train) | no credit required; sell images yes; run on Civitai yes, other paid services no; share merges yes, different permissions allowed; sell model or merges no | Civitai API |
| **Anima-Base v1.0** (second engine) | CircleStone Labs Non-Commercial License **v1.2** + NVIDIA Open Model License (2025-10-24) as a Cosmos-Predict2 derivative | yes: §1(c) personal, hobby, private-entertainment use without payment | yes: §2(e) outputs usable for any purpose, even commercially; §1(c) excludes training models "for commercial use" | **yes: §1(a) names LoRAs and textual inversions**; restrictions follow the Derivative (§2(a)) | on distribution: licence copy, Attribution Notice, modification statement, disclaimers (§3); individuals may sell Derivative weights (§2(c)); NVIDIA: Notice file "Licensed by NVIDIA Corporation under the NVIDIA Open Model License" and "Built on NVIDIA Cosmos", the latter also when Cosmos outputs train a model; OML terminates rights if a Guardrail in the model is bypassed | HF card + LICENSE.md, NVIDIA OML page |

### 1.2 Edit, conditioning and repair models

| Item | Licence | Personal NC | Outputs -> LoRA | LoRA / derivative | Sharing and notices | Source |
|---|---|---|---|---|---|---|
| **Qwen-Image 2.1** (and Comfy-Org repack) | Qwen RESEARCH LICENSE AGREEMENT, release date 2026-09-20 (HF tag `qwen-research`) | **grey**: grant is "for non-commercial purposes only" and Non-Commercial means research or evaluation only (§1(i), §2(a)) | yes (§4(b)); if the trained model is distributed or made available, show "Built with Qwen" or "Improved using Qwen" in its documentation; private LoRA: nothing due | you own your modifications (§5(a)); LoRAs on Qwen 2.1 itself stay under the research licence | licence copy, changed-file notices, a "Notice" text file with the Qwen attribution line (§3); "Qwen" not the primary name of a derivative (§4(c)); commercial use needs a separate licence (§2(b)); Chinese law, Hangzhou courts (§8) | HF LICENSE, HF API (both repos) |
| **Qwen-Image-Edit-2511** (and the Comfy-Org `Qwen-Image-Edit` repack) | Apache-2.0 (tag and card "License Agreement"; no LICENSE file) | yes | yes, no output terms | Apache: notices only on redistribution | licence copy and notices if redistributed | HF API + card |
| **FLUX 3 Image Klein** (weights; code and prompt upsampler Apache-2.0) | FLUX Kommunity License v1.0 (gated; no date in the text) | yes: §1(c) personal research, private entertainment, hobby projects | **no**: §4(b) bars using model, derivatives or any output to improve another AI model with a similar function; §1(a)(iii) counts models trained on its synthetic outputs as Derivatives | yes, and via §1(a)(iii) even a LoRA trained only on its outputs | §2(e) content-filter-or-review duty and AI disclosure where law requires; on distribution: licence copy, Attribution Notice (the `NOTICE.md` text), modification statement (§3); commercial output use only for users under US$5M revenue (§1(e), §2(a)) | five byte-identical re-uploads of LICENSE.md; GitHub README |
| **FLUX.1 Kontext dev** | FLUX [dev] Non-Commercial License **v2.0**, last updated 2025-11-25 on bfl.ai (lists Kontext dev); re-uploads of the repo file carry **v1.1.1** with the same output clause | yes if unpaid (hobby use is non-commercial) | **avoid**: outputs usable for any purpose except training, fine-tuning or distilling a model competitive with a FLUX [dev] model (§2(d)); "competitive" undefined | fine-tunes and LoRAs *of Kontext* stay non-commercial; an output-trained LoRA is not a Kontext "Derivative" under this licence | §2(e) filter-or-review duty for every licensee; licence copy, attribution notice, modification statement (§3) | bfl.ai licence page; unsloth and QuantStack re-uploads |
| **NoobAI ControlNets** (Eugeoter lineart_anime, depth, canny) | FAIPL-1.0-SD (cards); base `Laxhar/sdxl_noob`, which now redirects to `Laxhar/noobai-xl-EarlyAccess` (no licence metadata) | yes | yes under FAIPL; NoobAI's terms claim "variants" | n/a (conditioning) | FAIPL notices on redistribution | HF API + cards |
| Laxhar `noob_openpose` | **no licence stated** (no card) | probably governed by NoobAI terms as a variant [inference] | as NoobAI | n/a | unclear | HF API |
| Wenaka `NoobAI_XL_Inpainting_ControlNet_Full` | tagged Apache-2.0 on base `Laxhar/noobai-XL-1.0`, whose terms bind "variants" | yes | yes | n/a | conflicting upstream terms | HF API |
| **Xinsir ControlNet Union SDXL ProMax** | Apache-2.0 | yes | yes | n/a | Apache notices on redistribution | HF API + card |

### 1.3 Upscalers and restorers

| Item | Licence | Personal NC | Outputs -> LoRA | LoRA / derivative | Sharing and notices | Source |
|---|---|---|---|---|---|---|
| **2x-AnimeSharpV4** (RCAN and Fast; dated 1-7-25) | CC BY-NC-SA 4.0 | yes (non-commercial) | yes for private non-commercial use; the licence governs the weights, and upscaled pictures are not obviously adaptations of them [inference] | n/a | redistributing weights: attribution, NC, share-alike; grey only if a LoRA were ever shared commercially | HF card |
| **Real-ESRGAN** (x4plus, x4plus anime 6B) | BSD-3-Clause (repo, Xintao Wang 2021); weights are release assets with no separate licence | yes | yes | n/a | keep copyright notice and disclaimer; no endorsement | GitHub LICENSE |
| **SeedVR2** 3B / 7B (ByteDance-Seed; Comfy-Org and numz repacks) | Apache-2.0 | yes | yes | n/a | Apache notices | HF API (four repos) |

### 1.4 QA, tagging and segmentation

| Item | Licence | Personal NC | Outputs -> LoRA | LoRA / derivative | Sharing and notices | Source |
|---|---|---|---|---|---|---|
| **SAM 3** (and SAM 3.1 checkpoints, 2026-03-27) | SAM License, last updated 2025-11-19 (file unchanged since the first commit) | yes; royalty-free limited licence, no NC clause | yes: no output terms | n/a | HF access is gated (manual) and asks name, date of birth, country, affiliation, job title: the user applies, not an agent; licence copy with any distribution; acknowledge use in research publications; no reverse engineering; trade-control, ITAR, military and weapons exclusions | GitHub LICENSE + README, HF API |
| **Qwen3.5-27B** (2026-02-24) / **Qwen3.8-27B** (2026-08-05) | Apache-2.0 (LICENSE file in each repo) | yes | yes (no output terms): the clean route for any machine-written caption text | n/a | Apache notices | HF API + LICENSE |
| **WD EVA02-Large tagger v3** | Apache-2.0 | yes | yes (tags) | n/a | Apache notices | HF API |
| deepghs **imgutils** / `anime_teen` | MIT / MIT | yes | yes | n/a | MIT notice | GitHub LICENSE, HF API |
| deepghs **CCIP** (`deepghs/ccip`, `ccip_onnx`) | HF tag `openrail`, **no licence text** in either repo; "OpenRAIL" is a family, not one text | yes [inference] | yes (similarity scores) | n/a | unknown use restrictions; the OpenRAIL family passes use restrictions to derivatives | HF API + README |

### 1.5 Bodies and motion

| Item | Licence | Personal NC | Outputs -> LoRA | LoRA / derivative | Sharing and notices | Source |
|---|---|---|---|---|---|---|
| **MPFB2** | code GPL-3.0; bundled assets (base mesh, proxies, targets, textures, MHCLO clothes, rigs, poses) CC0 1.0 | yes | yes: LICENSE.md part D says exports, renders, screenshots and saved files are the user's data | n/a | none for CC0 assets; GPL for redistributed code; **some optional asset packs are CC-BY** (materials, targets, meshes), credit only if published | GitHub `LICENSE.md`; MakeHuman asset-pack and licence pages |
| **Anny** (NAVER, v0.6.2 2026-10-26) | code and model Apache-2.0; MakeHuman/MPFB2 assets CC0; Face Units CC0; SOMA topology Apache-2.0; **SMPL-X topology non-commercial** (separate download) | yes (default `anny` topology) | yes | n/a | Apache notices; the free install may fetch non-commercial assets when needed | GitHub LICENSE, README |
| **CMU Graphics Lab mocap** | site terms: free for all uses; may be copied, modified or redistributed without permission; may ship inside commercial products; may not be resold directly, even converted | yes | yes | n/a | when publishing results, the site asks for an acknowledgement naming mocap.cs.cmu.edu and NSF EIA-0196217 | mocap.cs.cmu.edu home and FAQ |
| **100STYLE** | CC BY 4.0 | yes | yes | n/a | credit in creative or commercial work (example "The 100STYLE Dataset - Ian Mason"); cite the 2022 paper in academic work | project page |

### 1.6 Hosted services

| Item | Terms | Personal NC | Outputs -> LoRA | LoRA / derivative | Content and other limits | Source |
|---|---|---|---|---|---|---|
| **BytePlus ModelArk / Seedream 5.5** (`dola-seedream-5-5-261028`) | Customer Agreement (eff. 2026-11-23), General Terms for AI Services, Service Specific Terms (ModelArk; Model Services), Acceptable Use Policy (eff. 2026-09-30; the GenAI AUP link serves the same text) | yes for registered customers; Model Services not available in the US; Thailand is on the availability list (2026-04-21) | customer owns output (AI Terms §2.1); **grey**: AUP AI-rule (iv) bars using outputs to develop, train, distil or fine-tune models competing directly or indirectly with BytePlus, dataset construction named; Customer Agreement §3.5 bars competitive purposes | n/a | AUP (e) obscene, (j) sexually explicit content prohibited; AI-rules (iii) prohibited content, (vi) do not delete, tamper with or conceal AI identifiers or labels, (ix) do not bypass content filtering; content filter on by default with a nudity/sexual category, baseline policies stay when off; `watermark` defaults to true (visible "AI generated" mark, lower right); C2PA by default for Seedream 4.0-5.0 (5.5 not listed); BytePlus does not train on customer data unless you opt in | BytePlus legal Markdown; `razmser/byteplus-docs` mirror |
| **Claude (Anthropic API / Claude Code)** | Usage Policy (eff. 2026-11-12); Commercial Terms (eff. 2025-06-17) for API keys; Consumer Terms (eff. 2025-10-08) for subscriptions | yes | **no for training text without authorisation**: AUP "Do Not Abuse Our Platform" bars using outputs to train an AI model (model scraping or distillation) without prior authorisation; Commercial Terms D.4 bars training competing models; Consumer Terms §3 bars developing or training AI models | n/a | AUP bans generating sexually explicit content, sexualising minors (fiction and role-play included; minor = under 18), NCII, IP infringement, and helping circumvent other platforms' guardrails or terms; nudity not mentioned; vision docs: no processing of explicit images that violate the policy; API: uploaded images not used for training; subscriptions: inputs may train models unless opted out, and safety-flagged material regardless; outputs owned by the user | anthropic.com/legal/aup (+ June 2024 archive), commercial-terms, consumer-terms; platform.claude.com vision docs |

### 1.7 Tools, infrastructure and the project boundary

| Item | Licence / terms | Notes | Source |
|---|---|---|---|
| kohya **sd-scripts** (`sd3` branch, cloned by `lib/kohya-setup.sh`) | Apache-2.0 | trainer; no output terms; the dashboard's trainer writes LoRAs to `models/loras` and has no upload or publish code | GitHub API; `kohya.py:72`, `kohya-setup.sh:10-16` |
| **ComfyUI** (Comfy-Org) | GPL-3.0 | covers the program, not the pictures it makes | GitHub API |
| ComfyUI-Impact-Pack, Inpaint-CropAndStitch / comfyui_controlnet_aux / SeedVR2 nodes | GPL-3.0 / Apache-2.0 / Apache-2.0 | same | GitHub API |
| **Comfy partner nodes** (if Seedream is called through ComfyUI) | Comfy Terms of Service, effective 2026-05-13 | partner-node use is subject to the provider's terms (BytePlus passes through); Comfy does not send identity to providers; Comfy does not train on inputs or outputs | comfy.org/terms-of-service |
| **Vast.ai** | Terms of Use, version date 2026-09-01 | no NSFW clause as such, but knowingly storing or sending unlawful or obscene content is barred; the user warrants rights to all content; providers are independent contractors; no competing products built with the service | vast.ai/terms |
| **Comfortable output backup** | Hugging Face dataset created private | backs up `ComfyUI/output` (restyles included); `exist_ok=True` means a pre-existing public repo of that name would be used as is; LoRAs (in `models/loras`) are not backed up | `backup.py:1-6, 57`; `config.py:15` |
| CyberHarem pipeline code (prior art, 07:28) | AGPL-3.0 | only if code is reused; AGPL duties start on distribution or network service | 07_prior_art.md:28 |
| **Arena of Valor assets** (project boundary) | the user's own export of the Garena Thailand client; publisher EULA (Proxima Beta, global, last updated 2024-10-08): §6(a) personal licence; §7(a) no commercial use or use for third parties; §7(g) no reverse engineering, datamining or derivative works | LoRAs, renders, restyles and captions are derivative works of the game's designs: keep all of them private; Garena Thailand's own terms not found | arenaofvalor.com/terms.html; memory file `aov-extraction-project.md:11, :41` |

---

## 2. Notes per item

### 2.1 Illustrious-XL v0.1, v1.0/v1.1 and v2.0

- v0.1 repo: `license_name: fair-ai-public-license-1.0-sd`, base `KBlueLeaf/kohaku-xl-beta5`, created 2024-09-20,
  last modified 2025-02-13; files include the two checkpoints, `TERM_OF_USE`, the technical report and a press
  release PDF dated 2025-02-12 (roadmap only, no licence terms). [api; official]
  https://huggingface.co/api/models/OnomaAIResearch/Illustrious-xl-early-release-v0
- v0.1 card (raw README line numbers): line 197 releases v0.1 under the "fair public ai license" but discourages
  monetisation or closed-source use; line 213 calls the untuned base "research-only purpose, as not tuned for
  aesthetics" (descriptive, not a grant condition [inference]); lines 228-236 forbid using results for harmful,
  illegal or unethical purposes; **lines 247-253 (Training/Merging Policy)** allow fine-tuning, merging and LoRA
  training but require openly sharing details of derived models, dataset and merge-recipe information, and keeping
  derivatives open source; lines 256-257 (Uploading/Generation Policy) say OnomaAI does not restrict uploading or
  spreading generation results, explicitly including "personally trained models / finetuned models / trained lora"
  results, and only asks that generation details be shared; **lines 260-263 (Monetization Prohibition)** forbid
  monetising closed fine-tunes or merges and say all derivatives must be openly published. The card is internally
  inconsistent (257 vs 251-263). [official] https://huggingface.co/OnomaAIResearch/Illustrious-xl-early-release-v0/raw/main/README.md
- `TERM_OF_USE`: the user owns Output (Onoma assigns its rights); users warrant rights to their Input; Onoma may use
  "Content" to improve its models (relevant only to Onoma's own services, not local use) with an e-mail opt-out; no
  trademark licence; licences end if the user sues Onoma over IP. Nothing on sexual content or publication.
  [official] https://huggingface.co/OnomaAIResearch/Illustrious-xl-early-release-v0/blob/main/TERM_OF_USE
- **OnomaAI's own reading** (HF discussion #1 on the v2.0 repo, reply by an OnomaAI organisation member,
  2025-04-21): v0.1 is FAIPL but not restricted to non-commercial use; OnomaAI recommends open licences for shared
  derivatives but does not actively enforce compliance case by case; to remove ambiguity it now redistributes
  Illustrious XL under the CreativeML Open RAIL (SDXL) licence. [official, org member]
  https://huggingface.co/OnomaAIResearch/Illustrious-XL-v2.0/discussions/1
- FAIPL-1.0-SD (Freedom of Development Project, 2023): grant without NC limit; "derived model" = any model based on
  the model; "modify" includes any training; "source code" includes models, not datasets; everyone who gets a copy
  from you gets the licence text and corresponding source; a modified version users reach over a network must
  offer its source (for a derived model, a link or written offer for that model suffices); 30-day cure; no
  contributor can revoke; **Output is not covered and no contributor claims rights in it**; Prohibited Uses
  (unlawful use, harming minors, disinformation, harmful PII, harassment, automated legal decisions,
  discrimination, exploiting vulnerable groups, medical advice, justice and immigration uses) bind the model and
  any derived model whether shared or not; nothing on sexual content. The project calls the -SD variant not a free
  licence. [official] https://freedevproject.org/faipl-1.0-sd/
- v1.0 and v1.1 repos: `license_name: sdxl-license` linking to the SDXL base LICENSE.md (CreativeML Open
  RAIL++-M). [api] https://huggingface.co/api/models/OnomaAIResearch/Illustrious-XL-v1.1
- v2.0 repo: `license: creativeml-openrail-m`, created 2025-04-18; card has no licence text. Discussion #4
  (2025-11-07) asks whether RAIL-M (SD 1.x) rather than RAIL++-M (SDXL) was intended; no OnomaAI answer. [api]
  https://huggingface.co/OnomaAIResearch/Illustrious-XL-v2.0/discussions/4
- CreativeML OpenRAIL-M: Derivatives include models trained by transferring weights, activations or **output** so
  they perform similarly, synthetic-data methods included (line 26); distribution needs the use restrictions as an
  enforceable term, a licence copy and kept notices (§4); Attachment A bans unlawful use, harming minors,
  harassment, disinformation, medical advice and similar, not sexual content as such (§5); licensor claims no rights
  in Output but no output use may contravene the licence (§6); §7 reserves remote restriction of violating use.
  [official] https://huggingface.co/spaces/CompVis/stable-diffusion-license/raw/main/license.txt
- **Reading [inference]:** a private LoRA trained on v0.1 is a derived model; under the FAIPL text nothing is owed
  while it is never given to anyone or exposed over a network; the card's "must publish" cannot be honoured for
  game-derived LoRAs and OnomaAI says it does not enforce it; the consistent course is never to share, sell or host
  them.

### 2.2 NoobAI-XL and its ControlNets

- NoobAI-XL 1.1 (README:118-142) and V-Pred 1.0 (README:217-254): FAIPL-1.0-SD inherited from Illustrious v0.1
  plus terms that bind "any use" of the model and its variants: I no harmful, illegal, unethical or offensive use;
  II no commercialisation of the model, derivative models or model-generated products; III open-source derivative
  models, merged models, LoRAs and products, share synthesis formulas, prompts and workflows, keep derivatives under
  FAIPL; IV disclaimer. [official] https://huggingface.co/Laxhar/noobai-XL-1.1 ,
  https://huggingface.co/Laxhar/noobai-XL-Vpred-1.0
- Civitai maps base "NoobAI" to "Fair AI Public License 1.0-SD (NoobAI terms)" with `requiresSameLicense: true`, and
  "Illustrious" to "Illustrious License" pointing at the FAIPL page; Pony to "Fair AI Public License 1.0-SD (Pony
  Diffusion terms)", described in Civitai's code as a modified FAIPL that bars inference on paid services. [repo]
  https://github.com/civitai/civitai/blob/main/packages/civitai-shared/src/basemodel.constants.ts
- NoobAI on Civitai (833294): `allowNoCredit` false, `allowCommercialUse` only RentCivit, merges allowed, different
  permissions allowed. [api] https://civitai.com/api/v1/models/833294
- ControlNets: Eugeoter lineart_anime, depth and canny are FAIPL with base `Laxhar/sdxl_noob` (which redirects to
  `Laxhar/noobai-xl-EarlyAccess`, no licence metadata); `Laxhar/noob_openpose` has no card and no licence;
  Wenaka's inpainting ControlNet is tagged Apache-2.0 on base `Laxhar/noobai-XL-1.0`. [api]
- **Reading [inference]:** private, non-commercial restyles with the NoobAI ControlNets are permitted; the
  "open-source products" term has no stated trigger for private use. Xinsir Union ProMax (Apache-2.0) covers line
  art, depth and normal in one file and keeps NoobAI terms out of the chain if that ever matters.

### 2.3 Amanatsu v1.1, Hassaku, WAI-Illustrious v17 (Civitai)

- Field meanings from Civitai's UI source (`PermissionIndicator.tsx`): `allowNoCredit` = "Use the model without
  crediting the creator"; `allowCommercialUse` Image = "Sell images they generate", Rent = "Run on services that
  generate for money", RentCivit = "Run on Civitai", Sell = "Sell this model", SellMerge = "Sell merges using this
  model"; `allowDerivatives` = "Share merges using this model"; `allowDifferentLicense` = "Have different
  permissions when sharing merges"; `sfwOnly` false = "NSFW generation allowed". [repo]
  https://github.com/civitai/civitai/blob/main/src/components/PermissionIndicator/PermissionIndicator.tsx
- Amanatsu (Illustrious), creator Ikena, model 1325426: v1.0 (1496424, 2025-03-05), **V1.1 (1496755, published
  2025-03-12)**, v2 (2288934, published 2025-10-29), all base "Illustrious", all Public; `allowNoCredit` false;
  `allowCommercialUse` Image, RentCivit, Rent; `allowDerivatives` true; `allowDifferentLicense` false; `sfwOnly`
  false. The descriptions add no licence terms. [api] https://civitai.com/api/v1/models/1325426
- Lineage [api; inference]: V1.1's note says it is based on Hassaku 2.1 with a back-merge of Style V1. Hassaku XL
  (Illustrious) V1.0's note says its base is an Illustrious-XL fine-tune later merged with WAI-NSFW-illustrious-SDXL;
  the Hassaku "V1.0 - Style" note says that variant got a "soft treatment" from the creator's Hassaku Pony V1.3
  model, so Pony-lineage weights may sit in the chain. Pony Diffusion V6 XL's terms (per Civitai: a modified FAIPL
  barring inference on paid services) do not affect private use. https://civitai.com/api/v1/models/140272
- Hassaku XL (Illustrious), model 140272: same permissions as Amanatsu. [api]
- WAI-illustrious-SDXL, creator WAI0731, model 827184: v17.0 (2883731) created and published 2026-04-23, availability
  Public on the civitai.com API; `allowNoCredit` true; `allowCommercialUse` Image, RentCivit; merges and different
  permissions allowed; `nsfw` true. [api] https://civitai.com/api/v1/models/827184
- None of these permissions mentions using generated pictures to train other models, so FAIPL's "output is not
  covered" is the governing rule. [inference]

### 2.4 Anima-Base v1.0 (CircleStone) and NVIDIA

- Repo: `license_name: circlestone-labs-non-commercial-license`, `LICENSE.md` in the repo, base
  `nvidia/Cosmos-Predict2-2B-Text2Image`, last modified 2026-11-12; files include `anima-base-v1.0`,
  `anima-aesthetic-v1.0/1.0b/1.1`, `anima-turbo-v1.0/1.1`, previews, the Qwen3-0.6B text encoder and the Qwen-Image
  VAE. [api] https://huggingface.co/api/models/circlestone-labs/Anima
- Card: model and derivatives non-commercial only; the restriction applies to the model, not generated pictures;
  allowed commercial examples include selling images and selling derivative weights as an individual; disallowed
  examples are paid APIs, paid platforms and weights embedded in monetised products; commercial licences by e-mail;
  the model is a Cosmos-Predict2 "Derivative Model" subject to the NVIDIA Open Model License; "Built on NVIDIA
  Cosmos". [official] https://huggingface.co/circlestone-labs/Anima
- LICENSE.md v1.2 (Delaware law): §1(a) Derivative includes LoRAs and textual inversions based on a CircleStone
  model; Outputs are not Derivatives; §1(c) Non-Commercial Purpose covers personal research, private entertainment
  and hobby projects without payment, and excludes revenue-generating use, impact on third-party end users and
  training models for commercial use; §1(d) Outputs exclude weights and LoRAs; §2(a) revocable non-commercial grant,
  restrictions follow Derivatives; §2(c) individuals may sell Derivative weights; §2(e) no ownership claim on
  Outputs, commercial output use allowed; §3 licence copy, Attribution Notice, modification statement and
  disclaimers on distribution; §4(a) bans commercial or production use, infringement of third parties' rights
  (publicity and digital-replica rights named), CSAM and NCII; §4(c) no circumventing usage restrictions; §8
  automatic termination on breach. [official] https://huggingface.co/circlestone-labs/Anima/blob/main/LICENSE.md
- NVIDIA Open Model License (version release date 2025-10-24): Derivative Model excludes outputs; NVIDIA claims no
  rights in outputs; Section 2.1 terminates rights automatically if a Guardrail contained in the model is bypassed
  or disabled without a substantially similar one; redistribution conditions: a Notice file with "Licensed by NVIDIA
  Corporation under the NVIDIA Open Model License", and **"Built on NVIDIA Cosmos" on a related website, interface,
  blog, about page or documentation when a Cosmos model is distributed, used to create a Derivative, or used (or
  its outputs used) to create, train or fine-tune an AI model**; use must also follow NVIDIA's Trustworthy AI terms
  (last modified 2024-06-27), which bar only unlawful uses. The Cosmos-Predict2 gate still shows the 2025-04-30
  version. [official; api] https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/ ,
  https://www.nvidia.com/en-us/agreements/trustworthy-ai/terms/ ,
  https://huggingface.co/api/models/nvidia/Cosmos-Predict2-2B-Text2Image
- **Reading [inference]:** the "Built on NVIDIA Cosmos" sentence sits under the redistribution heading but its
  triggers include training with outputs; for private Anima LoRAs, writing the phrase into the LoRA's README is
  free insurance. Whether CircleStone's NSFW training already removed a "Guardrail in the Model" is CircleStone's
  question; for this user it is a remote risk shared by every Anima LoRA.

### 2.5 Qwen-Image 2.1 and Qwen-Image-Edit-2511

- Qwen-Image-2.1: `license_name: qwen-research`, `LICENSE` in repo, created 2026-09-14; the Comfy-Org repack (which
  also carries the Qwen3-VL 8B encoder and a Qwen3.5-9B prompt enhancer) links to the same licence. [api]
- LICENSE "Qwen RESEARCH LICENSE AGREEMENT", release date 2026-09-20, licensor Hangzhou Tongyi Laboratory
  Technology: §1(i) Non-Commercial means research or evaluation purposes only; §2(a) non-commercial-only grant to
  use, copy, distribute, modify and make derivative works; §2(b) commercial use needs a separate licence; §3
  redistribution: licence copy, notices on changed files, a "Notice" text file with the Qwen attribution line, own
  terms allowed for modifications; **§4(b) a model created, trained, fine-tuned or improved with the Materials or
  their outputs that is distributed or made available must show "Built with Qwen" or "Improved using Qwen" in its
  documentation**; §4(c) "Qwen" may not be a derivative's primary name; §5(a) you own your modifications; §7(b)
  termination on breach; §8 Chinese law, Hangzhou courts; no content restrictions. [official]
  https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE
- Qwen-Image-Edit-2511: `license: apache-2.0`, created 2025-12-17; card says Apache 2.0; the Comfy-Org
  `Qwen-Image-Edit` repack (redirect target of `Qwen-Image-Edit_ComfyUI`) holds the 2511 files and is Apache-2.0.
  [api; official] https://huggingface.co/api/models/Qwen/Qwen-Image-Edit-2511

### 2.6 FLUX 3 Image Klein and FLUX.1 Kontext dev

- FLUX 3 Image Klein: HF repo gated (`auto`), `license_name: flux-kommunity-license`, created 2026-10-13, modified
  2026-11-19; `LICENSE.md`, `NOTICE.md` and README return 401. GitHub README: weights (Klein and Klein Base) under the
  FLUX Kommunity License, prompt upsampler and code under Apache-2.0; safety checks off by default; saved images
  carry EXIF tags naming AI generation. [api; repo] https://github.com/black-forest-labs/flux-3-image-klein
- The licence text was read from `unsloth/flux-3-image-klein-GGUF` and compared with four other re-uploads
  (`unsloth/flux-3-image-klein-FP8`, `ml-resources/flux-3-image-klein`, `ml-resources/flux-3-image-klein-comfy`,
  `OzzyGT/Flux_3_Image_Klein_sdnq_dynamic_8bit`): all five files are byte-identical (MD5 `5dfaded8...`, 19,593
  bytes), and their `NOTICE.md` matches §3(b). Content: §1(a)(iii) Derivative includes models made by transferring
  weights, behaviour or **Output** so they behave similarly, training on synthetic outputs and distillation
  included; §1(c) Non-Commercial Purpose includes personal research, private entertainment and hobby projects and
  excludes training models for commercial use; §1(e) Qualifying User under US$5M revenue; §2(a) Qualifying Users may
  use Outputs commercially; §2(d) no ownership of Outputs; §2(e) content filters or output review, AI disclosure
  where law requires; §3 licence copy, Attribution Notice, modification statement; §4(a) bans commercial use beyond
  §2(a), military, surveillance, biometric processing, rights infringement, CSAM and NCII; **§4(b) no use of the
  model, Derivatives or Output to improve another AI model with a similar function**; §4(d) no circumventing usage
  restrictions. [mirror] https://huggingface.co/unsloth/flux-3-image-klein-GGUF/blob/main/LICENSE.md
- VentureBeat (2026-10-15) confirms the licence name and the US$5M threshold and says the download's own terms
  control; it does not cover the output clause. [secondary]
  https://venturebeat.com/technology/black-forest-labs-opens-flux-3-image-klein-weights-with-free-commercial-use-limited-to-smaller-businesses
- FLUX.1 Kontext dev: HF repo gated, `license_name: flux-1-dev-non-commercial-license`, modified 2026-11-19; gate
  text points to the "FluxDev Non-Commercial License Agreement" and a POLICY.md. Re-uploads (`unsloth`, modified
  2026-10-30; `QuantStack`, 2025-07-24) carry "FLUX.1 [dev] Non-Commercial License v1.1.1", whose §2(d) bars training,
  fine-tuning or distilling a model competitive with FLUX.1 [dev] or FLUX.1 Kontext [dev]. BFL's site carries FLUX
  [dev] Non-Commercial License v2.0 (last updated 2025-11-25), listing Kontext dev among covered models, with the same
  §2(d), a §2(e) filter-or-review duty that applies to every licensee, and a Derivative definition **without** the
  synthetic-output clause Kommunity has. [official; mirror] https://bfl.ai/legal/non-commercial-license-terms ,
  https://huggingface.co/unsloth/FLUX.1-Kontext-dev-GGUF/blob/main/LICENSE.md

### 2.7 Upscalers, restorers, segmentation, VLMs, taggers

- 2x-AnimeSharpV4: `cc-by-nc-sa-4.0`, card dated 1-7-25, RCAN and RCAN PixelUnshuffle. [official]
  https://huggingface.co/Kim2091/2x-AnimeSharpV4
- Real-ESRGAN: BSD-3-Clause (Xintao Wang, 2021). [repo] https://github.com/xinntao/Real-ESRGAN/blob/master/LICENSE
- SeedVR2: `ByteDance-Seed/SeedVR2-3B`, `-7B`, `Comfy-Org/SeedVR2` and `numz/SeedVR2_comfyUI` all `apache-2.0`. [api]
- SAM 3: GitHub LICENSE "SAM License", last updated 2025-11-19, one commit (the initial one); grant to use, copy,
  distribute, modify and make derivative works; licence copy with any distribution; acknowledge use in research
  publications; no reverse engineering of the materials; trade-control, ITAR, military, nuclear, espionage and
  weapons exclusions; no output terms. README (03/27/2026) announces SAM 3.1 checkpoints in `facebook/sam3.1`, and
  says the project is under the SAM License. Both HF repos are gated (manual) and collect name, date of birth,
  country, affiliation and job title. [official; api] https://github.com/facebookresearch/sam3/blob/main/LICENSE
- Qwen3.5-27B and Qwen3.8-27B: `apache-2.0`, LICENSE files are the Apache License 2.0. [api; official]
- WD EVA02-Large tagger v3: `apache-2.0`. [api] https://huggingface.co/SmilingWolf/wd-eva02-large-tagger-v3
- imgutils: MIT (DeepGHS 2023); `deepghs/anime_teen`: MIT. [repo; api]
- CCIP: `deepghs/ccip` and `ccip_onnx` tagged `openrail`; no licence file; card silent on terms. [api]

### 2.8 Bodies and motion

- MPFB2 `LICENSE.md`: code GPLv3; assets CC0 1.0 (base mesh, proxies, targets, modifiers, textures, MHCLO clothes,
  rigs, poses, expressions, mesh JSON); part D: no claim on exports, scripted output, renderings, screenshots or
  saved models. [repo] https://github.com/makehumancommunity/mpfb2/blob/master/LICENSE.md
- MakeHuman: core assets CC0, no attribution needed; the asset-pack page lists CC0 packs and, since a 2026-07-24
  release, separate CC-BY sections for some materials, targets and meshes. [official]
  https://static.makehumancommunity.org/about/license.html ,
  https://static.makehumancommunity.org/assets/assetpacks/index.html
- Anny: LICENSE Apache-2.0 (NAVER 2025); README: MPFB2-derived assets CC0, Face Units CC0, SOMA topology
  Apache-2.0, SMPL-X topology non-commercial (separate download); the free install may fetch non-commercial assets
  when needed; the default `anny` topology carries minor nudity-related mesh edits (`anny-full` disables them);
  nipple blend shapes excluded by default since v0.3. [repo] https://github.com/naver/anny
- CMU: free for all uses; may be included in commercially sold products but not resold directly, even converted;
  acknowledgement text for published work; the FAQ says the data may be copied, modified or redistributed without
  permission. [official] http://mocap.cs.cmu.edu/ , http://mocap.cs.cmu.edu/faqs.php
- 100STYLE: CC BY 4.0; credit in creative or commercial work; cite the paper in academic work. [official]
  https://www.ianxmason.com/100style/

### 2.9 BytePlus ModelArk and Seedream 5.5

- **The GenAI AUP link is now the general AUP.** The HTML of
  `https://docs.byteplus.com/en/docs/legal/acceptable_use_policy_byteplus_genai` embeds a page body whose canonical
  URL is `/docs/legal/doc/docs-acceptable-use-policy` (updated 2026-11-19); the body is identical to the general
  AUP Markdown apart from a byte-order mark. The ModelArk "Terms and Conditions" page still links to the GenAI URL,
  and the content-filter page still names the GenAI AUP. [official]
- Acceptable Use Policy (effective 2026-09-30): general rules ban infringing IP (iii), commercial misuse of the
  services including offerings that compete directly or indirectly with BytePlus (iv), and content that is obscene
  (e) or promotes sexually explicit material, CSAM named (j). For AI Services: age-appropriate experiences; **AI-rule
  (iii)** no prohibited content; **(iv)** no use of outputs, interface behaviour or system responses to develop,
  train, distil, fine-tune, copy, extract or improve models or services in direct or indirect competition with
  BytePlus and its affiliates, dataset construction named; **(vi)** do not delete, tamper with or conceal the
  deep-synthesis identifiers or labels in outputs; **(ix)** do not bypass security, content filtering or risk
  controls. Responsible-AI requirements include notices that content is AI-generated. [official]
  https://docs.byteplus.com/en/docs/legal/docs-acceptable-use-policy
- General Terms for AI Services: comply with the AUP (§1.1) and AI-labelling law when publishing (§1.4); Reference
  Materials not to be used to train competing products; customer owns Output (§2.1); fine-tuned models stay on the
  platform (§2.2); BytePlus does not train foundation models on customer data (§3.3). [official]
  https://docs.byteplus.com/en/docs/legal/AI-Services-terms
- Service Specific Terms: ModelArk §1.1 third-party proprietary models carry their providers' terms; §2 AUP applies;
  **§4 BytePlus will not use your data to train models unless you opt in**. Model Services (ByteDance's own, which
  covers Seedream): licence within published territories, **not available in the United States** (§2(1)); IP
  indemnity for outputs that falls away if safety features were bypassed or outputs modified (§3.2); the customer
  indemnifies BytePlus for its own training or fine-tuning of models (§3.3(f)). [official]
  https://docs.byteplus.com/en/docs/legal/docs-service-specific-terms
- Customer Agreement (updated 2026-11-19, effective 2026-11-23) §3.5: no direct or indirect use for competitive
  purposes, including developing or improving a competing product or service. [official]
  https://docs.byteplus.com/en/docs/legal/docs-customer-agreement
- ModelArk AI Playground terms (2026-02-24): no use of Playground input or output to train any new model; Playground
  only. AI Models FAQ (2025-10-24): Playground and Starter-app data may train BytePlus models unless opted out; not
  for model-as-a-service corporate customers. [official]
- Availability list (2026-04-21) includes Thailand. [mirror] `availability.md`
- Product docs [mirror, `razmser/byteplus-docs`]: content filter enabled by default per endpoint, switchable;
  categories include "Nudity, Sexual, and Graphic Content"; baseline safety policies remain when off;
  `watermark` boolean defaults to true and adds an "AI generated" mark in the lower right; C2PA credentials embedded
  by default for Seedream 4.0, 4.5, 5.0 pro and 5.0 lite (5.5 not listed); screenshots, transcoding or compression
  may remove them; the Copyright and Portrait feature forbids training third-party models on its generated content
  (rule 9); Seedream 5.5 model id `dola-seedream-5-5-261028`.
- **What v2 actually did [local]:** `E:\Database\Yue\yue_aov_v2\seedream` holds 84 Seedream 5.5 JPGs with captions
  (00_local_evidence.md:27-31: 194 restyles checked, 84 kept). One picture inspected
  (`sd_anime-cel_d-come-028_full_az90_el0.jpg`, 1024x1536) has no visible mark in the lower-right corner and no
  C2PA, EXIF or AIGC strings. The request parameters are not recorded, so it cannot be told whether `watermark`
  was false (a documented option, 03:544) or a mark was cropped away.
- **Reading [inference]:** nude and partly dressed renders cannot go to Seedream. For dressed renders, training a
  private LoRA on outputs is not named, but "indirect competition" plus "dataset construction" make it grey, and
  v2 is already inside that grey zone. Requesting `watermark: false` is not tampering; cropping a generated mark
  would be. Keep originals unmodified and log request parameters.

### 2.10 Claude (Anthropic)

- Usage Policy, effective 2026-11-12 (published 2026-10-08): applies to all users, Claude Code included; "Do Not
  Generate Sexually Explicit Content" covers depicting or requesting sex acts, fetish or fantasy content, incest
  or bestiality, erotic chat (lines 175-180 of the text dump); child safety bans CSAM incl. AI-generated, and
  sexualising minors "including in fictional settings or via roleplay"; minor = under 18 regardless of
  jurisdiction (lines 100-108); NCII banned (115); IP infringement banned (63); helping circumvent the guardrails or
  terms of other platforms banned (163); **"Do Not Abuse Our Platform": using outputs to train an AI model (model
  scraping or distillation) without prior authorisation from Anthropic (173)**; jailbreaking without authorisation
  banned (171). The surveillance section's carve-outs mention content moderation. Nudity and image analysis are not
  mentioned. [official] https://www.anthropic.com/legal/aup
- The training rule is not new: the 2024-06-06 and 2024-06-26 versions already listed unauthorised use of prompts
  and completions to train an AI model ("model scraping"). [official]
  https://www.anthropic.com/legal/archive/09419cb2-b39f-4cec-93e5-167f598f6520
- Commercial Terms (effective 2025-06-17): Customer owns Outputs (Anthropic assigns its rights); Usage Policy
  incorporated (D.2, M.9); D.4 no use to build a competing product, including training competing AI models.
  [official] https://www.anthropic.com/legal/commercial-terms
- Consumer Terms (effective 2025-10-08): §3 no developing competing products, including developing or training AI
  models; automated access only through an API key or where explicitly permitted; Materials (inputs and outputs)
  may train Anthropic's models unless the user opts out, and are used for training regardless when flagged for
  safety review. [official] https://www.anthropic.com/legal/consumer-terms
- Vision docs, Limitations: Claude will not name people in images; Claude does not process inappropriate or
  explicit images that violate the Usage Policy; FAQ: Anthropic does not use uploaded (API) images to train models.
  [official] https://platform.claude.com/docs/en/build-with-claude/vision
- **Reading [inference]:** (1) Caption or tag text that Claude writes and that ends up in `.txt` training files is
  "outputs used to train an AI model"; keep captions script-made (06:489) from human- or local-model-made concept
  maps, or use local Qwen3.5/3.8 or WD EVA02 (Apache-2.0) for machine text. Claude's accept/reject verdicts that only
  select pictures, and Claude-drafted concept maps a script turns into tags, are grey. The v2 checker wrote a
  `caption` per picture (`check_results.json`), but no file in `yue_aov_v2` names the checker model. (2) Non-sexual
  nude renders of adult characters are not a listed violation, but the minors rules, the youthful look of anime
  characters and untested classifiers make the local-only rule for nude pictures the safe course; on a
  subscription, flagged pictures would also be retained for training. (3) Claude must not be used to help get
  around Seedream's nudity filter (AUP line 163 and BytePlus AI-rule ix).

### 2.11 The project's own boundary

- Memory file: the user's Arena of Valor export comes from the Garena Thailand client (package
  `com.garena.game.kgth`, line 11); boundaries: personal, non-commercial; no hooking or patching the live client;
  viewer local only, never hosted or shipped with game data; no redistribution (line 41). [local]
  `C:\Users\KNP\.claude\projects\D--Projects-Blender-sketchfab-studio\memory\aov-extraction-project.md`
- Comfortable MCP server instructions: adult content is fine for this user; real people's likeness, minors and
  Krea 2 filter-bypass LoRAs are not. [local] `E:\Projects\comfortable-vastai\tools\comfortable_mcp.py:104-105`
- Publisher EULA (Proxima Beta, global, last updated 2024-10-08): §6(a) personal, non-transferable licence; §7(a) no
  commercial use, promotion or use for third parties; §7(g) no reverse engineering, datamining, modifying or
  derivative works of the services or content; Schedule C-1 lets players make non-commercial videos. Garena
  Thailand's own terms were not found by two searches. [official] https://www.arenaofvalor.com/terms.html
- **Consequences [inference]:** LoRAs, renders, restyles and captions are derivative works of the game's character
  designs; the boundary is a risk limit, not a permission, and most model licences import it through their
  infringement clauses. So: never publish or share the LoRAs or datasets (this also keeps every licence's
  distribution duties dormant); do not upload them to Civitai or Hugging Face, even unlisted; check that the
  dashboard's backup repo really is private, or leave backup off for these datasets (06:277-279); keep rented Vast.ai
  instances short-lived and delete data on destroy, since the terms say nothing about providers' access to
  instance data and the user warrants having rights to the content.

---

## 3. Verdicts on claims in notes 00-07

| # | Claim (where) | Verdict | Evidence |
|---|---|---|---|
| 1 | Illustrious licence "CreativeML OpenRAIL-M / Fair AI PL" for v0.1-v2.0 (01_base_models.md:68; :358-359) | partly | v0.1 is FAIPL-1.0-SD with card demands; v1.0 and v1.1 are `sdxl-license` (RAIL++-M); v2.0 is CreativeML OpenRAIL-M (HF API). The row merges three licences. |
| 2 | v2.0 STABLE on HF is CreativeML OpenRAIL-M (01:94-95) | confirmed | HF API `creativeml-openrail-m`; OnomaAI member reply 2025-04-21 (discussion #1). |
| 3 | NoobAI under "NoobAI terms (not re-checked)" (01:69; :549) | confirmed, stricter than implied | Cards: no commercialisation incl. model-generated products; LoRAs, merges and products must be open-sourced. |
| 4 | Amanatsu licence "not stated (re-uploads say Fair AI PL)" (01:71); "not checked" (03:623) | refuted | Civitai API 1325426: credit required; sell images, paid services and Civitai generation allowed; merges with same permissions; no model sale; base mapped to FAIPL. |
| 5 | WAI-Illustrious v17 released 23 Apr 2026, "only on civitai.red", licence "Civitai terms" (01:70, :105) | partly | Date confirmed; civitai.com API lists v17 as Public; permissions: no credit, sell images, Civitai generation, merges with different permissions. |
| 6 | Anima: CircleStone NC binding derivatives; NVIDIA OML applies; outputs commercial OK (01:73, :175-176) | confirmed | LICENSE.md v1.2 §1(a) (LoRAs named), §2(e); OML 2025-10-24; adds §2(c) and the "Built on NVIDIA Cosmos" trigger. |
| 7 | Anima "outputs unrestricted"; licence "restricts the model, not outputs" (03:261, :371) | partly | Outputs usable even commercially (§2(e)), but training models for commercial use is outside §1(c), §4(a) bans infringing, CSAM and NCII outputs, and NVIDIA asks for a notice when outputs train a model. |
| 8 | Qwen-Image 2.1 under the Qwen Research Licence, non-commercial (01:76, :199-200) | confirmed | LICENSE release date 2026-09-20; §1(i) non-commercial = research or evaluation only. |
| 9 | Qwen 2.1 outputs may train models with a "Built with Qwen" notice (03:40, :262, :372) | partly | §4(b): notice only when the trained model is distributed or made available; the grant itself covers research or evaluation only. |
| 10 | Qwen-Image-Edit-2511 is Apache-2.0 (03:263, :352) | confirmed | HF API and card; Comfy-Org `Qwen-Image-Edit` repack also Apache-2.0. |
| 11 | FLUX 3 Klein: FLUX Kommunity v1.0, free commercial use under $5M (01:78, :215) | confirmed | Licence §1(e), §2(a) in five identical re-uploads; README names the licence; VentureBeat agrees on the threshold. |
| 12 | Klein §4(b) bars using outputs to improve similar models; models trained on its synthetic outputs are derivatives (03:38-39, :264, :355-357, :374) | confirmed | §4(b) and §1(a)(iii) in five identical re-uploads; official file gated. |
| 13 | Kontext dev: non-commercial; outputs may not train a competitive model (03:39, :267, :373) | confirmed | v1.1.1 (re-uploads) and v2.0 (bfl.ai) §2(d); output-trained LoRAs are not "Derivatives" under the [dev] licence; §2(e) filter-or-review duty. |
| 14 | ControlNets: Apache-2.0 (Xinsir), FAIPL (Eugeoter) (03:260) | confirmed | HF API and cards; `noob_openpose` has no licence; Wenaka inpaint Apache-2.0 on a NoobAI base. |
| 15 | 2x-AnimeSharpV4 CC BY-NC-SA 4.0 (04:424) | confirmed | HF card and tag. |
| 16 | Real-ESRGAN BSD-3-Clause (04:425) | confirmed | GitHub LICENSE and API. |
| 17 | SeedVR2 Apache-2.0 (04:427) | confirmed | HF API for ByteDance-Seed 3B/7B, Comfy-Org and numz repacks. |
| 18 | CMU mocap free for all uses; commercial products OK; no resale even converted (04:304) | confirmed | mocap.cs.cmu.edu home and FAQ; adds the acknowledgement request. |
| 19 | 100STYLE CC BY 4.0, credit requested (04:305) | confirmed | Project page. |
| 20 | MPFB2 GPL-3.0 code + CC0 assets; Anny Apache-2.0 + CC0, SMPL-X non-commercial (04:593-595) | confirmed | MPFB2 LICENSE.md (outputs are the user's); Anny LICENSE and README; adds: some optional MakeHuman packs are CC-BY. |
| 21 | WD EVA02 licence "see card" (05:416) | resolved: Apache-2.0 | HF API; matches 04:343. |
| 22 | Qwen3.5-27B / Qwen3.8-27B are Apache-2.0 (05:99-100, :115) | confirmed | HF API and LICENSE files. |
| 23 | Anthropic Usage Policy (eff. 12 Nov 2026) bans sexually explicit generation and does not address analysis of non-sexual nude images (05:180-182) | confirmed, incomplete | AUP text. Missing: outputs may not train an AI model without authorisation; no helping circumvent other platforms' guardrails; IP infringement banned. |
| 24 | Rule: nude and partly dressed pictures never go to a hosted API (05:193-196; 05:38-39) | partly | Required for BytePlus (AUP e, j; nudity filter). For Claude not required by the text but prudent (minors rules, untested classifiers, retention of flagged material on subscriptions). |
| 25 | "Hosted APIs refuse nude pictures (the task's premise)" (06:275) | partly | BytePlus: filter has a nudity category on by default and its AUP bans sexually explicit content. Claude: no rule against non-sexual nude analysis; refusal behaviour untested. |
| 26 | Whether Claude's vision models accept QA of nude adult renders (06:921-922) | unclear | No AUP rule against analysing non-sexual adult nudity; vision docs say explicit images violating the policy are not processed; untested. |
| 27 | BytePlus GenAI AUP lists sexually explicit content; body not opened (03:169-170, :611) | confirmed, resolved | The GenAI AUP URL now serves the general AUP (eff. 2026-09-30); item (j) and AI-rule (iii); body read in full. |
| 28 | ModelArk content filter on by default, nudity category, baseline policies when off (03:165-168) | confirmed | Content pre-filter page (mirror). |
| 29 | Seedream `watermark` defaults to true; W5 sets `watermark: false` (03:97, :544) | confirmed | Image API docs (mirror); asking for no mark is a documented option, not tampering under AUP AI-rule (vi). |
| 30 | Hosted providers' terms on using outputs for training not checked (03:375, :619) | partly resolved | BytePlus: outputs owned but competition-training ban incl. dataset construction (grey). Anthropic: outputs may not train an AI model without authorisation. Google, OpenAI, hosted BFL still unchecked. |
| 31 | Captions are made by script (06:489; 06:46) | consistent with the AUP | Keeps Claude outputs out of training text; recommended. |
| 32 | Yue v2 trained on Seedream 5.5 restyles, 84 kept; the checker wrote captions (00_local_evidence.md:27-31) | confirmed, with a terms note | 84 JPG + caption pairs in `yue_aov_v2\seedream`; this use sits in BytePlus AUP AI-rule (iv)'s grey zone; checker model not named in the files. |
| 33 | Keep nude datasets out of the dashboard's Hugging Face output backup (06:277-279) | confirmed, needed | `backup.py` backs up `ComfyUI/output` (restyles included) to a dataset created private (`:57`), but `exist_ok=True` does not check an existing repo's visibility. |

---

## 4. What this means for the pipeline [inference]

- Keep: Illustrious v0.1 as the training base; Amanatsu v1.1 or WAI v17 for restyles and use; Xinsir Union ProMax
  and the Eugeoter ControlNets for render-locked restyles; Real-ESRGAN, SeedVR2 or AnimeSharpV4 for textures; SAM 3
  (the user applies for access), WD EVA02, imgutils / CCIP and local Qwen3.5/3.8-27B for QA; MPFB2 (CC0 packs) or
  Anny (`anny` topology, not `smplx`) for body proxies; CMU and 100STYLE for motion.
- Region repair: prefer Qwen-Image-Edit-2511 (Apache-2.0). Keep FLUX 3 Klein outputs out of training sets; treat
  FLUX.1 Kontext dev outputs as excluded too. Use Qwen-Image 2.1 only if the user accepts the research-or-evaluation
  scope; no notice is due while LoRAs stay private.
- Seedream 5.5: dressed renders only; log request parameters (including `watermark`) and keep originals unmodified;
  the training use is grey under AUP AI-rule (iv), and v2 already relied on it. A fully local restyle route
  removes the question.
- Claude: orchestration, spec critique, disputes, diagnosis; no Claude-written caption or tag text in training
  files unless Anthropic authorises it; nude pictures stay local; prefer an API key for automated runs (Commercial
  Terms; no training on API images; the Consumer Terms limit automated access to API keys or explicitly permitted
  routes).
- Anima (if used): add "Built on NVIDIA Cosmos" to each Anima LoRA's README; do not sell or host.
- Never share the LoRAs or datasets. That rule keeps FAIPL, OpenRAIL-M, CircleStone, NVIDIA, Qwen, BFL and CC
  share-alike duties dormant and respects the game-IP boundary; it does not cure the Illustrious card's and
  NoobAI's "must publish" wording, which cannot be honoured for game-derived LoRAs (OnomaAI says it does not enforce
  its request).
- Adult gate: FAIPL and OpenRAIL-M ("harming minors"), CircleStone and FLUX (CSAM), BytePlus (minors, sexually
  explicit) and Anthropic (sexualising minors, fiction included) all make the gate a licence and
  policy requirement, not only a project rule (gate defined at 05_qa_eval.md:216-226).

---

## 5. Open questions and what I could not verify

- FLUX Kommunity License: read from five identical re-uploads, not the gated original. FLUX.1 Kontext dev's own
  gated `LICENSE.md` (modified 2026-11-19) was not read; whether it now says v1.1.1, v2.0 or something newer is
  unknown (the output clause is the same in both known versions).
- BytePlus: whether a private LoRA is "indirect competition" (AUP AI-rule iv, Customer Agreement §3.5) is not
  settled by any text; whether v2's Seedream pictures were requested with `watermark: false` or cropped is not
  recorded.
- Anthropic: whether the output-training rule reaches QA verdicts that only select pictures, or Claude-drafted
  concept maps that a script turns into tags (only Anthropic can say); whether v2's checker was Claude (not named
  in `yue_aov_v2`; the user's run logs would tell); Claude's behaviour on non-sexual nude renders of adult anime
  characters (untested).
- Illustrious: whether the v0.1 card's "must openly publish derivatives" binds private use (FAIPL attaches duties
  only to distribution and network access; OnomaAI says it does not enforce); whether v2.0 was meant to be RAIL-M or
  RAIL++-M (discussion #4 unanswered).
- NoobAI III: whether "products based on" the model reaches privately kept pictures.
- NVIDIA OML: whether "Built on NVIDIA Cosmos" binds private training (the sentence sits under redistribution but
  lists training triggers); whether CircleStone's NSFW training touches the Guardrail clause.
- CCIP: which OpenRAIL text the `openrail` tag means.
- Amanatsu lineage: whether the Hassaku "Style" variants really contain Pony weights (the creator's note is
  ambiguous); irrelevant for private use.
- Garena Thailand's own terms and any fan-content policy for RoV (two searches found nothing).
- Not checked: community add-ons mentioned in the notes (SNOFS and other NSFW LoRAs for Qwen edit models, huihui-ai
  abliterated VLMs, JoyCaption, ToriiGate, SnapRef and other Anima adapters, LLLite repacks, LanPaint, HY-Motion,
  Bandai Namco and LAFAN1 motion sets), FLUX.2 klein licences, and hosted alternatives (Google, OpenAI, BFL API,
  NovelAI); Hugging Face's own content policy for private datasets.

---

## 6. Changes against the first pass (14:53)

- FLUX Kommunity: confidence raised: five re-uploads byte-identical; `NOTICE.md` matches §3(b).
- FLUX.1 Kontext dev: re-uploads carry v1.1.1; v2.0's Derivative definition has no synthetic-output clause, so only
  the "competitive" bar applies; §2(e) applies to every licensee.
- BytePlus: GenAI AUP body resolved (it is the general AUP); added ModelArk §4 (no training on customer data
  without opt-in), §3.3(f) indemnity, Thailand availability, and the v2 dataset's 84 Seedream pictures (no visible
  mark, no C2PA/EXIF in the one checked).
- Illustrious: added OnomaAI's 2025-04-21 reply, v1.0/v1.1 `sdxl-license`, the v0.1 card's "research-only purpose"
  line and its internal inconsistency (README:257 vs :251-263).
- NVIDIA: "Built on NVIDIA Cosmos" trigger includes training with outputs; Trustworthy AI terms (2024-06-27) bar
  only unlawful uses; the Cosmos gate shows the 2025-04-30 version.
- Anthropic: training rule present since June 2024; added AUP lines 63 (IP) and 163 (circumventing other
  platforms); Consumer Terms training-on-Materials and automated-access rules; API images not used for training.
- Local: dashboard backup is private-on-create but `exist_ok`; trainer has no upload path; MakeHuman CC-BY packs;
  Amanatsu lineage via Hassaku (WAI-NSFW merge, possible Pony-model ancestry); CyberHarem code is AGPL-3.0.
- Verdicts added: #22, #25, #29, #32, #33; #27 moved from "confirmed (excerpt)" to "confirmed, resolved".

---

## Sources

Base models and checkpoints
- Illustrious v0.1 card: https://huggingface.co/OnomaAIResearch/Illustrious-xl-early-release-v0/raw/main/README.md ; API: https://huggingface.co/api/models/OnomaAIResearch/Illustrious-xl-early-release-v0 ; TERM_OF_USE: https://huggingface.co/OnomaAIResearch/Illustrious-xl-early-release-v0/blob/main/TERM_OF_USE
- Illustrious v1.0 / v1.1 / v2.0: https://huggingface.co/api/models/OnomaAIResearch/Illustrious-XL-v1.0 , https://huggingface.co/api/models/OnomaAIResearch/Illustrious-XL-v1.1 , https://huggingface.co/OnomaAIResearch/Illustrious-XL-v2.0 ; discussions: https://huggingface.co/OnomaAIResearch/Illustrious-XL-v2.0/discussions/1 , https://huggingface.co/OnomaAIResearch/Illustrious-XL-v2.0/discussions/4
- FAIPL-1.0-SD: https://freedevproject.org/faipl-1.0-sd/
- CreativeML OpenRAIL-M: https://huggingface.co/spaces/CompVis/stable-diffusion-license/raw/main/license.txt ; RAIL++-M (SDXL): https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/blob/main/LICENSE.md
- NoobAI-XL 1.1: https://huggingface.co/Laxhar/noobai-XL-1.1 ; V-Pred 1.0: https://huggingface.co/Laxhar/noobai-XL-Vpred-1.0 ; Civitai: https://civitai.com/api/v1/models/833294
- Amanatsu: https://civitai.com/api/v1/models/1325426 ; Hassaku XL: https://civitai.com/api/v1/models/140272 ; WAI-illustrious-SDXL: https://civitai.com/api/v1/models/827184
- Civitai permission labels: https://github.com/civitai/civitai/blob/main/src/components/PermissionIndicator/PermissionIndicator.tsx ; base-model licences: https://github.com/civitai/civitai/blob/main/packages/civitai-shared/src/basemodel.constants.ts
- Anima card: https://huggingface.co/circlestone-labs/Anima ; licence: https://huggingface.co/circlestone-labs/Anima/blob/main/LICENSE.md ; API: https://huggingface.co/api/models/circlestone-labs/Anima
- NVIDIA Open Model License: https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/ ; Trustworthy AI terms: https://www.nvidia.com/en-us/agreements/trustworthy-ai/terms/ ; Cosmos-Predict2 API: https://huggingface.co/api/models/nvidia/Cosmos-Predict2-2B-Text2Image

Edit, conditioning, repair
- Qwen-Image-2.1 licence: https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE ; API: https://huggingface.co/api/models/Qwen/Qwen-Image-2.1 ; Comfy-Org repack: https://huggingface.co/api/models/Comfy-Org/Qwen-Image-2.1
- Qwen-Image-Edit-2511: https://huggingface.co/Qwen/Qwen-Image-Edit-2511 ; Comfy-Org repack: https://huggingface.co/api/models/Comfy-Org/Qwen-Image-Edit
- FLUX 3 Image Klein: README https://github.com/black-forest-labs/flux-3-image-klein ; gated licence https://huggingface.co/black-forest-labs/flux-3-image-klein/blob/main/LICENSE.md ; re-uploads read: https://huggingface.co/unsloth/flux-3-image-klein-GGUF/blob/main/LICENSE.md , https://huggingface.co/unsloth/flux-3-image-klein-FP8 , https://huggingface.co/ml-resources/flux-3-image-klein , https://huggingface.co/ml-resources/flux-3-image-klein-comfy , https://huggingface.co/OzzyGT/Flux_3_Image_Klein_sdnq_dynamic_8bit ; article: https://venturebeat.com/technology/black-forest-labs-opens-flux-3-image-klein-weights-with-free-commercial-use-limited-to-smaller-businesses
- FLUX [dev] Non-Commercial License v2.0: https://bfl.ai/legal/non-commercial-license-terms ; Kontext dev repo: https://huggingface.co/api/models/black-forest-labs/FLUX.1-Kontext-dev ; v1.1.1 re-uploads: https://huggingface.co/unsloth/FLUX.1-Kontext-dev-GGUF/blob/main/LICENSE.md , https://huggingface.co/QuantStack/FLUX.1-Kontext-dev-GGUF/blob/main/LICENSE.md
- Eugeoter ControlNets: https://huggingface.co/Eugeoter/noob-sdxl-controlnet-lineart_anime , https://huggingface.co/Eugeoter/noob-sdxl-controlnet-depth , https://huggingface.co/Eugeoter/noob-sdxl-controlnet-canny ; NoobAI OpenPose: https://huggingface.co/api/models/Laxhar/noob_openpose ; inpainting: https://huggingface.co/api/models/Wenaka/NoobAI_XL_Inpainting_ControlNet_Full
- Xinsir Union: https://huggingface.co/xinsir/controlnet-union-sdxl-1.0

Upscale, QA, segmentation
- 2x-AnimeSharpV4: https://huggingface.co/Kim2091/2x-AnimeSharpV4
- Real-ESRGAN: https://github.com/xinntao/Real-ESRGAN/blob/master/LICENSE
- SeedVR2: https://huggingface.co/api/models/ByteDance-Seed/SeedVR2-7B , https://huggingface.co/api/models/ByteDance-Seed/SeedVR2-3B , https://huggingface.co/api/models/Comfy-Org/SeedVR2 , https://huggingface.co/api/models/numz/SeedVR2_comfyUI
- SAM 3: https://github.com/facebookresearch/sam3/blob/main/LICENSE ; README: https://github.com/facebookresearch/sam3 ; https://huggingface.co/api/models/facebook/sam3 , https://huggingface.co/api/models/facebook/sam3.1
- Qwen3.5-27B: https://huggingface.co/Qwen/Qwen3.5-27B/blob/main/LICENSE ; Qwen3.8-27B: https://huggingface.co/Qwen/Qwen3.8-27B/blob/main/LICENSE
- WD EVA02: https://huggingface.co/api/models/SmilingWolf/wd-eva02-large-tagger-v3
- imgutils: https://github.com/deepghs/imgutils/blob/main/LICENSE ; CCIP: https://huggingface.co/deepghs/ccip , https://huggingface.co/deepghs/ccip_onnx ; anime_teen: https://huggingface.co/api/models/deepghs/anime_teen

Bodies and motion
- MPFB2: https://github.com/makehumancommunity/mpfb2/blob/master/LICENSE.md ; MakeHuman: https://static.makehumancommunity.org/about/license.html , https://static.makehumancommunity.org/assets/assetpacks/index.html
- Anny: https://github.com/naver/anny
- CMU: http://mocap.cs.cmu.edu/ , http://mocap.cs.cmu.edu/faqs.php
- 100STYLE: https://www.ianxmason.com/100style/

Hosted services and platforms
- BytePlus AUP: https://docs.byteplus.com/en/docs/legal/docs-acceptable-use-policy (Markdown: https://docs.byteplus.com/docs/en/legal/docs-acceptable-use-policy.md) ; GenAI AUP link (serves the same body): https://docs.byteplus.com/en/docs/legal/acceptable_use_policy_byteplus_genai ; AI terms: https://docs.byteplus.com/en/docs/legal/AI-Services-terms ; service-specific terms: https://docs.byteplus.com/en/docs/legal/docs-service-specific-terms ; Customer Agreement: https://docs.byteplus.com/en/docs/legal/docs-customer-agreement ; Playground terms: https://docs.byteplus.com/en/docs/legal/tos_modelark_playground ; AI Models FAQ: https://docs.byteplus.com/en/docs/legal/AI_Models_FAQ ; ModelArk terms index: https://docs.byteplus.com/en/docs/ModelArk/Terms_and_Conditions ; docs mirror (content filter, image API, C2PA, Seedream 5.5, copyright feature, availability): https://github.com/razmser/byteplus-docs
- Anthropic Usage Policy: https://www.anthropic.com/legal/aup ; archived June 2024 versions: https://www.anthropic.com/legal/archive/09419cb2-b39f-4cec-93e5-167f598f6520 , https://www.anthropic.com/legal/archive/7197103a-5e27-4ee4-93b1-f2d4c39ba1e7 ; update post: https://anthropic.com/news/2026-usage-policy-update ; Commercial Terms: https://www.anthropic.com/legal/commercial-terms ; Consumer Terms: https://www.anthropic.com/legal/consumer-terms ; vision docs: https://platform.claude.com/docs/en/build-with-claude/vision
- Comfy ToS: https://www.comfy.org/terms-of-service
- Vast.ai terms: https://vast.ai/terms
- Arena of Valor EULA (Proxima Beta): https://www.arenaofvalor.com/terms.html
- Repos (licence via GitHub API): https://github.com/kohya-ss/sd-scripts , https://github.com/Comfy-Org/ComfyUI , https://github.com/ltdrdata/ComfyUI-Impact-Pack , https://github.com/lquesada/ComfyUI-Inpaint-CropAndStitch , https://github.com/Fannovel16/comfyui_controlnet_aux , https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler

Local files read
- `research_notes/Automatic character LoRA pipeline/00_local_evidence.md`, `01_base_models.md`, `03_stylisation.md`, `04_render_stage.md`, `05_qa_eval.md`, `06_review_orchestration.md`, `07_prior_art.md` (licence passages only)
- `catalog/catalog.json`, `lib/kohya-setup.sh`, `dashboard/comfortable/kohya.py`, `dashboard/comfortable/backup.py`, `dashboard/comfortable/config.py`, `tools/comfortable_mcp.py`
- `E:\Database\Yue\yue_aov_v2\check_results.json`, `caption_guide.md`, `seedream\` (84 JPG + caption pairs; one picture inspected)
- `C:\Users\KNP\.claude\projects\D--Projects-Blender-sketchfab-studio\memory\aov-extraction-project.md`
