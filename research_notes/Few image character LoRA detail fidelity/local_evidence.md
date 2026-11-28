# Local evidence: the case being diagnosed (first-hand measurements, 2026-11-22)

These notes are not from the web. They come from the actual training run, the trained LoRA file, the 12 training
pictures and the 200 generated pictures of this project. Everything marked **measured** was computed from those files;
everything marked **observed** was seen by comparing pictures side by side; **inferred** means a reasoned conclusion
that was not tested (the GPU instance is gone, so no new generations were made for this diagnosis).

Figures (already made, can be linked from the report with these relative paths from `reports/`):
- `figures/details-dataset-vs-generated.jpg`: top row = what the training pictures show (face, knot buttons, sash knot,
  full body), bottom row = what the LoRA drew.
- `figures/token-grain.jpg`: the full-body training picture at 832x1248, and the same picture averaged into 16 px and
  32 px blocks (the token sizes of the two UNet levels the LoRA changed).

## 1. The case

- Character: an adult mage from a mobile MOBA (official design; almost no fan art exists).
- Dataset: 12 pictures. 10 are screenshots of the official 3D model in a web viewer, all 1024x1536, plain dark-grey
  backdrop, neutral A-pose: face 3/4 view, head profile, head from behind (2), upper body from above, chest close-up,
  torso close-up, back, side (cowboy), one front full body. 2 are official 2D art: the splash illustration cut out on
  transparency (800x704, the figure about 250 px tall) and a 447x447 thumbnail of the face.
- Base model: WAI-Illustrious v17 (SDXL family, epsilon prediction).
- Training (read back from the LoRA file's metadata, **measured**): kohya sd-scripts `sdxl_train_network.py`,
  `networks.lora`, rank 16, alpha 8, UNet only (0 text-encoder modules in the file), AdamW, lr 1e-4, cosine schedule,
  1000 steps at batch 2 (2000 samples, 143 epochs, each picture seen about 167 times), `min_snr_gamma 5`, L2 loss,
  no noise offset, no caption dropout, latents cached, bf16. Buckets actually used: 10 pictures at 832x1216,
  1 at 768x704, 1 at 384x384 (the thumbnail). The 1024x1536 originals were reduced to about 81% linear size to fit
  the 1024x1024 pixel budget.
- Captions: Danbooru-style tags per picture. The trigger `yue_arena_of_valor` is in all 12. Outfit parts were tagged
  where visible (`red tassel knot`, `yellow sash`, `detached sleeves`, `see-through`, `hair ornament`, ...), and the
  renders carry `3d, simple background, grey background`.
- Test generation (200 pictures): 832x1216 (one pose 1216x832), 25 steps, Euler ancestral, CFG 6, single pass (no
  hires fix, no detailer), character LoRA at 0.85 plus one of 20 style LoRAs at 0.7-1.2, prompt
  `masterpiece, best quality, amazing quality, <style trigger>, yue_arena_of_valor, 1girl, solo, long hair, purple hair, hair rings, black dress, <pose tags>`,
  and `3d` added to the negative prompt for every style except the 3D one. An earlier test without any style LoRA used
  the character LoRA at 1.0 and the same character tags.

## 2. What exactly is wrong (observed, see `figures/details-dataset-vs-generated.jpg`)

The LoRA reproduces a "bag of attributes" (palette, materials, which kinds of element exist) but not their exact
shape, count or place:

| Design element in the dataset | What was generated |
|---|---|
| Hair colour (periwinkle), very long straight hair | Correct in all pictures |
| One large braided arch standing over the head | A small braided loop on top, or two small rings (the prompt said `hair rings`) |
| Blunt uneven fringe | Generic anime bangs with hair between the eyes |
| Amber eyes, blue eyeshadow wings, small square gold earring, pointed ears | Blue or violet eyes, no eye marks, no earring, round ears |
| Pale-yellow ribbon ornaments, red hair tie, a gold hairpin of two interlocked squares, a plate with a ring at the back | Missing; at most a small tie at the base of the braid |
| High collar with embossed cloud swirls, sheer chest panel | Present, roughly right |
| Two separate red frog-knot buttons, placed diagonally | A red cord with small knots along the collar, or one knot: right colour and area, wrong shape and count |
| Pale-yellow sash crossing in a V with a flat woven knot of three interlocked diamonds | Gold diamond brooches or gold chain trim; in one styled portrait the woven motif appears at the collar instead of the waist |
| Black-to-blue gradient front panel with orange and grey endless-knot swirls, side slit | Plain black dress with a slit; the panel and its pattern are missing; dress length changes from picture to picture |
| Long red braided rope hanging from the hip with a turquoise gem and a pale tassel | A red rope tied around the thigh like a garter; the gem turns up on a wrist cuff |
| Wide detached sleeves, charcoal outside, blue lining with grey loop pattern | Dark detached sleeves with blue lining appear, the pattern does not |

With a style LoRA added the same errors get stronger: outfit details simplify further and the dress often becomes a
generic short black dress.

## 3. Measurements

### 3.1 Which layers the LoRA changed (measured from the .safetensors file)

- 722 adapted modules, all rank 16, all inside UNet transformer (attention) blocks: `input_blocks` 4, 5, 7, 8,
  `middle_block`, `output_blocks` 0-5. There are **no** modules in the 320-channel, highest-resolution level
  (`input_blocks` 1-2, `output_blocks` 6-8, which have no attention in SDXL) and **no** ResNet/convolution modules.
- Computing each module's weight change (alpha/rank x up x down) and summing its squares:
  - by resolution level: 1280-channel level (works at 1/32 of the picture): 612 modules, **94.8%** of the squared
    weight change; 640-channel level (1/16 of the picture): 110 modules, **5.2%**.
  - by layer type: feed-forward 79.0%, cross-attention to the prompt 12.8%, self-attention 7.5%, projections 0.7%.
- For an 832x1216 picture that means the adapted layers see 52x76 tokens (16 px each) and 26x38 tokens (32 px each).
  The layers that draw at latent resolution (104x152, 8 px per cell) were not adapted at all.
- Caveat: squared weight change is a proxy for where the LoRA put its capacity, not a measurement of its effect on the
  picture.

### 3.2 How much of the training signal each design element gets (measured by colour segmentation)

Share of all training pixels, each picture at the size it was trained at (the denoising loss is an unweighted mean
over positions, so this is roughly each element's share of the loss before any weighting):

| Element | Share of training pixels |
|---|---|
| Plain backdrop | 42.9% |
| Dark dress, sheer panel and everything not listed | 32.3% |
| Hair | 14.8% |
| Skin | 4.1% |
| Pale-yellow parts (sash, knot, ribbons, hairpin, plate) | 2.5% |
| Saturated blue (skirt panel, sleeve lining) | 1.9% |
| Red parts (knot buttons, rope tassel, hair tie) | 1.0% |
| Orange swirl on the skirt | 0.5% |

The eyes, earring and eye marks are too small to segment by colour; by inspection they are readable in 2 of the 12
pictures and cover well under 0.5% of the pixels.

### 3.3 How large each detail is, in tokens of the adapted layers (measured)

| Detail | Close-up pictures | In the only front full-body picture |
|---|---|---|
| The two red knot buttons | 257x178 px and 284x121 px in the chest close-up (about 16x11 and 18x8 tokens of 16 px); 139x59 and 108x75 px in the portrait | 65x30 px for both together: 4x2 tokens of 16 px, 2x1 tokens of 32 px |
| Sash knot (three interlocked diamonds) | about 245x270 px in the single torso close-up (about 15x17 tokens of 16 px) | about 40x70 px: about 2.5x4.4 tokens of 16 px, 1.3x2.2 tokens of 32 px |
| Hairpin of two interlocked squares | readable in 2 pictures (from behind, from above) | not visible |

Each of these details is seen at a learnable size in 1 to 3 pictures and each time from one viewpoint only. In the
pictures that show the whole character it shrinks to a few tokens.

### 3.4 Loss weighting over noise levels (computed from the SDXL training schedule)

With epsilon prediction and Min-SNR gamma 5 the weight is min(SNR, 5) / SNR:
- 147 of the 1000 timesteps (t < 147, sigma below about 0.45) get a weight below 1.
- t 0-50 (sigma 0.03-0.22): mean weight 0.12, 0.7% of the total loss weight instead of 5%.
- t 50-100 (sigma 0.23-0.34): mean weight 0.41, 2.2% instead of 5%.
- t 100-200: mean weight 0.90. Above t = 200 the weight is 1.
- So the lowest-noise tenth of the schedule got 2.9% of the loss weight instead of 10%, and with 2000 samples in the
  run each picture was seen about 17 times at those noise levels.

### 3.5 Captions against prompts (measured)

- Tags that the captions attached to the design but that the 200-picture prompts never used (number of training
  pictures carrying the tag): `3d` 10, `braid` 9, `hair ornament` 6, `yellow sash` 6, `sleeveless` 5, `see-through` 5,
  `red tassel knot` 5, `detached sleeves` 5, `earrings` 4, `blunt bangs` 3, `wide sleeves` 3, `side slit` 3,
  `blue dress` 3, `red tassel` 3, `facial mark` 2, `yellow hair ornament` 2, `sandals` 2.
- Eye colour was tagged in only 2 pictures, with two different tags (`yellow eyes`, `orange eyes`), and never prompted.
- The prompts did use `black dress` and `hair rings`, generic tags for which the base model has strong pictures of its
  own (a plain black dress; two ring-shaped buns).
- `3d` was in 10 of 12 captions and in the negative prompt of 190 of the 200 pictures.

## 4. Reading of the evidence (inferred, in order of estimated weight)

1. **Too little signal per detail.** A detail's share of the gradient is roughly its area times how often it appears.
   The knots, hairpin, earring and eye colour each hold between about 0.1% and 1% of the training pixels and are seen
   from one viewpoint. Hair and the dress body hold about half of the non-backdrop pixels, so they are learned first
   and best. Nothing in the data shows the details in other poses, so in a new pose the model falls back on the base
   model's generic version.
2. **The LoRA could only change coarse layers.** 95% of its weight change sits where one token covers 32x32 px, 5% at
   16x16 px, none in the convolution layers that draw at 8 px. A two-token-wide knot can be marked as "something red
   here" at that grain, but not drawn with its real shape. This matches the symptom exactly: right elements, right
   colours, wrong geometry.
3. **Prompts and captions did not match.** The captions tied the outfit parts to ordinary tags, and the test prompts
   left those tags out while adding generic ones (`black dress`, `hair rings`) and putting `3d`, the tag on 10 of 12
   training pictures, into the negative prompt.
4. **Style LoRAs were summed on top.** Two LoRAs add their weight changes in the same attention layers; a style LoRA
   changes exactly the fine rendering that the character's details live in.
5. **One rendering style in the data.** 10 of 12 pictures are 3D renders with flat shading, so the details were learned
   as they look in that render and have to be translated to 2D anime at generation time.
6. **Resolution limits of the model.** The 4-channel SDXL VAE and a single 832x1216 pass leave a full-body knot only a
   few latent cells wide; no hires fix or regional detailer was used.
7. **Loss weighting (minor).** Min-SNR gamma 5 gave the lowest-noise tenth of the schedule 2.9% of the loss weight
   instead of 10%. This affects the crispness of small features more than their shape.

Not the cause, on the evidence: rank or step count as such (rank 16 over 722 modules is ample for one character, and
the step-750 and step-1000 checkpoints look alike).

## 5. What the owner can work with (for the recommendations)

- Runs ComfyUI on rented GPUs (usually an RTX 5090) through their own dashboard, which now has a built-in SDXL LoRA
  trainer based on kohya sd-scripts (rank, steps, learning rate, batch size and resolution are settable; LoCon/LyCORIS,
  masked loss, crops and text-encoder training are not exposed yet but sd-scripts supports them).
- The project's own model catalogue (checked live on 2026-11-08 according to its research notes) offers, among others:
  Illustrious / NoobAI checkpoints with many style LoRAs; Qwen-Image 2.1 Turbo (generation and instruction editing with
  up to 10 reference pictures); Qwen-Image-Edit 2511 with a "multiple angles" LoRA (new camera angles of a character
  from one picture); IP-Adapter Plus for SDXL; a Krea 2 style-reference LoRA; Anima, Z-Image, MOSS-Image; SDPose and
  ControlNets for pose; Impact Pack FaceDetailer; image-to-3D (TRELLIS.2). The report should say which of the methods
  it recommends map onto these.
- The owner works in Blender on other projects, and 10 of the 12 pictures are viewer screenshots of the official 3D model, so
  getting the model itself (or more screenshots from the same viewer: more angles, more close-ups) is realistic.
- Goal: the same character with correct design details in many poses and in many art styles, starting from official
  art and 3D renders only.
