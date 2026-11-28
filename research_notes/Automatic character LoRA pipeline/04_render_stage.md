# 04 Render stage: from the 3D library to captioned pictures

Researcher 4 of 7, written 2026-11-26. Scope: the step that turns a hero's skins in the 3D library into posed,
lit, framed pictures, their extra passes (masks, depth, normals, line art, OpenPose) and their captions, plus the
automatic checks that run before the one human review. Training, restyling and the review program are other notes.

Evidence labels: **[paper]** **[official]** (vendor or project documentation, licence text) **[repo]**
**[benchmark]** **[community]** (guides, forum posts, single-person tests) **[vendor]** (marketing claims)
**[local]** (measured or read on this PC today) **[inference]** (my reasoning, not tested).

The shared web-search budget ran out part-way through this work. Points I could not re-check at a primary source
are collected in section 14.

---

## 0. The short answer

1. **Render with rig-roster, keep Blender as the fallback.** rig-roster already reads the game's own staging,
   switches, spring bones and materials, poses through IK, hides pieces, shows limbs bare, borrows a body from
   another skin, frames from the skeleton, renders toon or path traced, and writes Danbooru captions headlessly
   [local]. What it lacks is the data side: per-piece visibility, ID masks, depth, normals, OpenPose JSON,
   a per-picture record, pose files and battle clips in the headless tool. Those are small additions next to what
   Blender would need to match rig-roster's game-accurate staging and springs [inference].
2. **Poses come from the game first.** The 11 heroes' battle files checked carry 12 to 33 artist-made clips (attacks, spells,
   runs, emotes "Dance01..06", "Dead", "Stun", sometimes "Rest", "Walk", "Float") on the same `Bip001` skeleton as
   the showcase model, on top of the showcase's Idleshow / Standby / Come [local]. Sample frames from all of them,
   filter by settle, clipping and switches, and pick diverse ones. Mixamo is out: Adobe's terms (published
   2025-10-03) forbid using any output to train AI models [official].
3. **Camera: over-sample only what a tag can name.** Danbooru, which Illustrious-family models learned from,
   tags side views on 2.9% of solo posts, back views on 3.0%, high angles on 1.3%, low angles on 1.2%,
   strong perspective ("foreshortening") on 0.75% [local query of Danbooru, 2026-11-26]. Back, side, high and low
   views can be over-sampled because each carries its tag; lens and slight camera height have no tag, so they must
   match illustrations: 50-85 mm full body, 85-135 mm portraits, eye level, with dead zones between tagged bands.
   Danbooru's own definition puts "from side" at 45-135 degrees from the front; v3 and rig-roster use other
   thresholds, and v3's "three-quarter view" tag has 0 posts on Danbooru [local].
4. **Close-ups are planned per accessory, not hoped for.** In v3 the earrings were at least 256 px in 1 of 201
   pictures, the X hairpin in 6, the knot buttons in 4, the eyes in 0 [local]. Plan 3+ views per accessory at
   256-600 px, from the directions its surface faces.
5. **Textures, not renders, get upscaled.** Yue's 1024 px costume atlas gives about 810 texels per metre of a
   1.70 m figure; a 0.2 m close-up at 1024 px needs about 5100 px per metre, a 6x magnification; 46% of the
   library's colour maps are only 512 px (12x) [local]. Upscale the textures 4x with a conservative anime upscaler
   on padded UV islands, so every view shows the same detail; generative upscaling per render invents per-view
   detail, the failure that rejected 110 of 194 Seedream restyles [local].
6. **Colour must be exact.** Blender 5.2's default AgX view transform turned Yue's cyan gem (0,204,204) into
   (97,178,178) and her lavender hair (158,158,242) into (152,158,195) on a flat test; "Standard" keeps them
   exact [local]. v3 rendered with AgX.
7. **States for outfit independence.** For each tag to be separable it must vary independently in the data:
   ornaments off, outfit pieces off, swimsuit-level body, nude (adults only), other skins, and if possible the
   outfit on another body [inference]. Body sources in order: the skin's own skin, rig-roster's borrowed body,
   bare limbs, a generic body fitted by bone names, then image-space completion with an NSFW-capable Illustrious
   inpainting setup at the seams only.
8. **Every caption tag is derived and validated.** Tags come only from scene data (visibility per piece, camera,
   pose class, face measurements, state), each checked against a tag dictionary; v3 used six tags that do not exist
   on Danbooru [local].

---

## 1. Starting point (what exists, measured today)

### 1.1 rig-roster (README, `capture.rs`, `shots.rs`, `snapshot.rs`) [local]

- **Capture.** "Round the model": turns evenly from the front, heights -20 / 0 / 25 / 50 degrees, framings Full
  body, Thighs up, Waist up, Chest up, Face, each fitted from the skeleton and the shown skin with a 7% margin,
  SDXL picture sizes, a caption file per picture (given text, then framing, side, height and background tags).
  Toon pictures about 20 ms each; path traced with 48 samples about 0.13 s at 416 x 608. Headless:
  `snapshot --round DIR --framings --turns --heights --caption --light-fixed`, or one shot with
  `--framing --around --pitch --lens` (defaults: lens 40 mm, pitch 6 degrees).
- **Caption angles** (`shots.rs::angle_tags`): "from behind" beyond 112.5 degrees from the front, "from side"
  beyond 67.5, "from above" at pitch >= 20, "from below" at <= -10. Framing words: full body, cowboy shot,
  upper body, portrait, close-up; plain backgrounds give "simple background" plus a colour.
- **Pieces.** Each part splits into connected pieces (texture seams do not split them), named by the joint that
  carries most of each; `--hide PART[:PIECE]`, `--focus PART:PIECE` (frames one piece).
- **Bare and borrowed bodies.** `--bare` draws a limb piece (85% of its weight on arm or leg bones) in the skin
  colour read off the face texture. `--borrow MODEL` takes another skin's body (biped and twist bones only; no
  head, springs, props or small trunk ornaments), refits each vertex by bone name and bone length, and draws it
  only where a hidden piece was. 168 of 537 skins share their hero's first skeleton to 1%, so refit is required.
- **Path tracer.** BVH, five skies, a sun, up to 6 bounces, normal maps, cut-outs; "Plain background" keeps only
  the floor shadow; "Filmic" off keeps texture colours (clipped at white); "Toon light"; lines over any look.
  512 samples of a 1000 px square take 2-6 s on this PC.
- **Poses.** Pose dots with two-bone IK, twist-bone rules measured on the library, collar bones following arms;
  `--drag`, `--steer`, `--rotate` headless; Save / Load `.pose.json` in the viewer only.
- **Face.** Face dots on the face bones; "Face shapes" (brow lines, eye and mouth rings) found from geometry;
  285 of 441 skins with face dots get shapes; kind of bone right 82% (brow), 82% (mouth/jaw), 69% (eye/lid).
- **Springs.** The source routine (`spring.rs`); `--springs N`, `--spring-turn R,K`, `--spring-rate`.
- **Clips.** `--clip NAME --time S` samples a clip of the opened file.
- **Not done** (README): no export of a picture next to its model; Blender bindings; per-material shading from
  records; background loading.

### 1.2 Yue v3 scripts (`build.py`, `render_mode.py`, `yuekit.py`, `captions.py`) [local]

- 28 pose specs: the idle frame, 23 hand-made IK variations of it ("sit" skipped) and 4 more frames of her own
  clips; 25 poses reached the 201 renders. Cloth and hair are
  settled by a home-made chain solver (gravity, pull to rest shape, capsule colliders), the source of the kinks
  the user saw. Clipping limits: skirt 3%, sleeve 8%, hair 8% of sampled vertices inside shrunk capsules.
- 8 shots per pose: three full-body turns, cowboy, upper, portrait, head, one detail. Lens drawn from
  35/50/70 mm (full body) or 50/70/85 mm, detail 85 mm. Background drawn from 8 plain colours and 7 HDRIs.
  Cycles 64 samples + OpenImageDenoise, view transform **AgX**, pictures 1024 x 1536 / 1365 / 1280 / 1024.
- Detail planner: part centre and extent, search over a fixed azimuth list per part and elevations 0/20/40,
  score = visible fraction x min(size, 600 px), reject below 35% visible (eyes 25%).
- Visibility: ray cast to up to 80 face centres per part; a part counts as seen at >= 20% and >= 16 px.

Measured on `visibility.jsonl` (201 pictures; see also `00_local_evidence.md` section 4):

| | count |
|---|---|
| Framing | full 75, cowboy 25, upper 25, portrait 25, head 25, detail 26 |
| Azimuth by Danbooru's bands | front (<= 45) 84, side (45-135) 72, back (> 135) 45 |
| Elevation | 0-9 deg: 123; **10-24 deg (untagged): 65**; >= 25 deg: 13; below 0: **0** |
| Backgrounds | plain 112, HDRI scene 89 |

| Piece | seen | >= 64 px | >= 128 px | **>= 256 px** | azimuth bins (of 8) |
|---|---|---|---|---|---|
| x hair ornament | 124 | 95 | 43 | **6** | 7 |
| hair clasp | 120 | 115 | 48 | **6** | 8 |
| chinese knot | 99 | 64 | 21 | **4** | 5 |
| earrings | 77 | 26 | 16 | **1** | 5 |
| braid cuff | 94 | 6 | 4 | **0** | 7 |
| hair tie | 64 | 9 | 2 | **0** | 8 |
| eyes | 62 | 10 | 2 | **0** | 4 |
| rope ornament (gem) | 81 | 68 | 45 | 42 | 8 |
| sash | 96 | 95 | 92 | 73 | 8 |

Caption tags used in v3 that **do not exist on Danbooru** (0 posts or no tag; checked 2026-11-26):
`three-quarter view` (57 captions), `hair ornament focus` (10), `waist focus` (3), `earrings focus` (2),
`chest focus` (2). `sleeve focus` and `back focus` were in the rules but not emitted. [local]

### 1.3 The library [local]

- **Texture sizes.** Of 8,316 colour maps (`*_D_*.png`) in showcase folders: 512 px 3,826 (46.0%),
  1024 px 2,554 (30.7%), 256 px 1,430 (17.2%), 128 px 335 (4.0%), 2048-class 13 (0.16%). File names lie:
  Yue's `5451_Aim_Body_D_512.png` is 1024 x 1024; her normal maps are 512.
- **Yue's texel density** (Blender 5.2.2 headless, read-only, `Yue3.glb`, scaled to a 1.70 m figure):
  costume atlas 807 texels/m, hair 924, skin 974, see-through parts 652, **face 3,215**.
- **Clips.** Yue's showcase file: `Idleshow`, `Standby`, `Come`. Her battle file: `Atk1-3`, `Dance01`, `Dead`,
  `Idle`, `Run`, `Spell1-3`, `Spell3_Back`, `Stun`. Ten more heroes' base battle files hold 13 (Alice) to
  33 (Butterfly) clips; every one sampled has 1 to 9 `Dance` emotes; some have `Walk`, `Rest`, `IdleRest`,
  `Float`, `Gohome`, `Prelude`. Same `Bip001` naming as the showcase rig.
- **Skins.** 7 skin folders + base for Yue; 513 skin folders over 47 heroes (mean 10.9); `stage.json` lists 580
  skins over 49 heroes (`00_local_evidence.md`).

---

## 2. Cameras: an illustration-like distribution, and the tags it implies

### 2.1 What illustrations look like (Danbooru, queried 2026-11-26) [local]

Post counts among the 7,301,442 posts tagged `solo` (Danbooru limits anonymous searches to two tags, so these
are "solo + X"):

| Tag | posts | share of solo |
|---|---|---|
| full_body | 983,317 | 13.5% |
| upper_body | 884,570 | 12.1% |
| cowboy_shot | 708,240 | 9.7% |
| portrait | 123,905 | 1.7% |
| close-up | 41,481 | 0.57% |
| from_behind | 216,424 | 2.96% |
| from_side | 209,563 | 2.87% |
| profile | 75,457 | 1.03% |
| from_above | 96,230 | 1.32% |
| from_below | 89,518 | 1.23% |
| dutch_angle | 109,714 | 1.50% |
| looking_back | 243,771 | 3.34% |
| foreshortening | 54,626 | 0.75% |
| straight-on | 47,671 | 0.65% |
| feet_out_of_frame | 177,329 | 2.43% |
| standing / sitting / lying | 879,109 / 825,472 / 331,117 | 12.0% / 11.3% / 4.5% |
| kneeling / squatting | 84,734 / 79,237 | 1.2% / 1.1% |

Among posts that carry a framing tag (37.5% of solo posts): full body 36%, upper body 32%, cowboy shot 26%,
portrait 4.5%, close-up 1.5%. Whole-site counts: `simple_background` 3.0 M and `white_background` 2.45 M of
about 12.6 M posts; `fisheye` 6,948; `3d` 31,482; `blender_(medium)` 4,560; `cel_rendering` 568.

Danbooru's wiki definitions [official, Danbooru wiki]: **from side** spans from 90 degrees to the subject's
shoulder to 45 degrees either way (so 45-135 from the front); **from behind** has no angle; **portrait** should
not go much below the armpits; **cowboy shot** cuts at the thighs, at most just above the knees; **upper body**
is about waist up; **full body** must fill most of the frame (otherwise "wide shot"); **straight-on** means head,
torso and hips all square to the viewer; `three-quarter_view` only points to "three quarter profile", which has
0 posts. Danbooru renames tags over time: `china_dress` is now an alias of `qipao`, `hairpin` of `hairclip`,
`game_cg` of `game_asset` (when each rename happened relative to the base models' training was not checked)
[local, Danbooru alias API].

Caveat: Danbooru tagging is incomplete (untagged views are mostly front or three-quarter, but not all), so these
shares are lower bounds for the tagged views [inference].

### 2.2 The rule: over-sample only what a tag names [inference]

A LoRA learns whatever is constant in its pictures into whatever tags are constant (the trigger). Anything a tag
names (from behind, from side, from above, from below, close-up, dutch angle) can be over-sampled far beyond
the illustration share, because the model can file it under that tag and leave the untagged default alone. Anything
no tag names (focal length, camera slightly above eye level, lighting mood, render softness) must match the
illustration prior, or it leaks into every output. This fits the user's v3 observation: 32% of v3's pictures
were taken 10-24 degrees from above with no tag, none from below, and each full-body shot (37% of the set) drew
its lens at random from 35, 50 and 70 mm [local numbers and code; the causal link is inference].

Corollary: put **dead zones** between tagged and untagged bands so no picture sits where the base model is unsure.

### 2.3 Recommended camera distribution (non-close-up shots)

| Variable | Bands (deg) and share | Tag |
|---|---|---|
| Azimuth from the character's front | 0-15: 15%; 15-40: 35%; dead 40-55; 55-125: 30%; dead 125-145; 145-180: 20% | none, none, `from side`, `from behind` |
| Elevation (camera above the target) | -5 to +8: 70%; +8 to +15: 8%; dead 15-30; +30 to +55: 12%; dead -5 to -15; -15 to -30: 10% | none, none, `from above`, `from below` |
| Roll | 0: 95%; 10-25: 5% | `dutch angle` |

Left and right sides 50/50, but never mirror pictures: Yue's X pin and hip cord are on one side [local design
spec]. The user's v4 split (30% front, 35% three-quarter, 15% side, 20% back) maps onto this once "side" is read as
55-125 degrees; the extra side share pays for the rear three-quarter views (around 125-135, folded into "side")
that illustrations use for over-the-shoulder looks [inference]. Add `looking back` when the head faces the camera
in a back view, `profile` when the face itself is seen side-on (head yaw to camera 70-110), `facing away` when no
face is visible, `looking at viewer` only when the head points within ~20 degrees of the camera and the face is
seen [inference, rule from scene data].

**Camera height versus pitch.** For mild elevations keep the camera level and use lens shift (Blender
`shift_y`) so vertical lines stay parallel, the way illustrations draw a standing figure; reserve real pitch for
the tagged bands [inference].

### 2.4 Lens

Perspective depends on camera distance; with the frame's long side on the 36 mm sensor side,
**distance D = H x f / 36** for a frame H metres tall (v3's `place()` uses this geometry) [local, derived].

| Framing (frame height H) | Lens | Distance |
|---|---|---|
| full body (~1.97 m incl. margins) | 50-85 mm | 2.7-4.7 m |
| cowboy (~1.15 m) | 70-85 mm | 2.2-2.7 m |
| upper body (~0.8 m) | 85 mm | 1.9 m |
| portrait (~0.45 m) | 85-135 mm | 1.1-1.7 m |
| accessory close-up (0.15-0.25 m) | 135-200 mm | 0.6-1.4 m |

Support: portrait photographers prefer several metres and a telephoto lens; selfie-range distances enlarge the nose
(Fried et al., SIGGRAPH 2016) [paper]. Strong perspective is rare and tagged in illustrations (`foreshortening`
0.75%, `fisheye` ~0.1% of posts) [local]. rig-roster's default 40 mm and v3's 35 mm both fall outside this.
Multi-view 3D datasets use other conventions (CharacterGen renders VRoid characters at FoV 40 from distance 1.5
of a unit box, posed with Mixamo clips) because they serve reconstruction, not illustration [paper].

### 2.5 Framing mix and picture sizes

Base mix of the general (non-close-up) shots for the main outfit: full body 33%, cowboy 27%, upper body 24%,
portrait 16%, plus close-ups from the planner (2.6; usually 15-25% of the whole set). This keeps the illustration ordering
(full > upper ~ cowboy >> portrait) while giving faces and accessories the extra share the requirements need; all
of it is tagged [inference from 2.1].

Render at kohya's SDXL bucket sizes (832 x 1216 full body, 896 x 1152 cowboy and upper, 1024 x 1024 portrait and
close-up) at 2x and halve, as rig-roster does, so the trainer neither rescales nor crops [inference; Comfortable's
trainer uses `enable_bucket`, `bucket_no_upscale`, 384-1536 buckets, local].

### 2.6 Automatic close-up planning per accessory

Why sizes matter: SDXL's attention layers work at 1/16 and 1/32 of the picture, and v1's LoRA put 94.8% of its
change at the 1/32 level [local, v1 report]. A 64 px piece is 4 x 4 tokens at 1/16 and 2 x 2 at 1/32; resolving a
knot's weave needs roughly 16 x 16 tokens at 1/16, i.e. about 256 px or more [inference].

Planner (per skin, per accessory piece):
1. Take the piece's triangles (rig-roster pieces; design-concept names from the piece map, section 7.4).
2. Compute its bounding box, extent and area-weighted mean normal (the way it faces) in the current pose.
3. Candidate directions: a cap of +-70 degrees around that normal, sampled every 15 degrees, restricted to the
   elevation bands of 2.3 (close-ups may also use the tagged high and low bands).
4. For each candidate: frame the piece so its extent fills 30-60% of the short side (256-600 px at 1024), lens
   from 2.4, render an ID pass at quarter size and score `visible_fraction x min(px, 600) x context`, where
   context is 1.0 if a neighbouring landmark (face, hand, hip) is also at least partly in frame, else 0.7.
5. Keep the best 3-4 candidates whose azimuths differ by >= 40 degrees, across at least 2 different poses (springs
   move hair ornaments and cords).
6. Targets per small accessory: **>= 256 px in >= 6 pictures from >= 3 azimuth bins**, plus **>= 64 px in >= 25
   ordinary pictures** (placement in context). Eyes and makeup: 8-12 face close-ups with each eye >= 200 px
   [inference; v3 had eyes >= 256 px in 0 pictures, local].
7. Caption: `close-up`, plus a Danbooru focus tag only where one exists (`eye focus` 4,444 posts, `hand focus`
   2,936, `hip focus` 16,325, `back focus` 2,946, `hair focus` 935, `foot focus` 39,621), `head out of frame`
   when the face is cut [local counts]. No invented focus tags.

---

## 3. Poses without cloth artefacts

### 3.1 The game's own clips first [local + inference]

- Showcase clips (Idleshow, Standby, Come) have hand-posed cloth and are what v4 proposes.
- **Battle clips are the big unused pool:** 12-33 per hero on the same `Bip001` names (attacks, spells, runs,
  walks, emotes, death, stun, rest). They give running, action, dancing and lying poses that illustrations use
  (sitting 11.3% and lying 4.5% of solo posts, section 2.1) and that hand-made IK poses produced with clipping in
  v3 ("sit" was skipped).
- Transfer: copy local rotations of the `Bip001` body bones onto the showcase skeleton (rest poses match by name;
  bone lengths differ, so rotations, not positions, and re-plant the feet with the existing leg IK); let the
  showcase's extra spring bones run with rig-roster's source routine. rig-roster cannot yet apply another file's
  clip; Blender can assign an action by bone names but nothing is scripted [local / inference].
- Frame sampling and filters:
  1. Sample every clip at 10 frames/s; for the showcase Come clip, drop frames where the scene's switches show a
     second copy of the character or hide its parts (rig-roster reads these switches).
  2. Run springs along the clip from its start to the sampled time (hair that lags in a run is what illustrations
     draw as `floating hair`), then measure spring residual speed; reject frames whose chains still whip
     (tip speed above a threshold) unless tagged as motion.
  3. Reject frames with cloth/hair penetration above v3-style limits, or self-intersection of limbs and body
     (section 9).
  4. Classify pose by scene data (feet contact, pelvis height, knee and hip angles, hands above head):
     standing, walking, running, jumping/midair, kneeling, sitting, lying on back / on stomach, arms up, etc.
  5. Pick diverse frames by farthest-point sampling in joint-rotation space (body bones only), with class quotas.
- Expected pool: Yue's 15 clips x 1-3 s x 10 fps gives several hundred candidate frames; 40-60 survive
  quotas [inference].

### 3.2 Retargeted motion capture: sources and licences

| Source | Licence / terms | Fit here |
|---|---|---|
| CMU Graphics Lab mocap | "free for all uses"; may ship in commercial products; may not resell the data, even converted [official, mocap.cs.cmu.edu] | Usable; dated quality, many everyday motions |
| 100STYLE (Mason et al. 2022) | CC BY 4.0, credit requested; 4 M+ frames, 100 locomotion styles, BVH, 60 fps [official, project page] | Usable with attribution; locomotion only |
| AMASS | non-commercial research only; no redistribution; training models for commercial purposes barred [official] | Avoid for anything beyond private research |
| LAFAN1 (Ubisoft) | CC BY-NC-ND 4.0 per mirrors; repo says "other" [community / repo] | Non-commercial; avoid |
| Bandai Namco Research Motiondataset 1-2 | README: CC BY-NC 4.0; a 2022 article said BY-NC-ND [repo vs community] | Non-commercial; stylised anime-game motions |
| Mixamo (Adobe) | royalty-free for projects, but Adobe General Terms section 17 (published 2025-10-03) bar using services or output to train any AI model or weights [official] | **Do not use for training data** |
| HY-Motion 1.0 (Tencent, 2025-12-30) | Tencent HY community licence; not licensed in EU, UK, South Korea; outputs SMPL-H 22 body joints, no hands [official model card / paper] | Text-to-motion for poses the game lacks; check licence; retarget SMPL to Biped |

Retargeting tools: Rokoko's Blender add-on (MIT; a retargeting panel with bone lists that need checking; Blender
2.80+) [repo]; rig-roster's own IK and handle rules for touch-ups [local]. A generic Biped-name map (Bip001
Pelvis/Spine/Neck/Head, L/R Clavicle, UpperArm, Forearm, Hand, Thigh, Calf, Foot, Toe0) covers all heroes because
the game uses 3ds Max Biped naming [local].

### 3.3 When to leave pose variety to later stages [inference]

The LoRA needs pose variety mainly so that the identity is not tied to "standing idle" and so that clothing is
seen deformed; it does not need every pose, because the base model knows poses and OpenPose ControlNets
(Laxhar's NoobAI OpenPose and Xinsir's union model are in the user's catalog) can impose them at generation
[local catalog]. Rule: include a class when the game clips give it clean (standing, walking, running, action,
dance, lying from `Dead`, kneeling or sitting where a clip has it); leave sitting-on-objects, interactions and
anything that needs cloth to drape on a seat to generation time; never ship a pose whose cloth intersects.

---

## 4. Expressions, lighting, backgrounds, shading

### 4.1 Expressions via face bones

Illustrations are expressive: `smile` 4.33 M, `blush` 4.25 M, `open_mouth` 3.65 M, `closed_mouth` 2.07 M,
`closed_eyes` 1.10 M, `one_eye_closed` 0.64 M, `expressionless` 0.19 M posts [local]. A LoRA trained only on idle
faces risks tying "neutral face" to the identity [inference].

Plan [inference]:
1. Take expressions the clips already contain (rig-roster's face census shows the clips both turn and shift face
   bones) [local].
2. Measure each sampled face from geometry: eye openness (upper-to-lower lid vertex distance over eye height,
   per eye), mouth openness (lip gap over mouth width), mouth-corner lift; caption `closed eyes`, `one eye closed`,
   `half-closed eyes`, `open mouth` / `closed mouth`, `smile` only above thresholds and only when the face is >= ~80 px.
3. Optional presets through rig-roster's face shapes (brow, eye, mouth groups), accepted only when a tagger agrees:
   WD EVA02-Large Tagger v3 (Apache-2.0, Danbooru tags to 2024-02-28, F1 0.477 at threshold 0.53) can confirm
   expression tags on face crops [official model card]. Use it for expressions only, never for design tags.
4. Always tag the default state (`closed mouth`), so the neutral face belongs to a tag, not to the trigger.

### 4.2 Lighting: consistency first

- **Colour fidelity measured** [local, Blender 5.2.2, flat unlit plane, sRGB in, PNG out]:

| Colour (sRGB) | Standard | AgX (Blender default) | Khronos PBR Neutral |
|---|---|---|---|
| lavender hair 158,158,242 | 157,157,241 | 152,158,195 | 147,147,233 |
| cyan gem 0,204,204 | 0,203,203 | 97,178,178 | 0,203,203 |
| red cord 204,26,26 | 203,25,25 | 191,37,13 | 202,1,1 |
| gold ornament 242,199,76 | 241,198,76 | 196,169,107 | 233,190,53 |
| skin 250,219,204 | 249,218,203 | 194,183,177 | 236,206,191 |
| black dress 31,31,36 | 30,30,35 | 23,23,28 | 3,3,15 |

  AgX greys the saturated design colours; v3 used it. For training renders use **Standard** in Blender, or
  rig-roster with Filmic off, and calibrate the key light so lit albedo equals texture colour [local / inference].
  This plausibly fed the "hair colour drift" seen in v2 restyles (9 rejections) [inference].
- Light rig: key from the camera side, 20-45 degrees off axis and 30-50 degrees up, a fill, toon shadow at a fixed
  depth; vary key yaw +-45 degrees relative to the camera on 85-90% of pictures; 10-15% back-lit or rim-lit, tagged
  `backlighting` (46,778 posts) [local count; mix is inference]. White light only; no coloured light on the
  identity set.

### 4.3 Backgrounds

- Illustrations often have none: `simple_background` is on about 24% of all Danbooru posts, `white_background`
  19.5%, `grey_background` 397 k, `gradient_background` 195 k, `transparent_background` 185 k [local].
- Recommended: plain backgrounds (white, light grey, mid grey, a few pastel colours), tagged
  `simple background, <colour> background`, written **with an alpha channel** so the trainer can use kohya's masked
  loss (`alpha_mask = true` per subset or `--alpha_mask`; transparent pixels get no loss, partial alpha a
  proportional weight; R channel of a mask image as the other route) [official, sd-scripts docs].
- Caveat from the same docs: the mask is applied at latent size (1/8), so fine details such as earrings or a lock
  of hair may be learned poorly; **dilate the alpha by about 16 px** (2 latent cells) before training, and keep the
  rendered background plain so the dilated rim is harmless [official + inference].
- Masked loss works per the docs only with DreamBooth-style (folder + caption) datasets [official]. One community
  test (60 pictures, card text masked) found the masked LoRA stopped reproducing the masked elements; no metrics
  [community].
- HDRI photo backgrounds (v3) add lighting and colour casts that no tag names; drop them. Composited generated
  backgrounds are optional (10-15% at most) and only with masked loss, so their content is never learned
  [inference].

### 4.4 Toon, path traced or flat

- No study compares toon-shaded and realistic renders as LoRA data; community advice is to tag 3D data as 3D and
  keep one visual target [community]. Danbooru has `3d` (any 3D software) and `cel_rendering` (568 posts) for
  cel-shaded 3D; `anime_coloring` (61,829) is the 2D style [local, Danbooru wiki].
- Recommendation [inference]: rig-roster **toon** with lines as the default identity render (closest to anime
  colouring, flat colour regions that survive any restyle, crisp silhouettes for small pieces at any zoom), plus
  20-30% **path traced with toon light** for shape and occlusion cues; caption both `3d`, add `cel rendering` on toon
  pictures only if the A/B test shows it helps. Flat/unlit renders only as the "albedo truth" for colour checks.
- Settle it by measurement: train two small LoRAs (toon vs traced, same shots and tags) and score identity and
  accessory accuracy with the pipeline's own vision checks; the render stage makes this a config switch.

---

## 5. Low-resolution textures

### 5.1 How bad it is [local, computed from 1.3]

Pixels per metre on the subject = picture height / frame height; magnification = that / texels per metre. The
512-atlas column assumes the same UV layout at half the resolution.

| Shot (bucket) | px per m | costume, 1024 atlas | costume, 512 atlas | face (3,215 tx/m) |
|---|---|---|---|---|
| full body 832 x 1216 | ~620 | 0.8x | 1.5x | 0.2x |
| cowboy 896 x 1152 | ~1,000 | 1.2x | 2.5x | 0.3x |
| upper body | ~1,440 | 1.8x | 3.6x | 0.4x |
| portrait 1024 | ~2,280 | 2.8x | 5.6x | 0.7x |
| close-up, 0.2 m frame | ~5,120 | 6.3x | 12.7x | 1.6x |
| close-up, 0.14 m frame (v3 minimum) | ~7,300 | 9.1x | 18x | 2.3x |

Above about 1.5x the texture blur is visible; above 4x painted patterns turn into blobs. Geometry (silhouettes,
the toon lines rig-roster draws from depth and piece IDs) stays sharp at any zoom, texture-painted detail does not
[inference].

### 5.2 Options

| Option | Licence | Notes |
|---|---|---|
| 2x-AnimeSharpV4 (RCAN, and a Fast variant at ~95% quality, 4-6x faster), 2025-01-07 | CC BY-NC-SA 4.0 | Trained on modern animation and digital art; described as very faithful to the input [official model card]; in the user's catalog [local] |
| Real-ESRGAN x4plus anime 6B | BSD-3-Clause (code) [repo] | The classic anime upscaler; in many ComfyUI workflows |
| APISR (CVPR 2024) | GPL-3.0 code; weights with an academic-use disclaimer [repo] | Built for real anime degradations |
| SeedVR2 3B/7B (ByteDance, arXiv 2506.05301, v2 2026-01-28) | Apache-2.0 (Comfy-Org repack) | One-step diffusion restorer; native ComfyUI nodes and templates (int8 convrot, fp8, mxfp8, nvfp4; a "sharp" 7B) [official]; trained for natural video and images, **generative**, so it can invent texture [paper + inference]; in the user's catalog [local] |
| OpenModelDB game-texture models (4x Textures GTAV, PBRify, VolArt) | per model | Game textures, mostly realistic or old-console; none for hand-painted anime textures [community] |

### 5.3 Recommendation [inference unless marked]

1. **Upscale textures, not renders.** A texture upscaled once looks the same from every camera; a render upscaled
   per picture by a generative model gets different invented detail per view. That is the v2 failure mode
   (accessories invented or moved in 110 of 194 restyles) [local].
2. Pipeline per colour map: split the atlas into UV islands from the mesh, pad each island 8-16 px at target size
   (edge-extend, not black), upscale 4x with 2x-AnimeSharpV4 applied twice or Real-ESRGAN anime 4x, re-mask to
   the islands, keep the original alpha channel resized with plain filtering; normal maps upscaled with a plain
   filter only. Padding before upscaling avoids colour bleeding between islands [vendor guide for the padding
   figure].
3. Store upscaled maps in a parallel folder and point the renderer at it (rig-roster needs a "texture override
   root" switch: missing).
4. Check: render each skin at full-body size with original and upscaled textures; mean colour per piece must stay
   within a few sRGB levels and the vision check must find no new marks; render close-ups to compare sharpness.
5. Keep generative refinement (SeedVR2, low-denoise img2img with the LoRA) for the restyle stage, after the
   identity is learned, and only with the accessory checks of that stage.

---

## 6. Passes for later stages

### 6.1 What each engine has

- Blender 5.2.2 LTS (introspected here) [local]: Combined, Z, Mist, Position, Normal, Vector, UV, Object Index,
  Material Index, Diffuse Color (albedo), Shadow, AO, light passes, Cryptomatte Object / Material / Asset, Shader
  AOVs, `film_transparent`, Freestyle still present, Grease Pencil Line Art modifier present; view transforms
  Standard, AgX (default), Khronos PBR Neutral. Cryptomatte levels set how many objects per pixel can be told
  apart [official manual, via search summary].
- rig-roster [local]: lines from depth and piece IDs (internal), a "normals" display look, "flat colours" and unlit
  looks, RGBA picture buffer. Missing exports: ID masks, depth, normals as data, line art alone, OpenPose,
  per-piece visibility, a JSON record per picture. Whether captured PNGs carry real alpha with "Plain background"
  is unverified.

### 6.2 What to write per picture [inference, formats from the sources cited]

| Pass | Format | Used by |
|---|---|---|
| RGBA picture | PNG, alpha = coverage | training (masked loss), compositing |
| Piece ID | 16-bit PNG, one value per piece, no anti-aliasing, + JSON legend (piece -> concept) | visibility counts, accessory checks after restyle, inpaint masks, seam masks |
| Depth | 16-bit PNG of inverse depth, near = white, normalised over the subject | depth ControlNets (NoobAI depth, Xinsir union, Anima LLLite), background compositing |
| Normals | 8-bit RGB camera-space normals | normal ControlNets, relighting |
| Line art | white lines on black, from rig-roster's edge pass without shading | lineart ControlNets, restyle |
| OpenPose | JSON (`pose_keypoints_2d` etc.) + PNG drawn in controlnet_aux style | pose ControlNets, review overlay |
| Record | JSONL: hero, skin, state, clip and time or pose file, camera (eye, target, up, lens, shift), lights, per-piece visibility fraction and pixels, texel magnification per piece, checks | captions, QC, review program |

### 6.3 OpenPose from the Biped skeleton

COCO-18 order [official, OpenPose source]: 0 Nose, 1 Neck, 2 RShoulder, 3 RElbow, 4 RWrist, 5 LShoulder,
6 LElbow, 7 LWrist, 8 RHip, 9 RKnee, 10 RAnkle, 11 LHip, 12 LKnee, 13 LAnkle, 14 REye, 15 LEye, 16 REar, 17 LEar.
BODY_25 adds 8 MidHip and 19-24 big toe, small toe, heel per foot [official]. controlnet_aux draws 17 limbs and
18 dots: stick width 4, dot radius 4 (scale with picture size), fixed colour list; hands 20 edges over 21 points;
face 70 points as white dots only [repo].

Mapping (R and L are the character's own sides in both systems) [inference, from Biped naming]:

| OpenPose | Biped source |
|---|---|
| Neck | midpoint of `Bip001 L UpperArm` and `R UpperArm` heads (OpenPose's neck sits between the shoulders) |
| R/L Shoulder | `Bip001 R/L UpperArm` head |
| R/L Elbow | `Bip001 R/L Forearm` head |
| R/L Wrist | `Bip001 R/L Hand` head |
| R/L Hip | `Bip001 R/L Thigh` head |
| R/L Knee | `Bip001 R/L Calf` head |
| R/L Ankle | `Bip001 R/L Foot` head |
| MidHip | `Bip001 Pelvis` head (or the thighs' midpoint) |
| Big toe / small toe / heel | `Bip001 R/L Toe0` tip; toe tip offset sideways; foot head projected to the ground and back |
| Nose, eyes, ears | face mesh landmarks: frontmost midline vertex, eye-piece centres (v3 already finds the eyes), skin points at the head's sides at eye height |
| Hands (21) | `Bip001 R/L Finger0..4`, `Finger01/02`, `...Nub` tips; extrapolate missing tips; skip mitten hands |

Points outside the frame are written with confidence 0. Because they are projected from the skeleton, back views
keep left and right correct, which pose detectors often swap [inference]. MPFB2 has its own OpenPose export for
its default rig, and toyxyz's Blender rig renders OpenPose, depth and canny together [community].

---

## 7. Captions from scene data

### 7.1 Keep v3's principle, fix its vocabulary [local + inference]

v3 writes tags only from scene data: a piece's tag appears when its visible fraction and pixel size pass
thresholds. Keep that, and change:

1. Angle thresholds to Danbooru's (side 45-135), with the dead zones of 2.3, one shared rule for rig-roster and
   Blender (today v3 uses 25/60/120 with `three-quarter view`; rig-roster 67.5/112.5).
2. Elevation tags only in the tagged bands; nothing between 15 and 30 degrees.
3. **A tag validator**: every tag must be a declared concept tag or a Danbooru tag (aliases resolved) with at least
   ~500 posts in the base model's era; use a frozen tag list (for example the WD v3 tagger's list, tags with at
   least 600 images up to 2024-02-28) because Danbooru renames tags after the models were trained
   (`china_dress` -> `qipao`) [official model card + local].
4. Visibility thresholds in latent terms: a concept tag (`yue_hair_ornament`) when the piece is >= 20% visible and
   >= 24 px (3 latent cells); a design word only when >= 48 px [inference].
5. Pose, expression and state tags from measurements (sections 3.1, 4.1, 8).

### 7.2 Rules (render stage output)

| Tag group | Source in the record |
|---|---|
| trigger + concept tags | state + per-piece visibility through the piece -> concept map |
| `1girl, solo` | manifest |
| medium | renderer: `3d` (+ `cel rendering` if adopted) |
| framing | framing kind + checks (feet in frame -> `full body`, etc.); `head out of frame` from face visibility |
| view | camera azimuth / elevation / roll bands; `profile`, `looking back`, `facing away`, `looking at viewer` from head direction |
| pose | pose class from joints and contacts |
| expression | face measurements |
| state | `nude`, `completely nude`, `topless female`, `bottomless`, `barefoot`, `bare legs`, `bare arms` from what is hidden |
| background | `simple background`, `<colour> background`; `transparent background` never (it is masked) |

Order: trigger and concept tags first, then a `|||` separator so kohya's `keep_tokens_separator` keeps them fixed
while the rest shuffles; `secondary_separator` can keep multi-word groups together; `enable_wildcard` allows
alternative captions per picture [official, sd-scripts config docs].

### 7.3 Merging with style tags [inference]

The render caption is the content truth. A restyle replaces only the medium tags (`3d` -> the target style's
tags) and must leave visibility-dependent tags true; if the vision check finds a piece missing, moved or added,
the picture is dropped or repaired, never re-captioned to match the error. The restyle prompt should list only
the pieces the record says are visible (v2's main failure was transplanting described pieces into crops that do
not show them) [local].

### 7.4 The piece -> concept map

v3 found Yue's pieces with hand-written colour and bone heuristics [local]. For 557 skins this needs automation:
render each piece alone (rig-roster can hide everything else) from its facing direction, give a vision model the
thumbnail, the dominant bone, the colour and the design spec text, and let it propose `concept` (identity skin,
hair, hair ornament, outfit, weapon, effect) and a design word; low-confidence pieces go to the human review
screen [inference].

---

## 8. Nude and partly dressed states

### 8.1 The gate (must come first)

- Nude or partly dressed pictures are made **only for characters who are adults and look adult**. The gate is a
  per-hero, per-skin flag in the manifest set by a person, plus an automatic second check (a vision model judging
  apparent age on the clothed renders; any doubt blocks), shown in the review program. The roster contains heroes
  designed as children or child-like (Alice is the clearest case); those never get states S1-S3 and never pass
  through any NSFW inpainting step [inference; the design reading of specific heroes needs the human check].
- Generic body models must be locked to adult parameters (Anny, for instance, is explicitly "for all ages")
  [official].

### 8.2 State ladder per skin [inference]

| State | What changes | Caption change |
|---|---|---|
| S0 full outfit | as modelled | concept tags by visibility |
| S0b ornaments off | hide hair-ornament / jewellery pieces | drop `<c>_hair_ornament` |
| S1 partly dressed | hide outer pieces (sleeves, skirt panels, cape) | drop `<c>_dress`, add Danbooru words for what remains |
| S2 swimsuit level | hide the outfit, show the borrowed body with its tight donor clothing | drop `<c>_dress`; donor clothing named in Danbooru words or masked |
| S3 nude (adults only) | hide everything but body, head, hair | `nude`, `completely nude`, `barefoot` |

The point is factorial independence: a concept tag can only be separated from the trigger if both occur without
each other. Hair is hardest: other skins with different hairstyles are the only clean source; ornaments can simply
be hidden [inference; community guides report outfits binding to the trigger when one outfit dominates].

### 8.3 Body sources, best first

1. **The skin's own body** where the game modelled skin under or beside the clothes [local].
2. **rig-roster's borrowed body** from the hero's most revealing skin (refit by bone name and length, shown only
   where hidden pieces were; the donor keeps its tight clothing) [local]. Missing pieces: recolour the donor's
   skin to this skin's tone (histogram match on skin-coloured texels), and remove or replace the donor's swimsuit
   for S3.
3. **Bare limbs** (`--bare`) for sleeves, gloves, stockings, boots [local].
4. **A generic base body fitted by bone names** when no skin of the hero is revealing: MPFB2 (code GPL-3.0, core
   assets CC0) or Anny (Apache-2.0 code and model, MakeHuman-derived CC0 assets; its SMPL-X topology download is
   non-commercial) [official]. Map Biped names to the body's rig, stretch bones to this skeleton as rig-roster's
   refit does, transfer weights (Robust Skin Weights Transfer via Weight Inpainting, SIGGRAPH Asia 2023, has a
   libigl reference implementation and a third-party Blender add-on for Blender 2.9-4.1) [paper / repo /
   community]. Realistic anatomy and textures will not match the stylised game bodies; use such a body mainly as
   a **geometry proxy** for depth, normal and OpenPose conditioning of image-space completion, not as the
   appearance [inference].
5. **Image-space completion** with an NSFW-capable Illustrious / NoobAI checkpoint: the NoobAI inpainting
   ControlNet (in the user's catalog) or LanPaint (training-free inpainting sampler for most model families,
   GPL-3.0, 2.1.0 listed 2026-08-12) [official / local catalog], conditioned on depth and OpenPose from the
   3D (proxy) body, masked to the body region only, so the face, hair and accessories stay rendered.

### 8.4 Garment-edge artefacts [inference]

- Hide whole pieces, never cut faces; check holes by rendering back faces in a flag colour (any flagged pixel
  inside the silhouette is a hole or poke-through).
- Seams between donor and own skin: from the ID pass, take the boundary between donor-body and own-skin pixels,
  dilate 8-16 px at 1024, inpaint at denoise 0.3-0.45; toon shading hides most seams.
- Verify the state: the user's catalog has Impact Pack NSFW body-part detectors; a picture captioned `nude` must
  show no garment detections and the expected body parts; else drop it [local catalog; use is inference].
- Never let the completion model see the full design prompt; prompt only the state (`nude`), so it cannot paint
  clothing back in.

---

## 9. Automatic checks (before the human review)

| Check | Method | Reject when [inference unless marked] |
|---|---|---|
| Cloth / hair clipping | sample spring-driven and garment vertices; inside-test against the body mesh (BVH ray parity) or v3's capsules | > 2-3% of a chain's vertices inside |
| Holes, poke-through | back-face flag colour in the ID pass | any flagged pixels on the character |
| Spring settle | tip speed after N steps | above threshold in a "still" pose |
| Framing | project joints and shown skin: full body needs head top and both feet in frame with >= 2% margin; cowboy bottom edge between mid-thigh and knee; portrait bottom edge above the armpits (Danbooru definitions) | out of band |
| Occlusion / visibility | ID-pass pixel count per piece vs the piece's unoccluded projected area | close-up target < 35% visible (v3's rule, local) |
| Texture magnification | piece texels per metre vs pixels per metre at its depth | > 2x for close-ups after upscaling |
| Colour | mean colour per piece vs flat albedo render | > ~6 sRGB levels off |
| Near-duplicates (parameters) | same pose id, |d az| < 15, |d el| < 10, same framing and state | duplicate |
| Near-duplicates (pixels) | imagededup (Apache-2.0; PHash for near-exact, CNN for transformed near-duplicates, similarity thresholds 0.5-0.9 per its docs) or DINOv2 / CLIP cosine | above threshold [repo + community] |
| Caption | tag validator, concept-tag vs visibility consistency | unknown tag, contradiction |
| Quotas | per accessory size/angle targets (2.6), per band shares (2.3) | unmet -> generator adds shots |

The generator closes the loop: unmet quotas create new shots before anything reaches the person [inference].

---

## 10. Volume

Community figures for multi-outfit character LoRAs: 2-3 outfits recommended where possible, one case of 9 outfits
needing about 3,000 steps; one dominant outfit binds to the trigger [community]. v1 report: 30-60 new captures
with multi-angle close-ups as the best-supported fix [local]. Proposed per hero [inference]:

| Subset | Pictures | Notes |
|---|---|---|
| Main skin, S0 | 150 | the v4 size; ~110 general shots + ~40 planned close-ups (8-10 accessories x 3-4, face 8-12) |
| Main skin, S0b / S1 | 20-30 | ornaments off, outer pieces off |
| Adult-gated S2 + S3 | 30-50 | shared by all skins of the hero (identity body); none for gated-out heroes |
| Each extra skin | 30-50 | own concept tags (`<c>_<skin>_dress`, `<c>_<skin>_hair` when the hairstyle differs); 3-5 skins whose face matches the main skin |
| Total | ~250-450 | balance with per-subset `num_repeats` so the main outfit is ~40-50% of steps |

Library scale: ~557 skins x ~40 + 50 heroes x ~200 is roughly 30,000 pictures. At rig-roster's measured speeds
(toon ~20 ms, traced 48 samples 0.13 s at 416 x 608; 512 samples of 1000 px in 2-6 s) that is about an hour of
toon rendering or one to two days of 512-sample path tracing on this PC (fewer samples with toon light cut that
several-fold); Cycles at v3's settings would be slower still [local timings, extrapolation inference]. Rendering is not the bottleneck; the review is.

---

## 11. Shot-list generator spec

### 11.1 Inputs
- `manifest.yaml` per hero: skins to use (main, extras), trigger and concept names, adult gate (person-set +
  automatic result), design spec path, piece -> concept map (proposed automatically, section 7.4).
- Scene facts from rig-roster per skin: pieces, bones, clips (showcase + battle), switches, springs, face groups,
  texel density per material.
- `shots.yaml` (defaults below), editable per hero.

```yaml
seed: 1234
render: {engine: roster, look: toon, traced_share: 0.25, supersample: 2, view: standard}
sizes: {full: [832,1216], cowboy: [896,1152], upper: [896,1152], portrait: [1024,1024], closeup: [1024,1024]}
framing_mix: {full: 0.33, cowboy: 0.27, upper: 0.24, portrait: 0.16}   # close-ups come from the planner
azimuth_bands:   # degrees from the front, both sides
  - {range: [0,15], share: 0.15, tag: null}
  - {range: [15,40], share: 0.35, tag: null}
  - {range: [55,125], share: 0.30, tag: from side}
  - {range: [145,180], share: 0.20, tag: from behind}
elevation_bands:
  - {range: [-5,8], share: 0.70, tag: null}
  - {range: [8,15], share: 0.08, tag: null}
  - {range: [30,55], share: 0.12, tag: from above}
  - {range: [-30,-15], share: 0.10, tag: from below}
roll: {share: 0.05, range: [10,25], tag: dutch angle}
lens_mm: {full: [50,85], cowboy: [70,85], upper: [85,85], portrait: [85,135], closeup: [135,200]}
lights: {key_yaw_rel_camera: [-45,45], key_elev: [30,50], backlit_share: 0.12}
backgrounds: {plain: [white, light grey, grey, light blue, beige, pink], alpha: true, generated_share: 0.0}
poses: {sources: [showcase, battle], fps: 10, classes: {standing: 0.40, walking_running: 0.15, action: 0.15, dance: 0.15, sit_kneel_lie: 0.15}}
closeups: {per_piece_views: 3, min_px: 256, max_px: 600, min_az_bins: 3, min_poses: 2, face_shots: 10}
states: {S0: 150, S0b: 10, S1: 15, S2: 10, S3: 30, extra_skin_S0: 40}   # S1-S3 only when adult gate passes
checks: {clip_max: 0.03, closeup_min_visible: 0.35, dup_az: 15, dup_el: 10, max_texel_mag_closeup: 2.0}
```

### 11.2 Algorithm
1. **Pose pool**: for each clip, sample frames, run springs along the clip, compute features (joint rotations,
   contacts, pelvis height, settle speed, clipping, switches), filter, classify, then farthest-point sample to the
   class quotas. Output `pose_id -> (clip, time)` or a `.pose.json`.
2. **States**: for each pose and state allowed by the gate, build the hide / bare / borrow list.
3. **General shots**: per state quota, draw framing, azimuth band, elevation band, roll, lens and light from the
   config with a seeded generator; stratify so every (framing x azimuth band) cell is filled before repeats;
   assign poses round-robin by class; compute the camera with rig-roster's framing (level camera + shift for the
   untagged elevation bands).
4. **Close-up planner** (section 2.6) per accessory piece and per face.
5. **Render** each shot: RGBA, ID, depth, normals, line art, OpenPose, record.
6. **Checks** (section 9); failed shots are replaced by re-drawing within the same cell; unmet quotas trigger new
   shots; stop after N attempts and report the gap.
7. **Captions** from the record (section 7), validated.
8. **Summary** for the review program: per-band and per-accessory coverage tables, failed-check counts, gate
   status, contact sheets per state.

### 11.3 Outputs
`<hero>/<skin>/<state>/<name>.png` (+ `_id.png`, `_depth.png`, `_normal.png`, `_lines.png`, `_pose.json`,
`_pose.png`), `<name>.txt` caption, `records.jsonl`, `coverage.json`, `checks.json`. Names carry pose, framing,
azimuth, elevation and state as in v3.

---

## 12. rig-roster and Blender features the generator needs

Status: **E** exists, **P** partial, **M** missing (as of the README and sources read on 2026-11-26) [local].

| Feature | rig-roster | Blender (+ v3 scripts, Sketchfab Studio) | Notes |
|---|---|---|---|
| Open a skin as staged (effects, scenery, switches hidden) | E | P (manual per hero) | |
| Sample a clip at time t, headless | E (`--clip --time`) | E (v3 `bake_frame`) | |
| Apply battle clips to the showcase rig by bone name | M | P (possible, not scripted) | largest pose source |
| Springs settled at a pose | E (source routine, `--springs`) | P (v3 home-made solver, artefacts) | |
| Springs run along the clip up to t (headless) | M (viewer playback only) | M | dynamic hair |
| Pose files headless (`--pose file.pose.json`) | M (viewer only) | E (v3 pose specs) | |
| IK posing | E | E (v3 two-bone) | |
| Mocap retarget to Biped | M | M (Rokoko add-on not set up) | licences in 3.2 |
| Expression presets via face groups | P (interactive face shapes) | M | |
| Eye / mouth openness measurement for captions | M | M | |
| Framing from skeleton, lens, turn, pitch | E | E | |
| Level camera with lens shift | M (unverified) | P (shift exists, not scripted) | |
| Frame on one piece | E (`--focus PART:PIECE`) | E (v3 `part_center`) | |
| Best view per piece by visibility | M | E (v3 detail search) | |
| Per-piece visibility fraction and pixels | M | E (v3 ray cast) | ID-pass counting is exact and cheaper |
| Piece -> design concept map | P (pieces named by bone) | P (Yue-only heuristics) | automate (7.4) |
| Hide / bare / borrow body headless | E | M | |
| Donor skin-tone match; donor clothing removal | M | M | |
| Cross-hero donor or generic base body by bone names | M (untested cross-hero) | M | |
| Outfit transplant onto another body | M | M | decorrelates outfit from identity |
| Toon shading + lines | E | M (not set up) | |
| Path tracing, plain background with shadow | E | E (Cycles) | |
| Colour-exact output | E (Filmic off) | E (Standard; v3 used AgX) | config fix |
| Transparent background | P (RGBA buffer; alpha unverified) | E (`film_transparent`) | |
| ID mask per piece | M | P (Cryptomatte / AOV / index exist, not scripted) | |
| Depth / normal / line-art exports | M (internal only) | P (passes exist, not scripted) | |
| OpenPose JSON + PNG from skeleton | M | M | mapping in 6.3 |
| Danbooru framing / angle / background captions | P (thresholds differ from Danbooru) | P (v3, other thresholds) | unify |
| Captions from visibility, concept tags, validator | M | P (v3, no validator) | |
| Clipping check | M | P (v3 capsules) | |
| Hole / back-face check | M | M | |
| Near-duplicate check | M | M | |
| Texture override folder (upscaled maps) | M | P (relink images) | |
| Texel-magnification check | M | M | |
| Per-picture JSON record | M (file name + caption only) | E (v3 `shots.jsonl`) | |
| SDXL bucket sizes | E | P (v3 used non-bucket sizes) | |
| Batch over the whole library | P (per model; cache; `build_roster`) | P (one blend per hero) | |

---

## 13. Open questions

1. Toon or path traced as the main identity render: no study exists; needs the A/B LoRA test (4.4).
2. Do battle clips transfer cleanly to showcase skeletons whose proportions differ (only 168 of 537 skins match
   the hero's first skeleton to 1%)? Needs a per-hero check of foot sliding and penetration.
3. How well does `cel rendering` (568 posts) or `3d` separate render look from identity, compared with masked
   loss alone?
4. Which heroes and skins pass the adult gate: needs the person's decision per hero; the automatic age check's
   reliability on stylised game faces is unknown.
5. Is a 4x conservative texture upscale enough for close-ups of 512 px atlases (still ~3x magnification at a
   0.2 m frame), or do the smallest accessories need a separate high-res re-texture?
6. Does hair separate from identity at all for heroes whose skins share one hairstyle?
7. Multi-view sheets (`multiple_views` 285,633 posts, `reference_sheet` 23,642, `turnaround` 5,133) as a few
   training pictures: helps multi-angle consistency or teaches sheet layouts? Untested.
8. Does rig-roster's `--borrow` work across heroes when Biped names match?
9. Do the showcase skins of a hero share the face mesh and texture (identity truly constant across skins)?

## 14. Claims relied on without a primary source opened in this session

- Blender manual on Cryptomatte levels and passes (docs.blender.org returned 403; facts from a search summary and
  the local introspection of Blender 5.2.2).
- AgX being the default and desaturating bright colours: measured locally, release-note text not opened (403).
- LAFAN1 licence (CC BY-NC-ND 4.0) from mirrors; Bandai Namco licence conflict (README BY-NC vs article BY-NC-ND).
- HY-Motion 1.0 territory exclusions from a third-party README and model-card metadata; licence text not opened.
- imagededup threshold guidance (0.5-0.9 for CNN) from a search summary; README fetched but silent on defaults.
- LanPaint version and date (2.1.0, 2026-08-12) from comfy.org's node listing; GitHub not opened.
- Robust Skin Weights Transfer Blender add-on version range (2.9-4.1) from a magazine article.
- Texture padding figure (8-16 px) from a vendor guide.
- The design reading that Alice is a child character (my reading of the roster; needs the person's check).
- Rokoko add-on price (the README states MIT but not price; Rokoko Studio is listed as a requirement).

---

## Sources

Local (read or measured 2026-11-26)
- `D:\Projects\Apps\rig-roster\README.md`; `crates\viewer\src\capture.rs`, `shots.rs`, `bin\snapshot.rs`;
  `crates\core\src\pose.rs`, `anim.rs`, `donor.rs`, `framing.rs`
- `E:\Database\Yue\yue_aov_v3\build.py`, `render_mode.py`, `yuekit.py`, `captions.py`, `visibility.jsonl`,
  `renders\*.txt`
- `E:\Database\Yue\yue_aov_v2\design_spec.md`, `caption_guide.md`
- `E:\AoV\export\...` (texture size census over 8,316 colour maps; FBX AnimStack names of Yue and 10 heroes)
- `E:\Database\Yue\Blender\yue-aov\source\Yue3.glb` (texel density, Blender 5.2.2 headless, nothing saved)
- Blender 5.2.2 LTS introspection and view-transform test (scratch scripts, nothing saved in projects)
- `E:\Projects\comfortable-vastai\catalog\catalog.json` (SeedVR2, 2x-AnimeSharpV4, NoobAI inpaint / OpenPose /
  depth / lineart ControlNets, Anima LLLite, SDPose, BiRefNet, NSFW detector kit), `dashboard\comfortable\kohya.py`
- `E:\Projects\comfortable-vastai\reports\Few image character LoRA detail fidelity.md`
- `00_local_evidence.md` in this folder
- Danbooru API (tags.json, counts/posts.json, wiki_pages, tag_aliases), queried 2026-11-26:
  https://danbooru.donmai.us/tags.json , https://danbooru.donmai.us/counts/posts.json ,
  https://danbooru.donmai.us/wiki_pages/from_side , .../cowboy_shot , .../portrait , .../upper_body ,
  .../full_body , .../close-up , .../from_above , .../from_below , .../from_behind , .../straight-on ,
  .../three-quarter_view , .../3d , .../anime_coloring , .../simple_background , .../tachi-e

Papers
- Fried, Shechtman, Goldman, Finkelstein, "Perspective-aware Manipulation of Portrait Photos", SIGGRAPH 2016:
  https://gfx.cs.princeton.edu/pubs/Fried_2016_PMO/fried2016-portraits.pdf
- Peng et al., "CharacterGen" (SIGGRAPH 2024), Anime3D rendering details: https://arxiv.org/html/2402.17214v3
- Wang et al., "SeedVR2: One-Step Video Restoration via Diffusion Adversarial Post-Training", arXiv 2506.05301
  (v1 2025-06-05, v2 2026-01-28): https://arxiv.org/abs/2506.05301
- Mason, Starke, Komura, 100STYLE (2022): https://arxiv.org/abs/2201.04439 ; https://ianxmason.github.io/100style
- HY-Motion 1.0: https://arxiv.org/pdf/2512.23464 ; https://huggingface.co/tencent/HY-Motion-1.0
- Anny body model (NAVER LABS Europe, 2025): https://arxiv.org/abs/2511.03589 ;
  https://europe.naverlabs.com/blog/anny-a-free-to-use-3d-human-parametric-model-for-all-ages/ ; https://pypi.org/project/anny/
- Robust Skin Weights Transfer via Weight Inpainting (SIGGRAPH Asia 2023 TC):
  https://www.dgp.toronto.edu/~rinat/projects/RobustSkinWeightsTransfer/ ; https://github.com/rin-23/RobustSkinWeightsTransferCode
- APISR (CVPR 2024): https://arxiv.org/abs/2403.01598 ; https://github.com/Kiteretsu77/APISR
- LanPaint (TMLR): https://arxiv.org/abs/2502.03491

Official documentation, model cards, licences
- kohya sd-scripts masked loss: https://raw.githubusercontent.com/kohya-ss/sd-scripts/main/docs/masked_loss_README.md
- kohya sd-scripts dataset config: https://raw.githubusercontent.com/kohya-ss/sd-scripts/main/docs/config_README-en.md
- ComfyUI SeedVR2 tutorial: https://docs.comfy.org/tutorials/utility/seedvr2 ; https://huggingface.co/Comfy-Org/SeedVR2
- 2x-AnimeSharpV4: https://huggingface.co/Kim2091/2x-AnimeSharpV4
- Real-ESRGAN licence: https://github.com/xinntao/Real-ESRGAN/blob/master/LICENSE
- OpenPose output format and COCO-18 map: https://github.com/CMU-Perceptual-Computing-Lab/openpose/blob/master/doc/02_output.md ;
  https://github.com/CMU-Perceptual-Computing-Lab/openpose/blob/master/src/openpose/pose/poseParameters.cpp
- controlnet_aux drawing code: https://github.com/huggingface/controlnet_aux/blob/master/src/controlnet_aux/open_pose/util.py
- WD EVA02-Large Tagger v3: https://huggingface.co/SmilingWolf/wd-eva02-large-tagger-v3
- Adobe General Terms of Use (published 2025-10-03), section 17: https://www.adobe.com/legal/terms.html
- Mixamo FAQ (403 to the fetcher; content via search summary): https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html
- CMU mocap terms: http://mocap.cs.cmu.edu/ and http://mocap.cs.cmu.edu/faqs.php
- AMASS licence: https://amass.is.tue.mpg.de/license.html
- Bandai Namco Research Motiondataset: https://github.com/BandaiNamcoResearchInc/Bandai-Namco-Research-Motiondataset
- LAFAN1: https://github.com/ubisoft/ubisoft-laforge-animation-dataset
- MakeHuman / MPFB2 licences: https://static.makehumancommunity.org/about/license.html ; https://github.com/makehumancommunity/mpfb2 ;
  https://extensions.blender.org/add-ons/mpfb/ ; MPFB OpenPose: https://static.makehumancommunity.org/mpfb/docs/openpose.html
- Blender passes manual (not opened, 403): https://docs.blender.org/manual/en/5.2/render/layers/passes.html

Repositories
- Rokoko Blender add-on: https://github.com/Rokoko/rokoko-studio-live-blender
- imagededup: https://github.com/idealo/imagededup
- LanPaint: https://github.com/scraed/LanPaint
- toyxyz OpenPose rig for Blender: https://toyxyz.gumroad.com/l/ciojz

Community and vendor
- Masked-loss character LoRA test (gustproof): https://huggingface.co/gustproof/sd-models/raw/main/posts/mask.md
- Loss-mask guide: https://rentry.co/d2ckzxmq
- Multi-outfit character LoRA guides: https://loradataset.com/blog/clothing-outfit-lora-dataset-guide ;
  https://civitai.com/articles/8310/lora-training-using-illustrious-report-by-a-beginner ;
  https://www.scribd.com/document/992524320/How-to-Train-Pony-Illustrious-Lora-With-Multiple-Costumes-Civitai
- Texture-upscaling padding (vendor): https://www.tripo3d.ai/blog/explore/ai-3d-model-generator-texture-upscaling-pipelines
- OpenModelDB game-texture models: https://openmodeldb.info/models/4x-Textures-GTAV-rgt-s ; https://openmodeldb.info/models/4x-PBRify-UpscalerV4
- Weight-transfer add-on coverage: https://digitalproduction.com/2025/04/23/weight-no-more-streamlining-blenders-weight-painting-with-robust-weight-transfer/
- LanPaint listing: https://comfy.org/cloud/supported-nodes/LanPaint.md
- HY-Motion server README (territory note): https://github.com/peprasetya/hemera-motion-server
