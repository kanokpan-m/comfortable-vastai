# 07 Prior art: LoRA factories and 3D-character-to-LoRA pipelines

Researcher 7 of 7. Written 2026-11-26. Research only; nothing was trained, rented or changed.

Evidence labels on every statement: [paper] peer-reviewed or arXiv paper, [official] first-party site or data (Danbooru API, model owner), [repo] repository, model card or dataset card (the author's own description), [benchmark] numbers reported by a repo or paper, [community] guide, forum or article by a third party, [vendor] product claim, [local] the user's own files or the earlier research notes in `research_notes/Few image character LoRA detail fidelity/`, [inference] my own reasoning.

Method notes:
- Civitai article and model pages return HTTP 403 to the fetcher, and several are now login-gated (mature content has moved to civitai.red). I read Civitai material through civarchive.com mirrors where they existed; where only a search snippet was available the bullet says *snippet only*.
- The shared web-search budget for this run ran out before I could search Daz3D guides, separate hair-token precedents or vendor game-studio trainers (Scenario, Layer). Those gaps are listed in section 10.
- Prior art already researched in the earlier notes (SynCD, StdGEN, CharacterGen, the Mitsua VRoid dataset, SpriteForge, the Japanese Koikatsu/Honey Select guides, the Civitai "3D data" article, VNCCS review, AngleCraft, RenderSynth, Break-A-Scene, pivotal tuning, masked loss) is summarised here with its original links and marked [local]; I did not re-fetch it.

---

## 0. Short answer

- The only LoRA factory at scale found: DeepGHS's CyberHarem, about 3,000 character LoRAs (SD1.5 family on every card checked; 2023 to August 2024) built with no human step from crawled fan art. Its lasting value is its tooling (waifuc, CCIP, imgutils, sdeval) and its checkpoint-selection loop (identity, corruption and prompt-controllability scores over about 1,000 test images per LoRA). It is also a warning: its model cards say the LoRA is not for people who need accurate outfits. Fan art from crawlers does not exist for Arena of Valor heroes in any case (155 Danbooru posts for the whole game).
- The closest precedent for the user's exact plan (3D-model snapshots, all angles, nude versions so the costume can be removed, Danbooru-style costume tokens) is a small 2023 Hugging Face project (okingjo, Genshin Impact and Honkai). It mixed 15 to 30 clothed and 15 to 30 nude 360-degree snapshots per costume with illustrations. It reported no measurements.
- Multi-outfit practice on Illustrious converged on one short token per outfit followed by the outfit's ordinary Danbooru tags (hollowstrawberry, 2025), or on Danbooru's own `character_(costume)_(series)` form. No precedent was found for separate hair or ornament tokens swapped between characters.
- 2026 brought agent tooling that matches the planned shape: SKILL.md training skills with a dataset doctor and a single confirmation (Rinne414), an agent pipeline whose training refuses any dataset not approved in a review panel, with the approval tied to a hash (agentY), and dataset studios with coverage meters and checkpoint voting (lora-dataset-studio). None of them measures accessory fidelity, view coverage or outfit leakage. Those checks would have to be built.

---

## 1. LoRA factories

### 1.1 DeepGHS CyberHarem (narugo1992), 2023 to 2024

What it was
- [repo] A Python pipeline under AGPL-3.0, described as a 100% automated anime character LoRA training pipeline. The GitHub repo was created 2023-07-27 and last pushed 2025-08-07 (85 stars). It is tested only on an A100 80 GB under Ubuntu. Training uses kohya sd-scripts; the earlier HCP-Diffusion trainer and P-LoRA pivotal tuning were dropped. Evaluation drives an A1111 WebUI through its API and recommends best steps. Publishing pushes to Hugging Face and Civitai. — https://github.com/deepghs/cyberharem ; https://api.github.com/repos/deepghs/cyberharem
- [repo] The CyberHarem Hugging Face organisation holds 3,019 models and 3,422 datasets. The newest model updates on the org page are dated 2024-08-20 (Genshin and Reverse:1999 characters), so the factory stopped producing around August 2024. — https://huggingface.co/CyberHarem
- [repo] README training example: batch 8, UNet LR 6e-4, text encoder not trained, dim 4, alpha 2, resolution 720 (`res_ratio` 2.2), regularisation images on, template `ch_lora_sd15.toml`, about 18 GB VRAM peak. Evaluation example: MeinaMix v11, batch 64, DPM++ 2M Karras, CFG 7, 30 steps, hires to 832x1216 at denoise 0.6 with R-ESRGAN 4x+ Anime6B, ADetailer on, LoRA weight 0.8, clip skip 2. Dynamic Prompts extension required. — https://github.com/deepghs/cyberharem
- [community] narugo1992's August 2023 write-up (archived): the pipeline starts with a character index, crawls nearly 20 sites (Sankaku, Danbooru, Pixiv, Zerochan and others), resolves the same character tagged differently across sites, and estimates that critical character tags on Danbooru are wrong close to 5% of the time. It uses more than 20 models, mostly for cleaning, and tens of thousands of lines of code. Before wrong-character filtering was fixed, batch-trained LoRA quality was much lower. Reproducibility is their stated first priority. — https://civarchive.com/articles/1964 (original https://civitai.com/articles/1964, 2023-08-26)
- [community] v1.5 announcement (2024-02-12): datasets grew to about 1,500 images (web, large), over 2,000 (anime screencaps, large), under 1,000 (medium), about 150 (small) and about 40 (tiny); training resolution rose from 512 to 720; an automatic algorithm picks the step by character fidelity, image quality and prompt controllability; it trained web datasets with fewer than 50 originals reliably (checked on 100+ LoRAs) but did not work well on small anime-screencap datasets, where image quality dominated; the bundled pivotal-tuning format did not work in Civitai's on-site generator, so trigger words failed there. — https://civarchive.com/articles/3860

Dataset build (per character)
- [repo] Example dataset card (Surtr, Arknights): 500 raw crawled images scaled to a 1,400 px minimum edge; the training package `stage3-p480-1200` holds 1,347 images (437 head crops, 910 others), i.e. a three-stage person / half-body / head crop at a minimum area of 480x480. Core tags (horns, red hair, long hair, purple eyes, breast size, etc.) were pruned from captions. The card lists 12 tag clusters, described as possibly mined outfits. — https://huggingface.co/datasets/CyberHarem/surtr_arknights/raw/main/README.md
- [repo] Pruned core tags include signature accessories, not only colours: Dusk's list has earrings, tassel and tassel earrings; Venti's has hat, beret, green headwear, bow, hair ornament and hair flower. — https://huggingface.co/CyberHarem/dusk_arknights/raw/main/README.md ; https://huggingface.co/CyberHarem/venti_genshin/raw/main/README.md
- [repo] imgutils' `drop_basic_character_tags` removes "basic character" tags by word pattern (suffixes such as eyes, hair, ear, horn, tail, wing, hairband, glasses; prefixes such as "hair over", "hair between"; whitelist for closed_eyes, holding, sitting). `dress` is not removed. — https://dghs-imgutils.deepghs.org/main/api_doc/tagging/character.html
- [inference] Since earrings and hair flowers are not caught by those word patterns, CyberHarem's core-tag list was presumably frequency-based (tags present in most images of the character). neme-anima's equivalent option prunes tags present in more than 35% of a character's frames (section 1.3).

Checkpoint selection and the test matrix
- [repo] Each model card lists five recommended steps with four numbers: CCIP, AI Corrupt, Bikini Plus and an overall Score. Surtr (1,347 images, SD1.5): best step 4485 at epoch 13 of about 20, CCIP 0.999, AI Corrupt 0.972, Bikini Plus 0.824, Score 0.847; 1,100 images generated for auto-testing. Dusk (1,317 images): best step 3290 at epoch 10, Score 0.721. Venti (1,292 images): best step 680 at epoch 4, 980 test images. Recommended LoRA weight 0.5 to 0.85, trigger weight 0.7 to 1.1. The Score formula is not documented. — model cards above; https://huggingface.co/CyberHarem/surtr_arknights/raw/main/README.md
- [repo] Per-step `metrics.json` files store step, epoch, file name, `ccip`, `aic`, `bp`. — https://huggingface.co/CyberHarem/dusk_arknights/raw/main/1645/metrics.json
- [repo] Preview prompt columns (about 49): `pattern_N` (reproductions of the dataset's own outfits, presumably the tag clusters [inference]); framing (portrait, full_body, profile, free); swapped outfits (shorts, maid, miko, yukata, suit, china, bikini, or for a male character shirt, uniform, suit, jacket, swim); poses (sit, squat, kneel, jump, crossed_arms); expressions (angry, smile, cry, grin); and columns named n_stand, n_lie and n_sex on the Arknights cards (n_stand only on Venti's). The cards do not define them; the names and the repos' not-for-all-audiences flag suggest nude prompts [inference]. — model cards above
- [repo] sdeval provides the three metrics. `CCIPMetrics` (fidelity) scores generated images against a folder of reference images. `BikiniPlusMetrics` (controllability) tags each image with a WD14 tagger (default `wd14_convnextv2`) and returns a weighted mean in which each positive-prompt tag contributes the tagger's confidence and each negative-prompt tag contributes 1 minus the confidence; weights are `1.5 ** v` from a tag-frequency value; higher is better; a `tag_blacklist` removes tags from scoring; it reads prompts from A1111 PNG metadata. `AICorruptMetrics` uses the `caformer_s36_v0_focal` corruption classifier; the direction of the score is not documented. — https://github.com/deepghs/sdeval ; https://deepghs.org/sdeval/main/_modules/sdeval/controllability/bikini_plus.html ; https://deepghs.org/sdeval/main/api_doc/corrupt/aicorrupt.html
- [repo] Every card ends with a list of people the model is not recommended for, including those who cannot accept any deviation from the original design and those who need high accuracy in recreating outfits. — model cards above

Copy
- [inference] The selection loop: save every epoch, generate a fixed prompt matrix per checkpoint, score identity, corruption and controllability automatically, and publish the top five with their numbers. This removes a human from checkpoint choice.
- [inference] Bikini Plus as a template for an outfit-leakage metric: prompt "identity token + other outfit" with the hero's own garments in the negative list, tag the outputs, and score how strongly the original garments are absent. The negative-tag term already does this.
- [inference] Native multi-framing (head / half-body / full) per source picture. With a 3D source, render each framing instead of cropping, so accessories keep their pixel density.
- [inference] The matrix columns (framing, outfit swaps, poses, expressions) as the base of the user's test matrix, extended with explicit camera columns (from behind, from side, from above, from below) and cross-character mixing columns.

Avoid
- [inference] Dim 4 at SD1.5 with 1,300 images and an identity-only metric: the cards themselves disclaim outfit accuracy. High identity scores (CCIP 0.98 to 0.999) coexist with that disclaimer, so CCIP does not certify accessories.
- [inference] Pruning signature accessories into the trigger without checking that each one appears reliably: they then depend on the trigger alone and no piece tag is left to call them back. The Yue v1 addendum [local] found the opposite lever useful: prompting with the per-piece training tags recovered most details.
- [inference] Applying nude test prompts to every character automatically. The user's pipeline must gate them (section 8).
- [repo] Formats that some UIs cannot read (the pivotal-tuning bundle that failed in Civitai's generator).

### 1.2 DeepGHS tools that outlived the factory

- [repo] waifuc (created 2023-06-27, last push 2024-08-24, 410 stars) chains a source, actions and an exporter. The README pipeline for one character: convert to RGB on white, drop monochrome and sketch images, keep only `illustration` and `bangumi` classes (no comic, no 3D), drop near-duplicates, keep images with exactly one face, split people, keep one face again, `CCIPAction(min_val_count=15)`, resize to a 800 px minimum edge, tag with WD14, pad to 512, drop duplicates again, take the first 200, rename. Rating filters (safe / r15 / r18) and mirroring exist but are commented out. — https://github.com/deepghs/waifuc
- [repo] CCIP (Contrastive Character Image Pretraining) was trained on about 240,000 images of 3,982 characters. It compares two images and says whether they show the same character; it cannot name characters, captures hairstyles well, is less sensitive to skin and hair colour, and tends to match unknown characters to the most similar known one. DeepGHS credits it with much of the v1.4 pipeline's quality and says dataset purity approaches hand-picking. — https://deepghs.org/waifuc/main/advanced_guides/ccip/index.html
- [benchmark] CCIP model table: the best model `ccip-caformer_b36-24` has F1 0.941, precision 0.938, recall 0.944 at a dissimilarity threshold of 0.213 (each model's threshold is set at its F1 maximum); clustering uses DBSCAN (min_samples 2) or OPTICS. — https://huggingface.co/deepghs/ccip
- [community] A third-party MCP server (citronlegacy/deepghs-mcp, 8 tools, 2026) lets an agent find DeepGHS datasets, search tags across 18 sites and generate waifuc and cheesechaser scripts; its claim that 20 to 40% of an unfiltered character dataset is wrong-character noise has no source. — https://github.com/citronlegacy/deepghs-mcp

Copy
- [inference] CCIP as one cheap identity gate (generated image versus the hero's clean renders) and as a clustering tool to find restyles that drifted into a different character.
- [inference] waifuc's class filter (illustration / bangumi / comic / 3d) can be reused backwards: the probability of the `3d` class on LoRA outputs is a ready-made "render look leaked" metric.
- [inference] Its rating classifier can verify that a "nude" eval prompt produced no garments and that a clothed prompt is not unexpectedly bare.

Avoid
- [inference] Assuming CCIP works out of the box on toon renders or on AoV heroes: it was trained on 2D illustrations, its own pipeline filters 3D images out, and it is weak on colour. Calibrate a threshold on the user's renders and Seedream restyles first.

### 1.3 Successors and 2025-2026 factories, skills and agent tooling

- [repo] neme-anima (created 2026-05-01, pushed 2026-11-20, 90 stars, MIT): per-character LoRAs for Anima from anime video. Shot split with PySceneDetect, DeepGHS YOLO detection through imgutils, ByteTrack tracklets, CCIP matching against reference images per character, 1 to 3 frames per tracklet chosen by sharpness, visibility and aspect ratio, crops to 1,024 long side, CCIP dedupe, WD14 EVA02-Large v3 captions, optional core-tag pruning (tags in more than 35% of a character's frames), per-character repeat multiplier, training through tdrussell/diffusion-pipe. Detections are cached so thresholds can be changed without re-running slow stages. A web UI allows inline tag edits, regex bulk edits with preview, re-cropping and moving images between characters. No automatic evaluation. — https://github.com/negaga53/neme-anima
- [community] KurutAI, "How I create multi-outfit anime LoRAs" (2025-12-24, archived): screencaps clustered by similarity, merged by hand into one cluster per character and then split into outfit clusters; thin outfits dropped or augmented; PixAI Tagger v0.9; tags cleaned per outfit by frequency; one trigger per outfit; kohya queued from a Streamlit app with steps computed from image count; 30 test images including some basic outfits to check the LoRA is not locked to its trained outfits; a bad model is retrained with a 1.3x to 1.7x step multiplier, never above 2x. The author calls the workflow outdated and claims kohya on WSL2 with Triton is over 3x faster on an RTX 5090 than on Windows. — https://civarchive.com/articles/24027/how-i-create-multi-outfit-anime-loras-my-full-workflow
- [repo] Rinne414/lora-training-skill (created 2026-07-27, pushed 2026-10-26, 14 stars, MIT): SKILL.md agent skills. `lora-pipeline` conducts collect, curate, tag, train, validate and Civitai draft. `dataset-doctor` returns PASS / WARN / FAIL with a fix per finding (resolution, duplicates, colour modes, step counts, trigger presence, tag hygiene, multi-line captions that the trainer silently truncates). A dry-run fixer moves files to `_quarantine/` instead of deleting. Training starts only after one plain-language confirmation card. Anima-first defaults: rank 32, LR 2e-5, repeats `clamp(round(150/images), 1, 10)` for about 1,500 steps; `shuffle_caption` off. Validation is a fixed-seed gallery per checkpoint, no metrics. Trainer: lora-scripts-next (SD-Trainer) HTTP API. — https://github.com/Rinne414/lora-training-skill
- [repo] agentY issue #75 (opened 2026-10-24, closed as completed 2026-10-28): an agent prepares the dataset (dedupe, drop blurry / small / watermarked, bucket crops, vision-model captions with trigger, trainer config) and writes a manifest with a keep or remove reason per item. The review gate shows a grid with captions, removed items with reasons that can be restored, inline caption edits, include / exclude toggles, crop dragging, bulk find-replace and warnings (too few, too similar, mixed subjects, watermarks), with Approve & train, Ask the agent and Cancel; without a UI it sends a captioned contact sheet and an editable manifest. Training refuses datasets that were not approved or were edited after approval; the approval is bound to a hash of captions, crops and included items. Monitoring shows step, ETA, loss sparkline, VRAM, LR and fixed-prompt samples every N steps. Only an SD1.5 smoke run (12 images, 30 steps) was tested live; with/without-LoRA comparison renders were left out in favour of a first / middle / last checkpoint sheet. — https://github.com/szprivate/agentY/issues/75
- [repo] comfyui-mcp `train_*` tools (blog 2026-07-20): datasets are validated and then swapped in atomically, sources are copied and never modified; ostris ai-toolkit runs unmodified in a pinned Docker image; FLUX.1-dev only in phase 1; guidance of 10 to 30 varied images, rank 16, 1,500 to 3,000 steps, loss settling around 0.1 to 0.3, identity recognisable by about a third of the run; the end-to-end test compared against a strength-0 control. Lessons: ai-toolkit writes a sidecar into the dataset folder so read-only mounts fail; preprocessing progress bars were mistaken for training steps; cancel must verify the container stopped; a job counts as complete only when the final save exists. — https://comfyui-mcp.artokun.io/docs/blog/lora-trainer-p1
- [repo] perfectgf/lora-dataset-studio (created 2026-07-05, pushed 2026-11-26, 382 stars): builds datasets from one photo or a folder and fills missing shots with edit models (Klein and Krea 2 Edit locally, Nano Banana Pro, gpt-image-2 or OpenRouter by API) from a catalogue of angle, expression, lighting, framing, outfit and background variations; JoyCaption or booru captions with per-trait caption policies; a curation grid with keep / reject, crop, identity checks (InsightFace), auto-triage by score and a composition meter; coverage advice flags gaps such as missing profile views without rejecting anything; training through ai-toolkit (Krea 2, FLUX.1, FLUX.2 Klein, Qwen-Image 2.1, Z-Image, SDXL, Anima), with a vast.ai plugin; Test Studio renders checkpoints and strengths in fixed-seed grids, with votes ranked by Wilson score and a face-similarity ranking. — https://github.com/perfectgf/lora-dataset-studio
- [community] A Japanese Anima walkthrough (2026-07-18) used a batch prompt tool: one character block plus 35 per-shot entries (face direction, framing, expression, pose, with ADD / DEL lines for costume pieces), 4 images each, 140 generated, 35 kept by hand. Captions: auto-tagged, then hair and eye colour and a signature trait removed so they bind to the trigger, outfit, pose and framing tags kept. A common-prompt eye-colour tag made back-view shots turn the face toward the camera; it had to be removed for back views. The author's conclusion: generation can be automated, picking images and organising captions still needs a person. Training used "Anima LoRA Factory" (a third-party tool with auto-captioning and bulk tag editing) at default settings. — https://note.com/sd1111sdxl_lab/n/ndac17d046ec5
- [repo] Justin21523/anime-lora-pipeline: video frames, cleaning, WD14 + CLIP character filtering, captions with blacklist, kohya orchestration; evaluation by CLIP and LPIPS; README marks the data pipeline done and baseline training, batch training and automated evaluation as not yet done; 0 stars. — https://github.com/Justin21523/anime-lora-pipeline
- [vendor] *snippet only*: other one-click trainers exist (Civitai's on-site trainer, PixAI, SeaArt, Tensor.art, LiblibAI online training); they auto-tag and train but publish no evaluation method; not examined further.

Copy
- [inference] From agentY: the manifest with a reason per kept or removed item, the restore-from-removed list, and an approval hash that the trainer checks. This makes the single human step enforceable by code.
- [inference] From Rinne414: PASS / WARN / FAIL findings with a proposed fix each, quarantine instead of delete, one confirmation card, caption hygiene checks (one line, trigger present).
- [inference] From lora-dataset-studio: a coverage meter that shows gaps (missing views or framings) as advice; identity check in the grid; a Wilson-score vote ranking if the user ever wants to compare checkpoints by eye.
- [inference] From neme-anima: cache every slow stage so that a changed threshold re-runs only the cheap stages; per-character repeat multipliers computed from counts.
- [inference] From comfyui-mcp: atomic dataset staging, a strength-0 control render, and the operational checks (read-write dataset folder, completion only when the final file exists).

Avoid
- [inference] Treating any of these as evaluated: none reports accessory fidelity, multi-view consistency or outfit leakage, and agentY and comfyui-mcp were smoke-tested on 6 to 12 images.
- [inference] Using edit models to invent missing angles (lora-dataset-studio's fill-in) when the 3D model can render them; see section 2.

---

## 2. Research systems and suites that make character data from 3D or synthetic views

- [repo] VNCCS (AHEKOT/ComfyUI_VNCCS; created 2025-09-27, pushed 2026-11-25, 1,803 stars; README headed "VNCCS 3.4 Workflow", release note 3.3.0): Character Creator with Illustrious, Anima or Qwen Image 2.1 and an NSFW switch that decides whether the base character wears clothes; the Cloner recommends a full-body source and offers separate undressed sprites, which the README says make later dressing much easier; Clothes Designer stores named costume sets per character with separate fields for head, face, top, bottom and shoes (glasses in face and hats in head so they survive emotion passes); `Naked` and `Original` are protected costume names. It warns that the cloner invents whatever the source does not show, that Anima may change character details too much, and that strong face-detailer denoise reduces recognisability. — https://github.com/AHEKOT/ComfyUI_VNCCS ; https://api.github.com/repos/AHEKOT/ComfyUI_VNCCS
- [repo] VNCCS Dataset Generator node (docs updated 2025-12-14): exports a character's sprites as a captioned training set named by character and game; a dataset is only as varied as the sprites. — https://www.runcomfy.com/comfyui-nodes/ComfyUI_VNCCS/dataset-generator
- [local] A January 2026 review of VNCCS: three-pass consistency scheme, Qwen-Image-Edit-2511 detailer, AnytestV4 + Illustrious openpose ControlNets; complex layered outfits unstable, the beta clothes LoRA can drop parts, side twin-tails come out broken, errors on the first sheet are amplified later. — https://lilting.ch/en/articles/vnccs-utils-qwen-detailer-investigation
- [local][paper] StdGEN (arXiv 2411.05738, CVPR 2025): canonical A-pose, six orthographic views, body, clothing and hair reconstructed as separate layers; renders 8 views at 45-degree steps plus top and bottom, 5 face close-ups and 20 random views; trained on 10,811 VRoid characters; StdGEN++ (arXiv 2601.07660, January 2026). — https://arxiv.org/html/2411.05738v2 ; https://arxiv.org/abs/2601.07660
- [local][paper] CharacterGen (arXiv 2402.17214): four orthographic views plus random-azimuth groups, A-pose, 10 Mixamo animations with random frames; 13,746 VRoid Hub characters; lists non-photorealistic rendering as future work. — https://arxiv.org/html/2402.17214v3
- [local][paper] SynCD (arXiv 2502.01720, ICCV 2025): 3D renders as depth guidance and feature warping raise multi-image consistency for rigid objects (DINOv2-I 0.495 without both, 0.598 with both); gains saturate quickly with dataset size (0.790 at 100 sets, 0.813 at 95K); low-quality synthetic subsets hurt. — https://arxiv.org/html/2502.01720v2
- [local][repo] Mitsua VRoid image dataset (about 600k renders, 3,000 public): randomises camera, pose, expression, lighting, outlines, toon shading, hand signs, skybox, ground, and shifts hair, eye, clothing and accessory colours, with a modified MToon shader. — https://huggingface.co/datasets/Mitsua/vroid-image-dataset-lite
- [local][community] SpriteForge (Qwen-Image-Edit-2511 LoRA from 100 pairs of 7 VRoid characters in 14 Mixamo animations, Blender 5.0): consistency came from the rendered template, not from generation; asymmetric designs and unseen angles are not captured from one reference. — https://tantk.github.io/spriteforge-pipeline
- [repo] CharacterSheet LoRAs (TripleView, QuadView for FLUX.2 Klein 9B and Krea 2; about 300 sheet examples): the card says accessories, clothing, asymmetric designs and complex garments can differ between views and side and back views may need regeneration. — https://huggingface.co/alissonerdx/charactersheet

Copy
- [inference] VNCCS's split of every costume into head / face / top / bottom / shoes fields with protected `Naked` and `Original` sets is the same structure as the user's concept tags; derive it automatically from mesh-piece names and positions.
- [inference] StdGEN's layering (body, clothing, hair) and camera grid (8 azimuths, top, bottom, face close-ups) as a checklist for the Round capture; its layers are exactly what "hide piece" and "borrow body" give for free.
- [inference] SynCD and SpriteForge both support using real renders as geometry and letting a model change only appearance, never inventing views.

Avoid
- [inference] Edit-model multi-view sheets (CharacterSheet, VNCCS Cloner) as a source of angles: both state accessory and view inconsistency, and the user has the real model.

---

## 3. Guides for turning 3D avatars and game models into LoRAs

### 3.1 Koikatsu and Honey Select 2 (render look, clothing states, cameras)
- [community] Japanese board thread (around 2023-05-01, archived 2023-05-06): match the shaders or the LoRA learns the game's surface texture; training 3D screenshots directly teaches the 3D texture, so first build a model that already produces that 3D-style look and train the screenshots on it; merging a Koikatsu style LoRA into the base before training the character reduced the style's influence a lot; one poster captured 8 directions each for a face close-up, the full body and the outfit from the neck down. — https://ai-art.blog.jp/archives/22474125.html
- [repo] RedRayz/MyLora (created 2023-04-02): `koikatsu.safetensors` style LoRA (negative weight reduces the flat-colour look) and `KKMix.safetensors`, a checkpoint made for training character LoRAs from Koikatsu screenshots, which the author says greatly reduces the Koikatsu style in the resulting LoRA. Base family not stated (SD1.5 era by date [inference]). — https://huggingface.co/RedRayz/MyLora
- [local][community] The 2023 Japanese guides: unmodified 3D screenshots gave 3D-looking LoRAs even from Koikatsu; lowering steps or weight to hide it cost consistency; fixes were a style LoRA merged into the base (38 renders; dim 64 / alpha 32; 10 x 10 at 512), the character trained on the merged base, later a style base built from five varied characters on white; distilling through the first LoRA worked but was laborious. — https://rentry.org/og5t6 ; https://rentry.org/bp87n ; https://rentry.co/Copier_LoRA
- [community] No source found on using Koikatsu's per-slot clothing states (on / half / off) to build separate outfit tags; the search found only general tagging advice. *(search result)*

### 3.2 VRoid and VRChat avatars
- [community] Qiita, VRChat avatar LoRA (2025-08-23): LoRAImgMaker, a paid Unity tool on Booth, takes face and pose screenshots of the avatar; the author deletes near-duplicate mouth shapes and nonsensical poses; WD14 at threshold about 0.1 with exclude lists for wrong or always-present tags; settings on an Illustrious-based furry model: Prodigy LR 1.0, dim 16, alpha 2, 1,024 px, about 20 epochs for about 60 images (nearly done by epoch 15), about an hour on an RTX 3060; the main complaint was that it produced the same picture every time. — https://qiita.com/pandrabox/items/38ddec725b62ea5ed0be
- [community] Other VRChat and VRoid write-ups (2023 to 2024) follow the same flow: capture in VRChat or Unity on a plain background, auto-tag, remove tags, train with kohya (not read in full). — https://note.com/yatoracat/n/n96d99f0b4fe5 ; https://hackmd.io/@reneil1337/avatar-lora ; https://www.taneyats.com/entry/lora-larning-stable-diffusion

### 3.3 MMD and in-game models of gacha characters (Genshin Impact, Honkai)
- [repo] okingjo Multi-identifier LoRAs (created 2023-02-27, last modified 2023-04-14; SD1.5, Anything V3, kohya): each costume in its own folder with its own identifier written after `1girl`. Ningguang default costume, 72 images: 36 illustrations, 15 clothed 360-degree 3D-model snapshots, 5 nude illustrations, 16 nude snapshots; Orchid costume, 43 images: 11 illustrations, 15 clothed snapshots, 2 nude illustrations, 15 nude snapshots. Barbara default, 164 images: 104 illustrations, 30 clothed and 30 nude snapshots; swimsuit, 94 images: 64 illustrations, 30 clothed snapshots; total (4 + 8) x (164 x 10 + 94 x 16) = 37,728 steps with a two-phase LR (default, then a tenth). Elysia, 5 costume folders of 52 to 129 images with 30 to 90 clothed snapshots each. WD14 at 0.7 to 0.8; captions edited by hand to minimise overlap between identifiers. — https://huggingface.co/okingjo/Multi-identifier_LORA_Model/raw/main/README.md ; https://huggingface.co/api/models/okingjo/Multi-identifier_LORA_Model
- [repo] okingjo Single-identifier LoRAs (2023-02-26 to 2023-06-04): Kokomi 149 images (30 nude and 30 clothed snapshots, 85 clothed and 4 nude illustrations); Raiden Mei (adult version) 96 images (30 nude and 30 clothed snapshots, 36 illustrations); 20 repeats; the stated reasons are accuracy and, for the nude snapshots, making the costume removable or replaceable. No measurement of either effect. — https://huggingface.co/okingjo/Single-identifier_LORA_Model/raw/main/README.md
- [community] HoYoLab post sharing official MMD models of Genshin characters and the Blender mmd_tools importer (not read in full). — https://www.hoyolab.com/article/5431938
- [local][community] An Illustrious model trained on MMD footage lists `3d` and `mmd` among its trigger tags (*snippet only*). — https://civarchive.com/seaart/models/667c39142250f756709044dddf39a3e3/versions/3bd6d2606d846fd26dafd0275e588d2e

### 3.4 Blender
- [community] *snippet only* (login-gated): "Making a dataset with Blender (for a character LoRA)", Civitai, 2025-02-21: Blender 4.3.2 or later, 6 to 9 angles including front, side, back and portrait, background colour swapped with BooruDatasetTagManager. — https://civitai.com/articles/11805/making-a-dataset-with-blender-for-a-character-lora
- [local][community] Civitai author with several LoRAs built mainly from 3D data: model rip or free camera, HUD off; camera tags alone give 13+ images without posing; avoid repeating the same pose, which becomes the LoRA's default pose; tag every render `3d`; example LoRAs used 25 renders + 5 drawings, and 5 drawings among 82. — https://civarchive.com/articles/11814/style-capture-use-3dpolygonal-images-in-your-lora-with-this-one-simple-trick
- [local][repo] AngleCraft (GPL-3.0, Blender 5.0+; cameras on a sphere, HDRI swaps, LoRA datasets as a use) and RenderSynth (Blender 4.5+; randomised parameters, depth and normal export). — https://github.com/glenn-de-backer/anglecraft ; https://extensions.blender.org/add-ons/rendersynth/

### 3.5 Daz3D
- Not researched: the search budget ran out before a Daz3D query. Nothing in this file covers Daz guides.

Copy (section 3)
- [inference] okingjo's pairing: per costume, a 360-degree ring of clothed snapshots and a matching ring of nude snapshots, captioned with the identity token and without the costume token. This is the only precedent found for the user's requirement 4, and rig-roster already makes both (hide piece, borrow body). Gate it to adult heroes.
- [inference] okingjo's identifiers in Danbooru costume form (`name_(costume)_(series)`) for skins; see section 5.
- [inference] The style-absorber base (KKMix, copier, rentry): with 557 skins of 50 heroes rendered in one rig-roster toon look, a single render-look LoRA trained across many heroes and merged into Amanatsu for training is cheap to try as an alternative or complement to Seedream restyling.
- [inference] The capture checklists: 8 directions x 3 framings per outfit (Koikatsu thread), avoid repeated poses, tag the medium (`3d`) or remove it from the base.

Avoid
- [inference] Treating any of these as tested on Illustrious-era models with today's trainers: almost all are SD1.5 work from 2023. The style-absorber trick in particular has no Illustrious test.
- [inference] Low variety from tools that capture many near-identical frames (the Qiita author's "same picture" problem, the user's own v3 pose and angle bias).

---

## 4. Character LoRAs trained from in-game models: Genshin, Honkai, Wuthering Waves, Star Rail, Honor of Kings, Arena of Valor

- [community] Iuno (Wuthering Waves, Illustrious XL 2.0; created 2025-06-15, v2 on 2025-06-16): v2 was retrained on a large amount of data from the in-game model instead of illustrations; the author reports facial details closer to the game, the foot Tacet mark now rendering, improved outfit detail, back views added and stability at weight 1.0; the crescent-shaped bracelet still does not render properly. Recommended tags list the ornaments and outfit pieces explicitly. — https://civarchive.com/models/1634305
- [community] *snippet only*: Honkai: Star Rail LoRAs on Illustrious made from in-game screenshots (Fugue), an HSR style LoRA trained entirely on screenshots where about a third of the images contain characters, and HSR character LoRAs of 450 to 550+ cropped images. — https://civitai.com/models/1112804/fugue ; https://civitai.com/models/60078/honkai-star-rail-style ; https://civitai.com/models/1283424
- [community] *snippet only*: a tensor.art Genshin "all characters" LoRA trained on about 18k images of 107 characters notes that costume tags are needed to restore each character's features. — https://tensor.art/models/752050921284040211
- [community] *snippet only*: Honor of Kings character LoRAs on LiblibAI (Da Qiao, Xiao Qiao, Mulan, Daji skins) are trained on web images, one SD1.5 author notes poor compatibility across base models; a Diaochan skin LoRA on Krea 2 separates two forms with two trigger words. — https://www.liblib.art/modelinfo/ae1e5b7c30ec496892188dcac143b76e ; https://civitai.com/models/2750170
- [official] Danbooru on 2026-11-26: `arena_of_valor` has 155 posts; the largest AoV character tag is `butterfly_(arena_of_valor)` with 24 posts, most heroes have 1 to 11 and many have none. `honor_of_kings` has 438 posts; its largest character tag has 47. No skin-level costume tags exist for either game. — https://danbooru.donmai.us/tags.json?search[name_matches]=*arena_of_valor*&search[order]=count&limit=40 ; https://danbooru.donmai.us/tags.json?search[name_matches]=*honor_of_kings*&search[order]=count&limit=40
- [repo] Danbooru-style costume tags exist for big franchises, e.g. `keqing_(opulent_splendor)_(genshin_impact)`, `scaramouche_(kabukimono)_(genshin_impact)` (as seen in DeepGHS's character-data commits). — https://huggingface.co/datasets/deepghs/game_characters

Copy
- [inference] Iuno is the clearest public before/after: switching from illustrations to in-game model data improved face and small marks and added back views. It supports the user's 3D-first approach.

Avoid
- [inference] Expecting model data alone to fix the smallest accessories: Iuno's bracelet still failed. Small items need their own close-up coverage and their own checks.
- [inference] Any crawling factory for AoV heroes: with 0 to 24 Danbooru posts per hero, there is nothing to crawl, and Illustrious / NoobAI cannot know these characters from tags.

---

## 5. Multi-outfit LoRAs and outfit-tag naming conventions (Illustrious, NoobAI, Pony)

Conventions found
| Convention | Example | Where | Label |
|---|---|---|---|
| Danbooru costume tag | `barbara_(summertime_sparkle)_(genshin_impact)`; `ningguang_(orchid's_evening_gown)_(genshin_impact)` | okingjo 2023; Danbooru itself | [repo] |
| Short prefix token per outfit, followed by the outfit's normal tags (not pruned) | `fbk_saint, very long hair, floating crown, white corset, ..., x hair ornament, ...`; `fbk_bch, blue bikini, bikini skirt, ...`; `inaina_prstss, strapless dress, ...` | hollowstrawberry, Illustrious 0.1 line (kohaku-xl-beta5), 10 to 12 outfits per LoRA, created 2025-02-08 | [repo] |
| Character trigger + short outfit suffix | `baseout`, `flutterout` (Castorice) | Civitai | [community] *snippet only* |
| Shared character trigger + exactly one outfit trigger per prompt; mixing outfit triggers blends them | SeaArt listing | | [community] *snippet only* |
| One trigger + outfit described by ordinary tags only (outfit triggers dropped as unreliable) | Civitai | | [community] *snippet only* |
| No outfit token; core traits pruned into trigger, clothing tags kept, outfits reproduced from tag clusters | `surtr_arknights` + cluster tag lists | CyberHarem | [repo] |
| One trigger per outfit (each outfit a separate concept) | KurutAI | 2025-12 | [community] |
| Costume set with region fields head / face / top / bottom / shoes; `Naked`, `Original` protected | VNCCS | 2026 | [repo] |

Hollowstrawberry details
- [repo] Fubuki (12 entries): hairstyle variants sit inside each outfit's tag list (side braid, twin braids, braided ponytail, sidelocks); accessories are tagged per outfit (x hair ornament, hairclip, choker, mini crown, hair flower); two variants of an outfit share one prefix and differ only by tags. There is no identity-only token: identity rides along with every outfit prefix. — https://huggingface.co/hollowstrawberry/fubuki_10outfits_illustrious ; https://huggingface.co/hollowstrawberry/ina_6outfits_illustrious
- [repo] Discussion (June 2023): a wings-and-headgear look bled into every output; the owner's advice was to treat wings as an accessory tagged in some images and not others; the actual cause was a missing caption-extension setting, so the trainer ignored all captions. — https://huggingface.co/hollowstrawberry/stable-diffusion-guide/discussions/7

Lessons from multi-outfit guides
- [community] rentry multi-outfit notes (2023-05-12; a VTuber with 8 outfit categories and 15 combinations; Lion 8-bit; LoKr for quick tests; no regularisation): each outfit tagged with its own hairstyle and pieces; a hair clip that differs per outfit was left untagged so it is learned with the hairstyle; prompting "hoodie" produced a different VTuber until the garment was trained as "black sweater"; conceptually closer Danbooru tags trained better ("letterman jacket" beat "grey jacket"); a hat tagged "black headwear" absorbed its cat ears, and "beret" (a kind of headwear) leaked into another outfit; small items (shirt text, a necklace) were multiplied by copy-paste; the swimsuit set, padded with distilled images, drifted to a generic face. The author's conclusion: just train each outfit normally, one at a time. — https://rentry.co/sbrct
- [community] kataragi (2023-04-14): the principle that tagged elements stay promptable and untagged ones bind to the trigger; remove body-feature tags (eye colour, hair colour, length, bangs, eyebrows), keep outfit, background, pose and expression tags; 29 images x 10 repeats x 15 epochs (about 870 steps), dim 64, alpha 128, LR 1e-4; the author found the LoRA used without its trigger better for outfit changes. — https://note.com/redraw_0/n/n97eae4a23895
- [community] *snippet only*: Khanykov01's multi-outfit guide (2024-08-26, now "Comprehensive Anima and IllustriousXL Multi-Outfit LoRA Guide", gated on civitai.red): a roughly even split of images per outfit kept outfits from bleeding; about 30 images per added outfit at 10 repeats. — https://civitai.com/articles/6990
- [community] *snippet only*: a Civitai Illustrious / NoobAI guide: 4 repeats can burn or bleed, use it only when an outfit will not train at 3; multi-outfit characters take about 10 to 14 epochs; write character traits and each costume's tags in the same order in every caption. — https://civitai.com/articles/19224
- [community] *snippet only*: a Pony / Illustrious kemono guide says a balanced mix of clothed and unclothed images is good and an all-unclothed set also works. — https://note.com/hibikine_kage/n/n5b40aace1af6

Copy
- [inference] Identity token in every image, one outfit token per skin outfit, and the outfit's ordinary Danbooru tags kept after the token (hollowstrawberry). Keeping component tags leaves single pieces removable; pruning them gives a stronger token. The user's v2 pruned them; an A/B between the two is the cheapest open experiment.
- [inference] Skin outfit tokens in Danbooru costume form, e.g. `yue_(skin_name)` style names, because Illustrious and NoobAI learned that structure from Danbooru [inference: plausibly helps, untested].
- [inference] One tag per mesh group, checked against visibility data, to avoid the scope errors in the rentry notes (one tag swallowing a neighbouring piece).
- [inference] KurutAI's test of "basic outfits" against every checkpoint, and an even image split per outfit.

Avoid
- [inference] Outfit tokens that also carry identity (fbk_base style) if outfits must move between characters: mixing needs identity and outfit in separate tokens, which none of the public multi-outfit LoRAs does.
- [inference] Generic garment tags shared with other characters' training (the "hoodie" case) for signature pieces: use the specific Danbooru term plus the concept token.
- [inference] Distilled or edit-model images that bring a generic face.

---

## 6. Numbers: pictures, repeats, epochs, steps

| Source | Base | Pictures | Schedule | Rank | Notes | Label |
|---|---|---|---|---|---|---|
| CyberHarem v1.5 (2024) | SD1.5, 720 px | about 40 to 2,000+ per character; Surtr 500 raw to 1,347 crops | about 20 epochs, best at epoch 4 to 13 | dim 4 / alpha 2 | bs 8, LR 6e-4, reg on; about 1,000 test images per LoRA | [repo] |
| okingjo (2023) | SD1.5 AnyV3 | 43 to 164 per costume; 15 to 30 clothed and 15 to 30 nude snapshots per costume | repeats 10 to 30; 3 to 10 epochs, then 2 to 8 more at a tenth or a third of the LR | 64 to 128 (stated loosely) | up to 37,728 steps | [repo] |
| kataragi (2023) | SD1.5 | 29 | 10 repeats x 15 epochs (about 870 steps) | 64 / 128 | | [community] |
| Koikatsu thread (2023) | SD1.5 | 8 directions x 3 framings per outfit | | | | [community] |
| rentry style base (2023) | SD1.5 | 38 renders | 10 x 10 at 512 | 64 / 32 (style), 32 / 16 (character) | | [local] |
| Qiita VRChat (2025) | Illustrious-based | about 60 | about 20 epochs, done by about 15 | 16 / 2, Prodigy | 1,024 px | [community] |
| Khanykov01 (2024) | Illustrious / Anima | about 30 per outfit | 10 repeats | | even split per outfit | [community] snippet |
| Civitai guide 19224 | Illustrious / NoobAI | | 3 repeats (4 risky), 10 to 14 epochs multi-outfit | | | [community] snippet |
| KurutAI (2025) | not stated | screencap clusters | auto steps; retrain at 1.3x to 1.7x, never above 2x | | 30 test images | [community] |
| Rinne414 skill (2026) | Anima | any | repeats clamp(round(150 / n), 1, 10), about 1,500 steps | 32, LR 2e-5 | | [repo] |
| comfyui-mcp (2026) | FLUX.1-dev | 10 to 30 | 1,500 to 3,000 steps | 16 | identity by about a third of the run | [repo] |
| Anima note (2026) | Anima | 140 generated, 35 kept | defaults | | | [community] |
| 3D-data Civitai author | various | 25 renders + 5 drawings; 82 with 5 drawings | | | | [local] |

- [inference] The public numbers cluster at 20 to 60 pictures per outfit for hand-made LoRAs and 1,000+ crawled pictures for the factory. None of them targets millimetre-scale accessories; the user's ~150 to 200 pictures per hero is already above every hand-made precedent.

---

## 7. What failed (collected)

- [repo] CyberHarem: identity scores 0.98 to 0.999 while every card disclaims outfit accuracy; small anime-screencap datasets did not work well; LoRA quality was much lower before wrong-character filtering; the pivotal-tuning bundle broke Civitai's generator. — section 1.1 links
- [community] Iuno: the crescent bracelet still fails after retraining on game-model data. — https://civarchive.com/models/1634305
- [community] rentry multi-outfit: tag-scope errors, a garment tag that summoned another character, a face drifting through distilled images. — https://rentry.co/sbrct
- [repo] hollowstrawberry discussion: captions silently ignored (caption extension), all concepts merged into the trigger. — https://huggingface.co/hollowstrawberry/stable-diffusion-guide/discussions/7
- [repo] Rinne414: multi-line captions silently truncated by the trainer. — https://github.com/Rinne414/lora-training-skill
- [community] Anima note: a face tag in the common prompt broke back views; distorted faces and hands, wrong poses, near-duplicate compositions in batch output; human selection still needed. — https://note.com/sd1111sdxl_lab/n/ndac17d046ec5
- [community] Qiita VRChat: the LoRA produced the same picture again and again (low variety). — https://qiita.com/pandrabox/items/38ddec725b62ea5ed0be
- [local] Koikatsu and HS2: 3D look learned; hiding it by fewer steps or lower weight cost consistency. — https://rentry.org/og5t6
- [repo] VNCCS and CharacterSheet: invented unseen parts, view-to-view accessory drift, Anima altering details. — section 2 links
- [repo] agentY and comfyui-mcp: with/without comparisons dropped; read-only dataset mounts failed; progress parsing misled; both only smoke-tested. — section 1.3 links
- [local] Yue v1 to v3 (the user's own): ornaments lost at 0.1 to 1% pixel share from one viewpoint; Seedream restyles moved or invented accessories (110 of 194 rejected); physics artefacts, HDRI backgrounds, random camera heights and a 35 mm lens pushed odd poses and angles into the LoRA. — task brief; `E:\Projects\comfortable-vastai\reports\Few image character LoRA detail fidelity.md`

---

## 8. Nude or partly dressed training data, and the adult gate

- [repo] okingjo's 2023 LoRAs are the only public precedent found that adds nude 3D snapshots specifically so the costume can be removed or replaced; nude snapshots were about half of each costume's snapshot set; no before/after measurement was published. — section 3.3 links
- [repo] VNCCS builds a base character with or without clothes (NSFW switch) and says separate undressed sprites make dressing much easier; `Naked` is a protected costume. — https://github.com/AHEKOT/ComfyUI_VNCCS
- [repo] CyberHarem did not add nude training images on purpose (it trained on whatever the crawl returned) but tested outfit swaps and, on the cards checked, prompt columns whose names suggest nude prompts; its controllability score (Bikini Plus) is the only automatic outfit-adherence metric found. — section 1.1 links
- [community] *snippet only*: a Pony / Illustrious guide recommends a balanced clothed / unclothed mix and says an all-unclothed set also works. — https://note.com/hibikine_kage/n/n5b40aace1af6
- [inference] Gate. Nude or partly dressed renders, their captions and any nude evaluation prompts may only be produced for heroes who are adults and look adult. Precedents show why a gate has to be explicit: the automatic factory's test matrix carried its n_* columns by default, with no per-character age check visible on the cards, and the 2023 snapshot project states no age policy. Proposed gate points: (1) a per-hero `adult: true` flag in the hero metadata that the render step checks before calling hide-piece or borrow-body for nude variants; (2) the review program shows the flag and asks the person to confirm "adult and adult-looking" per hero before the nude subset is included (part of the single planned human step, not an extra one); (3) the evaluation matrix generator omits nude and partly dressed columns for any hero without the confirmed flag; (4) the borrow-body source skin must belong to the same adult hero.
- [inference] Where nudity is gated off, the requirement "another outfit must not drag the original garments in" can still be served by alternative-outfit renders (other skins of the same hero, swimsuit or underwear-free plain bodysuit layers) and by the leakage metric.

---

## 9. Copy / avoid matrix for this pipeline

| Requirement | Copy | From | Avoid |
|---|---|---|---|
| 1. Small accessories | Per-element checks beside the identity score; accessory close-ups rendered natively; specific Danbooru terms per piece; one tag per mesh group | Iuno (failure), rentry (copy-paste and tag scope), CyberHarem (what identity scores miss), local v2 checks | Trusting CCIP or face similarity for accessories; tags whose scope swallows neighbours; pruning accessories into the trigger without per-piece checks |
| 2. Any angle and framing | 360-degree rings per costume; 8 directions x 3 framings; head / half / full rendered per pose; camera columns in the test matrix | okingjo, Koikatsu thread, CyberHarem stage3, StdGEN | Repeated poses (become the default); random lens and height spread; edit-model inventions of unseen views |
| 3. Mixable concept tags | Identity token always; outfit token per skin; outfit's ordinary tags kept after the token (A/B against pruned); region groups from mesh data | hollowstrawberry, okingjo, VNCCS, CyberHarem clusters | Outfit tokens that also carry identity; generic shared garment tags for signature pieces |
| 4. Outfit not baked in | Paired clothed / nude rings per costume for adult heroes; alternative-outfit renders; Bikini-Plus-style leakage metric with original garments in the negative list; "basic outfit" test prompts | okingjo, VNCCS, CyberHarem, KurutAI | Nude data or nude test prompts for heroes without a confirmed adult flag |
| Automation and the one human step | Manifest with reasons; approval hash checked by the trainer; PASS / WARN / FAIL doctor with quarantine; coverage meter; cached stages; atomic staging; strength-0 control | agentY, Rinne414, lora-dataset-studio, neme-anima, comfyui-mcp | A factory with no human step and disclaimers (CyberHarem); untested smoke-level tooling taken as proven |
| Render look | Toon render look absorbed into a training base merged from a style LoRA trained across many heroes; or tag `3d` consistently | KKMix, copier, rentry, Civitai 3D-data author | Hiding the look with fewer steps or lower weight |

---

## 10. Gaps, pages I could not open, claims not confirmed at a primary source

Could not open or only saw snippets
- Civitai articles 6990 (Khanykov01), 19224, 11805 (Blender dataset) and the Pony/Illustrious multiple-costume article: 403, login wall or civitai.red gate; only search snippets used.
- narugo1992's pivotal-tuning article (Civitai 2494): 404 on the mirror.
- tensor.art Genshin all-characters page: 403; snippet only.
- hollowstrawberry kohya-colab deepwiki page: 429.
- CyberHarem's overall Score formula: not documented in cards or README.
- sdeval's AI Corrupt score direction: not documented.

Not researched (search budget exhausted)
- Daz3D-to-LoRA guides; Koikatsu clothing-state workflows beyond general advice; separate hair-token or ornament-token precedents across characters; vendor game-studio trainers (Scenario, Layer); MMD-specific render guides beyond the snippets.

Claims relied on without primary confirmation
- KurutAI's "3x faster on WSL2 with Triton" claim.
- deepghs-mcp's "20 to 40% wrong-character noise" claim.
- Khanykov01's even-split and 30-images-at-10-repeats advice; the 3-versus-4-repeats and 10-to-14-epoch advice; the Castorice suffix tokens; the SeaArt "one outfit trigger at a time" warning; the Blender guide's 6 to 9 angles; the kemono guide's clothed / unclothed mix (all search snippets).
- The 2023 board-thread claims about shaders and style-merged bases (anonymous posts).
- Iuno's improvement claims (uploader's own description).
- VNCCS 3.4 version (README heading; no tagged release).

Open questions
- Does CCIP give usable identity scores on toon renders and Seedream restyles of AoV heroes? It was trained on 2D illustrations and filters 3D out.
- Does adding paired nude renders measurably reduce outfit leakage on Illustrious / Amanatsu, and at what ratio? No published measurement exists.
- Can a separate hair or ornament token be moved between characters without dragging identity? No precedent found.
- Does a style-absorber base (KKMix pattern) work on Illustrious with rig-roster's toon look, and does it beat Seedream restyling for accessory fidelity?
- Do Danbooru-form skin tokens benefit from Illustrious priors compared with plain `yue_dress`-style tokens?

---

## 11. Sources (all links used)

Factories and tools
- https://github.com/deepghs/cyberharem ; https://api.github.com/repos/deepghs/cyberharem
- https://huggingface.co/CyberHarem
- https://huggingface.co/CyberHarem/surtr_arknights/raw/main/README.md
- https://huggingface.co/CyberHarem/dusk_arknights/raw/main/README.md
- https://huggingface.co/CyberHarem/dusk_arknights/raw/main/1645/metrics.json
- https://huggingface.co/CyberHarem/venti_genshin/raw/main/README.md
- https://huggingface.co/datasets/CyberHarem/surtr_arknights/raw/main/README.md
- https://huggingface.co/api/models/CyberHarem/surtr_arknights
- https://civarchive.com/articles/1964 (narugo1992, 2023-08-26)
- https://civarchive.com/articles/3860 (narugo1992, 2024-02-12)
- https://github.com/deepghs/waifuc ; https://api.github.com/repos/deepghs/waifuc
- https://deepghs.org/waifuc/main/advanced_guides/ccip/index.html
- https://huggingface.co/deepghs/ccip
- https://dghs-imgutils.deepghs.org/main/api_doc/tagging/character.html
- https://github.com/deepghs/sdeval
- https://deepghs.org/sdeval/main/_modules/sdeval/controllability/bikini_plus.html
- https://deepghs.org/sdeval/main/api_doc/controllability/bikini_plus.html
- https://deepghs.org/sdeval/main/api_doc/corrupt/aicorrupt.html
- https://github.com/citronlegacy/deepghs-mcp
- https://github.com/negaga53/neme-anima ; https://api.github.com/repos/negaga53/neme-anima
- https://civarchive.com/articles/24027/how-i-create-multi-outfit-anime-loras-my-full-workflow
- https://github.com/Rinne414/lora-training-skill ; https://api.github.com/repos/Rinne414/lora-training-skill
- https://github.com/szprivate/agentY/issues/75
- https://comfyui-mcp.artokun.io/docs/blog/lora-trainer-p1
- https://github.com/perfectgf/lora-dataset-studio ; https://api.github.com/repos/perfectgf/lora-dataset-studio
- https://note.com/sd1111sdxl_lab/n/ndac17d046ec5
- https://github.com/Justin21523/anime-lora-pipeline
- https://github.com/hollowstrawberry/kohya-colab

Suites and research
- https://github.com/AHEKOT/ComfyUI_VNCCS ; https://api.github.com/repos/AHEKOT/ComfyUI_VNCCS
- https://www.runcomfy.com/comfyui-nodes/ComfyUI_VNCCS/dataset-generator
- https://lilting.ch/en/articles/vnccs-utils-qwen-detailer-investigation (local)
- https://arxiv.org/html/2411.05738v2 ; https://arxiv.org/abs/2601.07660 (local)
- https://arxiv.org/html/2402.17214v3 (local)
- https://arxiv.org/html/2502.01720v2 (local)
- https://huggingface.co/datasets/Mitsua/vroid-image-dataset-lite (local)
- https://tantk.github.io/spriteforge-pipeline (local)
- https://huggingface.co/alissonerdx/charactersheet
- https://arxiv.org/abs/2305.16311 (Break-A-Scene, local)

3D-to-LoRA guides and game-model LoRAs
- https://ai-art.blog.jp/archives/22474125.html
- https://huggingface.co/RedRayz/MyLora ; https://huggingface.co/api/models/RedRayz/MyLora
- https://rentry.org/og5t6 ; https://rentry.org/bp87n ; https://rentry.co/Copier_LoRA (local)
- https://qiita.com/pandrabox/items/38ddec725b62ea5ed0be
- https://note.com/yatoracat/n/n96d99f0b4fe5 ; https://hackmd.io/@reneil1337/avatar-lora ; https://www.taneyats.com/entry/lora-larning-stable-diffusion
- https://huggingface.co/okingjo/Multi-identifier_LORA_Model/raw/main/README.md ; https://huggingface.co/api/models/okingjo/Multi-identifier_LORA_Model
- https://huggingface.co/okingjo/Single-identifier_LORA_Model/raw/main/README.md ; https://huggingface.co/api/models/okingjo/Single-identifier_LORA_Model
- https://www.hoyolab.com/article/5431938
- https://civarchive.com/seaart/models/667c39142250f756709044dddf39a3e3/versions/3bd6d2606d846fd26dafd0275e588d2e (local)
- https://civitai.com/articles/11805/making-a-dataset-with-blender-for-a-character-lora (snippet)
- https://civarchive.com/articles/11814/style-capture-use-3dpolygonal-images-in-your-lora-with-this-one-simple-trick (local)
- https://github.com/glenn-de-backer/anglecraft ; https://extensions.blender.org/add-ons/rendersynth/ (local)
- https://civarchive.com/models/1634305
- https://civitai.com/models/1112804/fugue ; https://civitai.com/models/60078/honkai-star-rail-style ; https://civitai.com/models/1283424 (snippets)
- https://tensor.art/models/752050921284040211 (snippet)
- https://www.liblib.art/modelinfo/ae1e5b7c30ec496892188dcac143b76e ; https://civitai.com/models/2750170 (snippets)
- https://danbooru.donmai.us/tags.json?search[name_matches]=*arena_of_valor*&search[order]=count&limit=40
- https://danbooru.donmai.us/tags.json?search[name_matches]=*honor_of_kings*&search[order]=count&limit=40
- https://huggingface.co/datasets/deepghs/game_characters

Multi-outfit conventions
- https://huggingface.co/hollowstrawberry/fubuki_10outfits_illustrious ; https://huggingface.co/api/models/hollowstrawberry/fubuki_10outfits_illustrious
- https://huggingface.co/hollowstrawberry/ina_6outfits_illustrious
- https://huggingface.co/hollowstrawberry/stable-diffusion-guide/discussions/7
- https://rentry.co/sbrct
- https://note.com/redraw_0/n/n97eae4a23895
- https://civitai.com/articles/6990 (snippet; gated)
- https://civitai.com/articles/19224 (snippet)
- https://note.com/hibikine_kage/n/n5b40aace1af6 (snippet)

Local
- `E:\Projects\comfortable-vastai\research_notes\Few image character LoRA detail fidelity\data_bootstrapping.md`, `training_fixes.md`
- `E:\Projects\comfortable-vastai\reports\Few image character LoRA detail fidelity.md`
- `E:\Database\Yue\yue_aov_v2\caption_guide.md`
