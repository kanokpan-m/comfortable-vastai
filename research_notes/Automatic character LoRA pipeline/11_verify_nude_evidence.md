# 11 Verify: does clothing-state data keep outfits out of a character LoRA?

Research notes for the automatic character LoRA pipeline, written 2026-11-26. Task: find direct evidence for the
planned technique (for heroes a person has cleared as adult and adult-looking only: nude or partly dressed training
pictures, so the outfit is carried by its own tag and not baked into `<hero>`), plus papers on identity and clothing
separation, evidence on swappable hair tokens, Koikatsu / Daz3D guides, and reverse leakage (a LoRA that starts
drawing nudity or missing garments by default). Research and reading only; nothing was trained, generated or rented.

Evidence labels (same as 02): **[paper]** · **[official]** model card, docs or the data source itself ·
**[repo]** README or code · **[community]** articles, cards, forum posts · **[local]** this project's files ·
**[inference]** my reasoning, untested. Added here: **measured** (a number from a controlled comparison) versus
**anecdote** (a practitioner's report without a comparison). *snippet* = known only from a search-engine summary,
page not opened.

Limits of this pass (they shape the gaps below):
- reddit.com is blocked for both the search tool and the fetcher; the redlib mirrors in results did not resolve.
  Reddit content below comes only from search summaries.
- Bilibili returns a captcha page to the fetcher (www, m., and the opus API all failed), so the Chinese notes are
  snippet-only. No relevant Zhihu or LiblibAI page surfaced in six Chinese queries.
- Civitai returns 403; articles were read through civarchive.com where a mirror existed (1753, 2346, 4, 8370, 12229,
  23479, 32524). Civitai 6990 and 29347 mirrors returned 404; tensor.art returned 403.
- The search tool declined about five queries whose wording centred on nude training data, so coverage of
  practitioner write-ups on exactly this topic is thinner than the topic deserves. Neutral rewordings were used where
  possible.

---

## 0. The answer in one screen

1. **No measurement exists.** After a wider search than 02 and 07 (English, Japanese, Chinese; Civitai mirrors,
   note.com, Zenn, Yahoo Chiebukuro, rentry, Hugging Face, arXiv), no source compares a character LoRA trained with
   and without nude or partly dressed pictures, and none reports an outfit-leak rate. 02's finding stands
   (`02_concept_separation.md:344-347`, `:623-624`).
2. **Practice is older and wider than 07 found.** 07 called okingjo's 2023 Genshin/Honkai LoRAs the only precedent
   (`07_prior_art.md:255`). Also found: the Japanese 3D-source tradition trained identity on **all-nude** captures
   with the nudity tagged (Honey Select 2, 2023; Koikatsu compilations, 2023; a 38-character Koikatsu project, 2024),
   with outfits supplied by prompt afterwards; an SD-era OC log that freed outfits by adding underwear and swimwear
   pictures (three were "enough", 2023); a 2026 Japanese Q&A answer recommending a nude or underwear LoRA because
   dressing from undressed is easier; a 2023 Bilibili note that used nude-tagged pictures to absorb residual swimsuit
   straps in an outfit LoRA. All are **anecdote**; none shows a before/after.
3. **One experienced Illustrious/Pony trainer says the problem is mostly an SD 1.5 one**: on SD 1.5, one-outfit
   characters were hard to undress, which is why light or no clothing went into datasets; Pony/Illustrious "doesn't
   really have this issue"; but official swimwear or underwear designs should still be included (NanashiAnon, 2025,
   updated 2026). Other 2026 Illustrious-family reports still describe outfit lock-in. So the need for nude data on
   Illustrious is **unsettled**, not shown.
4. **The strongest support is indirect.** Contrast data works where it was measured, in neighbouring settings:
   clothing-changed synthetic pictures of the same people raised clothes-changing re-ID top-1 by up to 11.3% on PRCC
   (DLCR, WACV 2025); pasting segmented subjects together cut identity mixing in SDXL LoRA training (MuDI, NeurIPS
   2024: D&C-DS 0.371 DreamBooth, 0.432 Cut-Mix, 0.637 MuDI); masked degradation of the unwanted region reduced
   "semantic pollution" when a hair component is grafted onto another person (MagicTailor, IJCAI 2025, SD 2.1).
   kohya's own docs state the mechanism: with an identifier and no captions, clothes, hairstyle and background bind to
   the identifier and the clothes cannot be changed by prompt; with captions the character is expected to separate
   (`docs/train_README-ja.md:36,40`). None of these measures nude data in a character LoRA.
5. **Clothed contrast already clears the only numeric rule found.** A 2023 guide wants an item missing from at least
   a quarter of the pictures if the character must be drawable without it (FinalEclipse). In the planned Yue mix,
   blocks D1 + D2 (other skins, head swaps) alone put the dress-free share of identity pictures at about 29% (23 of
   80 points; about 34% once block C is dropped for a hero the gate does not clear), and with block C at about 44%
   (35 of 80) (`02_concept_separation.md:406-414`) **[inference from local numbers]**. Nude data is therefore an extra, not the only lever, which fits the adult gate.
6. **Reverse leakage: no LoRA-level report found, one measured dose-response at pretraining scale.** Training the
   same text-to-image model on corpora with 0% to 9.6% unsafe images raised unsafe outputs under adversarial prompts
   from 16.6% to 26.4%, saturating, set by the proportion not the count ("No Safe Dose", arXiv 2605.28137). Mitigations
   people use (tag the body state, rating tags, keep the share small, negatives at inference) are anecdote or
   base-model-level: Illustrious reports that rating tokens give simple control and never drops "provocative or
   specific" tokens (arXiv 2409.19946, Sec. 3.2, App. A.8). The plan's T2 / T3 / T9 cells do not yet test the reverse
   direction; one cell should (section 7).
7. **Hair tokens: feasible in research, unprecedented in LoRA practice.** MagicTailor grafts a person's hair from
   other images with measured gains (DINO 0.813 vs DreamBooth 0.798; code Apache-2.0, default base SD 2.1). ComposeMe
   (Snap, FLUX.1-dev) gives face, hair and clothing separate token groups with per-attribute metrics; its
   cross-reference ablation is qualitative. A 2026 hairstyle-transfer paper names "identity leakage in hairstyle" as
   the core failure. No community LoRA with a hair token swapped between characters was found; one Anima test kept
   hairstyle tags out of the trigger and got hair-down on request once.
8. **Daz3D: nothing.** No guide on training character LoRAs from Daz renders with clothing states, cameras or render
   look was found in six queries; Daz forum threads only debate the EULA. **Koikatsu / HS2: cameras and render-look
   fixes documented; per-slot clothing states (on / half / off) as separate outfit tags: still no source.**

---

## 1. What is measured (all of it, and how far it transfers)

| Source | Setting | What was compared | Numbers | Transfer to this plan |
|---|---|---|---|---|
| DLCR, WACV 2025 ([arXiv 2411.07205](https://arxiv.org/abs/2411.07205), [code](https://github.com/CroitoruAlin/dlcr)) **[paper]** | Clothes-changing person re-ID (discriminative) | Training with and without diffusion-inpainted clothing-changed pictures of the same identities (about 10x clothing variety, 2.1M generated images, five benchmarks) | Up to +11.3% top-1 on PRCC with CAL (baseline numbers not read; listing via [MLAnthology](https://mlanthology.org/wacv/2025/siddiqui2025wacv-dlcr)) | Same principle (counterfactual clothing on a fixed identity weakens the clothing cue), different model class. Supports head swaps and other skins more than nude data |
| MuDI, NeurIPS 2024 ([arXiv 2404.04243](https://arxiv.org/html/2404.04243v3), [code](https://github.com/agwmon/MuDI), no licence file) **[paper]** | SDXL, LoRA rank 32, U-Net only, DreamBooth + prior preservation | Seg-Mix: segmented subjects pasted together on a blank canvas, probability 0.3, fixed prompt | D&C-DS 0.371 DreamBooth / 0.432 Cut-Mix / 0.637 MuDI; D&C-DINO 0.388 / 0.460 / 0.610; human preference over 70% | Closest measured analogue to the planned head swaps and outfit-on-other-heads: composed, segmented contrast reduces attribute leakage between concepts in an SDXL LoRA |
| MagicTailor, IJCAI 2025 ([arXiv 2410.13370](https://arxiv.org/html/2410.13370v3), [code](https://github.com/Correr-Zhou/MagicTailor), Apache-2.0) **[paper] [repo]** | SD 2.1 base by default (`train.py:222` default `stabilityai/stable-diffusion-2-1-base`); SD 1.5 and SDXL shown only qualitatively | Component swap (examples: person + hair) against TI, DreamBooth, Custom Diffusion, Break-A-Scene, CLiC; 23 pairs, 138 images | CLIP-I 0.854 / DINO 0.813 / DreamSim 0.279 vs DreamBooth 0.841 / 0.798 / 0.323; ablation: no DM-Deg, no DS-Bal 0.837 / 0.798 / 0.317, CLIP-T falls 0.275 to 0.270 with both; user study identity fidelity 57.9% vs 14.7% DreamBooth | Measured evidence that a hair concept learned from one person drags that person along ("semantic pollution") unless the rest of the image is degraded; masks from Grounded-SAM (README line 86) |
| DisenBooth, ICLR 2024 ([arXiv 2305.03374](https://arxiv.org/html/2305.03374), [code](https://github.com/forchchch/DisenBooth), no licence file) **[paper]** | SD 2.1 | Identity-preserved text embedding plus per-image identity-irrelevant visual embedding | DreamBench DINO 0.675 vs DreamBooth 0.685, CLIP-T 0.330 vs 0.319; human identity rank 1.37 vs 2.20 | Separates background and pose, not clothing (clothing never discussed) |
| No Safe Dose, arXiv 2605.28137 (May 2026, v2 Nov 2026) **[paper]** | Same T2I model pretrained on 100K to 8M images with 0% to 9.6% unsafe; 10,000 generations per model, four judges | Share of unsafe training images vs unsafe output rate under adversarial prompts | 16.6% at 0% to 26.4% at 9.6%, saturating; the proportion matters, not the count; filtering leaves a 13.6% floor; fine-tuning on safe data erodes curation by 8.7 points | Reverse leakage at pretraining scale only; suggests the nude share, not the nude count, sets the default rate [inference] |
| StoryMaker ([arXiv 2409.12576](https://arxiv.org/html/2409.12576), [code](https://github.com/FireRedTeam/StoryMaker)) **[paper]** | SDXL encoder (ArcFace face + CLIP character crop) | Clothing swap by feeding a clothing image in place of the character image | Qualitative only: the authors conclude the character embedding contains clothing information | Learned identity representations absorb clothing unless trained apart |
| ComposeMe, Snap 2025 ([arXiv 2509.18092](https://arxiv.org/html/2509.18092v2), [project](https://snap-research.github.io/composeme/)) **[paper]** | FLUX.1-dev, frozen; decoupled attention | Separate token groups for face (Omni-ID), hair (CLIP-L), clothing (SigLIP-L); cross-reference training (each attribute from a different picture of the same subject) | FaceNet 0.687 multi-attribute; hair CLIP on FaRL-segmented hair; clothing CLIP on segmented clothing; the cross-reference ablation is qualitative | Metric template for per-attribute scoring; no code found; not SDXL |
| Illustrious, arXiv 2409.19946 **[paper]** | SDXL Danbooru base | Rating slot in the tag schema; "No Dropout Token" for provocative or specific tokens | Claim, not a table: rating tokens give simple control; prompting `general` helps (App. A.8) | Base-level support for rating tags on every caption and for never dropping body-state tags |
| kohya sd-scripts docs ([train_README-ja.md](https://github.com/kohya-ss/sd-scripts/blob/main/docs/train_README-ja.md), file last changed 2026-06-11, commit b1f32e58) **[official]** | DreamBooth / LoRA | Identifier method vs caption method; regularisation | Not measured. Line 36: identifier method binds hairstyle, clothes and background to the identifier, so clothes may not change by prompt. Line 40: captioning each picture's clothes is expected to separate character from the rest. Line 89: without regularisation, `shs 1girl` makes plain `1girl` look like the character | The mechanism the plan relies on, stated by the trainer's author as an expectation |

Not found anywhere: a character-LoRA ablation with and without unclothed pictures; an outfit-leak rate on nude or
other-outfit prompts; a reverse-leak rate on clothed prompts after nude data was added.

---

## 2. Community reports on outfit lock-in and clothing-state data (anecdote)

### 2.1 Unclothed, underwear or swimsuit pictures added to free the outfit

- **okingjo, 2023 (SD 1.5, Anything V3, kohya)** **[repo]**: Kokomi set of 149 = 4 nude illustrations (stated: so the
  AI knows the costume is removable), 85 illustrations, 30 nude and 30 clothed 360-degree snapshots of the game model
  (README lines 19-23); adult Raiden Mei set of 96 = 36 illustrations (3 in other costumes), 30 clothed and 30 nude
  snapshots, the latter stated as making the costume removable or replaceable (lines 50-56); two-phase LR, 20 repeats.
  The "results" section is sample pictures only. Model repo created 2023-02-26, last modified 2023-06-04.
  ([README](https://huggingface.co/okingjo/Single-identifier_LORA_Model/raw/main/README.md))
- **duskydreams, "OC LoRA Part 3 – ControlNet Augmentation", 2023-09-28** **[community]**: a small-dataset OC whose
  torso and headwear were overtrained; underwear and swimwear versions were generated with multi-ControlNet; the
  author reports that **three** such pictures made the LoRA flexible enough for clothing changes, suspects the
  clothing must expose at least shoulders and arms to become removable, and blames missing full-body unclothed views
  for the LoRA not understanding proportions. Folders: alternative-outfit set at 5 repeats with an `alternativeoutfit`
  tag, main set at 10 with `generaloutfit`. Weight 0.5-0.6 needed; torso overfitting remained. Base not stated (2023,
  SD 1.5 merges used for augmentation). ([civarchive](https://civarchive.com/articles/2346))
- **NanashiAnon, Civitai 8370, 2025-04-04, updated 2026-05-31 (Pony, later Illustrious)** **[community]**: SD 1.5
  characters trained on one outfit were hard to get out of it, so light or no clothing went into datasets; Pony and
  Illustrious do not really have that problem, so NSFW capability is not a goal unless training SD 1.5; official
  swimwear or underwear designs should be included where they exist, a few pictures are enough and they help body
  shape. Caption blocks: body block plus one block per outfit. ([civarchive](https://civarchive.com/articles/8370))
- **Yahoo Chiebukuro, 2026-01-26/27 (a PixAI-trained LoRA; base not stated)** **[community]**: asker's LoRA keeps costume A when
  prompted for B. Best answer: make a nude or underwear-state LoRA, because dressing from an undressed state works
  comparatively well and outfit-included LoRAs mostly fail unless the new outfit is strong (a sailor uniform sometimes
  works). Second answer: a LoRA binds costumes to the character whatever the triggers; prompting cannot fix it; lower
  the weight (which weakens everything) or train a costume-B LoRA.
  ([Q&A](https://detail.chiebukuro.yahoo.co.jp/qa/question_detail/q11324696081))
- **ReroWintermoon, Bilibili, 2023-10-26, "練衣服lora的小笔记"** *snippet* **[community]**: for an **outfit** LoRA, the
  hard part is not learning the head (colour blocks over faces, crops with `head out of frame`; too many blocks can be
  overfit); for swimsuits whose straps kept residue, lower-body pictures tagged `completely nude` were added so the
  model treats "nude" as a garment state of its own, which absorbed the residue and avoided head contamination.
  ([page](https://www.bilibili.com/opus/856648084968439841), captcha; content from two search summaries)
- **r/civitai, 2025-04-22** *snippet* **[community]**: a reply holds that anything present in every training picture,
  such as one outfit, is absorbed at least partly whatever the settings or tags; the fix is a dataset with other
  outfits, or inpainting the outfit with the LoRA off.
- **Neptunia LoRA (SD 1.5)** **[community, from 02]**: separate identity and dress tokens, very limited NSFW data,
  nude results may still show outfit elements (`02_concept_separation.md:345-346`, `:606-607`).
- **Counter-practice: an outfit-swap consensus without nude data.** Guides from 2025-2026 put alternative outfits,
  outfit tags and per-outfit triggers first (Zenn Illustrious guide, 2026-06-26: keep clothing tags, mix several
  outfits so the character's own features separate, which makes changing or removing clothes easier
  ([Zenn](https://zenn.dev/bananaotoko/articles/3ec0f02e900725)); Civitai 12229, 2025-03-06: tag outfit pieces so
  they stay out of the default look, remove them later by negative ([civarchive](https://civarchive.com/articles/12229));
  loradataset.com, 2026-09-15: untagged outfit "bakes to the trigger", fix by tags or outfit diversity
  ([page](https://loradataset.com/blog/anime-lora-dataset-wd14-danbooru-pony)); modl guide: different outfits
  prevent one baked look ([page](https://modl.run/guides/train-character-lora/))). None measured.

### 2.2 Numeric rules of thumb found

| Rule | Source | Status |
|---|---|---|
| An outfit or accessory should be in at least a quarter of the pictures to be learned, and missing from at least a quarter if the character must be drawable without it | FinalEclipse, Civitai 1753, 2023-08-14 (furry, two unnamed anime / e621 bases) ([civarchive](https://civarchive.com/articles/1753)) **[community]** | Only explicit share found; anecdotal |
| Three underwear or swimwear pictures made a tiny OC dataset outfit-flexible | duskydreams 2023 (above) | Single case |
| About half of each costume's 3D snapshots nude (15-30 of 30-60) | okingjo 2023 | Practice, no result |
| "A few" official swimwear / underwear pictures | NanashiAnon 2025 | Opinion |
| Mannequin and unworn-clothing pictures work for clothing LoRAs, tagged `mannequin` with no `1girl`/`1boy` | NanashiAnon, Civitai 32524, 2026-07-13 (Illustrious) ([civarchive](https://civarchive.com/articles/32524)) **[community]** | Supports block F2; anecdote |

### 2.3 What the community does **not** report

- No before/after grid of the same character with and without unclothed pictures, on any base.
- No outfit-leak rates. The only rate-like results near this topic are a small Anima multi-character test (outfit
  went to whoever stood foreground-right in 12 of 12 outputs) ([lilting.ch](https://lilting.ch/en/articles/anima-4char-outfit-owner-prompt))
  and single-seed weight sweeps ([lilting.ch](https://lilting.ch/en/articles/anima-kanachan-lora-bleed-weight-sweep)),
  both about multi-character bleed, not nude data.

---

## 3. Papers on separating identity from clothing and attributes

| Paper | Mechanism | Base, code | Measured effect | Use here |
|---|---|---|---|---|
| DLCR (WACV 2025) | Diffusion inpainting changes only clothing on the same identities, prompts from an LLM | Re-ID models; [code](https://github.com/CroitoruAlin/dlcr) | Up to +11.3% top-1 PRCC | Evidence that counterfactual clothing data weakens a clothing shortcut (section 1) |
| MuDI (NeurIPS 2024) | Seg-Mix augmentation | **SDXL LoRA**; code | D&C-DS 0.371 → 0.637 | Pattern for head swaps / outfit on other heads |
| MagicTailor (IJCAI 2025) | Dynamic masked degradation + dual-stream balancing; placeholders `<v0>` concept, `<v1>` component | SD 2.1 (SDXL qualitative); Apache-2.0 | DINO 0.813 vs 0.798 DreamBooth | Hair or ornament as a component token; noise outside the mask during training |
| DisenBooth (ICLR 2024) | Identity text embedding + per-image irrelevant visual embedding | SD 2.1; code | DINO 0.675 / CLIP-T 0.330 | Idea only; clothing not treated |
| ADI (CVPR 2024, [arXiv 2311.15841](https://arxiv.org/abs/2311.15841)) | Gradient invariance from constructed sample triples masks updates of irrelevant channels | Base and numbers not read | Claims gains on ActionBench | Contrast-triple idea (same concept, different wearer) |
| StoryMaker (2024) | Face + character-crop encoders, mask-supervised attention | SDXL; code | Qualitative clothing swap | Shows clothing inside identity embeddings |
| ComposeMe (2025) | Attribute-specific token groups; cross-reference training | FLUX.1-dev; no code found | Per-attribute metrics; qualitative ablation | Metric design for hair and clothing leak |
| Parts2Whole (2024, [arXiv 2404.15267](https://arxiv.org/pdf/2404.15267)) | Separate references for face, hair, clothes, shoes with subject masks | SD-family at 512 (project page); code not confirmed | Not read | Encoder route, not LoRA |
| Wardrobe Polyptych LoRA (2025, [arXiv 2507.10217](https://arxiv.org/abs/2507.10217)) | LoRA conditioned on a "wardrobe" polyptych, selective subject region loss | Base not stated on abstract page | Claims only | Not usable as is |
| Decoupled Guidance (2026, [arXiv 2607.00766](https://arxiv.org/abs/2607.00766)) | Subject and context in two guidance streams; swapping the subject token for a generic one shows "conditioning entanglement" | Plug-in, DiTs included | No numbers on abstract page | Inference-side idea |
| TokenVerse (2025, [arXiv 2501.12224](https://arxiv.org/abs/2501.12224)) | One modulation direction per word, combinable across images | DiT; no SDXL | No numbers on abstract page | Not for SDXL |
| LyCORIS study ([arXiv 2309.14859](https://arxiv.org/html/2309.14859v2)) | Caption study and outfit sub-class tokens (from 02) | SD 1.5 | Attention-only LoRA/LoKr was not enough to learn an outfit's appearance (search summary of the paper) | Train the conv / FF blocks too (the plan already trains the U-Net broadly) |
| Magic Clothing (2024, [arXiv 2404.09512](https://arxiv.org/html/2404.09512)) | Garment extractor; MP-LPIPS metric | SD 1.5 | Garment fidelity metric | Metric idea only |

What is missing in the literature: no paper trains a subject token with paired clothed / unclothed pictures and
measures whether the outfit leaves the subject token. The nearest designs separate identity from clothing with
encoders or masks, not with unclothed data.

---

## 4. Separate hair tokens that can be swapped

- **Research, measured:** MagicTailor (above) is the only tuning-based method found that learns a person and a hair
  component as two tokens from separate images and recombines them, with measured gains and an explicit failure name
  (the component's owner leaks into the person). Hairstyle transfer papers name the same failure: "The Devil Is in
  the Leakage" (ACM MM 2026, [arXiv 2607.11281](https://arxiv.org/abs/2607.11281)) says reference hair features keep
  the reference identity and pose and adds an adversarial term to suppress identity predictability (numbers not read);
  HairFusion ([arXiv 2408.16450](https://arxiv.org/abs/2408.16450)) uses a hair-agnostic input to keep the source
  identity. ComposeMe scores hair with CLIP on FaRL-segmented hair.
- **Base-model knowledge:** Danbooru counts on 2026-11-26: `alternate_hairstyle` 149,957 posts, `hair_down` 45,549
  ([tags API](https://danbooru.donmai.us/tags.json?search[name_comma]=alternate_hairstyle,hair_down)) **[official
  data]**. Danbooru-trained bases have seen many characters with non-default hair, so a hairstyle tag that is not the
  identity is a familiar structure to them **[inference]**.
- **Community:** no character LoRA with a per-character hair token used on other characters was found (07 found none
  either, `07_prior_art.md:18`). Nearest: an Anima kanachan LoRA (rank 32, 53 pictures) kept `side ponytail`,
  `ahoge`, `medium hair` as separate tags instead of pruning them into the trigger; one hair-down test worked and the
  author concluded hairstyle was not baked into the trigger; direction control stayed unreliable
  ([lilting.ch, 2026-04-26](https://lilting.ch/en/articles/wai-anima-lora-caption-rework)). Hollowstrawberry's
  multi-outfit Illustrious LoRAs place hairstyle variants inside each outfit's tag list (from 07). A hair-length slider
  LoRA exists; commenters report face damage at negative values ([civarchive](https://civarchive.com/models/114215/hair-length-slider-lora)).
- **Implication [inference]:** a swappable `<hero>_hair` needs the same two-sided contrast as the dress: the hero's
  face with other hair (block E, 5%) and the hero's hair on other heads (block F3, 4%) (`02_concept_separation.md:411,414`).
  MagicTailor's result says the second side is the one that fails if missing, and that masking the rest of the
  picture during training helps; the renderer can give hair masks for free (`02_concept_separation.md:74-76`).

---

## 5. 3D-source guides: Koikatsu, Honey Select 2, VRoid, MMD, Daz3D

### 5.1 Clothing state of the captures

| Source | Capture state | Captions | Outfits afterwards | Result reported |
|---|---|---|---|---|
| Emanon-chan, Honey Select 2 guide (English translation on [rentry.co/bp87n](https://rentry.co/bp87n), 2023) **[community]** | All 38 training screenshots nude; no reason given | Tagger (swin-v2, 0.5), identity tags removed, `realistic`, `nose`, `lips` added to carry the 3D look, trigger first | Not discussed | Samples without a 3D feel; no outfit test |
| "Tonight We Learn Characters" Koikatsu compilation ([rentry.org/og5t6](https://rentry.org/og5t6), 2023) **[community]** | Target character fully nude | Everything removed except white background, from behind, and `nude` / `completely nude` | Not discussed | 1girl alone enough; hair colour accurate; length not controllable |
| のうめん (nomen_machine), Koikatsu characters to LoRA ([note.com, 2024-08-05](https://note.com/nomen_machine/n/n12b67ac3f065)) **[community]** | Final captures nude, no accessories, fixed gaze, neutral face, near A-pose | `nude, completely nude`, `solo`, `white background` | Prompted at inference (dress, overalls, jumpsuit, blouse in the sample prompts) | Self-rated: one custom character 4/10; no comment on outfit adherence or unprompted nudity |
| okingjo 2023 | Paired clothed and nude 360-degree rings | Trigger after `1girl`, WD14 0.75-0.8 | Costume token per folder in the multi-identifier set | Samples only |
| brave_lily587 ([note.com, 2025-10-13](https://note.com/brave_lily587/n/n0167c22d49ae)) **[community]** | Body-only layer with clothing removed, other layers rendered transparent with the Goo shader | img2img prompt for the body layer only | Not LoRA training | Compositing workflow, not training |

Reading **[inference]**: the Japanese 3D tradition used the body-state tag as the thing that absorbs "no clothes", and
left outfits entirely to the base model. None of them tested whether the identity then wore prompted outfits
faithfully or drifted to nudity when no clothing was prompted. The user's plan differs: clothed pictures dominate and
nude pictures are a gated minority, which is closer to okingjo.

Koikatsu clothing toggles: CharaStudio's "Current State" menu sets clothing on, half or off and toggles accessories
(some characters use accessories as hair pieces, so turning all off can leave them patchy)
([guide, 2026-03-16](https://www.deviantart.com/renaikatsudou/art/Koikatsu-CharaStudio-Quickstart-Guide-1310243203))
**[community]**. No source uses per-slot states to build separate outfit or garment tags; 07's gap stands
(`07_prior_art.md:127`).

### 5.2 Cameras

- nomen 2024: 100 pictures per character: head-centred close-up 28, upper body 24, knee-up 24, full body 24;
  from front, behind, side, combined with from above and below; wide shot, low angle, ground level, dutch and dynamic
  angles dropped as unstable or hard to caption; camera parented to the head through a rotating cube (timeline
  animation mod) so height differences do not shift framing; recorded and cut into frames.
- Emanon 2023: 38 pictures: face 1, portrait 11, upper body 18, cowboy shot 8; 1024 crops, transparency to white.
- Koikatsu board thread 2023 (from 07): 8 directions each for face close-up, full body, and neck-down outfit.

### 5.3 Render-look fixes

- Stepping-stone style model: a LoRA trained on many screenshots of the game merged into the training base (Emanon:
  merge at 1.0, character trained with step-1 pictures as regularisation at 1 repeat; nomen: 30 characters x 100
  pictures = 3,000, merged into HimawariMix v11 as "deKK"; KKMix from 07). Base family of HimawariMix v11 not confirmed
  (the AnyLoRA starting point and 2024 date suggest SD 1.5) **[inference]**.
- nomen: white background, depth of field, bloom and vignette off; pale-haired characters removed from the
  stepping-stone set because asking for a white background pulled white hair; regularisation images tried and dropped
  because they removed too much of the game look.
- An Illustrious guide adds `3d`, `cgi`, `render` style terms to per-image negative captions (from
  `research_notes\Few image character LoRA detail fidelity\training_fixes.md:247`, Civitai 9148) **[local, community]**.

### 5.4 VRoid and MMD

- Nothing new beyond 07. VRoid capture tip: set outline width to 0 to avoid jagged lines (search summary of
  digitalcreativeai.net). No VRoid or MMD source on clothing states for LoRA training.

### 5.5 Daz3D

- No guide found on character LoRAs from Daz renders (six queries, English, including the Daz forums, Renderosity and
  Civitai). Daz forum posts (year not shown, May 10-26) discuss whether the EULA allows training on one's own renders:
  one user trained one LoRA from ControlNet-altered renders and stopped using it on EULA grounds; a long-time
  moderator read the AI clause as covering sharing results and said renders can be training input while the 3D data
  itself needs a separate licence ([thread](https://www.daz3d.com/forums/discussion/comment/9527926/)). Genesis 9
  character products sometimes ship "with clothes" and "without clothes" presets (search summary of a RenderHub
  listing). Nothing on cameras or render look specific to Daz. **Gap.**

---

## 6. Reverse leakage: nudity or missing garments by default

### 6.1 Evidence

- **LoRA level: none found.** No report of a character LoRA that began undressing characters or dropping garments by
  default after unclothed pictures were added, and no measured rate. Searches in English and Japanese for the symptom
  returned only general tagging advice.
- **Pretraining level, measured:** No Safe Dose (section 1): dose-response, set by the share, saturating.
- **Base-model control, claimed:** Illustrious tag schema `person count ||| character ||| rating ||| general ||| artist`,
  provocative or specific tokens never dropped, rating tokens give simple control, prompting `general` helps
  ([arXiv 2409.19946](https://arxiv.org/html/2409.19946), Sec. 3.1.2, 3.2, App. A.8) **[paper]**. The Illustrious
  v0.1 card names no rating vocabulary ([card](https://huggingface.co/OnomaAIResearch/Illustrious-xl-early-release-v0))
  **[official]**; Hassaku XL's page does not either ([civarchive](https://civarchive.com/models/140272)). Danbooru's
  own ratings are g / s / q / e (counts 2026-11-26: 4,663,225 / 5,376,378 / 1,260,681 / 1,278,851) and the WD v3
  tagger emits `general`, `sensitive`, `questionable`, `explicit` as category 9
  ([selected_tags.csv](https://huggingface.co/SmilingWolf/wd-eva02-large-tagger-v3/resolve/main/selected_tags.csv))
  **[official data]**; WAI-Illustrious uses `general, sensitive, nsfw, explicit` (`01_base_models.md:105-106`).
- **Mechanism, documented:** kohya's docs (line 40) expect captioned variation to separate the character from what
  varies; by the same logic a tagged body state should bind to its tag, not to `<hero>` **[official + inference]**.
- **Tools for the measurement:** imgutils `anime_rating()` / `anime_rating_score()` returns `safe` / `r15` / `r18`
  (Sankaku-based, described by its authors as a rough estimate; `caformer_s36_plus` recommended)
  ([docs](https://dghs-imgutils.deepghs.org/main/api_doc/validate/rating.html)) **[repo]**; WD / PixAI taggers'
  `nude`, `completely_nude`, `underwear_only` scores (already used as training-set tripwires,
  `05_qa_eval.md:669`).
- **Side tool, untested:** an ESD-style erase LoRA (prompt-only training against "nsfw, nudity") merged at about 0.8
  into a character LoRA, described for SD 1.5 with no results ([note.com, 2026-10-06](https://note.com/honji_nashi_23/n/n5db35da69c43))
  **[community]**. Would also weaken the deliberate nude test cells; not recommended for this plan **[inference]**.

### 6.2 Prevention that the evidence supports (all [inference] unless marked)

1. Body state as a fixed, never-dropped tag on every picture that shows the body (`completely nude`, `underwear only`,
   the donor suit's garment tags), before `|||` as 02 plans (`02_concept_separation.md:273`); Illustrious does the
   same for provocative tokens **[paper]**.
2. Rating tag on every caption from scene data (the renderer knows which pieces are on), in the base's vocabulary
   (`01_base_models.md:473`). For Amanatsu v1.1 the vocabulary is not documented; `general / sensitive / nsfw /
   explicit` is the WAI family's and fits the WAI-NSFW-illustrious v7.0 ancestor (`18_amanatsu_v2.md:36`), but this is
   unverified for v1.1 **[inference]**.
3. Keep the unclothed share small and fixed across heroes (block C 12% of all, of which only part is nude:
   `02_concept_separation.md:408`); No Safe Dose says the proportion drives the default **[paper, other scale]**.
4. Add a **reverse-leak cell** to the test matrix (05 / 02 have T2 outfit-off, T3 other outfit, T9 generic bleed
   but no cell that asks for the identity with no clothing words): `<hero>, <hero>_hair, standing, full body` with no
   clothing or rating tag, and the same with `general`; pass if `nude` / `completely_nude` < 0.5 and imgutils rating
   `safe` on at least 95% of samples, and if the planned garments of the default outfit are present when
   `<hero>_dress` is prompted (T1 already counts missing elements).
5. At inference, `general` in the positive or `nsfw, nude` in the negative for clothed work (Illustrious App. A.8)
   **[paper]**.

---

## 7. A minimal experiment that would settle it for this project [inference]

No public source measures the technique, so the pipeline has to. Smallest test that answers the question:
- Heroes: two that the adult gate has cleared (12_adult_gate_prefill.md lists 28 candidates; the person decides),
  one with many skins, one with few.
- Arms, same steps, seed and settings: **A** clothed contrast only (A, B, D1, D2, E, F blocks); **B** = A plus block C
  with true nude or underwear renders (12%); optional **C** = B with C's pictures lacking body-state and rating tags
  (to see whether the tags carry the effect).
- Cells: T1 recall, T2 outfit off, T3 other outfit (4 outfits), T9 generic bleed, the new reverse-leak cell, T6
  outfit without owner; 4 seeds x 3 framings each, scored by the per-element checker, the tagger and CCIP on head crops.
- Decision: keep block C only if B lowers the T2/T3 dress-leak rate by a margin larger than seed noise (repeat A
  twice to estimate it) without raising the reverse-leak rate above 5% or lowering T1 recall. If A already meets the
  05 gates, block C is not needed for that hero.

---

## 8. Base-model context from Danbooru (adult characters only)

Counts on 2026-11-26 ([counts API](https://danbooru.donmai.us/counts/posts.json?tags=raiden_shogun)) **[official data]**:

| Character (adult) | Posts | `alternate_costume` | `official_alternate_costume` | `nude` | `rating:g` | `rating:e` |
|---|---|---|---|---|---|---|
| raiden_shogun | 22,441 | 3,804 (17.0%) | 450 (2.0%) | 1,783 (7.9%) | 5,786 (25.8%) | 3,043 (13.6%) |
| yae_miko | 12,632 | 1,563 (12.4%) | 194 (1.5%) | 1,131 (9.0%) | 2,668 (21.1%) | 1,751 (13.9%) |

Reading **[inference]**: in the data that taught Danbooru bases these identities, the default costume is missing from
at least 12-17% of posts (more, since swimsuits and casual wear are often not tagged `alternate_costume`) and the
character is nude in about 8-9%; the bases render such characters in other outfits on request. This is consistent
with the 1/4 rule and with a gated nude minority, but it is base-scale training over thousands of pictures, not a
200-picture LoRA, so it shows the structure is learnable, not that the planned shares suffice.

---

## 9. Verdicts

| Claim | Verdict | Evidence |
|---|---|---|
| Adding nude or partly dressed pictures keeps the outfit out of `<hero>` | unclear | No measurement anywhere; anecdotes for (okingjo README lines 20, 56; Civitai 2346; Yahoo q11324696081; Bilibili opus 856648084968439841 snippet); Illustrious-era opinion that it is mostly unnecessary (Civitai 8370); mechanism stated by kohya docs line 36/40 |
| 02/07: no source measures the "nude base" technique (`02_concept_separation.md:344`, `:623`) | confirmed | Wider search in three languages found none (sections 1-2) |
| 07: okingjo is the only public precedent for nude 3D snapshots so the costume can be removed (`07_prior_art.md:255`) | partly | okingjo remains the only paired clothed/nude-ring precedent with that stated purpose; all-nude identity captures were standard in 2023-2024 Japanese HS2/Koikatsu guides (rentry bp87n, rentry og5t6, note.com nomen_machine), and duskydreams used underwear/swimwear (civarchive 2346) |
| Other skins and head swaps are the backbone; nude is an extra (`02_concept_separation.md:361`) | partly | Community consensus (Zenn 2026, Civitai 12229, loradataset.com); only numeric rule (missing from ≥ 1/4, civarchive 1753) is met by clothed blocks alone in the planned mix (`02_concept_separation.md:406-414`); measured analogues DLCR (+11.3% top-1) and MuDI (0.371 → 0.637), not LoRA-on-nude |
| Outfit lock-in is still a problem on Illustrious that needs unclothed data | unclear | Civitai 8370 says Pony/Illustrious do not really have it; Yahoo 2026 (PixAI) and Zenn 2026 (Illustrious) still describe lock-in and fix it with outfit variety; no test |
| Separate hair tokens can be swapped between characters | partly | Research shows it with masks and measured pollution (MagicTailor, arXiv 2410.13370; code Apache-2.0); no LoRA practice precedent (`07_prior_art.md:18`; this search); one Anima hair-down success (lilting.ch 2026-04-26) |
| Adding nude pictures risks nudity or missing garments by default | unclear | No LoRA-level report found; dose-response measured only at pretraining scale (arXiv 2605.28137) |
| Body-state and rating tags confine nudity to those tags | partly | Base-level claim (Illustrious arXiv 2409.19946 App. A.8, Sec. 3.2); kohya docs line 40 mechanism; no LoRA measurement |
| Koikatsu / HS2 guides document clothing states, cameras and render-look fixes | partly | Cameras and render look: yes (note.com nomen_machine; rentry bp87n, og5t6); clothing state: only "all nude"; per-slot on/half/off as outfit tags: no source (`07_prior_art.md:127` still holds) |
| Daz3D guides on clothing states, cameras, render look exist | unclear (none found; absence not proven) | Six queries; only EULA threads (daz3d.com forums comment 9527926) |
| Mannequin / unworn-garment pictures teach an outfit without a wearer | partly | civarchive 32524 (NanashiAnon, 2026, Illustrious), anecdote |
| kohya docs say caption method separates character from clothes | confirmed (as documented expectation) | sd-scripts `docs/train_README-ja.md:36,40,89` (commit b1f32e58, 2026-06-11) |

---

## 10. Open questions

1. Does block C lower T2/T3 dress-leak rates on Illustrious v0.1 / Amanatsu v1.1 beyond what blocks D1, D2, E and F
   already achieve? (Section 7 experiment.)
2. Does unclothed data raise the reverse-leak rate (identity prompt with no clothing words), and does tagging the body
   state and rating remove that rise?
3. Which rating vocabulary did Illustrious v0.1 and the Hassaku / Amanatsu line actually train on (`general`,
   `sensitive`, `questionable`/`nsfw`, `explicit`)? Neither card says.
4. Is the "SD 1.5 only" claim (Civitai 8370) true for 3D-render datasets, where every picture of a skin shows the
   same outfit pixel-identically, unlike fan art?
5. For hair tokens: is block F3 (hair on other heads, 4%) enough, or does MagicTailor-style masked degradation
   (noise outside the hair mask) need to be added to the trainer? sd-scripts' masked loss is the nearest available
   tool (08 notes).
6. Do donor-suit "body-only" renders (tight suits, not nude) give most of block C's benefit? If so, the adult gate
   costs little.

## 11. Could not verify

- Reddit threads on outfit bleed (domain blocked); r/comfyui: nothing surfaced.
- Bilibili articles (captcha): ReroWintermoon 2023 note and the 2026 Anima single-character summary
  ([cv49837383](https://www.bilibili.com/read/cv49837383)) known only from search summaries.
- Civitai 6990 (multi-outfit guide) and 29347 (tagging guide): mirrors 404; tensor.art articles 403.
- DLCR baseline numbers; ADI, MasterWeaver, Wardrobe Polyptych, Decoupled Guidance and DPF tables (abstract pages
  only).
- HimawariMix v11's base family; Illustrious v0.1's rating vocabulary.
- Any LoRA-level measurement of outfit leakage or reverse leakage.

---

## Sources

Local
- `02_concept_separation.md:25-29, 74-76, 273, 344-356, 361, 406-414, 531-541, 606-607, 623-624`
- `07_prior_art.md:9, 17-18, 127, 144-145, 253-260`
- `05_qa_eval.md:644, 669, 673`
- `01_base_models.md:105-106, 473, 535`
- `18_amanatsu_v2.md:36`
- `research_notes\Few image character LoRA detail fidelity\training_fixes.md:247`

Official / repo
- kohya sd-scripts docs: https://github.com/kohya-ss/sd-scripts/blob/main/docs/train_README-ja.md (lines 36, 40, 89)
- okingjo READMEs: https://huggingface.co/okingjo/Single-identifier_LORA_Model/raw/main/README.md ;
  https://huggingface.co/okingjo/Multi-identifier_LORA_Model/raw/main/README.md
- MagicTailor code: https://github.com/Correr-Zhou/MagicTailor (train.py line 222; README lines 86, 107)
- DisenBooth code: https://github.com/forchchch/DisenBooth
- MuDI code: https://github.com/agwmon/MuDI
- StoryMaker code: https://github.com/FireRedTeam/StoryMaker
- DLCR code: https://github.com/CroitoruAlin/dlcr
- imgutils rating: https://dghs-imgutils.deepghs.org/main/api_doc/validate/rating.html
- WD v3 tagger labels: https://huggingface.co/SmilingWolf/wd-eva02-large-tagger-v3/resolve/main/selected_tags.csv
- Illustrious v0.1 card: https://huggingface.co/OnomaAIResearch/Illustrious-xl-early-release-v0
- Danbooru: https://danbooru.donmai.us/wiki_pages/alternate_costume.json ; tags and counts APIs (queries in sections 4, 6, 8)

Papers
- No Safe Dose: https://arxiv.org/abs/2605.28137
- Illustrious: https://arxiv.org/html/2409.19946
- DLCR: https://arxiv.org/abs/2411.07205 ; https://mlanthology.org/wacv/2025/siddiqui2025wacv-dlcr
- MuDI: https://arxiv.org/html/2404.04243v3
- MagicTailor: https://arxiv.org/html/2410.13370v3
- DisenBooth: https://arxiv.org/html/2305.03374
- StoryMaker: https://arxiv.org/html/2409.12576
- ComposeMe: https://arxiv.org/html/2509.18092v2
- ADI: https://arxiv.org/abs/2311.15841
- Parts2Whole: https://arxiv.org/pdf/2404.15267
- Wardrobe Polyptych LoRA: https://arxiv.org/abs/2507.10217
- Decoupled Guidance: https://arxiv.org/abs/2607.00766
- TokenVerse: https://arxiv.org/abs/2501.12224
- Hairstyle leakage (DPF): https://arxiv.org/abs/2607.11281
- HairFusion: https://arxiv.org/abs/2408.16450
- Magic Clothing: https://arxiv.org/html/2404.09512
- LyCORIS: https://arxiv.org/html/2309.14859v2
- A Data Perspective on Identity Preservation (WACV 2025): https://arxiv.org/abs/2311.04315
- AnimeAdapter: https://arxiv.org/html/2605.20237v2

Community
- duskydreams, OC LoRA part 3: https://civarchive.com/articles/2346
- NanashiAnon guide: https://civarchive.com/articles/8370 ; clothing LoRAs: https://civarchive.com/articles/32524
- FinalEclipse furry process: https://civarchive.com/articles/1753
- Pro tips cheatsheet: https://civarchive.com/articles/12229
- Data prep tricks: https://civarchive.com/articles/23479
- hollowstrawberry guide: https://civarchive.com/articles/4 ; discussion: https://huggingface.co/hollowstrawberry/stable-diffusion-guide/discussions/7
- okingjo discussion: https://huggingface.co/okingjo/Multi-identifier_LORA_Model/discussions/1
- Yahoo Chiebukuro: https://detail.chiebukuro.yahoo.co.jp/qa/question_detail/q11324696081
- Zenn Illustrious guide: https://zenn.dev/bananaotoko/articles/3ec0f02e900725
- Bilibili ReroWintermoon (snippet): https://www.bilibili.com/opus/856648084968439841
- Emanon HS2 guide: https://rentry.co/bp87n ; Koikatsu compilation: https://rentry.org/og5t6 ; Copier: https://rentry.co/Copier_LoRA
- nomen_machine Koikatsu: https://note.com/nomen_machine/n/n12b67ac3f065
- brave_lily587 Koikatsu layers: https://note.com/brave_lily587/n/n0167c22d49ae
- CharaStudio quickstart: https://www.deviantart.com/renaikatsudou/art/Koikatsu-CharaStudio-Quickstart-Guide-1310243203
- lilting.ch: https://lilting.ch/en/articles/wai-anima-lora-caption-rework ;
  https://lilting.ch/en/articles/anima-4char-outfit-owner-prompt ;
  https://lilting.ch/en/articles/anima-kanachan-lora-bleed-weight-sweep
- loradataset.com: https://loradataset.com/blog/anime-lora-dataset-wd14-danbooru-pony
- modl guide: https://modl.run/guides/train-character-lora/
- Daz forum EULA thread: https://www.daz3d.com/forums/discussion/comment/9527926/
- ESD erase LoRA note: https://note.com/honji_nashi_23/n/n5db35da69c43
- Hair length slider: https://civarchive.com/models/114215/hair-length-slider-lora
- alea31415 LyCORIS experiments: https://huggingface.co/alea31415/LyCORIS-experiments/blob/main/README.md
