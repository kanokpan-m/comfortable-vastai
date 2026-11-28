# 01 Base models and trainers (state of November 2026)

Topic: which base model or models the automatic character-LoRA library should target, and with which trainer.
Written 2026-11-26 for the "Automatic character LoRA pipeline" research.

Evidence labels used on every statement:
**[paper]** peer-reviewed or arXiv paper; **[official]** the model maker's own card, blog or licence;
**[repo]** code or documentation in a repository; **[benchmark]** a published measurement; **[community]** blogs,
forum threads, hands-on tests by users; **[vendor]** a seller's claim; **[local]** files on this PC;
**[inference]** my own reasoning from the cited facts.

Method and limits: web searches and page reads on 2026-11-26, plus the project's own files. Civitai pages
(model pages, ecosystem pages, articles) answered HTTP 403, so every Civitai number below comes from a search-result
snippet and is listed under "claims relied on without confirmation". The web-search budget shared by the parallel
researchers ran out near the end; three planned checks were not run (listed in section 10). Nothing was
test-generated or trained for this note.

---

## 0. The answer in one screen

**Primary target: SDXL / Illustrious, epsilon prediction, trained with kohya sd-scripts v0.13.1
(`sdxl_train_network.py`), on Illustrious-XL v0.1, used on Amanatsu v1.1 (and WAI-Illustrious v17).**
Pilot one hero with a second arm trained directly on Amanatsu v1.1 and keep whichever scores better on Amanatsu.
- The user's favourite checkpoint, all existing captions (Danbooru tags with `yue_hair` / `yue_hair_ornament` /
  `yue_dress` concept tags) and the working trainer are SDXL [local].
- It is still the anime family people actually generate with: one Civitai sample (31 Oct 2026, 2,224 LoRAs) puts
  Illustrious at 61.9% of generated images and 26.8% of published LoRAs [community, snippet only]; Civitai's own
  ecosystem page lists about 206K Illustrious LoRAs against 43K for Anima [community/vendor, snippet only].
- Booru tags for views (`from behind`, `from side`, `from above`, `from below`), rating tags and native nudity are all
  there; the tooling the pipeline needs after training (Impact Pack detailers for 1024-px region re-render,
  OpenPose / union ControlNets, IP-Adapter, inpainting) is deepest here [local catalog; community].
- Its weaknesses are known and measured on this project: a 4-channel VAE and LoRA capacity at 16/32 px per token
  [local diagnosis]. Countermeasures exist inside sd-scripts (conv layers via `conv_dim`, LoKr, more close-up
  pictures, region re-render at inference) [repo; local].
- One scored community test on the same 33 pictures (29 Oct 2026) had an Illustrious v0.1 LoRA reach 6/10 scenes at
  the pass bar against 1/9 for FLUX.2 Klein 4B [community].

**Second target worth planning for: Anima (Anima-Base v1.0; 2B Cosmos-Predict2 DiT, Qwen3-0.6B text encoder plus
LLM adapter, 16-channel Qwen-Image VAE), trained with sd-scripts `anima_train_network.py`.**
- The only 2026 base built for anime: Danbooru-style tags plus natural language, `@artist` tags, data to
  September 2025, safety tags `safe/sensitive/nsfw/explicit`, 512²-1536² [official].
- Every transformer block works on 16-channel latents; sd-scripts support is mature (merged February 2026, about
  ten releases of fixes since) and fast: 0.52-0.73 s per step on an RTX 4090 at about 1 MP [repo].
- Against it: non-commercial licence [official]; in a hands-on test it followed costume tags less faithfully than
  WAI-Illustrious and drew the same character younger [community]; hands still break [community]; LoRAs trained on
  one Anima variant do not always fire on another [community].
- Plan it as the second engine and A/B it on the pilot hero with the same v4 dataset; do not migrate the library
  until it wins on the per-element detail check.

**Watch list:** MOSS-Image (Apache-2.0, 32-channel FLUX.2 VAE, uncensored per the local catalog notes, sd-scripts
support since 18 Oct 2026; its anime model is "in training") [official; repo; local; community].
Qwen-Image 2.1 stays the reference-based editing tool (up to 10 reference pictures), not a LoRA target
(non-commercial, CFG-distilled, weak on anime in one test) [official; repo; community].

**Not for this library:** FLUX 3 Image Klein and FLUX.2 Klein (pre-training data filtered; no nudity), Krea 2
(licence §4.2 requires content filters and §4.1(c) forbids circumventing them; photo-first), Pony V7 (old VAE, its
makers list degraded small details and faces), HiDream-O1-Image (anime is its weak spot; tooling young),
Chroma1-HD (natural-language, not anime-focused), Z-Image (natural-language first; nudity partial), the Lumina
anime line (Neta Lumina, NetaYume, NewBie, Illustrious-Lumina: overtaken by Anima, small ecosystems).

---

## 1. Comparison table

| Base | Released | Size, text encoder | Latent and native resolution | Prompting | Nudity out of the box | LoRA trainers | Licence |
|---|---|---|---|---|---|---|---|
| Illustrious-XL v0.1 / v1.0 / v1.1 / v2.0 | Sep 2024 - spring 2025 | SDXL UNet 2.6B, CLIP-L + CLIP-G | 4 ch, 8x; v0.1 1024, v1.0+ trained at 1536 [paper] | Danbooru tags | yes (merges do it well) [community] | sd-scripts, OneTrainer, ai-toolkit, diffusion-pipe, SimpleTuner [repo] | CreativeML OpenRAIL-M / Fair AI PL [official] |
| NoobAI-XL eps 1.1, v-pred 1.0 | late 2024 - 2025, final | SDXL, from Illustrious v0.1 [official] | 4 ch; about 1024² area [official] | Danbooru + e621 tags | yes [community] | same; v-pred needs `--v_parameterization --zero_terminal_snr` [repo] | NoobAI terms (not re-checked) |
| WAI-Illustrious v17 | 23 Apr 2026 (civitai.red) [community] | SDXL merge | 4 ch; 1024+ with hires | tags, 4 rating tags | yes [community] | use, not train | Civitai terms |
| Amanatsu (Illustrious) v1.1 | Mar 2025 [community] | SDXL merge of Hassaku 2.1 + V1 style [community] | 4 ch; 832×1216 recommended | tags | yes (Illustrious lineage) [inference] | use; train on its base or on it | not stated (re-uploads say Fair AI PL) [community] |
| Pony V7 | public by late Oct 2025 [community] | AuraFlow, 7B [official] | old VAE (card: "outdated"); 768-1536 [official] | score/style/source tags + NL [official] | 1:1:1 safe/questionable/explicit data [official] | SimpleTuner (recommended), diffusion-pipe AuraFlow [official; repo] | Pony licence, $1M revenue cap [official] |
| **Anima-Base v1.0** | previews from Jan 2026; base v1.0 May 2026 [community] | 2B Cosmos-Predict2 DiT (28 blocks), Qwen3-0.6B + 6-layer LLM adapter [official; repo] | Qwen-Image VAE 16 ch, 8x; 512²-1536² [repo; official] | lowercase tags with spaces + NL, `@artist` [official] | yes, explicit tags trained [official; local] | sd-scripts, diffusion-pipe, ai-toolkit, SimpleTuner [repo] | CircleStone Non-Commercial (outputs may be used commercially) [official] |
| Chroma1-HD | 2025 | 8.9B, FLUX.1-schnell derived, T5-XXL [official] | FLUX VAE 16 ch | natural language [official] | not safety-aligned [official] | ai-toolkit, diffusion-pipe, OneTrainer, SimpleTuner [repo] | Apache-2.0 [official] |
| Z-Image (Base, Turbo) | Turbo Nov 2025; Base 28 Jan 2026 [paper; community] | 6.15B single-stream DiT, Qwen3-4B [paper] | Flux VAE; 512²-2048² [paper; official] | natural language | partial; training data NSFW-scored and filtered [paper; local] | ai-toolkit, musubi-tuner, diffusion-pipe, OneTrainer, SimpleTuner, ComfyUI nodes [repo; local] | Apache-2.0 [official] |
| Qwen-Image 2.1 | 20 Sep 2026; Turbo 9 Oct 2026 [official] | 7B DiT, Qwen3-VL 8B [official] | 64-ch RGBA VAE, 16x; 2048² default [official] | natural language; edit with up to 10 references [official] | contested: "soft nudity only" [local] vs vendor test reaching explicit [vendor] | ai-toolkit (`qwen_image_2`), diffusion-pipe (T2I only), DiffSynth [repo; community] | Qwen Research Licence, non-commercial [official; vendor] |
| FLUX.2 klein 4B / 9B | 15 Jan 2026 [community] | 4B / 9B (text encoder not checked) | FLUX.2 VAE 32 ch [repo configs] | natural language | no; data filtered [community] | ai-toolkit, musubi-tuner, OneTrainer, SimpleTuner [repo] | 4B Apache-2.0, 9B non-commercial [community] |
| FLUX 3 Image Klein | 15 Oct 2026 [official] | 5.6B, Qwen3-VL-4B-Instruct [official] | `ae.safetensors`, channels not published (probably the FLUX.2 VAE, unconfirmed); "native 4K" claim [official] | natural language, 10 references, boxes [official] | no; pre-training filters, red-teamed [official]; community test: no NSFW [community] | ai-toolkit day one, NeMo AutoModel [official] | FLUX Kommunity v1.0, free under $5M revenue [official] |
| Krea 2 Raw / Turbo | 22-23 Jun 2026 [official] | 12B DiT, Qwen3-VL [official] | Qwen Image VAE 16 ch | natural language | licence requires deployers' content filters [official] | ai-toolkit, musubi-tuner, diffusion-pipe, SimpleTuner, ComfyUI nodes [repo; local] | Krea 2 Community, $1M revenue cap [official] |
| MOSS-Image Base / SFT | 16 Oct 2026 [official] | 5B, 42 blocks, Qwen3.5-9B [repo] | FLUX.2 VAE 32 ch, 2x2 patch, 16x effective [repo] | NL, JSON layout boxes, tags in finetunes [official; community] | "uncensored" [local] | sd-scripts 0.12.1+, ai-toolkit, diffusion-pipe [repo] | Apache-2.0 [official] |
| HiDream-O1-Image | 8 May 2026; Dev-2604 14 May [official] | 8B pixel-level transformer, no VAE, no separate text encoder [official] | pixels; up to 2048² [official] | natural language | "surprisingly permissive" [community] | ai-toolkit, musubi-tuner, community PEFT script [repo; community] | MIT [official] |
| Neta Lumina / NetaYume | 2025; NetaYume build Jan 2026 [community] | Lumina-Image-2.0, Gemma-2-2B [official] | FLUX VAE 16 ch; ≥1024 [official] | tags + NL | not stated | sd-scripts (Lumina), ai-toolkit, diffusion-pipe [repo] | Apache-2.0 (Neta Lumina) [official] |
| NewBie-image Exp0.1 | late 2025 [community] | 3.5B Next-DiT, Gemma3-4B + Jina CLIP v2 [official] | FLUX.1 VAE 16 ch | XML structure, NL, tags [official] | not stated | own NewbieLoraTrainer [official] | Newbie-NC-1.0, applies to LoRAs [official] |

---

## 2. Notes per family

### 2.1 SDXL: Illustrious, NoobAI, WAI, Amanatsu

- Illustrious versions and resolution: v0.1 trained at 1024 (about 1 MP); v1.0, v1.1, v2.0 at 1536 (about
  2.25 MP); v1.0+ generate 1536² natively [paper, Illustrious arXiv 2409.19946, via the earlier research notes].
- OnomaAI lists v3.0 (eps and v-pred) and v3.5 v-pred on its site; open weights are released step by step when a
  "Stardust" funding goal is met, and no 2026 OnomaAI release was found [official; community]. v2.0 "STABLE" on
  Hugging Face is the last-annealing-phase checkpoint, licence CreativeML OpenRAIL-M [official].
- The Illustrious authors trained text encoders at much lower LR than the UNet (v0.1: 3.5e-5 / 4.5e-6) and advise
  against tuning the text encoders on small data; they list CLIP being unstable for character details as a limitation
  [paper, via earlier notes].
- NoobAI-XL: fine-tuned from Illustrious v0.1, Danbooru + e621; eps 1.0 trained on 12.7M images for 32 epochs, eps
  1.1 adds two epochs; the v-pred series "has come to a successful end" with v-pred 1.0 (CFG 4-5, Euler) [official;
  community]. No 2026 NoobAI release was found [community].
- LoRA cross-use: eps LoRAs "often do not work" on v-pred models and v-pred LoRAs are for v-pred only; Illustrious
  (especially v0.1) LoRAs work fairly well on NoobAI while NoobAI LoRAs have problems on Illustrious-based models
  [community, several model pages].
- WAI-Illustrious v17: released 23 Apr 2026, only on civitai.red; 4 rating tags (general, sensitive, nsfw,
  explicit); optional `(aged up)` / `(mature female)` prompts to change the default character age; v16-trained
  character LoRAs kept identity on v17 [community, lilting.ch review]. One commercial guide calls it an
  "Illustrious 1.x merge" that leaves out v2.0 [community; lineage not confirmed].
- Amanatsu v1.1 (Ikena): built on Hassaku 2.1 with the V1 style merged back; v1.0 equals Hassaku XL v1.3 Style B;
  832×1216 recommended; CLIP skip 1; a commenter calls it "no vpred noobai model" [community, CivArchive copy of the
  Civitai page]. Hassaku V1 was built on Illustrious-XL and WAI-NSFW-illustrious [community]. So Amanatsu is an
  epsilon-prediction checkpoint of the Illustrious v0.1 era [inference; not confirmed by its author].
- Training bases made for LoRA portability exist: AnyIllustrious-XL 2.0.0 (DoRA-trained and merged twice on 5,120
  Gelbooru pictures "to reduce unintended style changes", made for Illustrious-XL v2.0, warns against
  `--noise_offset`) [community]; AnyNoobAI likewise [community, via earlier notes].

### 2.2 Pony V7

- AuraFlow-based, 7B; 768-1536 px; prompts "may be inconsistent"; score and quality tags work worse than in V6;
  small details and faces degrade depending on style, partly blamed on the "outdated" VAE; V7.1 is in progress to
  fix prompting, faces and small details [official model card].
- LoRA training: SimpleTuner recommended, with a conversion script for diffusers/ComfyUI [official];
  diffusion-pipe trains AuraFlow with `max_sequence_length = 768` for Pony V7 [repo]. ai-toolkit does not list it
  [repo]. V6 LoRAs do not transfer [community].
- Verdict for this library: the maker's own list of weaknesses is the library's requirement 1 [inference].

### 2.3 Anima and its derivatives

- Anima-Base v1.0 is the checkpoint to train LoRAs on; Anima-Aesthetic v1.0 (recommended for generation) and
  Anima-Turbo (8-12 steps, CFG 1) sit on top [official]. 2B parameters from `nvidia/Cosmos-Predict2-2B-Text2Image`;
  "several million" anime pictures plus about 800k non-anime art pictures, no synthetic data, anime cutoff
  September 2025 [official].
- Prompting: lowercase tags with spaces (underscores only in score tags); quality tags of two kinds (masterpiece..worst
  and Pony-V7-style score_9..score_1); year and period tags; safety tags; artists need the `@` prefix; weights need
  higher values than SDXL, e.g. `(chibi:2)`; tag dropout was used in training; natural language of at least two
  sentences recommended for several characters [official].
- Recommended sampling 30-50 steps, CFG 4-5, er_sde [official]. Weak at realism by design; plain default style
  without artist or quality tags [official].
- Fine-tuning advice from the model card: low LR, "for a rank 32 LoRA, start with 2e-5"; do not train the LLM
  adapter (`llm_adapter_lr = 0` in diffusion-pipe) [official]. diffusion-pipe adds that training the adapter "may
  help" on larger datasets with many new concepts [repo].
- sd-scripts: `anima_train_network.py`, `networks.lora_anima`; Qwen3-0.6B always frozen; the LLM adapter maps Qwen3
  embeddings to T5-compatible space; Qwen-Image VAE fixed at `z_dim=16`, 8x; bf16 only (fp16 gives NaN; no
  `--fp8_base`); defaults `--timestep_sampling sigmoid`, `--discrete_flow_shift 1.0`, `--weighting_scheme uniform`;
  example LR 1e-4 at `network_alpha=1`; caption dropout works together with cached text-encoder outputs (only Anima
  and MOSS-Image allow that) [repo, anima_train_network.md].
- Speed and memory, about 1 MP, batch 1, dim 16, cached latents and text: RTX 4090 0.73 s/step at 6.7 GB peak down to
  0.52 s/step at 20.0 GB when gradient checkpointing is skipped for all 28 blocks [repo].
- History: LoRA and full fine-tune support arrived as sd-scripts PR #2260 (posted 5 Feb 2026) and was merged into
  mainline by 8 Feb; early users hit fried LoRAs (a scaling bug, fixed 6 Feb), NaN in fp16, and blurry LoRAs from fp8
  DiT weights [community, HF discussion 35]. Later releases added LLLite ControlNet and inpainting for Anima (v0.10.5,
  v0.11.1), per-subset timestep offsets (v0.12.0), multi-GPU replica training and partial gradient checkpointing
  (v0.13.0), an AdaLN fix (v0.13.1) [repo releases].
- Community recipes: dim 16 / alpha 16, LR 1e-4, 10 epochs; dim 32 / alpha 8, LR 7e-5, 40 epochs; dim 32 / alpha 32,
  LR 1.22e-4; flow shift 1 vs 3 disputed [community]. A 12 GB guide (17 May 2026, Base v1.0): 20 pictures at 1024,
  natural-language captions, dim 16, LR 1e-4 AdamW8bit, about 4,000 steps, about 8.5 GB VRAM and 3 h on an RTX 4070
  [community].
- Character fidelity reports:
  - WAI-Anima v1 vs WAI-Illustrious v16 (16 Apr 2026, same prompts, seed 42): Illustrious followed "white robe, gold
    sash, gold embroidery" closely; Anima preview added unprompted blue fabric; img2img through Anima made the
    character look younger (rounder face), faded or recoloured a scrunchie; Anima drew better atmospheric backgrounds
    and more natural running poses [community].
  - A Civitai author comparing Anima and Illustrious LoRAs: Anima renders finer details but can add elements missing
    from the training data, so faithful reproduction "down to the finest details" may be a sticking point [community,
    snippet only; the article could not be opened].
  - 75 LoRAs on Anima (21 Feb 2026): almost none broke; major characters reproduced well; motifs of some character
    LoRAs bled into other prompts [community].
  - A LoRA trained on WAI-Anima fired much less on raw Anima-Base v1.0 (2 of 9 seeds with a light prompt, 6 of 9
    with a heavy costume prompt); the author concluded a retrain on Base v1.0 is needed; another collection says
    preview-3 LoRAs work fine on Base 1 [community, conflicting].
- Ecosystem: Civitai lists 43K+ Anima LoRAs [community/vendor, snippet]; in the local November catalog research
  Anima held 90 of the month's top-300 checkpoints and 62 of the top-300 LoRAs [local]. Derivatives: WAI-Anima
  (15 Apr 2026), AnimaYume v1.5 (Danbooru, e621, Gelbooru, Konachan; 5M pictures to 6 Aug 2026), Anima-2.9B (layers
  28 to 40, 1.7M more samples, July 2026 cutoff, 8x RTX 5080) [community].
- Licence: CircleStone Labs Non-Commercial, also binding derivatives; NVIDIA Open Model License applies as a Cosmos
  derivative; generated outputs may be used commercially; commercial licences from CircleStone [official].

### 2.4 Chroma

- Chroma1-HD: 8.9B, from FLUX.1-schnell, T5-XXL, FLUX VAE, 5M samples curated from 20M, Apache-2.0, "has not been
  aligned with a safety filter"; natural-language prompts [official]. Chroma1-Radiance (pixel space) was still a work
  in progress in late 2025; Chroma2-Kaleidoscope (on FLUX.2 Klein 4B base, chosen for commercial and NSFW freedom)
  appeared 24 Jan 2026 and was still "WIP" in August 2026 [community].
- Trainers: ai-toolkit (Chroma1-Base), diffusion-pipe (`type = 'chroma'`), OneTrainer, SimpleTuner [repo].

### 2.5 Z-Image

- 6.15B single-stream DiT (30 layers, hidden 3840), Qwen3-4B text encoder, Flux VAE; pre-training at 256² then any
  resolution up to the "1k-1.5k range"; a VLM assigns NSFW scores so inappropriate content can be filtered [paper,
  arXiv 2511.22699]. Z-Image (Base) vs Turbo: Base has CFG, negative prompts, 28-50 steps and is fine-tunable;
  Turbo is 8 steps, RL-tuned, not fine-tunable; 512²-2048²; Apache-2.0 [official].
- Z-Image-Edit: the official README still lists its weights as "to be released" while a Tongyi blog says released;
  a guide current to August 2026 lists it as unreleased [community; conflicting].
- Anime: the card claims "intricate anime and stylized illustrations"; the Z-Anime full fine-tune says "natural
  language works best, not tag lists" and is "partially NSFW capable" [official; community].

### 2.6 Qwen-Image 2.1

- 7B DiT (32 layers), Qwen3-VL 8B encoder, 64-channel RGBA VAE at 16x, 2K native (default 2048²), up to 10
  reference pictures, Qwen Research Licence; day-0 ComfyUI (Comfy-Org/Qwen-Image-2.1) [official].
- The model is CFG-distilled: training a LoRA without a de-distillation adapter breaks the distillation, so inference
  then needs CFG; diffusion-pipe trains T2I only [repo]. ai-toolkit uses a new type `qwen_image_2` [community].
- One character LoRA (31 pictures, rank 16, 2,000 steps, 3.5 h on an RTX 4070 with full offload) gave a weak
  likeness and a flat, 1990s-cel look [community]. Old 20B Qwen-Image LoRAs do not transfer [vendor].
- Use in this pipeline: detail correction from official close-ups (the earlier report's recommendation) rather than
  the LoRA target [local; inference].

### 2.7 FLUX.2 Klein and FLUX 3 Image Klein

- FLUX 3 Image Klein (15 Oct 2026): 5.6B image transformer, Qwen3-VL-4B-Instruct encoder (Apache-2.0), an
  autoencoder shipped as `ae.safetensors` whose channel count the card does not give (a search summary tied it to the
  FLUX.2 VAE; not confirmed); base 50 steps, guidance 3.5,
  distilled 16 steps; "train from this base"; LoRA from day one in ai-toolkit and NeMo AutoModel; dataset filters in
  pre-training, targeted post-training against harmful behaviour, red-teaming with an external partner; the reference
  CLI loads an NSFW image classifier; FLUX Kommunity License v1.0 (free commercial use under $5M revenue) [official].
- FLUX.2 VAE: 32 latent channels, 8x, 2x2 patch (128 channels per token) [repo configs; not the official card].
- A Japanese test found FLUX 3 klein "doesn't support NSFW, the same as FLUX.2"; FLUX.2 Klein NSFW comes only from
  community LoRAs [community].
- In the scored Civitai test, FLUX.2 Klein 4B trained on the same 33 pictures did not learn the outfit, added a
  tattoo, ignored the ponytail and duplicated the character at epoch 10 [community].

### 2.8 Krea 2

- 12B dense DiT, Qwen3-VL with multi-layer feature aggregation, Qwen Image VAE; Raw (undistilled, for LoRA training,
  about 52 steps) and Turbo (8 steps); "train on Raw, apply on Turbo" [official; community].
- Licence: commercial use only under $1M yearly revenue (§2.3); §4.2 requires "reasonable and appropriate Content
  Filter measures", naming NSFW and nudity detectors as examples; §4.1(c) forbids circumventing content filters;
  model names must start with "Krea" [official]. The project's catalog already excludes Krea 2 filter-bypass LoRAs
  [local]. A training set with nude pictures sits badly with these terms [inference].

### 2.9 MOSS-Image

- 5B single-stream DiT, 42 blocks, Rectified Flow; frozen Qwen3.5-9B; FLUX.2 VAE (32 ch, 8x, 2x2 patch) with a
  small decoder; Base and SFT share the architecture; Base is the one to fine-tune; Apache-2.0; released 16 Oct 2026
  [official; repo]. An anime-focused version "is in training" and a Turbo anime build is planned (status 4 Nov 2026)
  [community].
- sd-scripts `moss_image_train_network.py` (v0.12.1, 18 Oct 2026): `networks.lora_generic`, LoHa, LoKr; optional
  text-embedder LoRA at a lower LR; reproduce pre-training timesteps with `--timestep_sampling truncated_logit_normal
  --logit_mean -1.09 --logit_std 0.95 --discrete_flow_shift 1.0`; peak 13.2 GB (bf16, text cached), 9.1 GB (ConvRot
  INT8) [repo].
- Character test (16 Nov 2026, 70 pictures, rank 16, 2,000-3,000 steps): name-only prompts often gave another
  character; details weak (missing ahoge, generic eyes) [community]. A finetune author notes the base "doesn't know
  many characters and artists" from Danbooru [community]. The local catalog research found 119 of the month's top-300
  LoRAs were MOSS-Image ones [local].

### 2.10 HiDream

- HiDream-O1-Image: 8B pixel-level unified transformer, "no VAE, no disjoint text encoder", up to 2048², MIT,
  50 steps (Dev 28) [official]. A LoRA author found anime its weak spot (soft, generic) and nudity "surprisingly
  permissive" [community]. Training: ai-toolkit (HiDream I1, O1), musubi-tuner (HiDream-O1) [repo]. No ComfyUI or
  fine-tuning statement on the official page [official].

### 2.11 Lumina-based anime models

- Neta Lumina: Lumina-Image-2.0 fine-tune on over 13M anime pictures, Gemma-2B encoder, 16-ch FLUX VAE, Apache-2.0;
  LoRA tooling only on its roadmap [official]. NetaYume Lumina (duongve) latest build 10 Jan 2026; ai-toolkit LoRAs
  needed key conversion for ComfyUI [community].
- NewBie-image Exp0.1: 3.5B Next-DiT, Gemma3-4B-it + Jina CLIP v2, FLUX.1 VAE, XML prompts, Newbie-NC-1.0 which binds
  LoRAs too [official].
- Illustrious-Lumina v0.03: experimental 2B Lumina fine-tune (April 2025, Apache-2.0) [official].
- duongve, the author of NetaYume and of sd-scripts' Anima trainer, now publishes AnimaYume [community]; the line has
  effectively moved to Anima [inference].

### 2.12 Other 2026 bases seen in trainer lists

ERNIE-Image, Nucleus-Image, Boogu Image, Ideogram 4, Iris-3B, Ming-Image, Mage-Flow, Fibo 2.0, MiniMax-H3-Image appear
in ai-toolkit, diffusion-pipe, musubi-tuner and SimpleTuner lists [repo]. None is anime-focused in the sources read;
not evaluated further [gap].

---

## 3. The criteria, side by side

### 3.1 Anime quality and style range

- Illustrious/NoobAI know Danbooru artist tags natively (20 tags already in the catalog) and have the biggest style
  LoRA library (24 artist and 25 style LoRAs picked locally) [local]. Anima knows artists with `@name`, one per prompt,
  16 picked locally; 62 Anima style looks added [local; official].
- MOSS-Image, Krea 2, Z-Image and Qwen 2.1 reach anime through LoRAs; Qwen 2.1 and HiDream-O1 are weak on anime in
  hands-on tests [community; local].

### 3.2 Booru tags against natural language

- Tags: SDXL family, Anima (tags + NL), Neta Lumina, Pony V7 (special tags + NL) [official].
- Natural language: Z-Image, Qwen 2.1, FLUX, Krea 2, Chroma, HiDream, MOSS (plus JSON boxes) [official].
- The existing captions are tags written from scene data, so tag bases reuse them; NL bases would need a second
  caption writer [local; inference]. Anima wants spaces instead of underscores and accepts a mix [official].

### 3.3 Nudity and anatomy out of the box

- Native: SDXL anime family, Anima (safety tags include `explicit`), Pony V7, Chroma, HiDream-O1 (permissive),
  MOSS-Image (per local notes) [official; community; local].
- Partial or contested: Z-Image (NSFW-scored data; nudity yes, sex needs finetunes), Qwen 2.1 [paper; local; vendor].
- Filtered: FLUX.2 / FLUX 3 Klein; Krea 2 by licence duty [official; community].
- Anatomy: WAI v17 claims hires-fix limb self-correction [community]; Anima hands break, especially with `@artist`
  [community].

### 3.4 Small-detail capacity

| Base | Latent channels | Compression | Notes |
|---|---|---|---|
| SDXL family | 4 | 8x | LoRA attention sits at 16 px and 32 px per token; conv layers reach 8 px only with `conv_dim` [local diagnosis; repo] |
| Pony V7 | old VAE ("outdated") | 8x | small details and faces degrade [official] |
| Anima | 16 (Qwen-Image VAE) | 8x | DiT, so every block works on the same token grid (16 px if the patch is 2x2) [repo; inference] |
| Chroma, Z-Image, Neta Lumina, NewBie | 16 (FLUX VAE) | 8x | [official; paper] |
| Krea 2 | 16 (Qwen Image VAE) | 8x | [official] |
| FLUX.2 Klein, MOSS-Image | 32 (FLUX.2 VAE) | 8x, 2x2 patch | [repo]; FLUX 3 Klein probably the same, unconfirmed |
| Qwen-Image 2.1 | 64 RGBA | 16x | 2K native, so the same bits per pixel as 16 ch at 8x [official; inference] |
| HiDream-O1 | none (pixels) | 1x | 2048² [official] |

- Moving from 4 to 16 latent channels raised reconstruction PSNR from 25.12 to 28.62 dB in the SD3 paper; the Emu
  paper says the 4-channel loss shows most in small objects [paper, via the local report].
- The local diagnosis: in the v1 LoRA 94.8% of the weight change sat at the 32-px level, none at latent resolution;
  ornaments held 0.1-1% of training pixels [local]. A bigger VAE does not fix a data shortage: the report's
  first fix is more close-ups of every element [local].

### 3.5 Back and side views

- Tag bases have direct view tags (`from behind`, `from side`, `from above`, `from below`, `profile`) [inference].
  The Anima preview's text encoder was called "weak", able to make only poses that exist as Danbooru tags
  [community]. In the scored Illustrious test, back views never showed a shoulder tattoo [community].
- NL bases take camera descriptions; Qwen-Image-Edit 2511 and Qwen 2.1 have multiple-angle camera LoRAs [community].
- A LoRA's angle robustness comes mainly from the dataset's angle spread (the v4 plan) [inference; local].

### 3.6 LoRA training maturity

- SDXL: years of practice, every trainer; sd-scripts the reference [repo].
- Anima: sd-scripts (since Feb 2026), diffusion-pipe (author's own), ai-toolkit, SimpleTuner [repo]. Its makers say
  preview LoRAs were disposable; Base v1.0 is the one to train [official; community].
- MOSS: sd-scripts, ai-toolkit, diffusion-pipe, KohakuMossTrainer, GUIs, all since October 2026 [repo; community].
- Qwen 2.1, Krea 2, FLUX 3 Klein: ai-toolkit and others, months old [repo].
- Pony V7: SimpleTuner and diffusion-pipe only [official; repo].

### 3.7 Time and VRAM on one RTX 5090

- SDXL LoRA: the Comfortable test fixture's progress line reads 120/1000 steps in 3:10 at 1.58 s/step (batch 2,
  1024, gradient checkpointing); if it was copied from a real 5090 run, 1,000 steps take about 26 min [local; the
  fixture's origin is not documented]. 2025 community reports on 5090 SDXL training vary from 1 to 5 s/step, with
  slowdowns when VRAM spills [community].
- Anima LoRA: 0.52-0.73 s/step on a 4090 at about 1 MP batch 1; 6.7-20 GB [repo]. A 5090 should be somewhat faster
  [inference].
- MOSS-Image LoRA: 13.2 GB peak in bf16 with the text encoder cached [repo]; 1.1 s/step on a 16 GB card [community].
- Qwen 2.1 LoRA: 2,000 steps in about 3.5 h on an RTX 4070 with full offload [community].
- Krea 2: a rank-32 LoRA at 512 px fits 24 GB in diffusion-pipe [repo].
- At about $0.6 per hour, one to two hours per character LoRA costs roughly $0.6-1.2; 49 heroes about $30-60
  [local price; inference].

### 3.8 ComfyUI support

Native in core: SDXL, Anima, Z-Image, Qwen 2.1, Krea 2, FLUX 3 Klein (day one) [official; local]. MOSS-Image: native
plugin through the Manager, core integration in progress (October); the Comfortable dashboard already loads it with
the `moss_image` text-encoder type [official; local]. Pony V7: workflows and a custom PonyNoise node [official].
HiDream-O1: not stated [official]. ComfyUI's own training nodes burnt SDXL LoRAs and cannot train Anima (ComfyUI 0.46,
measured 2026-11-22) [local].

### 3.9 Licences (non-commercial use of the outputs is what matters here)

Apache-2.0: Z-Image, MOSS-Image, Chroma, Neta Lumina, FLUX.2 klein 4B. MIT: HiDream-O1. CreativeML OpenRAIL-M / Fair
AI PL: Illustrious. Non-commercial models: Anima (outputs commercial OK), Qwen 2.1, NewBie, FLUX.2 klein 9B.
Revenue-capped: Krea 2 ($1M, plus filter duty), FLUX 3 Klein ($5M), Pony V7 ($1M) [official].

### 3.10 Style-LoRA ecosystem

Illustrious ~206K, Pony ~102K, Anima ~43K, NoobAI ~8K LoRAs on Civitai [community/vendor, snippet only]. Buzz-earning
models in one month: 27 Illustrious, 4 Krea 2, 2 Anima, 1 Pony [community, snippet]. Local top-300 counts in
November: Anima 62 LoRAs, MOSS 119 LoRAs [local].

---

## 4. Trainers

- **kohya sd-scripts** main = **v0.13.1 (23 Nov 2026)**: SDXL, SD1/2, SD3, FLUX.1, Lumina, Anima,
  HunyuanImage-2.1, MOSS-Image [repo]. 2026 additions that matter here: LoHa/LoKr for SDXL and Anima (v0.10.2),
  OFTv2 and BOFT (v0.12.0), per-subset timestep offset (v0.12.0, flow models), `truncated_logit_normal` (v0.12.3),
  `--run_control` to watch, sample, save, pause and stop a running training (v0.13.0), replica multi-GPU for Anima and
  MOSS (v0.13.0), `networks/lora_post_hoc_ema.py` (v0.13.1) [repo]. Validation loss on held-out subsets
  (`validation_split`, `--validate_every_n_steps`) works for `sdxl_train_network.py` [repo].
  - **The `sd3` branch is frozen at tag v0.11.0 (12 Jun 2026)**: `git ls-remote` shows the `sd3` head and tag
    v0.11.0 on the same commit b8d1eb0, and GitHub's API dates it 2026-06-12 [local check, repo]. Comfortable's
    `lib/kohya-setup.sh` clones `sd3` by default [local].
  - Post-Hoc EMA: merges the run's saved checkpoints afterwards, no GPU needed; `--beta` (default 0.95) over the last
    quarter, or `--sigma_rel` (start 0.2, try 0.05-0.25) over all checkpoints [repo].
- **musubi-tuner**: Qwen-Image, Z-Image, FLUX.1 Kontext, FLUX.2 dev/klein, Krea 2 (ConvRot INT8), HiDream-O1,
  Kandinsky 5, Ideogram 4 scripts; no SDXL, no Anima [repo].
- **ai-toolkit**: SDXL, SD1.5, FLUX.1/2, FLUX.3 Image Klein, Chroma1-Base, Lumina2, Qwen-Image incl. 2.1, HiDream
  I1/O1, Z-Image variants, Anima, Krea 2 Raw/Turbo, MOSS-Image and many more, plus edit models; no Pony V7 [repo].
- **diffusion-pipe**: SDXL (trains the text encoders, no text caching; `v_pred = true`; kohya LoRA format), Anima
  (`llm_adapter_lr = 0`), Lumina 2, Chroma, HiDream, AuraFlow/Pony V7, Qwen-Image 2.1 (T2I), Z-Image, Krea 2,
  MOSS-Image, FLUX 2; most save ComfyUI-format LoRAs; 2026 log entries through 18 Nov 2026 [repo].
- **OneTrainer**: SDXL, FLUX.1, FLUX.2 dev/klein, Chroma, Qwen Image, Z-Image, Ernie Image, SD3.x and others; LoRA,
  full fine-tune, embeddings; Anima, Krea 2 and HiDream not listed [repo].
- **SimpleTuner**: the widest list (SDXL, AuraFlow, Flux.1/2, Chroma, Qwen, Z-Image, HiDream, Lumina2, Anima, Krea 2,
  Ideogram 4, ...) [repo].
- **ComfyUI core training nodes**: fine for Z-Image and Krea 2 in the dashboard; burnt SDXL; no gradient through
  Anima's attention [local].

---

## 5. The settled questions

### 5.1 Train on a base or on the merge?

- Community guidance: train on the family base for portability; train on one merge if it is the only one you will
  use [community]. A merge can "cook" base-trained LoRAs (WAI v13 over-saturation) [community]. The Illustrious
  family transfers v0.1-trained LoRAs to its merges and to NoobAI better than the reverse [community].
- For this library: train on **Illustrious-XL v0.1**, the root of the Hassaku/Amanatsu lineage, so every hero's LoRA
  is trained on the same base and all of them stack and swap on Amanatsu, WAI and other v0.1-era merges [inference].
  Run one pilot arm trained on **Amanatsu v1.1** itself; if it scores clearly better on Amanatsu in the per-element
  check, switch the whole library to Amanatsu as base (the LoRAs then stay mutually compatible but less portable)
  [inference]. Use Illustrious v2.0 STABLE only if the library moves to v1.x/v2.0 merges or needs 1536 training
  [inference].
- For Anima: train on Anima-Base v1.0, use on Aesthetic / WAI-Anima, and test each target [official; community].

### 5.2 Epsilon or v-prediction?

- v-prediction (NoobAI v-pred) needs zero terminal SNR, Euler, CFG 4-5; it gives wider colour and lighting; LoRAs do
  not cross between eps and v-pred [official; community; paper NAI V3 via earlier notes].
- Amanatsu, Hassaku and WAI are eps [community; inference], so the library is eps: no `--v_parameterization`, no
  `--zero_terminal_snr`, no noise offset [inference; community AnyNoobAI/AnyIllustrious advice]. Comfortable's auto
  v-pred switch (file name contains "vpred") must never trigger on library runs [local].

### 5.3 Train the text encoders on small data?

- SDXL: sd-scripts calls `--network_train_unet_only` highly recommended for SDXL LoRA; the Illustrious authors advise
  against TE tuning without enough data [repo; paper]. Community runs that do train them use a UNet:TE LR ratio of
  about 10:1 [community]. No Illustrious test showed TE training or pivotal tuning restoring small details [earlier
  notes]. Library default: frozen; one optional pilot arm with TE LoRA at 1/10 of the UNet LR, kept only if the
  concept tags (`yue_hair` and the rest) separate better [inference].
- If text-encoder outputs are cached, caption shuffling and tag dropout are silently off [repo, via earlier notes].
- Anima: Qwen3 is always frozen; leave the LLM adapter untrained (card) or at most 5e-5 [official; repo].
  diffusion-pipe suggests the adapter may help with many new concepts on larger data: a later arm, not a default
  [repo].
- MOSS: text-embedder LoRA optional, suggested at 5e-5 [repo].

### 5.4 Resolution above 1024?

- Only Illustrious v1.0+ was trained at 1536; v0.1 lineage (NoobAI, likely Amanatsu) is 1024-class [paper; official;
  inference]. Upscaling 1024-class sources to 1536 adds no real detail [community]. sd-scripts' masked loss works at
  latent resolution and its docs warn small items like earrings train poorly under a mask [repo, via earlier notes].
- Library default for SDXL: train at 1024² area with buckets 512-1536, and give ornaments pixels with close-up
  renders at 1024 rather than 1536 full-body pictures; at inference use region re-render at 1024 px (the addendum's
  measured fix for faces) [local; inference].
- Anima works at 512²-1536²; Z-Image to 2048²; Qwen 2.1 and HiDream-O1 at 2048² [official]. For Anima, 1024 with
  some 1536 buckets for close-ups is in range [inference].

---

## 6. Starting hyperparameters for the primary (SDXL, 150-300 pictures per character)

These are starting points to A/B on the pilot hero, not tested settings. Sources: the Comfortable defaults [local],
the earlier fidelity research (rank, LR and LoCon evidence) [local notes], community recipes [community].

```
script            sdxl_train_network.py   (sd-scripts tag v0.13.1)
base              Illustrious-XL v0.1     (arm B: Amanatsu v1.1)
network           networks.lora  dim 32  alpha 16
network_args      conv_dim=16 conv_alpha=8          # LoCon: conv layers down to the 8-px latent level
                  (arm C: networks.lokr, factor 8, full dimension)
train             --network_train_unet_only         (arm D: TE LoRA at 2e-5)
optimizer         AdamW8bit, lr 2e-4 (arm: 1e-4 and 3e-4), weight decay default
scheduler         cosine, warmup 5% of steps
batch             4 (gradient accumulation 1)
steps             about 30 views per picture: steps = 30 x pictures / 4
                  -> 150 pictures ~1,100 steps; 240 ~1,800; 300 ~2,250
save              every 10% of steps; keep all; pick by the per-element check;
                  then networks/lora_post_hoc_ema.py --sigma_rel 0.2 over all saves
resolution        1024, enable_bucket, min 512, max 1536, bucket_no_upscale
subsets           full/cowboy shots num_repeats 1; close-ups of every element num_repeats 2;
                  nude / partly dressed (adult heroes only) num_repeats 1
captions          shuffle_caption = true, keep_tokens_separator "|||":
                  "<trigger>, <concept tags present> ||| 1girl, solo, view, pose, background ..."
                  no tag dropout on the concept tags; whole-caption dropout 0-0.05
                  rating tag on every caption (general / sensitive / nsfw / explicit)
loss              min_snr_gamma 5 (arm: --debiased_estimation_loss); no noise offset; eps (no v-param)
augmentation      flip_aug OFF (asymmetric accessories), color_aug OFF
precision         bf16 mixed, fp16 save, --sdpa, --cache_latents_to_disk (reused across arms),
                  gradient checkpointing on (try off at batch 4 if it fits 32 GB)
validation        validation_split 0.05 on the full-shot subset, --validate_every_n_steps 200
```

- Why these numbers: the v1 run (rank 16 / alpha 8, LR 1e-4, 1,000 steps at batch 2 on 12 pictures, about 167 views
  each) lost ornaments for data reasons, and step 750 and 1000 looked alike [local]. Illustrious guides use dim 32-64
  with alpha dim/2 at 2.5e-4 to 5e-4 [community, via earlier notes]; 2e-4 sits between. LoCon is in because 94.8% of
  the v1 change sat at the 32-px level and none at latent resolution [local]. 30 views per picture is a mid value for
  datasets of this size [inference].
- Expected cost: about 1-2 h on one RTX 5090 per character, under $1.2 at $0.6/h [inference from the local fixture].

## 7. Starting hyperparameters for the second target (Anima)

```
script            anima_train_network.py  (sd-scripts v0.13.1), networks.lora_anima
base              anima-base-v1.0.safetensors, qwen_3_06b_base, qwen_image_vae, T5 tokenizer files
network           dim 32 alpha 32, lr 3e-5 (card: 2e-5 for rank 32; community up to 1e-4 at alpha 16/16)
                  LLM adapter not trained (no train_llm_adapter); --network_train_unet_only
optimizer         AdamW8bit, cosine, warmup 100
batch / steps     4; about 30 views per picture as above; save every 10%; Post-Hoc EMA as above
timesteps         --timestep_sampling sigmoid, --discrete_flow_shift 1.0 (defaults; shift 3 is an arm)
resolution        1024, buckets 512-1536
precision         bf16 only (no fp16, no fp8 DiT), --cache_latents --cache_text_encoder_outputs
                  (caption dropout still works with the cache on Anima)
captions          lowercase tags with spaces, Anima order (quality/meta/year/safety, 1girl, character,
                  series, general), safety tag on every picture, plus one or two plain sentences
```

## 8. What the Comfortable trainer needs to change

1. `lib/kohya-setup.sh`: `REF="${KOHYA_REF:-sd3}"` installs v0.11.0 of 12 Jun 2026. Pin the tag `v0.13.1` on main
   (Post-Hoc EMA, run control, OFTv2/BOFT, MOSS, Anima fixes) [local; repo].
2. `kohya.py command()`: alpha is hard-wired to rank/2 and the module to `networks.lora`; expose module
   (`networks.lora`, `networks.lokr`, `networks.loha`, optionally LyCORIS), `network_args` (`conv_dim`,
   `conv_alpha`, dropout), optimizer (AdamW8bit and others), loss switch (min-SNR or debiased), TE LR, validation
   options, `--save_every_n_steps` by default, and `--run_control` so the dashboard can sample, pause and stop
   [local; repo].
3. `kohya.py dataset_toml()`: one subset with `num_repeats = 1`; add several subsets with their own repeats and
   resolution, `shuffle_caption`, `keep_tokens` / `keep_tokens_separator`, `caption_dropout_rate`, `flip_aug = false`
   stated explicitly, and `validation_split` [local; repo].
4. `trainer.py`: uploads are resized to about 1024² and centre-cropped by `fit()`; the pipeline should write PNG +
   caption straight into the dataset folder at render size and let bucketing work; replace the 15-40-picture hint with
   a "character library, 150-300 pictures" preset [local].
5. Add an Anima engine next to the SDXL one (`anima_train_network.py`, settings in section 7) and mark
   `FAMILIES["anima"]` trainable through kohya, never through ComfyUI's nodes [local; repo].
6. After a run: Post-Hoc EMA merge, write a JSON record (base, hashes, settings, checkpoints) for the automatic
   evaluator, then a ComfyUI evaluation pass on Amanatsu per checkpoint [repo; inference].
7. Queue: one job at a time on one GPU for 49 heroes; cache latents to disk once per dataset so arms reuse them
   [local; inference].

## 9. Adult gate (where nude training images touch the base choice)

- Nude or partly dressed training images are for heroes who are adults and look adult; the human review step must
  confirm that per hero and per picture before training [task rule].
- Base-specific risks: WAI v17 ships prompts to "age up" the default character, a sign that these anime bases default
  young [community]; Anima drew a character younger in img2img [community]. The automatic evaluator should therefore
  include an age-appearance check on every nude or partly dressed sample and fail the checkpoint on any picture that
  reads as young, as the scored Civitai test did [community; inference].
- Captions: no youth tags; adult tags only where accurate; rating tags on every picture; youth-related tags in the
  generation negatives [inference].

## 10. Open questions

1. No controlled ornament-level comparison of SDXL, Anima and MOSS on one dataset exists; the pilot A/B on the Yue
   v4 set has to answer it.
2. Amanatsu's exact base (v0.1 era assumed) and WAI v17's lineage (v0.1 or 1.x) are not confirmed by their authors.
3. SDXL step time on the 5090 with the new settings (batch 4, LoCon dim 32) has not been measured.
4. Do Anima-Base v1.0 LoRAs fire reliably on Anima-Aesthetic and WAI-Anima? Reports conflict.
5. Does a TE LoRA or pivotal tuning improve separation of `yue_hair` / `yue_dress` on Illustrious? No evidence found.
6. Does Anima's "younger" drift persist in a LoRA trained on adult renders?
7. When does MOSS-Image's anime model ship, and does it know Danbooru characters?
8. Not run because the shared search budget ran out: Anima-Turbo release date and the Comfy Org co-development claim;
   a primary check of Amanatsu's licence; a re-check of NoobAI's licence terms.

## 11. Claims relied on without confirmation at a primary source

- Civitai counts (Illustrious ~206K, Pony ~102K, Anima ~43K, NoobAI ~8K LoRAs) and the 31 Oct 2026 sample
  (Illustrious 61.9% of images, 26.8% of LoRAs): search snippets; the pages answered 403.
- Anima-Base v1.0 release in May 2026 (one source says 15 May): secondary sources.
- Cosmos-Predict2 / Anima patch size 2x2 (16 px tokens): not stated in the documents read.
- Amanatsu is epsilon-prediction and of the Illustrious v0.1 era: a commenter and lineage inference.
- WAI v17 as an "Illustrious 1.x merge": a commercial guide.
- FLUX 3 Image Klein produces no nudity: one community test; BFL only describes filters.
- MOSS-Image "uncensored", Krea 2 base "refuses explicit", Z-Image "nudity yes, sex needs finetunes": local catalog
  notes, not re-verified.
- Qwen 2.1 nudity: vendor test against local notes.
- SDXL 1.58 s/step on the 5090: a test fixture in the repo, origin not documented.
- FLUX.2 klein release 15 Jan 2026: a Vercel page.
- Pony V7 public by 26 Oct 2025: a comment date.
- The AuraFlow VAE being the SDXL one: my recollection; the Pony card only says "outdated".
- FLUX 3 Image Klein's autoencoder being the 32-channel FLUX.2 VAE: a search summary; the card gives no details.
- `keep_tokens_separator` behaviour (prefix kept fixed, not shuffled or dropped): from the earlier notes' reading of
  `library/args.py` and `config_README-en.md`, not re-read this session.

---

## Sources

Model makers and repositories
- Anima model card: https://huggingface.co/circlestone-labs/Anima
- Anima sd-scripts discussion (Feb 2026): https://huggingface.co/circlestone-labs/Anima/discussions/35
- sd-scripts README and releases: https://github.com/kohya-ss/sd-scripts , https://github.com/kohya-ss/sd-scripts/releases
- sd-scripts Anima doc: https://github.com/kohya-ss/sd-scripts/blob/main/docs/anima_train_network.md
- sd-scripts MOSS doc: https://github.com/kohya-ss/sd-scripts/blob/main/docs/moss_image_train_network.md
- sd-scripts Post-Hoc EMA doc: https://github.com/kohya-ss/sd-scripts/blob/main/docs/lora_post_hoc_ema.md
- sd-scripts validation doc: https://github.com/kohya-ss/sd-scripts/blob/main/docs/validation.md
- sd-scripts docs index: https://github.com/kohya-ss/sd-scripts/tree/main/docs
- musubi-tuner: https://github.com/kohya-ss/musubi-tuner
- ai-toolkit: https://github.com/ostris/ai-toolkit
- diffusion-pipe and its model doc: https://github.com/tdrussell/diffusion-pipe , https://github.com/tdrussell/diffusion-pipe/blob/main/docs/supported_models.md
- OneTrainer: https://github.com/Nerogar/OneTrainer
- SimpleTuner: https://github.com/bghira/SimpleTuner
- Illustrious site: https://illustriousxl.org/ ; v2.0 card: https://huggingface.co/OnomaAIResearch/Illustrious-XL-v2.0 ; v0.1 card: https://huggingface.co/OnomaAIResearch/Illustrious-xl-early-release-v0 ; sponsor page: https://www.illustrious-xl.ai/sponsor
- Illustrious paper: https://arxiv.org/abs/2409.19946 (via the earlier notes and https://www.alphaxiv.org/abs/2409.19946.md)
- Illustrious-Lumina: https://huggingface.co/OnomaAIResearch/Illustrious-Lumina-v0.03
- Pony V7 card: https://huggingface.co/purplesmartai/pony-v7-base
- Chroma1-HD: https://huggingface.co/lodestones/Chroma1-HD
- Z-Image card and paper: https://huggingface.co/Tongyi-MAI/Z-Image , https://arxiv.org/html/2511.22699v2
- Qwen-Image 2.1: https://github.com/QwenLM/Qwen-Image-2.1
- FLUX 3 Image Klein: https://bfl.ai/blog/flux-3-image-klein , https://huggingface.co/black-forest-labs/flux-3-image-klein-base
- Krea 2: https://www.krea.ai/krea-2-open-source , licence https://krea.ai/krea-2-licensing
- MOSS-Image: https://openmoss.ai/MOSS-Image/
- HiDream-O1-Image: https://github.com/HiDream-ai/HiDream-O1-Image
- Neta Lumina: https://huggingface.co/neta-art/Neta-Lumina ; NewBie: https://huggingface.co/NewBie-AI/NewBie-image-Exp0.1

Community, vendor and news
- WAI v17 review: https://lilting.ch/en/articles/wai-illustrious-v17-review
- WAI-Anima vs WAI-Illustrious: https://lilting.ch/en/articles/wai-anima-anima-ecosystem-evolution
- Anima Base v1.0 vs preview3 LoRA test: https://lilting.ch/en/articles/anima-base-v1-preview3-compare-lora-compat
- Anima preview hands-on: https://lilting.ch/en/articles/anima-2b-anime-image-generation
- Anima 12 GB character LoRA guide: https://note.com/sepiablue/n/nf6cb2520d2a2
- 75 LoRAs on Anima: https://note.com/cute_agapan9087/n/n3f6fdf54cc3e
- Anima checkpoint ranking (June 2026): https://note.com/nifty_laelia5468/n/n6e5fd013c691
- Anima-2.9B: https://comfyui-wiki.com/en/news/2026-08-12-anima-2-9b
- Civitai Anima ecosystem (403, snippet): https://civitai.com/ecosystems/anima
- Civitai usage article (403, snippet): https://civitai.com/articles/37827/what-civitai-publishes-vs-what-people-actually-use
- Civitai Anima vs Illustrious LoRA article (snippet): https://civitai.com/articles/32635
- Scored single-character test, Illustrious v0.1 vs FLUX.2 Klein 4B: https://civarchive.com/articles/37590
- Amanatsu v1.1: https://civarchive.com/models/1325426?modelVersionId=1496755
- AnyIllustrious-XL for LoRA training: https://civarchive.com/models/823108
- Illustrious-family NSFW model guide (commercial): https://offlinecreator.com/civitai/illustrious-xl-nsfw-models-2026
- 2026 anime checkpoint guide: https://insiderllm.com/guides/best-anime-stylized-checkpoints-local-image-generation/
- Qwen 2.1 character LoRA (ai-toolkit): https://note.com/sepiablue/n/n9372886b9e5d
- Qwen 2.1 NSFW and licence (vendor): https://spicyapi.ai/blog/qwen-image-2-1-lora-open-weights-nsfw
- MOSS character LoRA: https://lilting.ch/en/articles/moss-image-kana-lora-evo-x2-rocm
- MOSS status: https://sumus.im/blog/moss-image
- HiDream-O1 LoRA: https://kotonia.ai/en/articles/hidream-o1-lora-why
- FLUX 3 Klein news: https://the-decoder.com/black-forest-labs-open-weights-image-model-flux-3-image-klein-runs-on-consumer-gpus-with-just-8-gb-of-vram/
- FLUX 3 klein NSFW test: https://note.com/kou_nak/n/n4197dce359c2
- Z-Anime: https://huggingface.co/SeeSee21/Z-Anime
- Z-Image Base news: https://comfyui-wiki.com/en/news/2026-01-28-alibaba-z-image-base-release
- Chroma2-Kaleidoscope: https://huggingface.co/lodestones/Chroma2-Kaleidoscope
- RTX 5090 SDXL training reports (2025): https://github.com/bmaltais/kohya_ss/issues/3332

Local
- `E:\Projects\comfortable-vastai\dashboard\comfortable\kohya.py`, `trainer.py`, `serene.py`; `lib\kohya-setup.sh`;
  `tests\test_serene.py` (progress-line fixture)
- `E:\Projects\comfortable-vastai\docs\model-research-2026-11.md` (catalog research, 2026-11-08)
- `E:\Projects\comfortable-vastai\reports\Few image character LoRA detail fidelity.md` and
  `research_notes\Few image character LoRA detail fidelity\training_fixes.md`
- `E:\Projects\comfortable-vastai\research_notes\Automatic character LoRA pipeline\00_local_evidence.md`
- `E:\Database\Yue\yue_aov_v2\caption_guide.md` and v3 caption files
- `git ls-remote` / `gh api` on kohya-ss/sd-scripts (2026-11-26): `sd3` head = tag v0.11.0, dated 2026-06-12
