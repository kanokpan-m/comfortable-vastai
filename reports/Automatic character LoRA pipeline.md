# One review per hero: an automatic pipeline from the 3D library to mixable character LoRAs

The library can feed an almost hands-off LoRA pipeline because every training picture can come from a 3D scene whose
contents are known exactly: which pieces are visible and how large, the camera angle, the pose, which garments are on.
The earlier Yue rounds failed where that knowledge went unused. The v2 Seedream 5.5 restyles were prompted with the
whole design, and 110 of 194 were rejected, mostly for drawing pieces the view does not show and for moving the hip
cord's gem. The v3 captions put the identity tag on all 201 pictures and the dress tag on every picture that shows the
body, so the LoRA could only learn "Yue in her dress". The small pieces were 256 px or larger in at most 6 of those 201
pictures, and the eyes never. The pipeline below uses the scene data at every step (shot plan, captions, restyle
prompts and masks, checks, the coverage view in the review) and keeps one human step: a person approves each hero's
dataset before training. One caution frames everything else: no paper, benchmark or community test measures what this
project needs (ornament fidelity, outfit leakage, hair and outfit swaps between characters), so the first hero, Yue v4,
is both the first production run and the experiment that fixes the settings for the other 48.

## The pipeline at a glance

| # | Stage | What runs | Who decides | Exists today |
|---|---|---|---|---|
| 0 | Library setup, once | Roster manifest; per-skin concept map (mesh piece to tag) and design spec drafted by agents; each hero's main face group; adult gate pre-filled from the game's lore | The person confirms once, in the review program | Staging data (`stage.json`); a design spec for Yue only |
| 1 | Shot plan | Camera bands, framing mix, close-up quotas per accessory, clothing states, poses from the game's clips | Automatic quota checks | Yue-only plan from v3 |
| 2 | Render | rig-roster headless: picture plus ID mask, visibility record, depth, normals, line art, OpenPose | Automatic plan-time checks | Capture exists; data exports missing |
| 3 | Caption | Written from scene data only, validated against Danbooru's tag list, `FIXED ||| DROPPABLE ||| FIXED` | Automatic | Partly (v3 `captions.py`) |
| 4 | Restyle | ComfyUI templates locked to the render (W1 SDXL, W2 Anima), one-piece repairs (W3), Seedream 5.5 for clothed extras only | Automatic, at most 3 tries | Parts in the catalogue; templates not built |
| 5 | Check | Pixel checks, then closed per-element questions on crops to a local vision model, taggers, identity score, age tripwire | Automatic; uncertain cases go to the review | v2's free-text vision check |
| 6 | Review | Review screen: coverage, triage, picture cards, approve-and-train with one bounded GPU approval | **The person (the one gate)** | No |
| 7 | Train | kohya sd-scripts v0.13.1, one LoRA per hero, subsets, loss masks | Automatic | Trainer exists; most options missing |
| 8 | Evaluate | Fixed grid, hard gates, automatic checkpoint choice, retry inside the approved budget | Automatic | No |
| 9 | Package | LoRA, usage card, ComfyUI generation template with detailers | Automatic | No |

The decisions behind it, each argued below:

- **Render engine: rig-roster**, which already stages every skin the way the game does, runs the game's spring bones,
  hides pieces and borrows bodies; it needs data exports (ID masks, visibility, passes). Blender with the v3 kit is the
  fallback and the stopgap for the pilot.
- **Restyle: local ComfyUI, locked to the render's own line art and depth**, with a region pass per accessory: the
  same Amanatsu-plus-NoobAI-ControlNet stack the user's cosketch canvas already runs on Vast, with no API cost. Seedream
  5.5 drops to an optional extra: it has no mask, geometry or seed input, its terms ban nudity, and they bar using its
  outputs to build datasets for models that compete with BytePlus.
- **Captions and contrast: scene data decides every tag**, and the shot plan varies each concept independently (hidden
  pieces, other skins, head and hair swaps, a mannequin body, body-only renders for adult heroes). Tags alone do not
  separate concepts; pictures that show one concept without the others do.
- **Training: one LoRA per hero** with kohya sd-scripts v0.13.1 on Amanatsu v1.1, the user's chosen target and the
  checkpoint cosketch runs, pinned by its hash (`0842c2a1…`), with Illustrious-XL v0.1 as a portability arm and Anima as
  the second base to test.
- **Checks: exact masks first, vision models last**, asked one closed question per element on enlarged crops; nude
  pictures only ever go to local models.
- **Evaluation: a CyberHarem-style grid** extended with per-element, angle and outfit-leakage gates picks the
  checkpoint, so the person never compares checkpoints by eye.
- **One human gate per dataset**, plus a one-time library setup (adult flags, concept maps) and the GPU spend approval,
  both inside the same review program.

## 1. What the earlier rounds already established

The measurements are from the project's own files ([local evidence](../research_notes/Automatic%20character%20LoRA%20pipeline/00_local_evidence.md);
the restyle tallies are keyword counts over the checker's free-text reasons, so the groups overlap).

| Round | What was measured | What it means for the pipeline |
|---|---|---|
| v1: 12 pictures, rank-16 LoRA | Each ornament held 0.1-1% of the training pixels, seen from one angle; 94.8% of the LoRA's change sat at the 32-px level; prompting with the training tags recovered most details; a 1024-px region re-render fixed face details ([prior report](Few%20image%20character%20LoRA%20detail%20fidelity.md)) | Pixels and viewpoints per detail, and prompts that use the training tags |
| v2: Seedream 5.5 restyles | 84 of 194 kept (43%); by framing from 14/18 (cowboy shots) to 0/7 (eye close-ups); 55% of rejects drew a piece the view hides, 44% moved or added the cyan gem, 29% changed the composition; the checker's two passes agreed on only 73.7% (kappa 0.47) | Prompts and references must be limited to what the view shows; geometry must be locked; checks need ground truth to be trusted |
| v2: renders | 203 of 215 kept; all 12 rejects were planning failures (target out of frame or hidden, one mesh glitch, one duplicate camera) | Plan-time checks from scene data can prevent render rejects entirely |
| v3: 201 posed renders | Identity tag on 201/201, `yue_dress` on all 176 pictures that show the body; small pieces 256 px or larger: X hairpin 6, clasp 6, knot buttons 4, earrings 1, braid cuff, hair tie and eyes 0; 32% of shots at an untagged 10-24 degree camera height, none from below; 89 HDRI backgrounds; lens drawn from 35/50/70 mm; 57 captions carry "three-quarter view", a tag with 0 Danbooru posts | Identity and outfit were confounded by construction; detail shots must be planned; untagged camera variables leak into outputs |
| Library | 49 heroes, 580 skins (median about 12, Yue 8); 46% of 8,316 colour maps are 512 px and 17% are 256 px; battle files hold 12-33 game-made clips per hero; Danbooru has 155 Arena of Valor posts in all | Skins are free outfit variety; textures limit close-ups; game clips are a clean pose source; the base model knows nothing about these heroes |

## 2. Library setup: roster, concept maps, design specs and the adult gate

Everything downstream reads three per-hero records, so they are made once for the whole library and confirmed once.

**Roster manifest.** One file joins `stage.json` (the game's own hero and skin descriptions) with the models the viewer
actually loads, and records per skin whether it loads cleanly and whether it shares the hero's skeleton. The parts of
this research used three different counts (50 heroes and 557 skins, 49 and 580, 537), and every total should come from
one place.

**Concept map per skin.** Each mesh piece gets one concept: identity (face, eyes, ears), `<hero>_hair`,
`<hero>_hair_ornament`, the outfit (`<hero>_dress` for the default skin, a per-skin name for the others), body, prop,
weapon or effect. v3 found Yue's pieces with hand-written colour rules, which will not scale to 580 skins. An agent
renders each piece alone, reads its bone and material, and proposes the concept and a Danbooru word for it; three critic
agents try to refute each proposal, and the person confirms what stays uncertain. One mesh group carries exactly one
tag, so a tag cannot silently absorb a neighbouring piece (the failure a 2023 multi-outfit write-up documents, where a
hat tag absorbed the cat ears beside it, [rentry](https://rentry.org/sbrct)). Outfits made of several pieces get region
fields in the style of VNCCS (head, face, top, bottom, shoes, [VNCCS](https://github.com/AHEKOT/ComfyUI_VNCCS)), and
props and effects are decided before rendering: their own tag, or masked out.

**Design spec per element**, machine-readable: concept tag, expected count, colour signature (hue band and minimum
chroma), location in words, the smallest size at which it can be judged, known wrong forms ("two braids", "plus-shaped
pin"), and tagger thresholds. v2's `design_spec.md` is the model; an agent drafts the rest from isolated renders and
the official portraits. The shot planner, the caption builder, every check, the evaluation grid and the review's
coverage panel read the same file, so thresholds live in one place.

**The adult gate.** Nude and partly dressed pictures are made only for heroes a person has confirmed are adults and look
adult. It is a hard rule of this pipeline, not a setting:

- The flag is per hero and per skin, defaults to false, and any doubt means no nude or partly dressed data.
- An agent pre-fills it from the game's own lore text (`Languages\TH_Garena_TH\languageMap_WorldConcept.txt` and
  `languageMap_Xls.txt` in the decompiled configs) and the official portraits, quoting its source. The person
  confirms.
- Automatic checks can only exclude. The DeepGHS `anime_teen` classifier reaches 74.9-78.0% accuracy over three
  classes on its own test set, so it serves as a tripwire, never as the gate ([imgutils](https://dghs-imgutils.deepghs.org/main/api_doc/validate/teen.html)).
- Youth-coded tags are blocked in captions, restyle prompts, evaluation prompts and the usage card; adult descriptors go
  into nude prompts and youth tags into their negatives. The base models drift young: WAI-Illustrious v17 ships "aged
  up" prompts, and one test saw Anima draw a character younger ([review](https://lilting.ch/en/articles/wai-illustrious-v17-review)).
- Nude pixels are processed only on the user's PC and the rented instance, never by hosted APIs or by Claude agents,
  which receive file paths and scores. LoRAs trained with nude data are kept as separate files from SFW-only ones, and
  the review hub serves nude subsets only on the local network.

**What the pre-fill found** (provisional; the game's Thai lore plus 566 official portraits,
[adult-gate notes](../research_notes/Automatic%20character%20LoRA%20pipeline/12_adult_gate_prefill.md)). No hero has a
present-day age anywhere in the game text: every number given is a childhood milestone. The gate therefore rests on role
and art, and the person's confirmation is the deciding step, not a formality.

| Provisional status | Heroes |
|---|---|
| Exclude (stated or drawn as a child or teenager) | Alice, Aoi, Annette, Astrid, Aya, Bonnie, Erin, Helen, Ishar, Keera, Teeri, Wisp |
| Unclear, excluded until the person decides | Capheny, Dolia, Dyadia, Krixi, Qi, Rouie, Roxie, Sinestrea, Yena |
| Adult-candidate on role alone (adult role and adult art, no age given) | Amily, Arum, Celica, Chealotte, Dextra, Lindis, Natalya, Yue |
| Adult-candidate | Airi, Azzen'Ka, Butterfly, Diaochan, Evita, Goverra, Ilumia, Kahlii, Lauriel, Liliana, Marja, Mina, Omen, Sephera, Taara, Tel'Annas, Veera, Veres, Violet, Wonder Woman |

One decision per hero is not enough. Nine adult-candidates have skins drawn younger, in school uniforms, or based on
characters who are minors in their own series: Veera's Ayase Momo, Violet's Nobara Kugisaki and school skins,
Diaochan's Eternal Sailor Moon, Butterfly's Asuna skins, Ilumia's Shuna, Amily's High School Detective, school uniforms
for Tel'Annas and Liliana, and Yue's ECHO: Breakthrough. These are blocked per skin, and the borrowed-body donor may
only be an allowed skin. Seven more carry milder flags (Kendo Club, Senior Prom, Cheerleader Captain and the like) for
the person to decide, along with whether an adult role is enough for the eight heroes with no age at all, Yue among
them. Two data problems surfaced on the way: Ishar's skins 52610-52612 show Sephera's portraits (byte-identical files),
and Helen's 18400 and 18402 portraits show adult women, probably art of Payna, whom Helen replaced in July 2022. The
review must not show wrong portraits, and Helen's two models need checking before anything is decided for them.

## 3. Render stage: rig-roster with data exports

rig-roster is the right engine because it already does what Blender would need weeks to match for 580 skins: it stages
each skin from the game's own camera and stand data, runs the game's spring-bone routine, poses by IK, hides any piece,
draws limbs bare, borrows a body from another skin by bone names, frames from the skeleton, and renders toon (about
20 ms a picture) or path traced, headless, with Danbooru captions (`D:\Projects\Apps\rig-roster\README.md`).
What it lacks is the data side ([render notes](../research_notes/Automatic%20character%20LoRA%20pipeline/04_render_stage.md)):

| Feature | Status | Needed for |
|---|---|---|
| Headless capture, framings, turns and heights, captions | Exists (`snapshot --round`) | Everything |
| Hide piece, bare limbs, borrowed body, focus on a piece | Exists | Clothing states, close-ups |
| Toon, path-traced, normals and flat-colour looks | Exists | Look A/B, checks |
| Per-piece ID mask and visibility record (fraction, pixel size) | Missing (v3 had it in Blender) | Captions, masks, checks, coverage |
| Depth, normals and line art as separate files | Missing (computed internally) | ControlNet locks in restyles |
| OpenPose keypoints (COCO-18 order) from the skeleton | Missing | Pose ControlNets, view checks |
| One JSON record per picture (camera, pose, state, pieces) | Missing | Manifest, provenance |
| Pose files and other files' clips loaded headless | Missing (viewer only) | Pose pool from battle clips |
| Texture-override folder | Missing | Upscaled textures |
| Head swap, hair swap, mannequin mode | Missing | Contrast data for concept separation |

The estimate for the exports is one to two weeks of Rust. For the pilot, the v3 Blender kit (ray-cast visibility, piece
masks) can stand in.

### Cameras that match illustrations

Every camera variable that no tag names leaks into the LoRA's outputs; v3's untagged 10-24 degree heights and 35 mm
lens fit the odd angles the user saw, though that link is inferred, not ablated. Danbooru's own statistics give the
target: of 7.3 million solo posts, 2.9% are tagged from the side, 3.0% from behind, 1.3% from above and 1.2% from below;
of the posts with a framing tag, 36% are full body, 32% upper body, 26% cowboy shots, 4.5% portraits and 1.5% close-ups
([Danbooru counts](https://danbooru.donmai.us/counts/posts.json)). Danbooru defines "from side" as 45-135 degrees from
the front and has no three-quarter tag at all ([wiki](https://danbooru.donmai.us/wiki_pages/from_side)). The rule is to
over-sample what a tag names and to match illustrations in everything no tag names, with dead zones between bands so
that a picture is never on the edge of two tags:

| Variable | Bands | Tag |
|---|---|---|
| Azimuth from the front | 0-40 degrees | none (front and three-quarter) |
| | 55-125 degrees | `from side` |
| | 145-180 degrees | `from behind` |
| Camera elevation | -5 to 15 degrees, about 80% of shots | none |
| | 30-55 degrees, about 10% | `from above` |
| | -15 to -30 degrees, about 10% | `from below` |
| Lens (distance = frame height x focal length / 36) | 50-85 mm full body, 85-135 mm portraits, 135-200 mm close-ups | none |

Keep v4's spread around the figure (about 30% front, 35% three-quarter, 15% side, 20% back) inside those bands. Long
lenses for faces follow the portrait-distortion study of [Fried et al.](https://gfx.cs.princeton.edu/pubs/Fried_2016_PMO/fried2016-portraits.pdf).
Low-angle shots need a planning check for holes and back faces, since game meshes are not built to be seen from below or
inside skirts.

### Close-ups by quota, not by luck

Each small piece gets at least 6 pictures at 256 px or more from at least 3 azimuth bins and 2 poses, plus at least 25
ordinary pictures in which it is 64 px or more, for placement in context. At 256 px a piece covers 16 x 16 tokens at
SDXL's finer attention level; at 128 px only 8 x 8. The planner picks views from the piece's facing direction, scored by
visibility, and refills any quota a check later empties. These numbers are the stricter union of what three research
parts proposed; they are design values to calibrate on the pilot, not tested ones.

### Poses, light, colour, background and textures

- **Poses from the game's own clips.** The battle files carry 12-33 artist-made clips per hero on the same Bip001 bone
  names (attacks, spells, runs, 1-9 dance emotes, rests), so they give action poses without home-made cloth physics,
  the cause of v3's kinks. Sample at about 10 fps, run the springs along the clip, reject frames with clipping or where
  the scene hides or doubles the character, and pick diverse frames per pose class. Only 168 of 537 skins share their
  hero's first skeleton within 1%, so each clip needs a per-skin foot-sliding and penetration check. CMU (free, no
  resale) and 100STYLE (CC BY 4.0) motion capture can fill gaps; Mixamo is out, because Adobe's terms bar using its
  output to train AI models ([Adobe terms](https://www.adobe.com/legal/terms.html)).
- **Colour-exact rendering.** Blender's default view transform, AgX, turned the cyan gem (0,204,204) into (97,178,178)
  and the lavender hair (158,158,242) into (152,158,195) in a flat test; "Standard" keeps them, and v3 rendered with
  AgX. rig-roster's filmic setting needs the same check.
- **Plain backgrounds with real transparency**, trained with kohya's loss mask, instead of HDRI photos: the mask
  removes the background from the loss without teaching "grey backdrop". The mask works at 1/8 resolution and kohya's
  documentation warns that earrings may not be learned, so masks are dilated and the accessories themselves never get
  zero weight ([masked loss](https://github.com/kohya-ss/sd-scripts/blob/main/docs/masked_loss_README.md)).
- **Textures upscaled once, not renders upscaled many times.** A 0.2 m close-up enlarges Yue's costume texture 6.3
  times, and 12.7 times on the 512 px maps that make up 46% of the library. A conservative 4x upscale of each texture,
  island by island with padding (2x-AnimeSharpV4, or Real-ESRGAN anime for a permissive licence), looks the same from
  every camera. A generative upscaler such as SeedVR2 run on each render invents different detail per view, the v2
  failure in another form. Patterns that exist only in 512 px textures remain a hard limit (see section 11).
- **Toon or path traced** is untested for anime LoRAs; it is a two-run A/B on the pilot and a switch in the renderer.

### Volume per hero

About 150 pictures of the main skin, 20-30 partly dressed, 30-50 swimsuit-level and nude for adult-gated heroes only, and
30-50 for each extra skin: 250-450 per hero and about 30,000 for the library, roughly an hour of toon rendering on the
user's PC. Section 4 splits these into contrast blocks.

## 4. Concept tags that can be mixed and matched

### Tags follow visibility, and contrast does the separating

A token can only give up a feature if some pictures show the identity without that feature and the feature without the
identity. The LyCORIS caption study, Custom Diffusion's category leakage and a 2026 trigger-entanglement paper all say
this in their own terms ([LyCORIS](https://arxiv.org/html/2309.14859v2); [Custom Diffusion](https://arxiv.org/abs/2212.04488);
[FAD](https://arxiv.org/abs/2603.27199)), and a 2026 outfit-LoRA guide puts it plainly: a LoRA learns whatever repeats
across its pictures and is not explained by the caption ([guide](https://loradataset.com/blog/clothing-outfit-lora-dataset-guide)).
A Neptunia LoRA with separate form and dress tokens still put outfit pieces into its nude results
([card](https://huggingface.co/michaelpstanich/Lora-Vert_Neptunia_Series)). So the shot planner draws concept toggles
independently per picture and enforces targets ([concept notes](../research_notes/Automatic%20character%20LoRA%20pipeline/02_concept_separation.md)):

| Block | Share of renders | What it shows | Separates | rig-roster today |
|---|---|---|---|---|
| A | 28% | Default look | Baseline | Exists |
| B | 12% | Random pieces hidden (ornaments, sleeves, sash) | Each piece from the rest | Exists (`--hide`) |
| C | 12% | Body only: swimsuit-level, or nude for adult-gated heroes | Identity from outfit | Swimsuit level exists (`--borrow`); a fitted adult body is missing |
| D1 | 16% | The hero's other skins | Identity from outfit (and hair, where skins change it) | Exists |
| D2 | 7% | The hero's head on other heroes' outfits | Identity from outfit | Missing (head swap) |
| E | 5% | Other hairstyles on the hero | Identity from hair | Missing (hair swap) |
| F1 | 6% | The hero's outfit on other heads | Outfit from identity | Missing (head swap) |
| F2 | 3% | The outfit on a grey mannequin | Outfit from any identity | Missing (mannequin mode) |
| F3 | 4% | The hero's hair on other heads | Hair from identity | Missing (hair swap) |
| G | 7% | Close-ups of garments and accessories without the head | Small pieces at size | Exists (`--focus`) |

On top come about 15% regularisation pictures of other heroes and 20-30% checked restyles. Targets: the outfit appears
in at most about 60% of the identity's pictures (about 50% with this recipe), at least 15% of the outfit's pictures are
without its owner, each concept appears in at least 40 pictures from at least 8 azimuths and 3 framings, and each small
piece meets the close-up quota. Heroes without adult clearance move block C into D2 and generic clothing. The shares are
a design proposal; nothing published tests them. Blocks A, B, D1 and G can be rendered now; the swap blocks wait for
the new rig-roster features, which can be prototyped first in Blender through Sketchfab Studio's agent link
(re-parenting head or hair pieces by bone names, as the borrowed body already does).

**Do skins really change the hair and keep the face?** Measured on the export without a GPU
([hair and face notes](../research_notes/Automatic%20character%20LoRA%20pipeline/13_hair_face_across_skins.md)):

- **Hair varies almost always**: the 553 measured skins form 536 distinct hair looks, and every skin ships its own hair
  texture. But seven heroes mostly keep one hairstyle outline and change only its colour: Bonnie, Dextra, Helen,
  Sinestrea, Teeri, Veres and Yue (3 outlines in 8 skins; skins 54500-54506 share the braid loop in different
  colours). For them, other skins separate hair colour, not hairstyle, and blocks E and F3 must carry the hairstyle.
  Because each skin's hair differs, each skin's hair gets its own tag, like its outfit, and `yue_hair` names the
  default skin's.
- **The face is less constant than assumed.** Skins do not share face files (412 distinct face textures in 421 skins),
  and the largest group of matching faces per hero holds 60% of the compared skins. Eye colour changes between skins of
  one face design (Helen's face is one painting with a new iris per skin), so the identity tag cannot own an eye colour:
  eye colour is captioned per picture, or identity pictures come from one eye-colour group. Crossover and port skins
  carry other characters' faces (Nezuko, Milim, Mikasa, the Asuna and Sailor Moon skins, Ayase Momo, Nobara, Shion, the
  ECHO ports); they are left out or get a token of their own. Each hero's identity pool is its main face group,
  confirmed once at library setup.
- **Two practical traps.** Parts are found reliably by material name, not texture name (pinyin words such as TouFa
  for hair, Lian for face, PiFu for skin, BianZi for braid, LiuHai for bangs, YanJing for eyes). And the face textures
  keep data in their alpha channel, so texture upscaling must treat RGB and alpha separately: one resize wiped their
  colour.

### Caption template

Captions follow `FIXED-A ||| DROPPABLE ||| FIXED-B`, which sd-scripts' `keep_tokens_separator` supports: the parts
before the first and after the second separator stay fixed, and only the middle is shuffled and tag-dropped
([config docs](https://github.com/kohya-ss/sd-scripts/blob/main/docs/config_README-en.md)).

- FIXED-A: count, identity tag (only when the face shows, or the framing is cowboy shot or wider), the visible concept
  tags.
- DROPPABLE (shuffled, dropped at 0.2): descriptors of pieces the renders sometimes hide, pose, expression.
- FIXED-B: body state, framing, view, medium, background, rating.

Rules: a concept tag is written when the piece is at least 20% visible and 24 px; between 5% and 20% it is masked; below
5% it is left out. Descriptors are written only for pieces that some pictures hide. Every tag is checked against a
frozen Danbooru tag list (the WD EVA02 v3 tagger's), which rejects v3's invented tags. Camera tags are never dropped,
because dropping them teaches random angles. Caption dropout is 0 and horizontal flip is off, since the accessories are
one-sided. Examples, with the user's tag format:

| Picture | Caption |
|---|---|
| Default, full body, side | `1girl, solo, yue, yue_hair, yue_hair_ornament, yue_dress ||| chinese knot, sash, rope, gem, standing, light smile ||| full body, from side, 3d, simple background, general` |
| Body only, adult-gated | `1girl, solo, yue, yue_hair, yue_hair_ornament ||| standing, arms at sides ||| nude, full body, 3d, simple background, explicit` |
| Outfit on another head | `1girl, solo, lauriel, yue_dress ||| chinese knot, sash ||| cowboy shot, 3d, simple background, general` |
| Hairpin close-up, no face | `yue_hair, yue_hair_ornament ||| braid ||| close-up, from behind, 3d, simple background, general` |
| Restyle, portrait | `1girl, solo, yue, yue_hair, yue_hair_ornament ||| earrings, makeup, looking at viewer ||| portrait, anime coloring, white background, general` |

The last tag of each caption is the rating tag, in whatever form the base model was trained with (`general`,
`sensitive`, `nsfw`, `explicit` for the Illustrious line and Anima).

The garment close-up deliberately carries no identity tag: in v3 the identity tag on hip-rope and garment close-ups is
exactly what taught the identity to mean the outfit. This differs from the multi-outfit LoRAs in the prior art, which
bind the identity into every outfit token, the arrangement the user's requirement rules out
([prior art notes](../research_notes/Automatic%20character%20LoRA%20pipeline/07_prior_art.md)).

### The naming risk in `yue_dress`

CLIP's tokenizer cuts `yue_dress` into `yue`, `_` and `dress`, and both SDXL text encoders are causal, so the `yue`
inside `kaine, yue_dress` gets the same encoding as an identity tag `yue` in that position
([tokenizer](https://github.com/openai/CLIP/blob/main/clip/simple_tokenizer.py)). Every concept tag of this form
carries the identity word, which predicts that an outfit swap pulls in the owner's face. The mechanism is confirmed;
the size of the effect is untested. `yue` also already names other Danbooru characters and artists
(`yue_(cardcaptor_sakura)` 190 posts, `yue_(show-ei)` 333), while Arena of Valor has 155 posts in total. Before scaling:

1. The dataset builder runs a tokenizer check (CLIP for SDXL, Qwen3 for Anima) and a prior probe: what the bare trigger
   draws on the base model.
2. A three-arm A/B on identical Yue v4 pictures: the user's `yue_dress` form, token-disjoint names that pass the check,
   and Danbooru costume form (`yue_(…)_(arena_of_valor)`, okingjo's 2023 convention). Identity drag is scored with CCIP
   on head crops of `<other hero>, <Yue's dress tag>` and `yue, <other outfit>` prompts.
3. If drag is real, the user-facing names stay in a lookup table and training uses the disjoint tokens; pivotal-tuned
   embeddings (OneTrainer) are the last resort.

### What the nude subset is for, and what it is not

The purpose is contrast: the hero seen without the outfit from the same angles and at the same sizes, so that the
outfit tag carries the outfit. Neutral standing poses and the game's own poses do that. Sexual acts in the identity
dataset add no contrast and add poses and compositions the LoRA will copy, the same mechanism that made v3's camera
heights reappear in outputs. Explicit scenes at generation time are the base checkpoint's job: Illustrious-family
models are trained with rating tags and draw them natively, so every caption carries a rating tag and explicit content
stays a prompt, never a default. The reverse leak (nudity or missing garments when the default outfit is prompted) is
gated in evaluation (section 9).

**What the evidence says.** A search in English, Japanese and Chinese found no measurement of the technique: no LoRA
trained with and without unclothed pictures, no outfit-leak rate ([nude-evidence notes](../research_notes/Automatic%20character%20LoRA%20pipeline/11_verify_nude_evidence.md)).
The practice itself is old. Japanese Koikatsu and Honey Select guides (2023-2024) trained identities on nude captures
only and left outfits to prompts; okingjo (2023) paired clothed and nude 3D rings per costume; a 2023 OC log made a small
LoRA outfit-flexible with three underwear and swimwear pictures. None of them tested outfit adherence. One experienced
Pony and Illustrious trainer holds that outfit lock-in was mainly an SD 1.5 problem, while other 2026 reports still
describe it, and 3D renders repeat each outfit pixel for pixel, which fan art never does. The one numeric rule found (an
item must be missing from at least a quarter of the pictures to stay removable) is met by blocks D1 and D2 alone, about
29% of the identity pictures. So nude data is an extra lever, not the foundation, and heroes the gate excludes lose
little. No report was found of a LoRA that started drawing nudity after unclothed pictures were added; the only
measurement is at pretraining scale, where unsafe outputs rose from 16.6% to 26.4% as such data went from 0% to 9.6% of
the set, driven by the proportion. Hence a small unclothed share, a body-state tag and a rating tag on every caption, and
a reverse-leak cell in evaluation that prompts the identity with no clothing words. The pilot's run with and without
block C, on one adult-confirmed hero, will be the first measurement of any of this.

Bodies come from, best first: the skin's own body; rig-roster's borrowed body, which brings the donor skin's tight
clothes and therefore yields swimsuit-level pictures, not nude ones, and may only come from a skin the gate allows;
bare limbs; then, for adult-gated heroes only, a
generic adult body fitted by bone names (MPFB2 with CC0 assets, or Anny under Apache-2.0 with its age locked to adult),
skin colour taken from the face texture as rig-roster's "bare" already does, rendered in 3D for every view, with 2D
inpainting only at the seams (NoobAI inpainting ControlNet or LanPaint) and an NSFW body-part detector confirming that
the picture matches its caption.

### Mixing outfits and heroes at generation time

Adding two character LoRAs over the whole picture costs identity: in TARA's SDXL tables, DINO identity fell from 0.535 to
0.356 after merging separately trained DreamBooth LoRAs, and joint training beat merging in Custom Diffusion (0.706
against 0.695) ([TARA](https://arxiv.org/html/2508.08812); [Custom Diffusion](https://arxiv.org/abs/2212.04488)). So:

- One hero, another outfit: the hero's LoRA, the outfit's tags, and the hero's own concept tags in the negative.
- One hero's outfit on another: a two-pass clothing inpaint (SAM 3 "dress" mask, the owner's LoRA, denoise 0.6-0.8),
  character first: ComposLoRA found activating the character LoRA first gave the best compositions
  ([ComposLoRA](https://arxiv.org/html/2402.16843v2)).
- Two heroes: each LoRA on its own region, with ComfyUI's LoRA hooks and masks or FreeFuse, whose ComfyUI branch ships
  SDXL and Anima workflows ([FreeFuse](https://github.com/yaoliliu/FreeFuse)).
- Jointly trained LoKr adapters per group of about ten heroes only if the swap tests fail.

## 5. Stylisation: a set of ComfyUI workflows in place of Seedream

Seedream 5.5 (`dola-seedream-5-5-261028`, announced 9 Nov 2026) improved multi-round editing stability, RGBA output and
layer splitting, not restyling fidelity ([ByteDance Seed](https://seed.bytedance.com/en/blog/more-realistic-images-more-stable-editing-across-100-rounds-introducing-seedream-5-5)).
Its API has no seed, negative prompt, mask or geometry input, only `<bbox>` and `<point>` hints; it costs $0.020 per
output up to 2.6 MP plus $0.008 per input picture, about $0.065 per kept picture at v2's pass rate; and the BytePlus
policy bans sexually explicit content, so the nude subset cannot go through it whatever the filter setting
([ModelArk docs](https://ai.byteplus.com/ark/region:ap-southeast-1/docs/seedream-5-5); [pricing](https://ai.byteplus.com/ark/region:ap-southeast-1/docs/model-pricing)).
The same policy bars using its outputs to train models that compete with BytePlus "directly or indirectly", naming
dataset building, which makes any Seedream picture in a training set a terms risk (section 11).
The hosted alternatives are better editors in general (GPT-Image-2.5 Sunburst leads the Arena image-edit board at 1519
on 16 Nov 2026; Nano Banana 2.1 takes 14 references with a half-price batch tier; FLUX 3 Image takes 10), but every one
of them bans sexual content and none takes an exact mask or a geometry condition
([notes](../research_notes/Automatic%20character%20LoRA%20pipeline/03_stylisation.md)). NovelAI V5's new Precise
Reference with an Outfit mode (24 Nov 2026) is the only hosted anime service found that tolerates NSFW; its accessory
fidelity is untested.

The replacement is a set of local templates on the user's ComfyUI, all locked to the render:

| Template | What it does | Settings to start from | Nudity | Licence notes |
|---|---|---|---|---|
| **W1a: SDXL img2img locked to the render** | Img2img with the target Amanatsu from the beauty render, NoobAI line-art-anime ControlNet plus NoobAI depth (Xinsir Union ProMax as a fallback arm) fed by the renderer's own passes; prompt built only from the pieces this view shows; then one region pass per visible accessory (below) | Denoise 0.55-0.7, 28 steps, CFG 5-6; line art 0.7 and depth 0.3-0.5, with end points set by the formula below (at denoise 0.6: line art ending about 0.85, depth about 0.7) | Native | NoobAI ControlNets under the fair-ai licence |
| **W1b: SDXL full redraw with colour hold** | The same guides, but a full redraw (denoise 0.85-1.0) whose colours are held by a Differential Diffusion change map made from the renderer's flat-colour pass; cosketch's answer to "img2img keeps the render look at low denoise and loses the structure at high" | Colour hold about 0.2 (each painted pixel may change 80%), mask blurred 4 px; line art held strictly inside face and accessory masks, released elsewhere | Native | As W1a |
| **Region pass (both W1 arms)** | cosketch's Redo: crop the piece's ID mask plus max(48 px, 0.6 x its size), at least 256 px, snapped to a bucket and enlarged; redraw with the base pass's own model, LoRAs and prompt, the piece's words first, `SetLatentNoiseMask` plus Differential Diffusion on a mask grown 12 px and blurred 6 px; two versions; composite back in pixels through the same soft mask | Denoise 0.35-0.5 with the line-art ControlNet ending at 1.0 (an earlier end holds nothing at this denoise); `ImpactControlNetApplyAdvancedSEGS` or Inpaint Crop and Stitch as the node route | Native | Inpaint Crop and Stitch GPL-3.0 (a tool, not a model) |
| **W2: Anima restyle** | Anima base v1.0 with LLLite control from line art or depth, @artist tags or Anima style LoRAs, LLLite inpainting for region passes; optional SnapRef in `char` mode with the current view only | CFG 4-5, 28-30 steps | Native (uncensored) | Non-commercial base |
| **W3: one-piece repair** | Crop one piece, give the render crop as the reference, edit with full steps, one change per edit | Qwen-Image-Edit 2511 for anything that enters training; Qwen-Image 2.1 (10 references, masks) for evaluation-only repairs | Soft nudity only; avoid for nude pictures | Edit 2511 Apache-2.0; Qwen-Image 2.1's grant covers research or evaluation only |
| **W4: render-look absorber (no restyle)** | A style LoRA trained on many heroes' toon renders, merged into the training base, so character LoRAs learn the character and not the 3D look | One style LoRA plus a merge | n/a | Koikatsu-era practice (KKMix), untested on Illustrious |
| **W5: Seedream 5.5, optional** | Scenes, relighting or styles around an already checked figure | Watermark off, opaque background, only the current view as reference, visible pieces anchored with `<bbox>` from the ID masks, failures sent to W3 | Refused | Only for styles also produced locally, and in a training set only if the user accepts the dataset clause |

Four rules keep restyles from becoming the v2 failure again. Restyles stay a minority of the set (20-30%), and accessory
close-ups come from renders or keep the render's pixels inside the accessory mask: the renders are the ground truth for
embroidery. Each style bucket contains dressed, partly dressed and nude pictures in similar shares, or the LoRA learns
that the style means a clothing state; a Seedream-only style would mean "dressed". Prompts and references come only from
the view's visibility record. Licences decide which outputs may become training data: FLUX 3 Image Klein's licence forbids
using outputs to improve similar models and FLUX.1 Kontext dev's forbids training a competing model on them, so neither
belongs in the training set.

### What cosketch already measured, and what it changes

The user's cosketch canvas runs this exact stack (Amanatsu with NoobAI ControlNets on rented Vast GPUs through
Comfortable, no API costs), and its docs hold the most careful measurements the project has
([generation](../research_notes/Automatic%20character%20LoRA%20pipeline/14_cosketch_generation.md),
[control research](../research_notes/Automatic%20character%20LoRA%20pipeline/15_cosketch_control_research.md),
[speed and lessons](../research_notes/Automatic%20character%20LoRA%20pipeline/16_cosketch_speed_lessons.md),
[history](../research_notes/Automatic%20character%20LoRA%20pipeline/17_cosketch_history.md)). The checkpoint it runs
is `amanatsuIllustrious_v11.safetensors` from the user's Hugging Face repo named `ananmatsu_v2`: the "V2" is the repo's
name, and the file is byte for byte Amanatsu v1.1. The author's real v2 was used elsewhere: the Yue LoRAs of 22-23 Nov
were trained and tested on it (section 8). cosketch's numbers are all for v1.1.

- **ControlNet windows were mis-set in the first draft.** ComfyUI's start and end percents are fractions of the full
  noise schedule, and an img2img run only executes its last part. To hold a share f of the executed steps at denoise d,
  the end must be 1 − d + f·d. At denoise 0.55-0.7 a depth guide "ending at 0.5" holds only 2 to 8 of 28 steps, and a
  region pass at denoise 0.35-0.5 needs its line guide to end at 1.0 to hold anything. Denoise does not cut the steps
  either: ComfyUI runs `steps` of `int(steps / denoise)`.
- **Line fidelity is measurable and high.** With line art 0.7 held to 0.7, 28 steps at CFG 6 kept 95.9% of the input
  lines within 4 px, DMD2 at 8 steps 99.2%, and no guide 55% (30 sketch-seed pairs, bootstrap intervals). A line guide
  over blank areas means "keep this blank", which suppresses invented pins and gems, and also each style's own line work;
  hence the strict hold inside face and accessory masks only (cosketch's `guideFree` masks).
- **Colour drifts when a picture is redrawn from a rendered picture.** Redrawing at 0.7 turned blue hair teal, light
  refines at 0.35-0.5 turned colours greener and grainier, and chained redraws went from blonde to orange; starting
  from flat colours kept the hue. So every pass starts from the render (never from the previous output), W1b holds
  colour from the flat pass, and each piece's colour difference against the render is checked.
- **Masked passes leave the outside alone only after a pixel composite.** A masked Differential Diffusion redraw
  changed the outside by 1.8 of 255 (VAE noise) where a whole-picture redraw changed the face by 52; compositing back
  in pixels through the soft mask makes the outside exactly unchanged. cosketch's seam band (a mask fading with a cosine
  over 0.3 head heights, times a maximum change of 0.7, at denoise 1) is the template for the fitted-body seams.
- **References carry palettes, not designs.** The NoobAI IP-Adapter at linear 0.6 kept each colour on its part; its
  "style transfer" weight type mixed colours across parts. Style LoRAs at 0.8-0.9 held the pose but repainted hair and
  outfits when only lines constrained them. An OpenPose skeleton never carried an unusual pose in 56 runs and added
  nothing when lines held. Depth "pushes toward the doll's shape": good for fidelity, to be lowered for styles that
  change proportions.
- **An earlier Arena of Valor dataset already showed the edit-model limit.** In a Veera set made with Qwen-Image-Edit
  2511 (10 Nov 2026, in `D:\Projects\Archive\cosketch\lora\veera`), 29 of 43 candidates were kept: background, style and
  expression edits kept the horns, wings and skirt, while pose and angle edits reinvented them (7 of 8 standing poses
  grew bat wings) and one face read younger. Poses and angles come from the renderer.
- **Speed.** One 28-step pass at 1 MP with a ControlNet took 3.38 s on an RTX 5090 (4.35 s on a 4090); DMD2 at 8 steps
  1.15 s, with higher line fidelity but a different look (LPIPS 0.12) and a weak negative prompt at CFG 1.5, so DMD2 is
  a pilot arm, not the default (its LoRA is CC BY-NC-SA). W1 with three region passes comes to about 14 s a picture on
  a 5090. The host mattered more than the graph: thread caps, `--highvram` and the attention kernel changed speed 1.4
  to 7 times (section 10).

Reusable as they are: `tools/research/runner.py` (an on-box websocket runner with per-node timing), `jobs.mjs` (builds
templates from one graph builder and prunes them), `pc/tools/build-workflow.mjs` (generates matching UI and API JSON
with model download URLs), `tools/research/metrics.py` (line recall, precision, Chamfer, colour difference, LPIPS),
`tools/test/mock-comfy.mjs` (a stand-in ComfyUI and Comfortable for offline tests), `flagstep.sh` (instance bring-up),
the region-pass and detailer graphs in `pc/web/fix.js` and `detail.js`, agreement across versions as a sign of invented
detail, and the Veera candidate manifest and design-sheet formats. cosketch's numbers were tuned on sketches at 8 DMD2
steps, never on renders, so they are starting points for the pilot, not settings.

### What the Comfortable catalogue already has

Checked against `catalog.json` 2026.11.08.2 ([ComfyUI notes](../research_notes/Automatic%20character%20LoRA%20pipeline/09_verify_comfyui.md)):
WAI-Illustrious v17, the NoobAI ControlNets (depth, canny, line-art-anime), Xinsir Union ProMax, the NoobAI inpainting
ControlNet, Anima base with LLLite control and inpainting, BiRefNet, the NSFW body-part detectors (no garment
detector), 2x-AnimeSharpV4, SeedVR2, Qwen-Image 2.1 Turbo edit, Qwen-Image-Edit 2511, IP-Adapter Plus and the Qwen3-VL
4B starter are in. Missing, and to be added as packs: Amanatsu itself (v1.1 downloads without a login; v2 needs a Civitai
login), Illustrious-XL v0.1 (the portability arm), Inpaint Crop and Stitch, LanPaint, the SAM 3.1 weights, Real-ESRGAN anime and FreeFuse; their node packs are all in the
Comfy Registry. Three details from the source code: the node shown as "ControlNetApply (SEGS)" is class
`ImpactControlNetApplyAdvancedSEGS` (the old class is deprecated); Impact Pack's SAM 3 takes only boxes and points, so a
text-prompted mask comes from core `SAM3 Detect` bridged with "Bounding Boxes to SEGS"; and `SAM3 Detect` keeps one
detection per concept unless the prompt says `concept:N`, after squashing the frame to 1008 px, so small pieces are
cropped before detection.

The choice between W1, W1 with a bootstrap LoRA trained on renders only, W2, W4 and Seedream is a 20-shot A/B on Yue,
scored with the same checks and reported per framing and style against v2's 43%, with head and hair close-ups as the
deciding cells. It costs one GPU session.

## 6. Automatic checks: detail enforcement without a person

### Planned so that renders cannot fail

The scene data prevents the whole class of render rejects seen in v2: a detail shot needs its target at least 50%
visible and 128 px, the body at least 60% in frame, the camera outside every mesh, and no duplicate camera key. Clipping,
holes (back faces drawn in a flag colour), spring settling, framing against Danbooru's definitions, texture enlargement
and colour against a flat albedo render are checked before the picture is ever shown to anyone.

### Pixel checks before any vision model

The two dominant v2 failures are pixel facts. Signature colours outside their masks (cyan outside the dilated gem mask,
gold in the hair outside the ornament masks) catch the moved gem and the extra pins; silhouette overlap with the render's
alpha catches composition changes; edge agreement inside each piece's mask and colour difference per mask catch reshaped
and recoloured pieces. They are cheap, repeatable and explainable, and they leave the vision model only the ambiguous
cases. Whole-picture CLIP or DINO similarity is not a pass criterion: it rewards copying and tolerates local errors.

### Vision models: closed questions on crops

Benchmarks of 2026 show why the question format matters more than the model: on closed four-option difference
questions frontier models reach 84-89% (VDiff-Bench), while open "list the differences" prompts find at most 40.7% of
real changes (DiffSpot); leading questions and objects in unexpected places raise hallucination; cropping raises
small-detail scores ([VDiff-Bench](https://arxiv.org/html/2609.06245); [DiffSpot](https://arxiv.org/html/2605.29615);
[QA notes](../research_notes/Automatic%20character%20LoRA%20pipeline/05_qa_eval.md)). The design that follows:

- One closed question per design element, generated from the design spec, with "elsewhere" and "not visible" options,
  a count and a box, answered in JSON. The expected answer is never written into the question.
- Asked on enlarged crops: in v3's full-body shots the earrings, hair tie and braid cuff are about 18 px wide, smaller
  than one of Claude's 28-px visual patches and about 2 SDXL latent cells.
- Checker: a local Qwen3.5-27B or Qwen3.8-27B (FP8, alone on the 5090, majority of three samples; Qwen3.5-27B scores
  93.7 on V* with crop tools, Apache-2.0). For clothed pictures only, a second model family through a batch API: a
  Claude or Gemini model, whose errors differ from Qwen's. v2's two passes of one model agreed on only 74%.
- Nude pictures go only to a local model that has passed calibration. Hosted models may refuse them or block the
  input, and keeping nude pixels local is a rule of this pipeline in any case.
- Calibration before trust: renders are labelled data (exact visibility, masks and angles), and v2's 194 checked
  restyles plus the person's verdicts from the first review add stylised labels. Thresholds are set per checker for an
  automatic-accept precision of 0.95.

Routing: an automatic accept when every hard check passes and both checkers agree; an automatic reject on a hard pixel
failure or when both checkers flag it; everything else goes to the review, sorted by uncertainty and shown with
evidence crops. A random 10% of accepts and 5% of rejects also go to the review, which measures the automatic error
rates. A reserve pool approved in the same session lets a retrain add pictures without a second review.

### Other automatic signals

- **Identity**: DeepGHS CCIP (F1 0.917 at difference 0.178; 0.941 at 0.213 for the best model,
  [CCIP](https://dghs-imgutils.deepghs.org/main/api_doc/metrics/ccip.html)), calibrated on the library first: it was
  trained on 2D illustrations, is weak on colour, and DeepGHS's own pipeline filters 3D pictures out. Same-hero,
  different-skin render pairs measure whether it reacts to outfits; if it does, identity is scored on head crops.
- **Taggers as tripwires and leak meters**: WD EVA02-Large v3 for precision (its vocabulary contains nearly all of Yue's
  design tags); PixAI v0.9 favours recall and inflates false leaks.
- **SAM 3** (text-prompted masks, the core `SAM3 Detect` node) to locate accessories in stylised pictures and LoRA
  outputs, with thresholds calibrated on the renders' exact masks, since no benchmark covers anime accessories. Prompts
  say `x hair ornament:10` to allow more than one detection, and small pieces are cropped first, because the node
  squashes every frame to 1008 px.
- **Line fidelity inside each mask**: cosketch's `metrics.py` (line recall, precision and Chamfer distance, plus colour
  difference) restricted to each dilated piece mask on an enlarged crop, with one anime line extractor on both the
  render and the output (XDoG picks up shading edges on renders).
- **Agreement across versions**: a piece drawn by only one of several region-pass versions is an invention; cosketch
  measured agreement voting at 75.7% precision for its line suggestions.
- **imgutils classifiers** for the 3D look, finish and aesthetic level, and `anime_teen` as the exclude-only age
  tripwire.

Retry rules bound the cost: at most three attempts per restyle (new seed; then a prompt listing only visible pieces; then
a stronger lock or a mask-limited inpaint; then fall back to the render), and a style is dropped for a framing when it
passes below 20% after ten or more attempts.

## 7. The review program: the one human step

No existing tool links a restyle to its render, holds per-piece masks, takes element-level verdicts with boxes, shows
coverage by angle, framing, outfit state and style, regenerates one picture, gates training on an approval, or enforces
an adult-only gate. TagGUI, BooruDatasetTagManager and qapyq edit tags well; OneTrainer, ai-toolkit, kohya_ss and
Civitai's new Training Studio handle repeats and samples; FiftyOne can show a render, its restyle and its mask side by
side as group slices and is a usable stopgap for looking, not for deciding
([review notes](../research_notes/Automatic%20character%20LoRA%20pipeline/06_review_orchestration.md)).

The program to build is a **Review screen in the Comfortable Vue app, served on the PC by the existing phone hub**
(aiohttp, PIN sign-in, `/api` passthrough to the instance). Reviewing then costs no GPU time, works from the phone, and
can call rig-roster or the Blender agent link for re-renders. Screens:

1. **Library setup (once)**: per hero, the adult flag with the agent's source and the portraits, per-skin blocks, the
   main face group that forms the identity pool, and the concept map with the uncertain pieces highlighted.
2. **Roster and queue**: heroes by stage, the GPU's state and cost so far.
3. **Hero overview**: design spec; coverage matrix (angle x framing x outfit state x style) with empty and thin cells
   flagged; an element table with pixel sizes per angle; the concept co-occurrence matrix with confound warnings
   (outfit in more than 60% of identity pictures); tag balance; the tokenizer check; the QA summary.
4. **Triage grid**: uncertain pictures first, then the audit sample.
5. **Picture card**: flick between render and restyle, mask overlay, a strip of element crops, each vision-model claim
   with its box, caption chips with the fixed part protected, full provenance.
6. **Approve and train**: a pre-flight check (quotas met, adult gate consistent, no youth tags, tokenizer check passed),
   and in the same dialog one bounded GPU approval: the instance or offer, the price per hour, and a cap on GPU hours and
   retrain iterations.
7. **Training monitor and evaluation scorecard**, with the leak tests and the chosen checkpoint.

Keys follow photo-culling practice: A accept, X reject, U undecided, J/K next and previous, Space flicks between render
and restyle, R regenerates, T edits tags, Shift for bulk. A target of under 15 minutes per hero after the pilot, logged,
keeps the human step honest.

**The manifest** is the single source of truth: `dataset.json` (hero, versions, approval), `items.jsonl` (one row per
picture: `file_name`, sha256, source render, camera, pose, clothing state, visibility per piece, QA claims with boxes,
review state, training subset) and an append-only `events.jsonl`. The `file_name` columns load directly as a Hugging
Face ImageFolder. Approval freezes it: its hash goes into the training run's comment, and the trainer refuses a dataset
whose hash changed after approval, the gate agentY implemented in October 2026 ([agentY #75](https://github.com/szprivate/agentY/issues/75)).
It exports kohya's TOML with subsets, captions split at `|||`, and mask images.

## 8. Training

### Base model

The primary target stays SDXL / Illustrious with epsilon prediction. The user's checkpoints (Amanatsu v1.1 and v2,
Illustrious-family models on the Hassaku line), the Danbooru-tag captions and the working trainer are all SDXL;
Illustrious still dominates the anime LoRA ecosystem; its view, rating and nudity tags are native; and the post-training
tools the pipeline needs (detailers, ControlNets) are deepest there. The training base, though, should be the exact checkpoint the LoRAs will run on
([base-model notes](../research_notes/Automatic%20character%20LoRA%20pipeline/01_base_models.md);
[Amanatsu notes](../research_notes/Automatic%20character%20LoRA%20pipeline/18_amanatsu_v2.md)):

- **Two Amanatsu files are in use, and only their hashes tell them apart.** cosketch runs v1.1 (SHA256 `0842c2a1…`),
  from the user's repo named `ananmatsu_v2`. The four Yue LoRAs trained on 22-23 Nov, and their 200-picture style
  grid, used the author's real v2 (SHA256 `190dec16…`, Civitai version 2288934): each LoRA's header records that hash.
  The pipeline targets one of them, pinned by hash in every template and training config. **The user chose v1.1 on
  27 Nov 2026**, after the comparison in the addendum: LoRAs are trained on v1.1 itself, and the character LoRAs plug
  straight into cosketch, which runs the same file.
- **v1.1** comes from Illustrious-XL v0.1 through Hassaku 2.1, with Amanatsu's style merged back in; the author
  confirmed "no merge with Illustrious 1.0". **v2** recreates the style on the further-trained Hassaku v3 line, is
  more sensitive to artist tags, and its author warns that these later models are "less compatible to most loras
  trained on Illustrious or Noob". Both are epsilon models.
- **Evidence for training on the target.** The only local comparison, on v2 with the same seeds and the same
  12-picture recipe, had the v2-trained LoRA draw the knot buttons, sash and cords more fully than the WAI-trained one
  (observed, not scored). Illustrious-XL v0.1 stays a portability arm, and only for v1.1, whose root it is; Illustrious
  v1.0 or later is in neither lineage.
- **Sampling.** v1.1 sits on Hassaku 2.1 before its fix, whose users found karras and exponential schedulers noisy,
  so the templates use normal, simple, sgm_uniform or beta until karras is tested. v2's parent line breaks at CFG 2 or
  below. The author's defaults are Euler a at CFG 6 (3-7), tags written with spaces, and CLIP skip left at its
  default.
- **Licence.** Civitai's flags ask for credit, allow selling pictures, and forbid selling the model. FAIPL-1.0-SD is
  inherited, outputs are free to use as training data, and a LoRA is a derivative.
- **A cheap first test.** The existing WAI-trained and v2-trained Yue LoRAs, made from the same 12 pictures, can be
  scored per element on both Amanatsu files without training anything new: about 240 pictures, 15-30 minutes of GPU.
  It has been run; see the addendum at the end.

| Base | Verdict | Why |
|---|---|---|
| Amanatsu v1.1 itself (SHA256 `0842c2a1…`; chosen 27 Nov 2026) | **Primary** | Ecosystem, tags, tools, the user's own checkpoint and cosketch's; 4-channel VAE and coarse LoRA layers are its known limits |
| Illustrious-XL v0.1 | Portability arm, for v1.1 only | The root of v1.1's lineage; LoRAs on it transfer across Illustrious merges, at some fidelity cost on the target |
| Anima base v1.0 | **Second target, A/B on the pilot** | 2026 anime base on Danbooru tags with a 16-channel VAE, uncensored, mature in sd-scripts; non-commercial licence, weaker costume-tag fidelity in one test, drift towards younger faces, fragile LoRA transfer between variants |
| MOSS-Image | Watch | Apache-2.0, 32-channel VAE; its anime model has not shipped |
| Qwen-Image 2.1 | Editor only | CFG-distilled (a LoRA breaks the distillation), non-commercial |
| FLUX 3 Image Klein, FLUX.2 Klein, Krea 2 | Out | Filtered training data or licence duties to filter content conflict with the nude subset |
| Pony V7 | Out | Its makers say small details and faces degrade (VAE) |
| Z-Image, Chroma | Out | Natural-language prompting first; Z-Image only partly NSFW |

### Settings and what the pilot decides

The research parts proposed different recipes, and the prior report's discipline applies: change one thing at a time
against a baseline. The pilot therefore runs:

- **Arm A**: v1's settings (`networks.lora` rank 16, alpha 8, AdamW 1e-4, UNet only) on the v4 data, so the data's
  effect is measured on its own.
- **Arm B**: rank 32 / alpha 16 plus `conv_dim` 16 / `conv_alpha` 8, AdamW8bit at 2e-4, batch 4, cosine with 5% warm-up,
  min-SNR 5.
- In the winner: a 2 x 2 of learning rate (1e-4, 2e-4) x length (15 and 30 views per picture), then conv layers on and
  off. Conv layers stay only if they raise small-element recall; their evidence so far is nil on SDXL.

Fixed in every arm: UNet only (sd-scripts and the Illustrious authors advise against tuning text encoders on small
data), no flip, the caption template above with tag dropout 0.2 on the middle part, subsets with their own repeats
(close-ups x2), loss masks from the renders, 1024 buckets with dedicated close-ups rather than 1536 full-body pictures
(only Illustrious v1.0 and later were trained at 1536), and a checkpoint every 250 steps. The new Post-Hoc EMA script
averages a run's checkpoints into one more candidate. Validation pictures come from extra renders of the same shot plan,
not from the planned set. Length is stated as views per picture, never as epochs or steps, so it scales with the set.

Read in the v0.13.1 source ([sd-scripts notes](../research_notes/Automatic%20character%20LoRA%20pipeline/08_verify_sd_scripts.md)),
the recipe needs these adjustments:

- `|||` only acts when shuffling or tag dropout is on, and every caption needs it, or the separator reaches the text
  encoder as text. The default 75-token limit cuts the fixed tail of long tag captions first, so the runs use
  `--max_token_length 225`. Caching text-encoder outputs together with shuffling or dropout stops the run with an error
  (the dashboard does not cache them).
- `is_reg` always balances regularisation pictures to the training count, about half of all samples, so the 15% share
  of other heroes is a normal subset sized with `num_repeats`. sd-scripts' undocumented per-subset
  `diff_output_preservation` attribute (the base model's own prediction as the target) is a pilot arm.
- Loss masks: `alpha_mask = true` per subset keeps validation and the other subset options working; mask images need a
  dataset block of their own. The masked loss is averaged over the whole picture, so heavily masked pictures give
  smaller gradients and need more repeats.
- `validation_split` is accepted only per dataset block, and without `validation_seed` the two splits overlap; the
  validation set is separate extra renders in any case.
- LoKr files (native or LyCORIS) and LoCon conv layers load in ComfyUI at code level; native full-matrix LoKr needs a
  dim of 1,024-10,000, since 100,000 becomes an infinite alpha in fp16. Min-SNR and debiased estimation both apply if
  both are given, so the debiased arm drops min-SNR.

### Changes to the Comfortable trainer

- Pin sd-scripts to the v0.13.1 tag in `lib/kohya-setup.sh`. It clones the `sd3` branch today, which is frozen at
  v0.11.0 (12 Jun 2026) and lacks Post-Hoc EMA, `--run_control`, the Anima fixes and MOSS-Image
  ([releases](https://github.com/kohya-ss/sd-scripts/releases)). The script never refreshes an existing checkout or
  venv, so it needs a version stamp that forces a re-clone and a requirements reinstall: the requirements jump a major
  version (transformers 4.54 to 5.17, diffusers 0.32 to 0.40) and v0.13.1 needs PyTorch 2.6 or later.
- Read the run's state from `--run_control`'s status file: its stop command never writes the final `<name>.safetensors`,
  and the dashboard's progress regex also matches sd-scripts' "validation steps" bars.
- A bundle upload for pipeline datasets: subsets with repeats, masks, the dataset TOML, sample prompts and the manifest.
  Today an upload resizes and centre-crops to multiples of 32 and flattens transparency onto white, and a run has one
  subset with `num_repeats = 1`.
- Whitelisted options: network module and arguments (LoCon, LoKr), `keep_tokens_separator`, shuffle and tag dropout,
  flip off, masked loss, validation, save interval, alpha separate from rank (fixed at rank/2 today).
- `--run_control` routes (status, events, per-image loss, sample, save, stop) in place of parsing the progress bar, and
  the Post-Hoc EMA step at the end.
- An Anima engine, for the A/B.
- The base checkpoint pinned by SHA256, and each finished LoRA's `ss_new_sd_model_hash` checked against it at
  packaging. The file-name v-prediction switch in `kohya.py` must never fire for either Amanatsu file (both are
  epsilon).

## 9. Evaluation and automatic checkpoint choice

CyberHarem, the one factory that ran at scale (3,019 LoRAs on Hugging Face), generated about 1,000 test pictures per LoRA
and picked steps automatically by CCIP identity, a corruption score and Bikini Plus, a tagger-based prompt-adherence
score ([CyberHarem](https://github.com/deepghs/cyberharem); [sdeval](https://github.com/deepghs/sdeval)). Its cards
also carry the warning that matters here: CCIP scores of 0.98-0.999 sat beside disclaimers that the LoRAs are not for
anyone who needs accurate outfits. Identity metrics do not certify accessories, so the grid adds the missing gates.

**Two-stage grid.** Every saved checkpoint is screened with about 24 pictures drawn from the leak and small-element
cells; the two best get the full grid: outfit conditions (default; another outfit; nude, adult-gated heroes only;
ornaments off; hair off; the outfit on another hero; another hero's hair) x views (front, three-quarter, side, back,
above, below) x framings, covered pairwise, plus styles, a base-model reference and a column with the detailer pass the
user will actually run. The full grid on every checkpoint would cost more GPU time than the training.

**Gates and metrics.**

| Gate | Measure |
|---|---|
| Identity | CCIP on head crops, calibrated threshold |
| Per-element recall | Closed vision-model questions, counted only where the element is large enough to judge |
| Outfit, ornament and hair leakage | Bikini-Plus-style score with the hero's own garments as negative tags (WD v3), confirmed per element; localised per-garment questions follow L-VQAScore, which tracks human ratings at Spearman 0.818 against 0.704 for VQAScore ([L-VQAScore](https://arxiv.org/html/2507.07079v1)) |
| Reverse leak | Unprompted nudity rate and garment recall when the default outfit is prompted |
| View adherence | A view estimator (Orient Anything V2 or a vision model) calibrated on renders, with back, above and below cells |
| 3D look, quality, prior drift | imgutils classifiers; drift of poses and angles against the base-model reference |
| Apparent age | `anime_teen` on every nude or partly dressed output; any young-looking picture fails the checkpoint |

Selection: hard gates first, then an objective weighted towards small-detail recall and leakage, then the earliest
checkpoint within one bootstrap standard error of the best, which limits overfitting and keeps the base model's own
poses. Then a strength sweep (0.6, 0.8, 1.0). A golden set of about 48 prompts x 2 seeds per hero catches regressions
between versions (McNemar's test per element). The training loop stops when every gate passes, after three iterations,
when the gain is under 2 points, or at the budget cap, and ends with a report instead of silence.

**What a finished hero ships with**: the LoRA; a usage card (required tags, concept tags to negate for swaps,
strengths), because the prior report's addendum showed that prompting without the training tags was the largest single
loss; and a frozen ComfyUI generation template with a prompt builder from the concept tags and detailers on head, torso
and each accessory, masked by SAM 3 prompts calibrated on the renders. The template is scored as the grid's detailer
column, so the metrics describe what the user will run.

## 10. Orchestration: skills, workflows and a runner

**Split the work by its kind.** Per-picture work (render, caption, restyle, pixel checks, batch vision questions,
coverage, export, train, evaluate) belongs in a deterministic, idempotent local runner: cheap, reproducible, resumable
after a crash. Claude Code workflows are for judgment, where several independent agents beat one: drafting design specs
and concept maps with three refuting critics, adjudicating QA disputes, planning shots to fill coverage gaps, diagnosing
a failed evaluation. Workflows cannot take input mid-run (the documentation says to run each sign-off stage as its own
workflow), rerun every later agent after a failure, and pause at usage limits only in interactive sessions
([workflows docs](https://code.claude.com/docs/en/workflows)). So the review splits the automation in two:

- **`lora-prepare <hero>`** (saved workflow): runs the runner's stages, adjudicates disputes, fills coverage gaps, and
  ends by putting the hero in the review queue.
- **Review** (the person, in the app).
- **`lora-train-eval <hero>`** (saved workflow): trains through the dashboard API, runs the grid, picks the checkpoint,
  diagnoses failures with agents looking through different lenses, retrains within the approved budget, and packages
  the result.
- **`lora-library-setup`**, once: concept maps, design specs and the adult-gate pre-fill for all heroes.

**A new skill beside `comfortable` and `game-rig-repair`**, for example `building-character-loras`: SKILL.md under 500
lines with the procedure and the hard rules (adult gate, local-only nude data, no hosted restyles of nude pictures, one
change per experiment), references one level deep (pipeline, manifest, tag spec, QA rubric, templates, coverage, costs,
lessons), and scripts that are run rather than read (`plan_shots`, `render_roster`, `captions`, `comfy_batch`,
`qa_pixels`, `qa_vlm`, `coverage`, `export_kohya`, `train_remote`, `eval_grid`, `select`). It follows Anthropic's skill
rules ([best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)).

**ComfyUI runs only frozen templates.** Agents fill whitelisted inputs of API-format templates whose `graph_sha256` the
catalogue already records; they never write node graphs at run time. On ComfyBench, ComfyMind's tested-modules approach
reached 100% pass and 83% resolve against 56% and 32.5% for a graph-writing agent ([ComfyMind](https://arxiv.org/abs/2505.17908)).
Job ids are chosen by the client (a uuid5 of item, template hash and parameters), so resubmitting after a crash is
safe, and outputs are recorded in the manifest because ComfyUI's history lives in memory.

**The GPU.** Comfortable's rules require the user's yes for each rental and each stop, start or destroy, and an earlier
session recorded the user's standing permission to rent the best offer without asking, which covers renting only. The
approve-and-train dialog therefore carries one bounded approval, and the runner keeps the instance busy from training
through evaluation and any retrain, since auto-stop would otherwise stop it during a long scoring gap. If it stops
anyway, the pipeline waits and notifies instead of starting it. Several heroes are batched per GPU session; for breaks
longer than six to eight hours, destroying after backup is cheaper than stopping.

**Running a batch well**, from cosketch's measurements on Vast hosts:

- The runner runs on the GPU box, not over the tunnel, where node times round to the round trip.
- Every new instance gets a timing probe first: the same graph ran 1.4 to 7 times slower by host. For SDXL batches,
  set `COMFORTABLE_HIGHVRAM=1` and `COMFORTABLE_ATTENTION=pytorch`, since ck attention made a 5090 slower than a 4090.
  After every restart, confirm the expected flags in `/system_stats` argv: a quoting slip once dropped all of them
  silently.
- Every template carries the same loader block, or ComfyUI unloads the checkpoint between templates (13.7 s against
  2.5 s for the next picture). Jobs are grouped by style-LoRA stack, since switching LoRA weights costs about 5 s.
- Pictures stay at a few fixed bucket sizes, since autotune spends 1.3-2.5 s on each new size.
- Each attempt gets a fresh `prompt_id`: the server never checks for duplicates, and `GET /api/jobs/{id}` reports the
  old history entry first. Output nodes carry a nonce so a retry still returns pictures.
- Only the full VAE touches training pictures; the tiny one changes them. Runs are not bit-exact at a fixed seed
  (SSIM 0.997-0.998), so outputs are stored, never regenerated.

## 11. Cost, time and what is not measured

| Item | Per hero (estimate) | Basis |
|---|---|---|
| Renders | PC only, minutes | rig-roster toon about 20 ms a picture |
| Restyles (W1, about 100-150 attempts) | 0.5-1 GPU-hour | cosketch measured 3.4 s per 28-step pass with one ControlNet on a 5090; about 14 s a picture with three region passes (inferred) |
| Local vision checks | 0.3-0.5 GPU-hour | Estimated 2-4 s per check |
| Training (about 2,000 steps) | 0.5-1 GPU-hour | The 23 Nov Yue runs: 1,600 steps at batch 4 in 25 min, 41 min with LoCon (GPU not recorded) |
| Evaluation, two-stage | 0.5-1 GPU-hour | About 200-400 pictures plus scoring |
| Hosted second checker (clothed pictures only) | $1-3 | About $0.009 per check on Claude Sonnet 5.5 batch |
| Total | **about 2-3.5 GPU-hours, $2-5** | RTX 5090 at about $0.60/h |
| Library of 49 heroes | about 100-170 GPU-hours, roughly $110-250 with hosted checks, plus 8-20 hours of review | Before measurement |
| Pilot experiments on Yue | about 15-30 GPU-hours | Ten to twenty short trainings and the restyle A/B |

Apart from the training time, which comes from the user's own runs, the GPU figures are estimates. The research parts'
totals for the library ranged from about $190 to $1,680 depending on these assumptions, so the pilot measures seconds per step, restyle seconds per template, check tokens per call,
checker precision and review minutes, and the budget is recomputed before the other 48 heroes are queued.

**Licences and terms** ([licence notes](../research_notes/Automatic%20character%20LoRA%20pipeline/10_verify_licences.md)).
For a private, non-commercial library that is never shared, the core chain is clean. Illustrious-XL v0.1 (FAIPL-1.0-SD),
Amanatsu and WAI (Civitai permissions over an FAIPL base), the Eugeoter and Xinsir ControlNets, Real-ESRGAN, SeedVR2,
2x-AnimeSharpV4, SAM 3, the Qwen3.5/3.8 checkers, WD EVA02, imgutils, MPFB2, Anny, CMU and 100STYLE all allow private use
and put no limit on using their outputs as training pictures; their duties start when something is distributed. What
does not fit:

| Item | Issue | Rule here |
|---|---|---|
| LoRAs on Illustrious v0.1 or NoobAI | FAIPL derivatives: the v0.1 card asks for derivatives to be published, and NoobAI requires LoRAs to be open-sourced | Never train on NoobAI itself; the library stays private, which the game-IP boundary requires anyway |
| Anima LoRAs | Derivatives under CircleStone's non-commercial licence; the NVIDIA licence asks for "Built on NVIDIA Cosmos" | Private only |
| FLUX 3 Image Klein and FLUX.1 Kontext dev outputs | Their licences bar using outputs to improve or train similar or competing models | Never in a training set |
| Qwen-Image 2.1 outputs | May train a model, but the grant covers research or evaluation only | Qwen-Image-Edit 2511 (Apache-2.0) for repairs that enter training |
| Seedream 5.5 outputs | The BytePlus policy (effective 30 Sep 2026) bans sexually explicit content and using outputs to train models that compete with BytePlus "directly or indirectly", naming dataset building; v2 already trained on 84 such pictures | Another reason to restyle locally; Seedream pictures stay out of training sets unless the user accepts that risk |
| Claude | The usage policy forbids using Claude's outputs to train an AI model without authorisation | Captions are written by code from scene data and Danbooru's tag list; agents may check, plan and propose, but their text never goes into a caption file (v2's checker also wrote captions; they are rebuilt from scene data) |
| The game's assets | Nearly every licence above bars uses that infringe third-party rights | The personal, never-shared boundary is a condition of every licence, not only a project rule. The dashboard backup creates its Hugging Face dataset as private but does not check an existing repository's visibility |

**Where the evidence stops.** Nothing published scores knot-, ornament- or pattern-level fidelity, outfit leakage or
hair swaps for any method; the controlled results in this report come from SD 1.x or from DreamBooth objects. The
proposed shares, quotas and gates are design values. Four specific gaps:

- **Patterns.** The checks cover presence, count, place and colour, not the weave of a cloud swirl or the gold
  embroidery. A per-element pattern score (the same pose generated under line-art and depth control, compared with the
  render crop inside the piece's mask) is a proposal, and signature patterns on 512 px textures may need repainting once
  at high resolution, from the game's 2D art where it exists.
- **Hair separation.** Skins change the hair for most heroes, but for seven, Yue among them, only its colour.
  Hairstyle separation for those rests on swap renders that do not exist yet, and no LoRA practice has shown a hair tag
  that moves between characters (research methods such as MagicTailor have, on older bases).
- **Nude contrast** is practised (okingjo, the Koikatsu and Honey Select guides) and has never been measured.
- **The checkers** (local Qwen on 30-50 px ornaments, CCIP on toon renders, SAM 3 on anime accessories, the view
  estimator) are all uncalibrated on this data; the renders are the calibration set.

## 12. Build order and the Yue v4 pilot

The shortest path to a measured result uses stopgaps, then builds the permanent parts in the order the pilot shows they
matter:

1. **Trainer**: pin sd-scripts v0.13.1; add subsets, caption options, masks, `--run_control`, the bundle upload. Small,
   and every experiment depends on it.
2. **Pilot data from existing tools**: the v3 Blender kit for visibility and masks, rig-roster's headless capture for
   pictures, a hand-written dataset TOML; the caption builder rewritten to the template and the tag validator.
3. **Pilot experiments**, each deciding one design question:

| Experiment | Decides |
|---|---|
| Score the existing Yue LoRAs per element on both Amanatsu files, with no new training: the WAI-trained and v2-trained ones from the same 12 pictures, and the rank-32, LoCon and text-encoder arms from the v2 dataset (done 26-27 Nov; see the addendum) | Which Amanatsu to target, how much training on the target matters, and a first reading on conv layers and text-encoder training |
| Prior probe of the trigger; tokenizer check | Trigger and concept names |
| Naming A/B (three arms) | Whether `yue_dress` drags the face, and the naming scheme for the library |
| 20-shot restyle A/B (W1a, W1b, W1 plus bootstrap LoRA, W2, W4, Seedream), with arms for CFG 3-4.5 and DMD2 8 steps, and ControlNet ends set by the formula | The ComfyUI workflow set, and whether Seedream stays |
| Arms A and B, then the 2 x 2 and conv on or off | The training preset |
| With and without block C, on one adult-confirmed hero | Whether nude contrast reduces outfit leakage, and the reverse leak |
| Toon against path-traced renders | The render look |
| Amanatsu v1.1 as base against Illustrious v0.1 against Anima | The training base |
| CCIP, vision checker, SAM 3 and view estimator calibration on renders and v2's labels | Thresholds and which checkers to trust |
| Hair swaps (blocks E and F3) on Yue, whose 8 skins share 3 hairstyle outlines | Whether a hair tag can be swapped between characters at all |

4. **rig-roster exports**: ID masks and visibility, passes, OpenPose, JSON records, headless pose files and battle
   clips, texture overrides; then head and hair swap and the mannequin mode.
5. **Templates W1 to W3** registered in the Comfortable catalogue, with graph hashes and whitelisted inputs, built with
   cosketch's template generator and region-pass graphs, and tested offline against its stand-in ComfyUI.
6. **The QA layer**, then **the review screen**, then **the evaluation harness**, then **the skill and the three saved
   workflows**.
7. Scale to the other 48 heroes in GPU batches, with the measured budget.

## Conclusion

The library's advantage is that it never has to guess: every picture can be planned, captioned, restyled and checked
against a scene whose contents are known. The earlier rounds lost details, bound the outfit to the identity and drifted
in angle exactly where they relied on a model's idea of the design instead of that knowledge. Built this way, the
pipeline needs a person once per hero, and that person sees a coverage matrix, the uncertain pictures with their evidence
and a pre-flight check rather than hundreds of thumbnails. What remains unknown, from naming to nude contrast to
checker accuracy, is settled by the Yue v4 pilot, which also produces measurements nobody has published.

The research notes behind this report, with every source, are in
[research_notes/Automatic character LoRA pipeline](../research_notes/Automatic%20character%20LoRA%20pipeline/):
local evidence (00), base models (01), concept separation (02), stylisation (03), render stage (04), checks and
evaluation (05), review and orchestration (06), prior art (07), verification of sd-scripts, ComfyUI, licences, nude-data
evidence, the adult gate and hair and face across skins (08-13), cosketch and Amanatsu (14-18), and the Amanatsu
comparison (19).

## Addendum: Amanatsu v1.1 against v2, measured on 26-27 November 2026

The cheap first test of section 12 was run: the five existing Yue LoRAs on both Amanatsu files (hashes verified), six
views, three seeds, 180 pictures on a rented RTX 4090 in 563 seconds, then scored blind per design element by ten
vision-model agents with closed, descriptive questions, six real renders hidden among them as controls and 24 pictures
scored twice ([comparison notes](../research_notes/Automatic%20character%20LoRA%20pipeline/19_amanatsu_comparison.md);
pictures and raw answers in `E:\Database\Yue\amanatsu_compare_2026-11-26`).

![Amanatsu v1.1: rows are the two 12-picture LoRAs and the three v2-dataset LoRAs; columns portrait, upper body, cowboy shot, full body front, back, side.](figures/amanatsu_v1.1_seed1234.jpg)

![Amanatsu v2, same LoRAs, prompts and seed.](figures/amanatsu_v2_seed1234.jpg)

| LoRA | Small details on v1.1 | on v2 | Outfit on v1.1 | on v2 |
|---|---|---|---|---|
| 12 pictures, trained on WAI v17 | 23% | 21% | 39% | 55% |
| 12 pictures, trained on Amanatsu v2 | 18% | 21% | 41% | 57% |
| v2 data set, rank 32 | 57% | 63% | 95% | 91% |
| v2 data set, LoCon | 61% | 62% | 87% | 86% |
| v2 data set, rank 32 + text encoder | 58% | 69% | 89% | 91% |

What it shows:

- **The data set decides; the checkpoint adjusts.** The v2 data set (379 samples: renders, checked restyles, concept
  tags) took small details from about 20% to 57-69% and the outfit from 39-57% to 86-95%. The front X hairpin went from
  0-6% to 50-78%, the braid arch from 6-46% to 94-100%, the hip cord with its gem from 0-21% to 50-92%. Rank and steps
  differ between the two groups too, but the three v2-data-set arms sit close together, which points at the data. This
  is the first measurement behind the report's central claim.
- **Training on the file you generate with is worth a few points.** The v2-trained LoRAs scored 5-11 points higher on
  v2 than on v1.1; with the same LoRA, view and seed, v2 was better 29 times and v1.1 13 times (sign test p about 0.02).
  They remain usable on v1.1.
- **v2 is harsh on LoRAs trained elsewhere.** The WAI-trained LoRA scattered the cyan gem on v2 (clean in 4 of 18
  pictures against 16 of 18 on v1.1) and drew floating ribbons, as the author's compatibility warning predicts. That
  matters for third-party style LoRAs on v2.
- **The 3D look did not leak**: 179 of 180 pictures were judged drawings, with no `3d` in the prompt, for both data sets.
- **Still weak in the best cell** (rank 32 with text encoder, on v2): the back clasp 62%, earrings 61%, eye makeup 61%,
  the skirt-panel pattern 58%, the sash knot 67%. These are the close-up quotas' targets in v4.
- **Not settled**: LoCon and text-encoder training (within the noise of 18 pictures per cell), a LoRA trained on v1.1
  (none existed), other styles. Scorers proved unreliable on ears and on counting extra hair ornaments, and missed the
  front hairpin on 2 of 5 controls, so absolute numbers are conservative.

For the choice of target: either file works with LoRAs trained on it, and the gap is small next to the data effect. v2
has the measured edge for the LoRAs that exist, and more sensitivity to artist tags; v1.1 has cosketch's softer look and
treats LoRAs trained elsewhere more kindly. The look you prefer is a fair tiebreaker.

**Decision, 27 Nov 2026: Amanatsu v1.1.** What follows from it:

- Every pilot training runs on v1.1 itself (pinned `0842c2a1…`); Illustrious-XL v0.1, v1.1's root, is the portability
  arm. The first v1.1-trained LoRA, scored with this same blind harness, measures whether training on v1.1 recovers the
  5-11 points the v2-trained LoRAs lose when moved to v1.1.
- Until then, the existing v2-data-set LoRAs already work on v1.1: LoCon kept the most small details there (61%), plain
  rank 32 the most outfit (95%).
- Sampling on v1.1 stays on the normal, simple, sgm_uniform or beta schedulers (its Hassaku 2.1 parent was noisy with
  karras and exponential), Euler a at CFG 6.
- Third-party Illustrious style LoRAs, which v2 handled badly, are safer on v1.1, which helps the many-style restyles.
- v1.1 downloads from Civitai without a login (version 1496755); it still needs a catalogue pack, like Illustrious-XL
  v0.1.
