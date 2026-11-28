# Local evidence: what the earlier Yue rounds and the 3D library show (measured 2026-11-26)

These numbers come from the project's own files, not from the web. "Measured" means computed from the files named;
keyword counts are approximate (a rejection reason can mention several causes, and a keyword can match a sentence
that says a piece is fine).

## 1. The 3D library

- `E:\AoV\export\stage.json` (built from the game's own `CActorInfo` descriptions) lists **49 heroes and 580 skins**
  (Flowborn is left out on the user's instruction). Skins per hero: Butterfly 26, Tel'Annas 24, Krixi 23, Violet 22,
  Lauriel 19, Airi 18; Veres, Diaochan, Capheny, Veera and Alice 17; ... Yue 8; Dolia and Bonnie 6; Erin 5;
  Goverra 3; Chealotte and Wonder Woman 2; Dyadia and Evita 1. Median about 12. Each skin is a different outfit
  (often with different hair) on the same identity: natural outfit variety for separating identity from clothing.
- The exported FBX use the game's own textures, often 512 px (e.g. Yue's `5451_Aim_Body_D_512_1.png`), so close-ups
  above roughly texture resolution show blur.
- rig-roster already has: toon and path-traced shading, hiding any mesh piece, "bare" limbs in skin colour,
  "borrow body" from the hero's most revealing skin (refit by bone names), multi-angle "Round the model" capture with
  Danbooru caption files, headless `snapshot --round`. Body census (memory, 2026-11-26): a skin's skeleton matches the
  hero's first skin within 1% in only 168 of 537 skins (277 within 5%), so a donor body must be refitted, not copied.

## 2. Yue v1 (12 pictures, the prior report)

See `reports/Few image character LoRA detail fidelity.md`: ornaments lost; each held about 0.1-1% of the training
pixels from one viewpoint; the LoRA (rank 16, UNet attention only) wrote 94.8% of its change at the 1/32 level.
Prompting with the training tags recovered most details (addendum, 2026-11-23).

## 3. Yue v2: Seedream 5.5 restyles checked by a vision model (`E:\Database\Yue\yue_aov_v2\check_results.json`)

409 checked pictures: 215 renders (203 kept, 12 rejected) and **194 Seedream 5.5 restyles (84 kept, 110 rejected:
43% pass)**. The checker recorded per picture: keep, reason, braid count, front X ornament, back clasp, extra hair
accessories, free-text issues, caption.

Keep rate by style (10 styles, 18-21 pictures each):

| Style | Kept |
|---|---|
| watercolor | 11/20 |
| anime-cel | 10/19 |
| guofeng | 10/18 |
| retro-anime | 9/20 |
| splash-art, flat-bold, sketch-color, thick-paint | 8/18 to 8/21 |
| semi-real | 7/20 |
| pixiv-soft | 5/20 |

Keep rate by framing (measured): cowboy 14/18, full body 18/39, portrait 19/45, upper body 8/17, head 13/39,
hair-top 6/18, hip close-up 5/11, **eye close-up 0/7**. The close-ups, which carry the small details, fail most.

Rejection causes (keyword counts over the 110 rejections' reasons and issues):

| Cause | Rejections mentioning it |
|---|---|
| Extra or changed hair ornament (extra X pins, plus-shaped crosses) | 57 |
| The hip cord's cyan gem added or moved (chest, sleeve, arm, shoulder, braid cuff) | 50 |
| The red cord or tassel added or moved | 47 |
| Braid count or shape (two loops, braid reshaped) | 45 (11 with braid count other than 1) |
| Composition changed (zoomed out, head moved, torso added) | 24 |
| Chest knot buttons redesigned | 11 |
| Hair colour drift (paler, silver, darker) | 9 |
| Extra head or face shown where the render hides it | 6 |
| No reason recorded | 13 |

Reading: the dominant failure is **transplanting a described piece into a view that does not show it**: the prompt
described the whole design, and the model placed the gem, cord and hairpins wherever the crop had room. That is why
v3 recorded per-shot visibility, so that a restyle prompt can list only the visible pieces. 43 rejections also had
`extra_hair_accessories = true`.

## 4. Yue v3: posed Cycles renders with ray-cast visibility (`E:\Database\Yue\yue_aov_v3\visibility.jsonl`)

201 shots. For each piece: shots where it is seen (visible fraction >= 0.2 and projected size >= 16 px, the rule in
`captions.py`), shots where it is at least 128 px, and the median projected size when seen:

| Piece | Seen in | >= 128 px in | Median size |
|---|---|---|---|
| sleeves | 138 | 138 | 530 px |
| back cords | 60 | 56 | 580 px |
| sash | 96 | 92 | 379 px |
| shorts under dress | 79 | 79 | 295 px |
| rope ornament (gem) | 81 | 45 | 259 px |
| rope (hip cord) | 77 | 69 | 199 px |
| braid | 182 | 108 | 152 px |
| face | 141 | 84 | 149 px |
| hair clasp | 120 | 48 | 103 px |
| x hair ornament | 124 | 43 | 92 px |
| chinese knot | 99 | 21 | 89 px |
| backless dress | 16 | 6 | 64 px |
| earrings | 77 | 16 | 45 px |
| hair tie | 64 | 2 | 37 px |
| braid cuff | 94 | 4 | 34 px |
| eyes | 62 | 2 | 34 px |

Reading: even a 201-shot set with one close-up per pose shows the smallest pieces large only a handful of times
(eyes 2, hair tie 2, braid cuff 4, earrings 16). A shot planner should guarantee each small piece a minimum number of
large views from several angles, instead of hoping the pose loop produces them.

User feedback on v3 (2026-11-23): cloth and hair physics produced kinks and wobble; HDRI photo backgrounds, random
camera heights and a 35 mm lens made LoRA outputs adopt odd poses and camera angles.

## 5. The trainer as it stands (`dashboard/comfortable/kohya.py`, `trainer.py`)

kohya sd-scripts `sdxl_train_network.py`, `networks.lora`, rank 16, alpha rank/2, UNet only, AdamW, cosine, warm-up
5% (max 100), min-SNR 5, bf16, SDPA, latents cached, gradient checkpointing, buckets 384-1536 without upscaling, one
dataset folder with one subset (`num_repeats = 1`), v-pred flags when the file name says v-pred. Not exposed: network
module and `network_args` (LoCon, LoKr, DoRA), multiple subsets or resolutions, `keep_tokens`, shuffling, tag and
caption dropout, masked loss, text-encoder training, sample prompts. Z-Image and Krea 2 train through ComfyUI's core
nodes; those nodes burnt SDXL LoRAs and fail on Anima (measured 2026-11-22).
