# Amanatsu v1.1 against v2 with the existing Yue LoRAs (run 2026-11-26/27)

The cheap test from the report's pilot plan: score the existing Yue LoRAs per design element on both Amanatsu files,
with no new training. Pictures, manifest, blind key, raw answers and the analysis are kept in
`E:\Database\Yue\amanatsu_compare_2026-11-26\`.

## Setup

- GPU: Vast.ai RTX 4090 (Sweden, $0.48/h), instance 62694950, ComfyUI through Comfortable with `--highvram` and PyTorch
  attention. Auto-stopped after the batch.
- Checkpoints, verified by SHA256 on the instance: Amanatsu v1.1 `0842c2a1d8b8982d0421…` (Civitai 1496755) and Amanatsu
  v2 `190dec1694ad327926c2…` (Civitai 2288934).
- LoRAs (from `C:\Users\KNP\Comfortable\loras`, base read from each file's header):

| Short name | File | Trained on | Data | Network |
|---|---|---|---|---|
| 12pic WAI-trained | `yue_arena_of_valor_il` | WAI-Illustrious v17 | 12 pictures (10 renders, 2 official) | LoRA rank 16 / alpha 8, 1,000 steps |
| 12pic v2-trained | `yue_arena_of_valor_amanatsu2` | Amanatsu v2 | the same 12 pictures | same |
| v2set rank32 | `yue_aov_v2_lora32` | Amanatsu v2 | v2 dataset: 203 renders, 84 Seedream restyles x2, 2 official x4 (379 samples) | LoRA rank 32 / alpha 16, 1,600 steps |
| v2set LoCon | `yue_aov_v2_locon` | Amanatsu v2 | same | LyCORIS LoCon 32/16, conv 16/8 |
| v2set rank32+TE | `yue_aov_v2_lora32_te` | Amanatsu v2 | same | rank 32 plus text encoder |

- Grid: 2 checkpoints x 5 LoRAs x 6 views (portrait, upper body, cowboy shot, full body front, from behind, from side) x 3
  seeds (1234, 77, 2026) = 180 pictures at 832x1216, Euler a, normal scheduler, 25 steps, CFG 6, LoRA 1.0 on model and
  CLIP. Each LoRA family was prompted in its own training tags: the 12-picture pair with the design tags of its captions
  (`braid, blunt bangs, hair ornament, earrings, facial mark, see-through, red tassel knot, yellow sash, detached sleeves,
  side slit`, without `hair rings` and `black dress`), the v2-dataset LoRAs with `yue_hair, yue_hair_ornament, yue_dress`
  plus face tags. No `3d` in either prompt. Negative: `worst quality, bad quality, low quality, signature, watermark, text`.
- Speed: 180 pictures in 563 s on the 4090, about 3.1 s each including checkpoint and LoRA switches.

## Scoring

Blind: every picture was copied under a hashed name, and the key stayed out of the scorers' reach. Six real renders of
Yue were mixed in as hidden controls. Ten Claude agents answered one closed, descriptive question per element ("what shape
is the most prominent ornament on the front of the head?", with options covering the true design and common wrong
forms); correctness was computed afterwards from the design spec, so no question named the expected answer. 24 pictures
were scored twice by a separate agent to measure agreement.

### How far the scorers can be trusted

| Element | Controls read right | Agreement between two scorers |
|---|---|---|
| hair colour | 6/6 | 22/24 |
| braid | 6/6 | 14/20 |
| front ornament | 3/5 | 24/24 |
| back ornament | 3/3 | 14/18 |
| earrings | 5/5 | 21/24 |
| ears | 1/4 | 15/24 |
| eye colour | 4/4 | 18/20 |
| eye makeup | 4/4 | 24/24 |
| chest knots | 4/5 | 18/23 |
| sash | 3/4 | 12/17 |
| hip cord | 3/5 | 16/16 |
| dress top | 4/5 | 23/24 |
| skirt panels | 4/4 | 13/14 |
| side slit | 4/4 | 14/16 |
| sleeves | 5/5 | 17/18 |
| extra hair ornaments | 3/6 | 17/24 |
| cyan gem elsewhere | 6/6 | 23/24 |

Reliable enough to compare: hair, front ornament, earrings, eye colour, eye makeup, hip cord, dress top, skirt panels,
sleeves, cyan gem elsewhere. Unreliable: ears (the scorers called Yue's real pointed ears round on 3 of 4 controls) and
extra hair ornaments (the true design's gold braid cuff gets counted as an extra piece). The front ornament is
under-counted (2 of 5 controls missed). Braid, back ornament and sash are in between.

## Results

Share correct where the element could be judged; small details = braid, front and back ornament, earrings, ears, eye
colour, eye makeup, chest knots, sash, hip cord; outfit = dress top, skirt panels, side slit, sleeves; no leaks = no extra
hair ornaments and no cyan gem away from the hip.

| LoRA | Checkpoint | Small details | Outfit | No leaks | Broken |
|---|---|---|---|---|---|
| 12pic WAI-trained | v1.1 | 23% (34/151) | 39% (23/59) | 67% (24/36) | 0/18 |
| 12pic WAI-trained | v2 | 21% (33/154) | 55% (32/58) | 47% (17/36) | 1/18 |
| 12pic v2-trained | v1.1 | 18% (29/159) | 41% (25/61) | 56% (20/36) | 0/18 |
| 12pic v2-trained | v2 | 21% (33/156) | 57% (33/58) | 56% (20/36) | 0/18 |
| v2set LoCon | v1.1 | 61% (96/158) | 87% (47/54) | 61% (22/36) | 0/18 |
| v2set LoCon | v2 | 62% (99/160) | 86% (48/56) | 64% (23/36) | 1/18 |
| v2set rank32 | v1.1 | 57% (88/155) | 95% (53/56) | 67% (24/36) | 0/18 |
| v2set rank32 | v2 | 63% (100/159) | 91% (49/54) | 69% (25/36) | 0/18 |
| v2set rank32+TE | v1.1 | 58% (93/161) | 89% (49/55) | 53% (19/36) | 0/18 |
| v2set rank32+TE | v2 | 69% (112/163) | 91% (50/55) | 69% (25/36) | 0/18 |

Selected elements (12pic pair against the v2-dataset trio, ranges over checkpoints): front X hairpin 0-6% against
50-78%; braid arch 6-46% against 94-100%; hip cord with gem 0-21% against 50-92%; detached sleeves with blue lining
12-33% against 93-100%; amber eyes 0% against 50-79%. Still weak in the best cell (rank32+TE on v2): back clasp 62%,
earrings 61%, eye makeup 61%, skirt-panel pattern 58%, sash knot 67%.

Paired comparison, same LoRA, view and seed, counting which checkpoint got more small details right:

| LoRA | v1.1 better | v2 better | Tie | Sign test (two-sided) |
|---|---|---|---|---|
| 12pic WAI-trained | 4 | 4 | 10 | n.s. |
| 12pic v2-trained | 4 | 9 | 5 | p about 0.27 |
| v2set LoCon | 7 | 7 | 4 | n.s. |
| v2set rank32 | 2 | 10 | 6 | p about 0.04 |
| v2set rank32+TE | 4 | 12 | 2 | p about 0.08 |
| The three v2-dataset LoRAs pooled | 13 | 29 | 12 | p about 0.02 |

Every generated picture was judged a 2D drawing or painting (179 of 180), so the renders' 3D look did not leak into
prompts without the `3d` tag, for either data set.

## Reading

1. **The data set decides, the checkpoint only adjusts.** The v2 data set (more pictures, more angles, concept tags,
   restyles) moved small-detail accuracy from about 20% to about 60-69% and outfit accuracy from about 40-57% to
   86-95%. The 12-picture and v2-dataset LoRAs also differ in rank (16 against 32) and steps, so this is not a pure data
   effect, but the three v2-dataset arms (plain, LoCon, text encoder) differ far less among themselves than from the
   12-picture pair, which points at the data.
2. **Training on the checkpoint you generate with is worth a few points.** The v2-trained LoRAs scored 5-11 points
   higher on v2 than on v1.1 (pooled paired test p about 0.02). They still work on v1.1, so a library trained on one file
   stays usable on the other.
3. **v2 punishes LoRAs trained elsewhere.** The WAI-trained LoRA scattered the cyan gem much more on v2 (clean in 4 of
   18 pictures against 16 of 18 on v1.1) and drew floating ribbon artefacts (see the contact sheet). This matches the
   author's warning that the Hassaku v3 line is less compatible with Illustrious LoRAs, and matters for third-party style
   LoRAs used with v2.
4. **Conv layers and text-encoder training are not settled.** LoCon was no better than plain rank 32 overall; the
   text-encoder arm was best on v2 (69%) but within the noise of 18 pictures per cell.
5. **The look differs.** v1.1 renders softer and more painterly, v2 flatter and closer to cel shading (contact sheets in
   `reports/figures/amanatsu_v1.1_seed1234.jpg` and `amanatsu_v2_seed1234.jpg`).

## Caveats

18 pictures per cell; scorer limits as listed above; no LoRA trained on v1.1 was available, so "v1.1 as target"
was not measured with a v1.1-trained LoRA; one style only (default look, white background); the 12-picture and
v2-dataset LoRAs differ in more than data.
