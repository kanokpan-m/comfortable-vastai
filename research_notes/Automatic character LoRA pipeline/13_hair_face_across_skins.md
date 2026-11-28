# 13. Do a hero's skins change the hair and keep the face? (measured 2026-11-26)

Question for the concept tags: separating `<hero>_hair` from the identity needs pictures of the hero with other
hairstyles; keeping the identity constant across skins needs the same face. Measured from the user's export
(`E:\AoV\export`) without a GPU: texture hashes, FBX mesh sizes, and small CPU renders of each showcase model's
bind pose. Nothing in `E:\AoV` was written; all working files are in the session scratchpad (temporary, section 8).

Labels: **[measured]** computed here from the files named; **[visual]** I looked at the renders or textures;
**[inference]** my reading, not tested by training.

## 1. Answer

- **Hair changes in almost every skin [measured].** The 553 measured skins (of 557 model files) form 536 distinct
  hair looks (head outline plus hair colour, section 3.4). Each of the 424 skins with a separate hair part uses its
  own hair colour texture (424 distinct pixel hashes within the heroes, no repeat); hair vertex counts repeat only
  in five recolour groups (Bonnie 54100/54104/54105, Dextra 53400/53401, Dolia 15900/15902, Ishar 52604/52606,
  Omen 50611/50612). Verdict "hair varies" for 43 of the 44 heroes with at least three measured skins; Dextra only
  partly (one hairstyle outline in all 9 skins, 4 hair colours).
- **But for 7 heroes mainly the colour changes [measured, visual].** Bonnie, Dextra, Helen, Sinestrea, Teeri,
  Veres and Yue keep mostly one hairstyle outline (hair-only outline groups at most half the skins; e.g. Yue 3 of 8,
  Bonnie 2 of 6, Dextra 1 of 9). Their other skins teach `<hero>_hair` a colour, not a shape: the hairstyle will
  tend to stay with the identity unless hair swaps are added (block E in `02_concept_separation.md:411,419-421`)
  **[inference]**.
- **The face is not one shared asset [measured].** 421 skins have a separate face part; they use 412 distinct face
  textures and 387 distinct face meshes (vertex counts). Only 9 skins repeat a face texture of the same hero. File
  identity therefore cannot answer the question; whether the face *looks* the same was measured on renders framed
  by the face itself.
- **Same face design, by render [measured; thresholds set by eye, section 3.4].** The largest same-design group per
  hero (inner-face luminance correlation NCC >= 0.85) holds 250 of the 419 compared faces (60%); 298 (71%) at a
  looser 0.75. Per hero: **shared** (>= 70% of compared faces in one group) 19 heroes; **mostly shared** (50-70%)
  16; **partly shared** (30-50%) 6: Diaochan, Omen, Taara, Veera, Violet, Yena; **varies** (< 30%) 5: Airi,
  Butterfly, Ilumia, Krixi, Tel'Annas; not decidable 3: Dyadia and Evita (one skin), Wonder Woman (no separate face
  part). 15 heroes change category at the looser threshold (marked in table B): soft verdicts.
- **Inside one face design the colours still change [measured, visual].** Median inner-face colour difference
  inside the main group 2-34 levels of 255 (table B). Helen's face textures are the same painting with a different
  iris colour in almost every skin (green, red-brown, blue-violet, teal, violet, green, pink); among heroes with at
  least two skins that have separate eye textures, 16 of 17 show more than one dominant iris hue. Eye colour is not
  a constant of the hero.
- **Crossover and port skins carry other faces [measured, visual].** Outside the hero's main face group with
  NCC 0.36-0.63: Keera Nezuko Kamado, Qi Milim Nava, Aoi Mikasa Ackermann, Veera Ayase Momo and My Melody's Love,
  Violet Nobara Kugisaki, Alice Eternal Sailor Chibi Moon, Diaochan Eternal Sailor Moon, Taara Shion, Butterfly's
  two Asuna skins, Aya Cinnamoroll's Dream, and the ECHO ports of Yue, Capheny and Veres (table C). The Original is
  outside the main group for Butterfly, Taara, Veres, Yena and Veera's second "Original" entry (10911).
- **134 measured skins could not be compared on the face [measured].** These old models draw face, hair and body
  from one texture and material, so the face cannot be cut out by part; they are listed per hero in table C.

## 2. Inputs and counts [measured]

| Count | Value | Source |
|---|---|---|
| Heroes, skins described | 49, 580 | `E:\AoV\export\stage.json` (`heroes[].skins[]`) |
| Roster skin entries | 575 (Butterfly's five extra "Technoblade" entries 11634-11638 are in stage.json only, `stage.json:3130-3259`) | `E:\AoV\export\roster.json` |
| Roster skins with an existing model file | 558; 557 distinct files (Krixi 10611 "Terrible Tornado" and 10612 "Krixi 12" point at one file, `roster.json:58209` and `:58360`) | roster.json + file system |
| Roster skins without a model | 17 (e.g. Alice 11811, Krixi 10610, Tel'Annas 50109; newbie entries 10698, 10699, 14299, 50199) | roster.json |
| Measured (face-framed render made) | 553 of 557 files | this note |
| Not measured | Alice 11805 (no face triangles found), Goverra 59602 (face outside the head window; `showcase_report.txt:38` lists its face and hair parts as missing from the scene), Qi 52810 Annie Leonhart (face covers 0.2% of the head window), Violet 11122 ECHO: Spotlight (face outside the head window; this skin skins a second skeleton, per the AoV project memory) | this note |

The showcase file is the roster's `model` for each skin (the file rig-roster opens). For a recoloured body file
(`X_Body_RT_n_ShowM`) the parts it lacks (the face) are taken from `X_ShowM`, as rig-roster's `plain_model` does
(`D:\Projects\Apps\rig-roster\crates\core\src\package.rs:1025-1038`, used in `model.rs:251-266`).

## 3. Method

### 3.1 Which part is hair and which is face [measured]

- **Parts.** Every mesh in the showcase FBX, split by material slot (the polygons that use that slot), read with a
  small binary FBX reader (pure Python). Shown or hidden comes from the hero's `materials.sidecar.json`
  (`objects[<file>].renderers[].enabled` and `objects[<file>].inactive`); hidden parts and effect materials
  (`EF_`, `Eff_`, `_EF`, `liuguang`, `glow`, `lobby`) are left out.
- **Names, in this order: material, then renderer object, then colour texture.** Vocabulary seen in the export's
  material, object and bone names: hair = `hair` (also the typos `Hiar`, `Hari`), `TouFa`, `BianZi` (braid),
  `LiuHai` (fringe), `Ponytail` (Biped bone); face = `Face`, `Lian` (as a word: `13010_GongBenWuZangLian_ShowVeryHigh`),
  `Head`; eyes = `Eye(s)`, `YanJing`, `Yanzhao` (eye cover), `JieMao` (lashes), `MeiMao` (brows); `YanZhuang` (eye
  make-up) occurs only as an extra material slot without polygons. A word such as Body, Skin, PiFu, Cloth, Weapon,
  Wing stops the search. Material names carry the answer: hair parts were classified 474 times by
  the material name, 15 by the renderer, 1 by the texture; face parts 443, 20 and 3. Texture names alone mislead:
  Airi Summer Bash's body, face and skin materials all use `1309_GongBenWuZang_Hair_RT_00_D_512.png`.
- **The game's own hair shader agrees.** Among the material references of showcase renderers, shader id
  `-2556572959237454620` (anisotropic hair parameters `_anisotropy`, `_AnisoDirectionTex`) is used by 350
  hair-named references and 3 others (Goverra's fur `Body_Mao`, Tel'Annas' silk `SiChou`, an Omen body record).
- **The main character only.** A named hair or face part counts when at least 15% of its vertices are carried
  (weight >= 0.5) by the main skeleton's head bone or the bones below it (hair: or 30% by hair-named bones). This
  drops companions' heads (Yue ECHO's `LinChong` face and hair, Krixi Shan Hai's `ChengHuang` hair). The main
  skeleton is the `Bip001 Head` whose subtree carries most skin weight (Krixi Summer Bash has a second Biped under
  an effect object).
- rig-roster's own word list for head-borne parts is the same family (`pose.rs:318`:
  `["hair", "hiar", "hari", "toufa", "bianzi", "hat", "maozi"]`).

### 3.2 Hashes and mesh sizes [measured]

- Colour texture = `_MainTex` or `_AlbedoMap` of the material record in the sidecar, resolved beside the FBX or in
  the show folder's `textures/`. Two hashes: SHA-1 of the file and SHA-1 of the decoded RGBA pixels (same picture
  saved twice counts once). Cross-checked with `Get-FileHash`: Dolia 1591 and 1593 face textures have the same
  SHA-1 `957548779E04D3EF48833FD820511442EBF82914` under different names; Bonnie's base and RT_1 hair textures
  differ (`210C52E8...` vs `D7D832B7...`).
- Mesh size = vertices used by the polygons of that material slot, parsed from the FBX (`Vertices`,
  `PolygonVertexIndex`, `LayerElementMaterial`). A skin's hair size is the sum over its hair parts.
- 8 skins have hair with no colour texture (base colour only, e.g. Airi Original's best-quality hair); their
  signature is the base colour.

### 3.3 Renders without a GPU [measured]

- **Bind pose.** In these files each skin cluster's `TransformLink x Transform` is the same matrix (mesh at bind) for
  every cluster of a mesh (deviation 0.0 on Yue 5451 and Krixi 1062), so vertices are placed by it; bones at bind
  come from `TransformLink`.
- **Frame.** Y up, metres. Front from, in order: the eye parts' centroid against the head bone, the face parts'
  centroid, feet-to-toes (Biped), face normals. When a named face came out lopsided (left-right symmetry < 0.65)
  the other horizontal axis was tried and kept if clearly more symmetric (3 skins: Krixi 10620, Mina 12001, 12006).
  A first window per hero is sized by the hero's median head-to-pelvis distance (0.22-0.89 m).
- **Views.** Unlit albedo, z-buffered, orthographic: (a) the face (named face and eye parts; for old models, head
  triangles not on hair bones), re-framed on the face itself (centroid and RMS radius of its covered pixels, using
  only the part of the face mesh the head carries, so necks and shoulders do not shift it), 128 px; (b) the whole
  head (hair, headwear, face) at twice that window; (c) hair only.
- **Alpha.** A texture's alpha cuts the surface only when the material asks for it (`_AlphaTest` or `_BlendMode`
  > 0, or `_ZWrite` 0; older shaders: always) and the alpha is not a data channel. The HoK-style face albedos keep
  data in alpha (97% of `5459_Aim_Face_D_High.png` below 10/255, material `_AlphaTest` 0). Pillow 13.0.0's RGBA
  resize wiped the colour of such textures (observed), so colour and alpha are resized apart.

### 3.4 Comparisons, thresholds and calibration

- **Face:** on a 64x64 grid of the face-framed render, over the inner face (central half: eyes, nose, mouth), the
  normalised cross-correlation of luminance, best over shifts of up to 2 cells (NCC; insensitive to brightness and
  contrast, little moved by a recoloured iris), plus the mean absolute colour difference (MAD, 0-255).
  Same design: NCC >= 0.85; loose: >= 0.75; identical: NCC >= 0.97 and MAD <= 6.
- **Hair:** head views framed by the face: outline = IoU of the silhouettes (>= 0.85 same), colour = RGB distance
  of the mean colour of the pixels the face does not cover (<= 40 same); hair-only outline = IoU of the hair-only
  views, for named hair parts.
- **Groups:** the skin with most neighbours plus its neighbours form a group, then repeat (no chaining).
- **Calibration [visual].** Face-framed strips of Airi, Annette, Bonnie, Butterfly, Capheny, Dextra, Helen, Ilumia,
  Kahli, Keera, Krixi, Lauriel, Mina, Sephera, Sinestrea, Teeri, Tel'Annas, Veera, Violet and Yue; hair strips of
  Arum, Bonnie, Dextra, Helen, Keera, Mina, Sephera, Sinestrea, Teeri, Veres and Yue. Anchors: near-identical faces
  (same painting, at most the iris recoloured) NCC 0.988-0.993 (Helen 18403, Yue 54501, Keera 53102 against their
  Originals); same painting with iris and make-up changes or a slightly different face mesh 0.90-0.97 (Helen
  18404-18409, Yue 54503-54506); different faces 0.41-0.68 (Keera Nezuko 0.50, Veera Ayase
  Momo 0.47, Helen Blossomy Belle 0.65, Yue Apocalyptic Crown 0.68 and ECHO 0.41). Faces judged the same by eye but
  scored 0.71-0.85 exist (Tel'Annas 50110, 50112, 50117, 50120; Lauriel 14104; Sinestrea 53511, 53512): hence the
  loose column.

### 3.5 Verdict rules

- Hair: **varies** when hair looks >= 60% of measured skins and the largest look group <= 34%; **mostly shared**
  when one look holds >= 50%; else **partly varies**; under 3 skins: too few. Notes add "hairstyle outline mostly
  shared" (hair-only outline groups < 50% of compared) and "colour mostly shared" (colour groups < 50%).
- Face: share of compared faces in the largest same-design group: >= 70% shared, 50-70% mostly shared, 30-50%
  partly shared, < 30% varies.

## 4. Results [measured]

Totals: 424 skins with a separate hair part, 424 distinct hair colour textures, 418 distinct hair vertex counts;
421 with a separate face part, 412 distinct face textures, 387 distinct face vertex counts; in 92 the face part's
colour texture is also used by body parts (face drawn from the body atlas). Exact face texture repeats: Amily
19302/19304, Annette 51906/51907/51908, Aya 54300/54301, Dextra 53400/53404, Dolia 15900/15902, Roxie 51400/51406,
Sinestrea 53507/53508, Violet 11100/11103.

### 4.1 Per hero: counts from the files (A)

"Separate hair/face part" = skins whose showcase model has a hair/face part on the main head; distinct counts are
over those skins.

| Hero | Described | Loadable | Measured | Separate hair part | Distinct hair colour textures | Distinct hair meshes (vertex count) | Separate face part | Distinct face textures | Distinct face meshes | Face texture = body atlas |
|---|---|---|---|---|---|---|---|---|---|---|
| Airi | 18 | 18 | 18 | 10 | 10 | 10 | 11 | 11 | 10 | 4 |
| Alice | 17 | 15 | 14 | 12 | 12 | 12 | 9 | 9 | 9 | 5 |
| Amily | 10 | 10 | 10 | 7 | 7 | 7 | 7 | 6 | 7 | 1 |
| Annette | 13 | 13 | 13 | 9 | 9 | 9 | 9 | 7 | 7 | 1 |
| Aoi | 11 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 7 | 0 |
| Arum | 13 | 13 | 13 | 8 | 8 | 8 | 9 | 9 | 9 | 4 |
| Astrid | 12 | 12 | 12 | 9 | 9 | 9 | 10 | 10 | 10 | 2 |
| Aya | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 7 | 8 | 0 |
| Azzen'Ka | 9 | 8 | 8 | 3 | 3 | 3 | 3 | 3 | 3 | 1 |
| Bonnie | 6 | 6 | 6 | 6 | 6 | 4 | 6 | 6 | 4 | 0 |
| Butterfly | 26 | 20 | 20 | 14 | 14 | 14 | 13 | 13 | 13 | 2 |
| Capheny | 17 | 17 | 17 | 14 | 14 | 14 | 14 | 14 | 14 | 2 |
| Celica | 8 | 8 | 8 | 6 | 6 | 6 | 6 | 6 | 4 | 1 |
| Chealotte | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 0 |
| Dextra | 9 | 9 | 9 | 9 | 9 | 8 | 9 | 8 | 6 | 0 |
| Diaochan | 17 | 17 | 17 | 12 | 12 | 12 | 10 | 10 | 10 | 2 |
| Dolia | 6 | 6 | 6 | 6 | 6 | 5 | 6 | 5 | 5 | 0 |
| Dyadia | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 |
| Erin | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 0 |
| Evita | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 |
| Goverra | 3 | 3 | 2 | 3 | 3 | 3 | 3 | 3 | 3 | 0 |
| Helen | 9 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 0 |
| Ilumia | 16 | 16 | 16 | 12 | 12 | 12 | 12 | 12 | 12 | 6 |
| Ishar | 13 | 13 | 13 | 11 | 11 | 10 | 10 | 10 | 8 | 1 |
| Kahli | 11 | 11 | 11 | 6 | 6 | 6 | 7 | 7 | 7 | 0 |
| Keera | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 11 | 5 |
| Krixi | 23 | 19 | 18 | 12 | 12 | 12 | 12 | 12 | 12 | 2 |
| Lauriel | 19 | 18 | 18 | 13 | 13 | 13 | 16 | 16 | 16 | 9 |
| Liliana | 13 | 13 | 13 | 8 | 8 | 8 | 7 | 7 | 7 | 1 |
| Lindis | 9 | 9 | 9 | 4 | 4 | 4 | 4 | 4 | 4 | 0 |
| Marja | 9 | 9 | 9 | 6 | 6 | 6 | 6 | 6 | 5 | 0 |
| Mina | 14 | 13 | 13 | 13 | 13 | 13 | 10 | 10 | 9 | 4 |
| Natalya | 16 | 15 | 15 | 14 | 14 | 14 | 14 | 14 | 14 | 9 |
| Omen | 13 | 13 | 13 | 8 | 8 | 7 | 5 | 5 | 4 | 4 |
| Qi | 10 | 10 | 9 | 7 | 7 | 7 | 8 | 8 | 7 | 2 |
| Rouie | 11 | 11 | 11 | 11 | 11 | 11 | 11 | 11 | 11 | 2 |
| Roxie | 9 | 9 | 9 | 6 | 6 | 6 | 5 | 4 | 3 | 0 |
| Sephera | 13 | 13 | 13 | 9 | 9 | 9 | 9 | 9 | 9 | 0 |
| Sinestrea | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 11 | 11 | 0 |
| Taara | 11 | 11 | 11 | 7 | 7 | 7 | 9 | 9 | 9 | 2 |
| Teeri | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 4 | 0 |
| Tel'Annas | 24 | 22 | 22 | 16 | 16 | 16 | 16 | 16 | 16 | 3 |
| Veera | 17 | 17 | 17 | 13 | 13 | 13 | 13 | 13 | 11 | 0 |
| Veres | 17 | 16 | 16 | 14 | 14 | 14 | 14 | 14 | 13 | 2 |
| Violet | 22 | 22 | 21 | 11 | 11 | 11 | 14 | 13 | 13 | 3 |
| Wisp | 12 | 11 | 11 | 8 | 8 | 8 | 5 | 5 | 5 | 5 |
| Wonder Woman | 2 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Yena | 15 | 15 | 15 | 12 | 12 | 12 | 14 | 14 | 13 | 3 |
| Yue | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 7 | 4 |

### 4.2 Per hero: render comparison and verdicts (B)

"Same face design" = largest group at NCC >= 0.85 among faces compared (skins with a separate face part); "Loose"
= the same at 0.75; "Colour spread" = median inner-face MAD of the group's members to its medoid. Hair columns are
over all measured skins except "Hair-only outline" (skins with named hair parts). "(loose: ...)" marks a face
verdict that changes at 0.75.

| Hero | Faces compared | Same face design (largest group) | Loose (NCC>=0.75) | Colour spread in main group (MAD) | Hair looks (outline+colour) | Head outline groups | Hair colour groups | Hair-only outline groups | Hair verdict | Face verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| Airi | 11 | 3 of 11 | 3 | 8.0 | 18 of 18 | 15 | 12 | 8 of 10 | varies | varies |
| Alice | 9 | 7 of 9 | 7 | 18.4 | 14 of 14 | 14 | 10 | 11 of 11 | varies | shared |
| Amily | 7 | 4 of 7 | 4 | 28.6 | 10 of 10 | 10 | 7 | 7 of 7 | varies | mostly shared |
| Annette | 9 | 9 of 9 | 9 | 14.8 | 13 of 13 | 13 | 10 | 8 of 9 | varies | shared |
| Aoi | 10 | 8 of 10 | 9 | 9.0 | 10 of 10 | 7 | 6 | 5 of 10 | varies | shared |
| Arum | 9 | 8 of 9 | 9 | 7.3 | 11 of 13 | 10 | 8 | 4 of 8 | varies | shared |
| Astrid | 10 | 8 of 10 | 8 | 12.1 | 12 of 12 | 12 | 6 | 7 of 9 | varies | shared |
| Aya | 8 | 4 of 8 | 5 | 4.7 | 7 of 8 | 7 | 5 | 6 of 8 | varies | mostly shared |
| Azzen'Ka | 3 | 2 of 3 | 2 | 1.9 | 8 of 8 | 7 | 8 | 2 of 3 | varies | mostly shared |
| Bonnie | 6 | 6 of 6 | 6 | 8.9 | 6 of 6 | 6 | 5 | 2 of 6 | varies (hairstyle outline mostly shared) | shared |
| Butterfly | 13 | 3 of 13 | 5 | 14.1 | 20 of 20 | 19 | 11 | 13 of 14 | varies | varies (loose: partly shared) |
| Capheny | 14 | 7 of 14 | 10 | 9.5 | 16 of 17 | 16 | 11 | 14 of 14 | varies | mostly shared (loose: shared) |
| Celica | 6 | 4 of 6 | 6 | 7.4 | 8 of 8 | 8 | 7 | 4 of 6 | varies | mostly shared (loose: shared) |
| Chealotte | 2 | 1 of 2 | 2 | - | 2 of 2 | 2 | 2 | 2 of 2 | too few skins | mostly shared (loose: shared) |
| Dextra | 9 | 9 of 9 | 9 | 25.0 | 4 of 9 | 1 | 4 | 1 of 9 | partly varies (hairstyle outline mostly shared, colour mostly shared) | shared |
| Diaochan | 10 | 4 of 10 | 5 | 6.4 | 17 of 17 | 17 | 11 | 10 of 12 | varies | partly shared (loose: mostly shared) |
| Dolia | 6 | 3 of 6 | 4 | 21.2 | 6 of 6 | 5 | 6 | 5 of 6 | varies | mostly shared |
| Dyadia | 1 | 1 of 1 | 1 | - | 1 of 1 | 1 | 1 | 1 of 1 | too few skins | single comparable skin |
| Erin | 5 | 3 of 5 | 4 | 22.5 | 5 of 5 | 5 | 3 | 4 of 5 | varies | mostly shared (loose: shared) |
| Evita | 1 | 1 of 1 | 1 | - | 1 of 1 | 1 | 1 | 1 of 1 | too few skins | single comparable skin |
| Goverra | 2 | 1 of 2 | 1 | - | 2 of 2 | 2 | 2 | 2 of 2 | too few skins | mostly shared |
| Helen | 8 | 7 of 8 | 7 | 12.8 | 7 of 8 | 5 | 5 | 3 of 8 | varies (hairstyle outline mostly shared) | shared |
| Ilumia | 12 | 2 of 12 | 4 | 10.1 | 16 of 16 | 16 | 13 | 9 of 12 | varies | varies (loose: partly shared) |
| Ishar | 10 | 8 of 10 | 8 | 11.5 | 13 of 13 | 12 | 8 | 10 of 11 | varies | shared |
| Kahli | 7 | 5 of 7 | 5 | 34.4 | 11 of 11 | 11 | 7 | 6 of 6 | varies | shared |
| Keera | 12 | 11 of 12 | 11 | 12.3 | 11 of 12 | 8 | 7 | 7 of 12 | varies | shared |
| Krixi | 12 | 3 of 12 | 7 | 9.6 | 18 of 18 | 18 | 13 | 10 of 12 | varies | varies (loose: mostly shared) |
| Lauriel | 16 | 8 of 16 | 10 | 18.7 | 17 of 18 | 13 | 9 | 10 of 13 | varies | mostly shared |
| Liliana | 7 | 4 of 7 | 5 | 18.2 | 13 of 13 | 12 | 6 | 8 of 8 | varies (colour mostly shared) | mostly shared (loose: shared) |
| Lindis | 4 | 2 of 4 | 2 | 8.5 | 9 of 9 | 9 | 8 | 3 of 4 | varies | mostly shared |
| Marja | 6 | 3 of 6 | 4 | 22.7 | 9 of 9 | 9 | 7 | 6 of 6 | varies | mostly shared |
| Mina | 10 | 8 of 10 | 10 | 7.8 | 13 of 13 | 10 | 10 | 11 of 13 | varies | shared |
| Natalya | 14 | 9 of 14 | 11 | 17.1 | 15 of 15 | 15 | 13 | 14 of 14 | varies | mostly shared (loose: shared) |
| Omen | 5 | 2 of 5 | 2 | 3.5 | 12 of 13 | 9 | 8 | 7 of 8 | varies | partly shared |
| Qi | 8 | 7 of 8 | 7 | 14.7 | 9 of 9 | 9 | 5 | 7 of 7 | varies | shared |
| Rouie | 11 | 7 of 11 | 8 | 18.0 | 11 of 11 | 9 | 5 | 7 of 11 | varies (colour mostly shared) | mostly shared (loose: shared) |
| Roxie | 5 | 5 of 5 | 5 | 9.4 | 9 of 9 | 9 | 9 | 6 of 6 | varies | shared |
| Sephera | 9 | 7 of 9 | 7 | 12.3 | 13 of 13 | 13 | 10 | 6 of 9 | varies | shared |
| Sinestrea | 12 | 9 of 12 | 11 | 9.6 | 10 of 12 | 5 | 7 | 4 of 12 | varies (hairstyle outline mostly shared) | shared |
| Taara | 9 | 4 of 9 | 6 | 19.7 | 11 of 11 | 11 | 6 | 6 of 7 | varies | partly shared (loose: mostly shared) |
| Teeri | 8 | 8 of 8 | 8 | 10.1 | 8 of 8 | 8 | 6 | 3 of 8 | varies (hairstyle outline mostly shared) | shared |
| Tel'Annas | 16 | 4 of 16 | 10 | 12.9 | 22 of 22 | 19 | 10 | 11 of 16 | varies (colour mostly shared) | varies (loose: mostly shared) |
| Veera | 13 | 4 of 13 | 6 | 5.6 | 17 of 17 | 16 | 11 | 8 of 13 | varies | partly shared |
| Veres | 14 | 7 of 14 | 10 | 6.9 | 15 of 16 | 14 | 9 | 6 of 14 | varies (hairstyle outline mostly shared) | mostly shared (loose: shared) |
| Violet | 13 | 4 of 13 | 5 | 5.9 | 21 of 21 | 16 | 16 | 10 of 10 | varies | partly shared |
| Wisp | 5 | 4 of 5 | 5 | 19.0 | 11 of 11 | 11 | 5 | 8 of 8 | varies (colour mostly shared) | shared |
| Wonder Woman | 0 | 0 of 0 | 0 | - | 2 of 2 | 2 | 1 | 0 of 0 | too few skins | not comparable |
| Yena | 14 | 6 of 14 | 8 | 10.3 | 15 of 15 | 13 | 5 | 7 of 12 | varies (colour mostly shared) | partly shared (loose: mostly shared) |
| Yue | 8 | 6 of 8 | 6 | 4.7 | 7 of 8 | 4 | 5 | 3 of 8 | varies (hairstyle outline mostly shared) | shared |

### 4.3 Faces outside each hero's main group, and skins not compared (C)

First id in the main group is its medoid; numbers are NCC to it.

| Hero | Main face group (skin ids) | Faces outside it (NCC to the group's medoid) | Old single-texture skins not compared |
|---|---|---|---|
| Airi | 13009, 13010, 13012 | 13007 Kendo Club (0.48); 13008 Summer Bash (0.504); 13011 Heavenly Striker (0.649); 13013 Betta Fighter (0.239); 13015 Dimension Breaker (0.293); 13017 Foodie Ninja (0.216); 13018 Coven Grocery (0.726); 13019 Jingle Mingle (0.207) | 13000, 13001, 13002, 13003, 13004, 13005, 13006 |
| Alice | 11802, 11807, 11808, 11809, 11810, 11816, 11817 | 11812 Eternal Sailor Chibi Moon (0.592); 11818 Dream Express (0.486) | 11800, 11801, 11803, 11804, 11806 |
| Amily | 19302, 19304, 19306, 19310 | 19305 Cosmos: Astral Walker (0.134); 19307 Ruby Rouge (0.604); 19312 High School Detective (0.302) | 19300, 19301, 19303 |
| Annette | 51904, 51905, 51906, 51907, 51908, 51909, 51911, 51912, 51913 | - | 51900, 51901, 51902, 51903 |
| Aoi | 53601, 53600, 53602, 53605, 53606, 53608, 53609, 53611 | 53604 Summer Bash (0.747); 53612 Mikasa Ackermann (0.413) | - |
| Arum | 18706, 18705, 18708, 18709, 18712, 18713, 18714, 18715 | 18704 Miko - Purple Thread (0.816) | 18700, 18701, 18702, 18703 |
| Astrid | 50211, 50200, 50203, 50205, 50207, 50208, 50209, 50210 | 50202 Slugger (0.604); 50206 Sumeru: Baize (0.537) | 50201, 50204 |
| Aya | 54300, 54301, 54303, 54304 | 54302 Cerise Imp (0.744); 54307 Weather Plushie (0.141); 54308 Miracle-prone: Koi Fish (-0.181); 54309 Cinnamoroll's Dream (0.586) | - |
| Azzen'Ka | 12700, 12708 | 12704 Traveling Bard (0.149) | 12702, 12703, 12705, 12706, 12707 |
| Bonnie | 54100, 54101, 54102, 54103, 54104, 54105 | - | - |
| Butterfly | 11622, 11613, 11618 | 11600 Original (0.735); 11607 Celestial Bladedancer (0.733); 11608 Royal Guard: Swan (0.644); 11610 Lightning Flash Asuna (0.629); 11611 Stacia Asuna (0.599); 11614 Sunken Fable (0.689); 11616 The Sagacious (0.797); 11619 Rockstar (0.63); 11620 Drakaina Exosuit (0.783); 11621 Gentle Blade (0.638) | 11601, 11602, 11603, 11604, 11605, 11606, 11633 |
| Capheny | 52416, 52406, 52410, 52411, 52412, 52413, 52415 | 52403 Experiment #524 (0.642); 52404 Cherry Blossom (0.829); 52405 Hack Sprayer (0.665); 52407 Harley Quinn (0.846); 52408 Ceremonial March (0.846); 52414 Miracle-prone: Teng Snake (0.7); 52417 ECHO: Trailblazer (0.494) | 52400, 52401, 52402 |
| Celica | 19206, 19204, 19205, 19207 | 19202 Sweet Dreams (0.811); 19203 Mechsmith (0.849) | 19200, 19201 |
| Chealotte | 20600 | 20601 Hexsword (0.841) | - |
| Dextra | 53402, 53400, 53401, 53404, 53405, 53406, 53407, 53408, 53409 | - | - |
| Diaochan | 15203, 15209, 15210, 15218 | 15204 WaVe: Diamond (0.753); 15211 Seamstress (0.674); 15212 Eternal Sailor Moon (0.624); 15213 Leisure Afternoon (0.672); 15216 Azalea Fairy (0.523); 15217 Artisan (0.518) | 15200, 15201, 15202, 15205, 15206, 15207, 15208 |
| Dolia | 15900, 15901, 15902 | 15903 Unfolding Reverie (0.721); 15904 Merfolk (0.793); 15905 Divine Steed (0.445) | - |
| Dyadia | 57700 | - | - |
| Erin | 56700, 56701, 56703 | 56704 Hypnotic Beyond (0.532); 56705 Cloudside Ballad (0.849) | - |
| Evita | 58900 | - | - |
| Goverra | 59600 | 59601 Perfect Getaway (0.025) | - |
| Helen | 18400, 18403, 18404, 18405, 18406, 18407, 18409 | 18408 Blossomy Belle (0.649) | - |
| Ilumia | 13607, 13610 | 13602 High Priest of Sunlight (-0.046); 13605 Soldier's Fortune (0.226); 13606 Lady Lilac (0.749); 13608 Jazzy Night (0.298); 13609 Nyxus (0.759); 13611 Sacred Lotus (0.17); 13612 Ocean's Heart (0.732); 13613 Divine Decree (0.438); 13614 Spectral Sail (0.526); 13615 Shuna (-0.043) | 13600, 13601, 13603, 13604 |
| Ishar | 52603, 52604, 52605, 52607, 52608, 52609, 52610, 52612 | 52606 Day of the Dead (0.739); 52611 Freak Show (0.586) | 52600, 52601, 52602 |
| Kahli | 11006, 11007, 11009, 11010, 11011 | 11005 Pineapple Rice (0.612); 11008 Mecha Era (0.083) | 11000, 11001, 11003, 11004 |
| Keera | 53109, 53100, 53101, 53102, 53103, 53104, 53105, 53110, 53111, 53112, 53113 | 53107 Nezuko Kamado (0.517) | - |
| Krixi | 10600, 10615, 10621 | 10605 Class Skipper (0.608); 10608 Emperyan Champion: Aquarius (0.803); 10609 Springtime Breeze (0.756); 10611 Terrible Tornado (0.673); 10613 Synthetic Thing (0.325); 10617 Krixi Shining Ace (0.651); 10618 Sakura Ukiyoe (0.488); 10620 Chronomancer (-0.008); 10622 Shan Hai: Crystals (0.806) | 10601, 10602, 10603, 10604, 10606, 10607 |
| Lauriel | 14103, 14100, 14105, 14106, 14107, 14108, 14114, 14116 | 14101 Skin #1 (0.729); 14104 Divine Grace (0.849); 14109 Machine Girl (0.227); 14110 Twirling Dancer (0.288); 14111 Dimension Breaker (0.638); 14117 Miss Purrfecta (0.184); 14118 Night Owl (0.302); 14120 Divine Steed (0.112) | 14102, 14115 |
| Liliana | 51006, 51007, 51008, 51014 | 51009 WaVe: Oscillator (0.732); 51013 Glazed World (0.442); 51015 Coven Grocery (0.532) | 51000, 51001, 51002, 51003, 51004, 51005 |
| Lindis | 17705, 17706 | 17708 Golden Presage (0.555); 17709 Floraland (0.559) | 17700, 17701, 17702, 17703, 17704 |
| Marja | 12104, 12105, 12108 | 12101 Aquatic Charisma (0.788); 12106 Shadowgraph (0.139); 12107 Consort Illumine (0.482) | 12100, 12102, 12103 |
| Mina | 12006, 12000, 12001, 12007, 12011, 12012, 12013, 12014 | 12002 Skin #2 (0.847); 12008 Full Moon Party (0.642) | 12003, 12004, 12005 |
| Natalya | 14202, 14200, 14201, 14203, 14204, 14208, 14209, 14212, 14213 | 14206 Burning Embers (0.49); 14207 Feretto Mistress (0.839); 14210 Sumeru: Pixiu (0.763); 14214 Kuromi's Heart (0.7); 14215 Crimson Requiem (0.51) | 14205 |
| Omen | 50611, 50612 | 50606 Pitch Black (-0.136); 50607 Undead Performer (0.335); 50613 Artisan (0.27) | 50600, 50601, 50602, 50603, 50604, 50605, 50608, 50610 |
| Qi | 52805, 52801, 52802, 52803, 52804, 52806, 52808 | 52809 Milim Nava (0.487) | 52800 |
| Rouie | 19106, 19100, 19101, 19102, 19104, 19105, 19108 | 19103 Snow Festival (0.39); 19109 Reunion of Time (0.625); 19110 Sugar High (0.846); 19111 Vow of Eternal Love (0.601) | - |
| Roxie | 51400, 51405, 51406, 51408, 51409 | - | 51401, 51402, 51403, 51404 |
| Sephera | 52704, 52705, 52706, 52707, 52708, 52711, 52712 | 52709 Spring Lustre (0.151); 52710 WaVe: Aurora (0.234) | 52700, 52701, 52702, 52703 |
| Sinestrea | 53503, 53500, 53501, 53502, 53504, 53507, 53508, 53509, 53513 | 53510 Summer Bash (0.711); 53511 Hideaway (0.815); 53512 Hellraiser (0.841) | - |
| Taara | 14407, 14406, 14411, 14413 | 14400 Original (0.25); 14401 Tribal Chief (0.636); 14402 Aquatic Charisma (0.522); 14405 Yakuza (0.78); 14412 Shion (0.497) | 14403, 14404 |
| Teeri | 54600, 54601, 54602, 54603, 54605, 54606, 54607, 54608 | - | - |
| Tel'Annas | 50114, 50100, 50115, 50121 | 50106 Royal Guard: Swallow (0.521); 50108 Dimension Breaker (0.299); 50110 Cupid's Messenger (0.815); 50111 Fox Shrine Maiden (0.796); 50112 Wreathing Mist, Suanni (0.836); 50113 Twilight Sentry (0.161); 50116 Mystic Outrider (0.752); 50117 Herald of Light (0.774); 50118 Legendary Sorceress (0.719); 50119 Inceptive Chords (0.437); 50120 Amber Era (0.819); 50122 Forest Guardian (0.297) | 50101, 50102, 50103, 50104, 50105, 50107 |
| Veera | 10900, 10907, 10910, 10913 | 10905 Black Swan (0.637); 10906 Dark Consort (0.715); 10908 Samba Parade (0.646); 10911 Original (0.322); 10912 Elysium (0.607); 10914 Coven Grocery (0.753); 10915 Endowed Grace (0.474); 10916 My Melody's Love (0.422); 10917 Ayase Momo (0.468) | 10901, 10902, 10903, 10904 |
| Veres | 52006, 52007, 52009, 52010, 52012, 52014, 52015 | 52000 Original (0.561); 52003 Emperyan Champion: Scorpio (-0.106); 52004 Autumn Whisper (0.767); 52008 S-Dreamer (0.808); 52011 Glazed World (0.602); 52013 Mesmerizing Show (0.841); 52016 ECHO: True Colors (0.356) | 52001, 52002 |
| Violet | 11100, 11102, 11103, 11112 | 11107 Dimension Breaker (0.635); 11110 Wedding Day (0.705); 11113 Demonic Morphed (0.445); 11114 Techno Guns (0.534); 11115 Celestial Guardian (0.703); 11116 Full Moon Party (0.755); 11117 Petal of Rizz (0.538); 11119 Dragon Millennium: Shining Star (0.486); 11120 Nobara Kugisaki (0.507) | 11101, 11104, 11105, 11106, 11108, 11109, 11111, 11121 |
| Wisp | 50809, 50807, 50810, 50811 | 50806 Rain Walker (0.756) | 50800, 50801, 50802, 50803, 50805, 50808 |
| Wonder Woman |  | - | 50400, 50401 |
| Yena | 15415, 15405, 15406, 15407, 15410, 15414 | 15400 Original (0.542); 15402 Goddess of Luck (0.553); 15403 Sanguine Beauty (0.55); 15404 Strawberry Roller Girl (0.505); 15408 Pirate Queen (0.066); 15409 WaVe: Flame (0.79); 15412 Seraphic Virgo (0.845); 15413 Miracle-prone: Deer (0.687) | 15401 |
| Yue | 54500, 54501, 54503, 54504, 54505, 54506 | 54507 Apocalyptic Crown (0.68); 54508 ECHO: Breakthrough (0.409) | - |

## 5. What this means for the pipeline [inference]

1. **Hair separation from other skins works for most heroes, but often only by colour.** For the 7 heroes with
   one hairstyle outline, other skins cannot separate the hairstyle shape from the identity; block E (hair swaps,
   `02_concept_separation.md:411`) is needed there, and the rule "if they do not, raise E" (`:419-421`) should be
   driven by the hair-only outline count, not by "different hair" in general. Yue is one of them (3 hair-only
   outline groups in 8 skins; her colour changes in every skin).
2. **A per-hero `<hero>_hair` cannot own one design across skins**: the 553 measured skins form 536 hair looks. The
   per-skin tags already proposed (`yue_ss_hair`, `02_concept_separation.md:291`) fit the data; a single
   `<hero>_hair` fits only the default skin.
3. **Identity pictures should come from the hero's main face group** (table C), with the human review confirming
   the group once per hero. Crossover and port skins (NCC < 0.65) are other characters: drop them or give them
   their own identity token. For Airi, Butterfly, Ilumia, Krixi and Tel'Annas no group holds a third of the faces:
   expect a blurred identity unless one group is chosen.
4. **Eye colour is not design-owned across skins.** `05_qa_eval.md:444` lets the concept tags own hair and eye
   colour; with eye colour changing inside one face design, either caption it per picture or train the identity
   on one eye-colour group. Check before relying on the tag rule.
5. **Old single-texture skins** (table C, last column) need a human look or a different face cut (by head weights
   and skin tone, as rig-roster's `donor.rs:139-166` does for skin colour) before they join an identity set.

## 6. Blind spots and what I could not verify

- **Names decide hair and face parts.** An overlay named like hair is counted as hair (Rouie 19104's starry
  `Xingkong_EF02` pass uses the hair texture), a gem material on the hair mesh is counted as hair (Annette 51912
  `Baoshi`), a face mesh named generically is missed (falls back to head weights).
- **Recolour with the same mesh** is caught as same outline, other colour; but the colour is the mean of hair and
  headwear pixels, so a recoloured hat counts as a hair colour change, and streaks or gradients averaging to a
  similar mean count as the same colour.
- **Hairstyle drawn into a helmet, hood or hat**: the head outline includes headwear; the hair-only outline helps
  only where the hair is its own part, and a hat modelled into the hair mesh counts as hair. A helmet or mask over
  the face hides it from the comparison (Ilumia High Priest of Sunlight's face part shows only the lower face;
  Airi Original wears a mask).
- **Bind pose and textures only**: no spring bones, no expression clips, no shaders. A face painted with closed
  eyes (several Ilumia skins) counts as a different face; eye masks and shadows are drawn with a hard alpha cut;
  tints applied by shaders through masks are ignored.
- **Showcase file only**: other LODs, evolving stages and A/B forms (Airi Dimension Breaker) are not compared;
  animation switches are ignored. Butterfly Original's showcase file lacks the 64600 remodel's face and hair parts
  (`showcase_report.txt:20`), so what was measured for 11600 is the face in that file.
- **Old single-texture models** (134 skins): faces not compared; their head views are framed on a "face" that
  includes hair, so in hair comparisons they tend to count as distinct looks.
- **Resolution and thresholds**: faces are about 60 px across in 128 px renders; eye shape details are near that
  resolution. NCC 0.85 was set by eye on 20 heroes, not on a labelled set; 15 heroes change category at 0.75.
  Because NCC ignores colour, a pure palette swap of a face counts as the same face (by design; MAD in table B
  shows the colour change).
- **Iris colour** was estimated only from separate eye textures (dominant saturated hue), 17 heroes with >= 2 such
  skins; rough.
- **Not verified**: how a trained LoRA actually behaves on these groups; whether the game shows the showcase face
  textures unchanged in the lobby (no shader names for the shared shader bundle, per the AoV project memory).

## 7. Sources

- `E:\AoV\export\stage.json` (49 heroes, 580 skins; the five extra Technoblade entries at `:3130-3259`),
  `E:\AoV\export\roster.json` (`:58209`, `:58360`), `E:\AoV\export\showcase_report.txt` (`:20`, `:38`,
  `:130-131`), `E:\AoV\export\<Hero>\base|skins\<id>\show\materials.sidecar.json` and the showcase FBX files.
- rig-roster: `crates\core\src\package.rs:1025-1038` (recolour body + plain file), `model.rs:251-266`,
  `pose.rs:318` (head-borne words), `donor.rs:47-63` (skin tone test), `donor.rs:139-166` (skin colour from
  head-weighted vertices).
- Claims checked: `00_local_evidence.md:13-14`, `02_concept_separation.md:68-69`, `:291`, `:360-361`,
  `:411`, `:419-421`, `04_render_stage.md:581-583`, `:778-779`, `05_qa_eval.md:444-445`.
- Texture check with PowerShell `Get-FileHash -Algorithm SHA1` (section 3.2).

## 8. Working files (temporary, session scratchpad)

`C:\Users\KNP\AppData\Local\Temp\claude\2e47962f06ad31c4\1d970968-1faa-4ab6-9952-f51e16f13028\scratchpad\hairface\`:
`fbxlite.py` (FBX reader), `headrender.py` (CPU renderer), `measure.py` (per skin), `metrics.py`, `analyze.py` (per
hero), `full\skins.jsonl` (every part, hash, size, frame), `full\heroes.json` (groups, verdicts),
`full\review\<Hero>.png` (contact sheet per hero: face, head, hair rows with group marks) and
`full\renders\<Hero>\` (renders). Run with `E:\AoV\tools\venv\Scripts\python.exe -I`: `prepass.py <dir>`, then
`measure.py <out>`, then `analyze.py <out>\skins.jsonl <out>\heroes.json` (about 2 and 1 minutes on 8 processes).
The scratchpad can be cleared; the tables above are the durable result.
