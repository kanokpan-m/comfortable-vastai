# 02 Separable identity, hair, outfit and accessory concepts

Research notes for the automatic character LoRA pipeline, written 2026-11-26. Topic: how captions, data and the
adapter must be set up so that `yue` (identity), `yue_hair`, `yue_hair_ornament`, `yue_dress` (and the same for every
hero and skin) can be switched on and off, swapped between heroes and combined, and so that prompting another outfit,
or none, does not drag the original garments in.

Evidence labels used on every statement:
**[paper]** paper (arXiv or proceedings) · **[official]** official docs, model card, or the data source itself
(Danbooru's own pages) · **[repo]** a repository README or code · **[benchmark]** a scored comparison ·
**[community]** practitioner articles, community LoRA cards, forum threads · **[vendor]** a seller's claim ·
**[local]** measured on this project's files · **[inference]** my reasoning, not tested.
"Not re-checked" = taken from the earlier report or from memory without opening the source in this pass.

Limits of this pass: the shared web-search budget ran out after about ten searches by this researcher; after that only
pages already known were opened directly (arXiv, GitHub, Hugging Face, Danbooru, ComfyUI blog). Civitai returns 403 to
the fetcher; one Civitai article was read through its civarchive mirror before the limit, others are known only from
search snippets and are marked so. Evidence on the "nude base" technique and on large multi-character LoKr packs is
therefore thinner than wanted, and is reported as found.

---

## 0. The answer in one screen

1. **Why outfits bake in.** The identity tag is the only token present in every picture of the character, and in the
   v3 set the dress is on in every picture that shows the body: identity on 201/201 captions, `yue_dress` on 176/201,
   and the 25 without it are close-ups and head shots, so "no dress" only ever meant "no body" **[local]**. A token
   can give up a feature only if the data show the identity without it and the feature without the identity
   **[inference]**, which is what practitioners and papers report in their own terms **[community] [paper]**.
2. **Data that breaks the link is cheap here.** Hide pieces per render at random, independently of camera and pose;
   use the hero's other skins (median about 12 per hero, Yue 8) as natural outfit variety; swap heads between heroes
   (Yue's head on other outfits, other heads on Yue's outfit); render the outfit on a grey mannequin body; and, for
   heroes a person has marked adult and adult-looking only, body-only pictures. Captions keep coming from scene data
   **[local] [inference]**.
3. **Captions.** Concept tags are pruning per concept: pieces that always come with a concept are left out of the
   caption so the concept tag owns them; generic Danbooru descriptors only for pieces that the renders sometimes hide.
   Concept tags, framing and view, body state, medium and background go in the fixed parts of the caption (`|||`);
   descriptors, pose and expression are shuffled and dropped at about 0.2; no whole-caption dropout; no flip
   **[official kohya docs] [paper: LyCORIS, Illustrious, FAD] [inference]**.
4. **Names.** CLIP's tokenizer cuts `yue_dress` into `yue`, `_`, `dress` **[official code]**, so every concept tag
   contains the identity token, and CLIP's text encoder is causal **[paper, not re-checked]**, so that token gets the
   same state it has as the identity tag. `kaine, yue_dress` should therefore pull Yue's face in **[inference,
   untested]**. Check every tag with the tokenizer and keep concept tags token-disjoint from the identity, or use
   trained embeddings (pivotal tuning). Separately, `yue` already names other Danbooru characters and artists and
   Arena of Valor has only 155 Danbooru posts, so a base model half-knows "yue" as other people and hardly knows AoV
   **[official data]**.
5. **Adapter.** Start with one LoRA per hero (rank 32, or LoKr factor 8 at full dimension, UNet only). For mixing
   across heroes, move to one jointly trained LoKr per group of heroes: summing separately trained LoRAs costs
   identity (SDXL DreamBooth-LoRA DINO 0.535 to 0.356 after merging, in TARA's tables) and joint training beat merging
   in Custom Diffusion (image alignment 0.706 against 0.695) **[paper]**. LoKr at full matrix and factor 2 to 8
   carried a 5.2-million-image Danbooru base model (Kohaku-XL Epsilon) **[official model card]**.
6. **Leakage is measured on generations**, with a fixed prompt matrix (identity with another or no outfit, outfit on
   another identity, hair without ornaments, generic prompts with the LoRA loaded) scored by the existing per-element
   VLM check, a Danbooru tagger, CCIP identity distance and SAM 3 localisation; the checkpoint is chosen by these
   numbers **[inference; tools official/repo]**.
7. **Composition at inference.** With one multi-concept model, prompt the concept tags and put an unwanted concept tag
   in the negative. With two adapters, use ComfyUI's LoRA hooks with masks, FreeFuse's automatic masks, or a second
   inpainting pass; schedule the character before the outfit **[official] [repo] [paper]**.
8. **Adult gate.** Every nude, underwear or suggestive render, 2D nude conversion and nude test prompt runs only for
   heroes a person has marked adult and adult-looking. Youthful-looking heroes get clothed contrast only (other skins,
   head swaps, mannequins) and are never trained into an adapter that contains nude data **[inference / policy]**.

---

## 1. Starting point, measured on this project's files

- **Library.** `E:\AoV\export\stage.json` lists 49 heroes and 580 skins; skins per hero from 26 (Butterfly) to 1
  (Dyadia, Evita), median about 12, Yue 8. Each skin is a different outfit, often with different hair, on the same
  identity **[local, 00_local_evidence.md]**.
- **rig-roster** hides any piece, draws arm and leg pieces "bare" in the skin colour read off the face texture, and
  borrows a body from another skin of the same hero, refitted by bone names. The borrowed body brings **the tight
  clothes the donor wears (a swimsuit, a bodysuit)**, not its hair, loose cloth or ornaments; only 168 of 537 skins
  share the hero's first skeleton within 1% **[local, rig-roster README]**. So a "body-only" render is a
  donor-suit picture, not a nude one, and its caption must name the suit **[inference]**. The renderer already knows
  which part and piece each pixel shows (it draws outlines from it), so per-concept masks are a small step
  **[local] [inference]**.
- **v2 concept tags.** `yue_hair` replaced 6 hair tags, `yue_hair_ornament` 2, `yue_dress` 14 descriptors including
  the hip `rope` and its `gem` **[local, caption_guide.md]**.
- **v2 restyles.** 84 of 194 Seedream restyles kept. The dominant failure was a described piece transplanted into a
  view that does not show it: an extra or changed hair ornament in 57 rejections, the hip cord's cyan gem added or
  moved (chest, sleeve, arm, shoulder, braid cuff) in 50 **[local, check_results.json via 00_local_evidence.md]**.
  Any such picture that slipped into training would teach the LoRA that the gem floats; the checker that caught them
  is also a ready-made leakage detector for generated test images **[inference]**.
- **v3 co-occurrence (counted 2026-11-26 over the 201 caption files).** `yue_arena_of_valor` 201, `yue_hair_ornament`
  186, `yue_hair` 185, `yue_dress` 176, all three concept tags together 160, `3d` 201 **[local]**. Identity and dress
  are confounded wherever the body is visible. Garment close-ups also carry the identity tag, e.g.
  `hands-on-hips_detail-rope_az-90_el0.txt`: `yue_arena_of_valor, yue_dress, 1girl, solo, 3d, blender (medium),
  close-up, hip focus, head out of frame, from side, sash, rope, gem, shorts under dress, ...`, so the identity token
  also learns the hip rope **[local] [inference]**. The hair-clasp close-up `hand-on-hip_detail-hair-clasp_az90_el40`
  is tagged `head out of frame` although the head is in frame: `captions.py` adds that tag whenever the *face* is not
  seen **[local]**.
- **Trainer.** `kohya.py` writes one dataset, one subset, `num_repeats = 1`, and exposes no keep-tokens, shuffling,
  tag or caption dropout, regularisation subset, masked loss or LyCORIS module **[local]**. sd-scripts itself is at
  0.13.1 (2026-11-23) and also trains Anima (`anima_train_network.py`) and MOSS-Image **[repo]**.
- **What the base models already know.** Danbooru's `arena_of_valor` tag has 155 posts. The 20 most-used tags
  starting with `yue` include the characters `yue_(cardcaptor_sakura)` (190 posts), `yue_(arifureta)` (163),
  `yuel_(granblue_fantasy)` (807), `yuegui_(genshin_impact)` (645) and artist-style names such as `yue_(show-ei)`
  (333) and `yue_(memento1113)` (198) **[official site data, fetched 2026-11-26; the page does not show tag
  categories, artist status is from the names]**. Danbooru-trained bases (Illustrious, NoobAI, Anima) will know "yue"
  as several other characters and styles and AoV hardly at all **[inference]**.

---

## 2. Captions

### 2.1 What a token learns

- Practitioner rule, stated plainly: "A LoRA learns whatever repeats across its training images and isn't explained by
  the caption"; if one person wears the garment in every photo, that person becomes part of the trigger
  ([loradataset.com, 2026-10-28](https://loradataset.com/blog/clothing-outfit-lora-dataset-guide)) **[community]**.
  A 2024 SD 1.5 guide: anything visible in every image becomes part of the character unless tagged; keep clothing,
  jewellery and high collars out of identity sets where possible; "Naked is just fine" for face close-ups
  ([scottbaker.ca, 2024-02-28](https://www.scottbaker.ca/AI/LoRA-Training)) **[community]**.
- The LyCORIS paper's caption study (SD 1.5): with no tags the concept is captured but controllability and
  base-style preservation fall; with all tags controllability rises and the descriptor captures "only a partial and
  limited aspect" of the concept; a recurring "Christmas tree" tag tied one concept's descriptor to the background
  ([LyCORIS, Section H.3](https://arxiv.org/html/2309.14859v2)) **[paper]**.
- Custom Diffusion: fine-tuning on one plushy made every plushy prompt produce the target unless 200 real images
  retrieved from LAION (caption similarity above 0.85) regularised it; a personal cat and dog failed to compose,
  which the authors relate to overlapping attention maps of the two tokens
  ([Custom Diffusion](https://ar5iv.labs.arxiv.org/html/2212.04488)) **[paper]**.
- Mechanism **[inference]**: the denoising loss is explained jointly by all caption tokens. A feature that always
  co-occurs with two tokens is split between them in a ratio the data cannot fix; it moves onto the right token only
  when some pictures show it with one token and without the other. Tag dropout changes which tokens are present at a
  step, so it moves features onto the tokens that are never dropped: useful for pushing piece details onto a concept
  tag, harmful if applied to the concept tags themselves.

### 2.2 Concept tags, per-piece tags or pruning

| Strategy | What the trigger or tag holds | Editability | Evidence |
|---|---|---|---|
| Prune every fixed detail into the trigger | Whole design | None: the outfit is the identity | Best fidelity in the SD 1.5 caption study **[paper]**; recommended by the earlier report for a single-outfit goal **[local]** |
| Keep every Danbooru piece tag | Part of the design per tag | Piece by piece | The v1 LoRA drew the ornaments only when the 17 caption tags were in the prompt **[local, addendum 2026-11-23]**; a trigger that co-occurs with the same context words fails alone on SD 1.5, SDXL, FLUX and Qwen-Image ([FAD, CVPR 2026 workshop, no code](https://arxiv.org/abs/2603.27199)) **[paper]** |
| Concept tags (v2): pruning inside each concept group | One group per tag | Group by group | Same shape as the LyCORIS dataset: one unique token per character and per outfit sub-class (`<token> outfit`), with tags bound to the concept (hair colour, gender, the outfit's own tags) removed ([Appendix D.1](https://arxiv.org/html/2309.14859v2)) **[paper]**; Illustrious kept character names out of tag dropout ("No Dropout Token") and reports "excelling character feature separation in limited budget" ([Illustrious](https://arxiv.org/abs/2409.19946)) **[paper]** |

Rule proposed for the caption writer **[inference, built on the evidence above]**:
1. A piece that is always present when its concept is present gets no descriptor; the concept tag owns it.
2. A piece that the renders sometimes hide (a toggle, section 3) gets its Danbooru descriptor when visible, so it can
   be left out or negated at inference (`yue_dress` without `detached sleeves`).
3. Descriptors sit in the droppable middle of the caption at rate about 0.2, so the concept tag also learns to carry
   them alone. Illustrious used multi-level dropout (for example keeping max(30% of tags, 10) in 30% of steps) with
   protected names **[paper]**; Kohaku-XL Epsilon shuffled general tags and dropped 15%
   ([model card](https://huggingface.co/KBlueLeaf/Kohaku-XL-Epsilon)) **[official]**.
4. Concept tags are never dropped and never written when their concept is not visible.

Granularity **[inference]**: group pieces by where they sit and how a user would switch them, not by mesh. Head
group: `_hair` (style, colour, braid, hair tie), `_hair_ornament` (X pin with braid cuff, back clasp, and the earrings).
Body group: `_dress` (dress, collar, knot buttons, sash with woven knot, sleeves, skirt panels, shorts, shoes, and the
hip cord with its gem, which hangs from the sash). Optional `_weapon`. A tag says *what*, not *where*: putting the
earrings and the hip gem under one accessory tag invites the model to put either anywhere, the way the v2 restyler
put the hip gem on the chest when the whole design was described **[local evidence + inference]**. Each extra
concept tag costs data (section 3.8).

### 2.3 kohya's caption controls (sd-scripts dataset config)

All from [config_README-en.md](https://github.com/kohya-ss/sd-scripts/blob/main/docs/config_README-en.md) **[official]**:
- `keep_tokens_separator`: in `1girl, hatsune miku, vocaloid ||| stage, microphone, white shirt, smile ||| best
  quality, rating: general`, the first and last parts stay fixed and the middle is shuffled and dropped. This beats
  `keep_tokens = N` because the number of visible concept tags changes per picture. (`keep_tokens` counts
  comma-separated tags, not tokenizer tokens; [note.com, 2026-06-04](https://note.com/honji_nashi_23/n/na7243b300136)
  **[community]**.)
- `secondary_separator` (`;;;`) makes a group of tags shuffle and drop as one tag, e.g. `rope;;;gem`.
- `shuffle_caption`, `caption_tag_dropout_rate`, `caption_dropout_rate`, `caption_dropout_every_n_epochs` can be set
  per subset; `keep_tokens` and `flip_aug` per subset; `resolution` and `batch_size` per dataset.
- `enable_wildcard` gives `{a|b}` choices and multi-line captions (one line chosen per step);
  `enable_multiline_caption` with `---===---` separator lines gives several caption candidates per picture. Shuffling,
  tag dropout and token warm-up apply only to a candidate without line breaks. With random candidates the
  text-encoder outputs cannot be cached, except for MOSS-Image ([README 0.12.2](https://github.com/kohya-ss/sd-scripts))
  **[official/repo]**. The Comfortable command does not pass `--cache_text_encoder_outputs`, so shuffling and dropout
  work as is **[local]**.
- `is_reg = true` marks a regularisation subset **[official]**.

Dataset file the trainer should be able to write (values are proposals, **[inference]**; option names **[official]**):

```toml
[general]
enable_bucket = true
bucket_no_upscale = true
caption_extension = ".txt"
shuffle_caption = true
keep_tokens_separator = "|||"
caption_tag_dropout_rate = 0.2
caption_dropout_rate = 0.0      # whole-caption dropout would teach the look unconditionally
flip_aug = false                # one-sided pieces (diagonal knot buttons, hip cord)

[[datasets]]
resolution = 1024
batch_size = 4

  [[datasets.subsets]]          # A+B: default skin, full look and random toggles
  image_dir = "yue/default"
  [[datasets.subsets]]          # C: body only (adult gate)
  image_dir = "yue/body"
  [[datasets.subsets]]          # D+E: other outfits, other hair
  image_dir = "yue/other_outfits"
  [[datasets.subsets]]          # F: Yue's outfit and hair without Yue (head swaps, mannequin)
  image_dir = "yue/without_identity"
  num_repeats = 2
  [[datasets.subsets]]          # G: detail close-ups, several angles each
  image_dir = "yue/details"
  num_repeats = 2
  caption_tag_dropout_rate = 0.1
  [[datasets.subsets]]          # regularisation: other heroes, same render look, none of Yue's tags
  image_dir = "reg/other_heroes"
  is_reg = true
```

### 2.4 Naming the identity and the concepts

- **Tokenizer fact.** CLIP's pre-split pattern is `'s|'t|'re|'ve|'m|'ll|'d|[\p{L}]+|[\p{N}]|[^\s\p{L}\p{N}]+`; each
  piece is then BPE-encoded with `</w>` on its last symbol. `foo_bar` becomes `foo`, `_`, `bar`
  ([simple_tokenizer.py](https://github.com/openai/CLIP/blob/main/clip/simple_tokenizer.py)) **[official code]**.
  So `yue_dress` = `yue</w> _</w> dress</w>` and `yue_hair_ornament` = `yue _ hair _ ornament`: the identity word
  token sits inside every concept tag, and the category words `hair`, `ornament`, `dress` bring their base-model
  meaning **[inference from the code]**.
- **Causal text encoder.** CLIP's text transformer uses masked (causal) self-attention ([CLIP paper, Section 2.4](https://arxiv.org/abs/2103.00020))
  **[paper, not re-checked]**, and SDXL conditions on CLIP ViT-L and OpenCLIP bigG ([SDXL](https://arxiv.org/abs/2307.01952))
  **[paper, not re-checked]**. The state at `yue` inside `kaine, yue_dress` therefore depends only on `kaine, yue`,
  i.e. it is the identity state. Expected consequences **[inference, untested]**: (a) outfit swaps drag the
  outfit owner's face; (b) training pictures of other heroes in Yue's dress pull against the identity binding of the
  same token; (c) with two heroes' tags in one prompt, both identity tokens appear several times.
- **What to do.**
  1. Automated tokenizer check in the dataset builder **[inference]**: the token-id sequence of the identity trigger
     must not occur inside any concept tag, and different heroes' tags may share only the category word. Whether a
     form such as a concatenated word passes depends on CLIP's merge table and cannot be judged by eye, so the check
     runs the real tokenizer (both SDXL encoders share CLIP's BPE; for Anima use its Qwen3 tokenizer, and write tags
     lowercase with spaces as the [Anima card](https://huggingface.co/circlestone-labs/Anima) asks **[official]**).
     User-facing names like `yue_dress` can stay in the dashboard as aliases.
  2. Or pivotal tuning: new embeddings for the identity and each concept, trained with the LoRA. OneTrainer does it,
     packaging the embedding inside the LoRA by default and warning that "not all generation programs support a
     packaged embedding" ([OneTrainer wiki](https://github.com/Nerogar/OneTrainer/wiki/Additional-Embeddings))
     **[repo]**, so for ComfyUI save it separately and prompt `embedding:<name>` **[inference, ComfyUI's SDXL
     embedding loading not re-checked]**. The diffusers advanced SDXL script has `--train_text_encoder_ti`
     ([HF blog](https://huggingface.co/blog/sdxl_lora_advanced_script)) **[official, not re-checked]**. No pivotal
     tuning was found in sd-scripts' LoRA trainer (search result only).
  3. **Prior probe for the identity trigger** **[inference]**: 16 seeds of `1girl, solo, <trigger>` on the base
     checkpoint, tagged with the PixAI tagger and clustered with CCIP; reject a trigger that pulls a consistent
     character, hair colour or artist style. DreamBooth chose rare identifiers for this reason
     ([DreamBooth](https://arxiv.org/abs/2208.12242)) **[paper, not re-checked]**.
  4. **First cheap experiment** **[inference]**: same images, two caption sets (`yue_dress` scheme vs a
     token-disjoint scheme), one LoRA each, then measure identity drag in `<other identity>, <yue dress tag>` prompts
     with CCIP (section 5). It decides whether the naming rule matters in practice.
- Community naming in the wild: Hollowstrawberry's six-outfit Ina LoRA on Illustrious uses one token per outfit
  (`inaina_prstss`, `inaina_painter`, `inaina_relax`, ...) plus garment tags, with no standalone character trigger
  ([HF card](https://huggingface.co/hollowstrawberry/ina_6outfits_illustrious)) **[community]**; a Neptunia LoRA kept
  separate form and dress tokens (`VertNormal`, `VertDress`) and still reports that the form tokens "still contain
  data pertaining to their corresponding outfits" and that "Nude results may still include outfit elements"
  ([HF card, SD 1.5](https://huggingface.co/michaelpstanich/Lora-Vert_Neptunia_Series)) **[community]**: tokens
  alone, without contrast data, do not separate.

### 2.5 Visibility: tag, omit, or mask

- v3 rule: a piece is "seen" at visible fraction >= 0.2 and >= 16 px, "hidden" below 0.05 or 6 px; in between it is
  neither tagged nor removed **[local, captions.py]**. That middle band is exactly the leak to avoid: those pixels are
  explained by whatever tags are present, usually the identity **[inference]**.
- **Three states: tag, omit, mask.** Ambiguous pieces get loss weight 0 through sd-scripts' masked loss (mask images
  in `conditioning_data_dir`, or `alpha_mask = true`; white trains, black is ignored, grey is partial). Masks act at
  latent resolution, 1/8 of the image, and "fine details (such as ahoge or earrings) may not be learned well", so
  dilate them ([masked loss doc](https://github.com/kohya-ss/sd-scripts/blob/main/docs/masked_loss_README.md))
  **[official]**. The piece-ID pass gives exact masks; the same masks cover head-swap seams, holes left by hidden
  garments and fragments left by a borrowed body **[inference]**.
- **Identity tag only where the identity shows**: the face visible (v3's face rule: >= 30% and >= 40 px), or the
  figure framed at cowboy shot or wider. Close-ups of garments, accessories or the back of the head drop the identity
  tag and keep the concept tag. This alone turns v3's 26 close-ups into "concept without identity" contrast
  **[inference]**. Fix `head out of frame` to test the head, not the face **[local]**.

### 2.6 Tagging spec template

```
FIXED-A ||| DROPPABLE ||| FIXED-B
FIXED-A   count tags; identity tag (only if the identity shows); the concept tags whose concept is visible
DROPPABLE descriptors of optional pieces (only if visible); pose; expression; minor detail tags
FIXED-B   body state (nude, underwear only, bodysuit, mannequin, no humans); framing; view; gaze; medium or style;
          background
```

Ordering follows Illustrious's training order (person count, character names, rating, general tags, artist, ...;
[Illustrious](https://arxiv.org/abs/2409.19946)) and Anima's (count, character, series, artist, general;
[Anima card](https://huggingface.co/circlestone-labs/Anima)) **[paper] [official]**. Framing and view stay fixed
because dropping them teaches random camera angles under the identity, the failure the user saw in v3 **[local
observation + inference]**. Concept names below follow the user's scheme; substitute the token-checked forms of 2.4.

| # | Image type | Example caption |
|---|---|---|
| 1 | Default look, full body | `1girl, solo, yue, yue_hair, yue_hair_ornament, yue_dress \|\|\| earrings, detached sleeves, rope, gem, standing, hand on own hip, light smile \|\|\| full body, three-quarter view, looking at viewer, 3d, blender (medium), simple background, grey background` |
| 2 | Default skin, ornaments hidden, back view | `1girl, solo, yue, yue_hair, yue_dress \|\|\| detached sleeves, standing \|\|\| cowboy shot, from behind, facing away, 3d, blender (medium), simple background, white background` |
| 3 | Garment close-up, no head | `1girl, solo, yue_dress \|\|\| rope, gem, sash \|\|\| close-up, hip focus, head out of frame, from side, 3d, blender (medium), simple background, grey background` |
| 4 | Back-of-head ornament close-up | `1girl, solo, yue_hair, yue_hair_ornament \|\|\| hair tie \|\|\| close-up, hair ornament focus, from behind, facing away, 3d, blender (medium), simple background, grey background` |
| 5 | Body only, donor suit (adult gate) | `1girl, solo, yue, yue_hair, yue_hair_ornament \|\|\| earrings, standing, arms behind back \|\|\| black bodysuit, full body, looking at viewer, 3d, blender (medium), simple background, grey background` |
| 6 | Body only, 2D-converted (adult gate) | `1girl, solo, yue, yue_hair \|\|\| standing, light smile \|\|\| completely nude, cowboy shot, three-quarter view, anime coloring, simple background, white background` |
| 7 | Another own skin (skin code `ss`) | `1girl, solo, yue, yue_ss_hair, yue_ss_outfit \|\|\| sitting, smile \|\|\| upper body, from side, 3d, blender (medium), simple background, beige background` |
| 8 | Yue's head on another hero's outfit (per-hero LoRA) | `1girl, solo, yue, yue_hair, yue_hair_ornament \|\|\| armor, cape, gauntlets, thighhighs, standing \|\|\| full body, from side, 3d, blender (medium), simple background, grey background` (multi-hero model: the outfit's own concept tag, e.g. `kaine_armor`, in FIXED-A) |
| 9 | Yue's face with other hair | `1girl, solo, yue \|\|\| short hair, black hair, ponytail \|\|\| upper body, looking at viewer, 3d, blender (medium), simple background, grey background` |
| 10 | Yue's outfit on another head | per hero: `1girl, solo, yue_dress \|\|\| short hair, black hair, red eyes, standing \|\|\| full body, three-quarter view, 3d, blender (medium), simple background, grey background`; multi-hero: `1girl, solo, kaine, kaine_hair, yue_dress \|\|\| ... \|\|\| ...` |
| 11 | Outfit on a grey mannequin | `yue_dress \|\|\| detached sleeves \|\|\| no humans, mannequin, full body, from side, 3d, blender (medium), simple background, white background` |
| 12 | Stylised copy (passed every per-element check) | the source caption with `3d, blender (medium)` replaced by the style's tags from the v2 caption guide (e.g. `anime coloring, official art`) |
| 13 | Regularisation (per-hero LoRA) | another hero's render with generic tags only, none of Yue's: `1girl, solo \|\|\| short hair, black hair, armor, standing \|\|\| full body, 3d, blender (medium), simple background, grey background` |
| 14 | Two heroes (multi-hero model, optional) | `2girls, yue, yue_hair, yue_dress, kaine, kaine_hair, kaine_armor \|\|\| standing \|\|\| full body, 3d, blender (medium), simple background, grey background`; for LLM-encoder bases add a natural-language candidate line ("yue in yue_dress on the left, kaine in kaine_armor on the right") via `enable_multiline_caption` |

Danbooru tags used above exist: `unworn clothes` (10,725 posts, "present in the image but ... not being worn by any
character"), `mannequin` (1,986 posts), `no humans` ([unworn clothes](https://danbooru.donmai.us/wiki_pages/unworn_clothes),
[mannequin](https://danbooru.donmai.us/wiki_pages/mannequin), [no humans](https://danbooru.donmai.us/wiki_pages/no_humans))
**[official]**. The v2 rule stays: no colour tags for hair, eyes or the base costume, because the concept tags own them
**[local]**.

---

## 3. Data

### 3.1 The rule: every concept varies independently

Targets the shot planner can check automatically **[inference; numbers are proposals, none is tested]**:
- For each concept c of identity i: c present in at most about 60% of the pictures where i shows, and i present in at
  most about 85% of the pictures where c shows (so 15% or more of c's pictures are without its owner).
- Each concept in at least 40 pictures, from at least 8 azimuths and 3 framings; each small piece in at least 8 views
  at 128 px or more from at least 3 azimuths (the v3 table shows eyes, hair tie and braid cuff that large in only 2 to
  4 shots, [00_local_evidence.md](00_local_evidence.md)) **[local]**.
- Toggles drawn independently of pose, camera and background; nothing else held constant across a concept's pictures.

Related ideas in papers: MuDI's Seg-Mix pastes segmented subjects at random positions and scales to stop identity
mixing, on SDXL, with twice the baseline success rate and over 70% preference
([paper](https://arxiv.org/abs/2404.04243), [project](https://mudi-t2i.github.io/)) **[paper]**; Break-A-Scene's
union sampling trains random subsets of a scene's concepts with a masked loss and a cross-attention loss
([paper](https://arxiv.org/abs/2305.16311)) **[paper]**; Custom Diffusion's joint multi-concept training
(section 4) **[paper]**.

### 3.2 Image types and how to make them

| Type | Contrast it supplies | How, with the existing tools | Status |
|---|---|---|---|
| Random toggles on the default skin (ornaments, earrings, sleeves, hip cord hidden) | hair without ornament; dress without optional pieces | rig-roster `--hide PART[:PIECE]`, or Blender | Exists **[local]** |
| Other skins of the hero | identity without the default outfit and hair | stage.json skins, same capture | Exists **[local]** |
| Body only (adult gate) | identity without any outfit | borrowed body (donor suit) or "bare" limbs; 2D nude conversion with local models | Partly exists **[local]**; conversion **[inference]** |
| Head swap A: Yue's head on other heroes' outfits | identity with foreign outfits | attach the triangles carried by Yue's head bones (face, hair, head ornaments) to another hero's dressed body at the neck; recolour visible body skin; mask the seam | New feature **[inference]**; analog: AvatarMix composes head and body of two 3D avatars and fixes the seam with a local diffusion pass ([CVPR 2026 Findings](https://arxiv.org/abs/2606.03506)) **[paper]** |
| Head swap B: other heads on Yue's outfit (5 to 8 donors) | outfit without Yue | same feature, reversed | New **[inference]** |
| Hair swap | Yue's hair on others; Yue with others' hair | hair pieces carried by head bones, scaled to the target head | New **[inference]** |
| Grey mannequin | outfit as an object | Yue's own body or borrowed body in a plain grey material, head hidden or replaced by a plain egg shape | Small change **[inference]** |
| Generic clothes (hoodie, swimsuit, casual) | identity with non-AoV clothes | one round of generate-and-curate with the first LoRA (CCIP-filtered, no original garments), or an edit model | **[inference]**; prior report: one strictly curated round is the supportable limit **[local]** |
| Detail close-ups without head | concept without identity | already in v3 (26) | Exists **[local]** |
| Stylised copies | medium contrast | restyle prompt lists only the visible pieces; per-element check | Exists; 43% pass in v2 **[local]** |

### 3.3 Body-only pictures (adult gate)

- No source was found that measures the "nude base" technique. The supporting evidence is indirect: clothing-free
  identity sets are standard advice for face LoRAs **[community, 2024]**; a LoRA with identity and dress tokens but
  "very limited NSFW data" reports "Nude results may still include outfit elements" **[community, SD 1.5]**; and the
  mechanism of 2.1 **[inference]**.
- Practical route **[inference]**: borrowed-body renders first (caption the donor's suit); for true nude or underwear
  pictures, a 2D conversion with a local model (Illustrious or NoobAI inpainting, or the Z-Image NSFW starters in the
  Comfortable catalogue), masked to torso and legs so the head and identity stay untouched, with depth or line
  ControlNet from the render to keep pose and proportions; a CC0 base-body mesh refitted to the skeleton is the 3D
  alternative (effort unverified). Each result is checked: no garment fragments (VLM plus the piece list), CCIP
  identity unchanged, anatomy plausible. Hosted APIs refuse nude edits (task brief).
- Share: 10 to 15% of the identity's pictures, mixed with and without the hair ornaments; zero for heroes not
  cleared by the adult gate, whose contrast comes from head swaps, other skins and generic clothes instead
  **[inference]**.

### 3.4 Other skins as natural outfit variety

- 580 skins over 49 heroes, median about 12, Yue 8, each a different outfit and often different hair on the same face
  **[local]**. This is the cheapest real contrast and should be the backbone of identity-versus-outfit separation
  **[inference]**.
- Precedent: the LyCORIS dataset trained Ika Musume with 118 default-outfit, 20 alternative-outfit and 34 "others"
  pictures, Abukuma with 54 and 48 in two uniforms and 28 others; outfit sub-classes had their own tokens, "others"
  had none ([Appendix D.1](https://arxiv.org/html/2309.14859v2)) **[paper]**.
- Caveat **[inference]**: skins that change the face (masks, different makeup) need a CCIP check against the default
  skin's face before they carry the identity tag.

### 3.5 The outfit on other identities

- Head swaps (3.2) are the robust route: geometry and every accessory come from the game model, nothing is invented
  **[inference]**.
- Refitting a garment onto another hero's body could reuse borrow-body's bone-name refit, but spring-driven cloth will
  not transfer cleanly **[local + inference]**.
- Edit models (Qwen-Image 2.1 with references, Qwen-Image-Edit 2511) can dress another character in the outfit for
  stylised variety, but the v2 experience (57% of restyles rejected, mostly invented or moved accessories) says each
  result needs the per-element check **[local]**. The try-on LoRA found (TryAnything, FLUX Kontext, trained on 240
  real-person pairs) says nothing about illustrations ([card](https://huggingface.co/Alissonerdx/TryAnything))
  **[repo]**.
- Outfit-LoRA practice that transfers here: several wearers, plus 15% mannequin or flat lay, faces cropped or
  masked, and a leak test that renders the garment on unlike wearers and with no person ([loradataset.com,
  2026-10-28](https://loradataset.com/blog/clothing-outfit-lora-dataset-guide)) **[community]**.

### 3.6 Garment-only and hair-only pictures

- Garment only: the grey-mannequin render with `no humans, mannequin` at 3 to 5%; mannequin-only data gives "a stiff
  fit", so keep worn pictures dominant **[community + inference]**.
- Hair only on a mannequin head is an unnatural picture for a Danbooru-trained model **[inference]**; better: hair
  swaps onto other heads, back- and top-of-head close-ups without the identity tag, and Yue with other skins' hair.

### 3.7 Regularisation

- DreamBooth's class-prior images counter language drift and keep diversity ([paper](https://arxiv.org/abs/2208.12242))
  **[paper, not re-checked]**. Custom Diffusion's 200 retrieved real images stopped category leakage; generated
  regularisation images caused saturation artefacts on the category prompt in its tests **[paper]**.
- Per-hero LoRA **[inference]**: use other heroes' renders in the same medium as the `is_reg` subset (so "3d girl" does
  not turn into Yue), plus a few base-model generations of the generic words the captions use (`china dress`,
  `hair ornament`), about 15% of steps. In a multi-hero model the other heroes are the regularisation.

### 3.8 Composition recipe (per-hero LoRA, Yue, about 400 renders)

**[inference: proposed shares; no source tests them]**

| Block | Content | Tags in FIXED-A | Share | Yue |
|---|---|---|---|---|
| A | Default skin, everything on, v4 camera spread (about 30% front, 35% three-quarter, 15% side, 20% back) | yue, yue_hair, yue_hair_ornament, yue_dress | 28% | 112 |
| B | Default skin with random toggles (ornaments off in half; earrings, sleeves, hip cord off at random) | yue, yue_hair, (yue_hair_ornament), yue_dress | 12% | 48 |
| C | Body only: donor suit, underwear or 2D nude; ornaments on in half (adult gate) | yue, yue_hair, (yue_hair_ornament) | 12% | 48 |
| D1 | Other own skins (7 skins, about 9 each) | yue + that skin's tags | 16% | 64 |
| D2 | Yue's head on other heroes' outfits | yue, yue_hair, (yue_hair_ornament) | 7% | 28 |
| E | Yue's face with other hair (hair swaps; other skins' hair) | yue (+ foreign hair descriptors) | 5% | 20 |
| F1 | Yue's outfit on 5 to 8 other heads | yue_dress | 6% | 24 |
| F2 | Yue's outfit on the grey mannequin | yue_dress | 3% | 12 |
| F3 | Yue's hair and ornaments on other heads | yue_hair, (yue_hair_ornament) | 4% | 16 |
| G | Close-ups without head: X pin, clasp, cuff, earrings, knot buttons, sash knot, cord and gem, 3+ angles each | the piece's concept tag | 7% | 28 |
| Reg | Other heroes, same medium, generic tags | none of Yue's | +15% of steps | 60 |
| Style | Checked 2D copies spread over A to G | as source, style tags | +20 to 30% | 80 to 120 |

Resulting ratios: `yue_dress` in about 50% of Yue's identity pictures; Yue's identity in about 75% of `yue_dress`
pictures; `yue_hair` absent in about 26% of identity pictures if Yue's other skins change her hair (if they do not,
raise E); `yue_hair_ornament` absent in about 28% of `yue_hair` pictures.

Variants **[inference]**: a hero without adult clearance moves C's 12% to D2 (+6) and generic clothes (+6). In a
multi-hero model, F1 and F3 use the other heroes' identity tags, so swaps are trained explicitly; `num_repeats` per hero
evens out Butterfly's 26 skins against Evita's one; the regularisation subset is dropped. Every skin that should be
usable as its own concept needs about 40 pictures of its own, so the full library is roughly 580 x 40 = 23,000
renders plus the separation blocks.

---

## 4. The adapter

### 4.1 One per hero, one for all, or separate outfit and hair adapters

| Option | Mixing within a hero | Mixing across heroes | Risks | Evidence |
|---|---|---|---|---|
| One multi-concept LoRA per hero | Prompt | Stack two LoRAs | Identity loss and bleed when stacked | SDXL DreamBooth LoRA, DINO 0.535 to 0.356 after merging; TARA keeps 0.533 to 0.528 ([TARA](https://arxiv.org/html/2508.08812)) **[paper]**; merge loses to switching as LoRA count grows ([ComposLoRA](https://arxiv.org/html/2402.16843v2)) **[paper]**; "for every LoRA added, less and less of your entered prompt makes a difference" (Civitai, search snippet) **[community]** |
| One jointly trained LoKr per group of heroes, or all | Prompt | Prompt (swap renders trained) | Similar heroes may confuse; adding a hero means retraining; nude data and youthful-looking heroes cannot share one adapter | Joint training beat merging: image alignment 0.706 against 0.695 ([Custom Diffusion](https://ar5iv.labs.arxiv.org/html/2212.04488)) **[paper]**; LoKr full matrix, factor 2 to 8, 5,210,319 Danbooru images ([Kohaku-XL Epsilon](https://huggingface.co/KBlueLeaf/Kohaku-XL-Epsilon)) **[official]**; strict token control separated characters ([Illustrious](https://arxiv.org/abs/2409.19946)) **[paper]** |
| Identity LoRA plus separate outfit and hair LoRAs | Stack | Stack | Each LoRA learns its wearers' faces unless masked; up to 580 outfit files; still stacking | Outfit-LoRA guide: vary wearers, mask faces, test with a character LoRA at 0.7 to 0.9 **[community]**; LoHa "better at learning multiple concepts" ([LyCORIS guidelines](https://github.com/KohakuBlueleaf/LyCORIS/blob/main/docs/algorithms/guidelines.md)) **[repo]** |

Recommendation **[inference]**: phase 1, one LoRA per hero, to validate the tag scheme, the toggles and the leak
metrics on Yue and two or three more heroes; phase 2, one LoKr per group of about ten heroes (groups split by the adult
gate), trained jointly with cross-hero swap renders, once the per-hero leak numbers pass. Separate outfit-only adapters
only where an outfit must work on characters outside the library; then train them with masked loss on the garment
pixels so they cannot learn faces **[inference; masked loss official]**.

### 4.2 Capacity

- LyCORIS paper defaults: LoRA dim 8 / alpha 4, LoHa dim 4 / alpha 2, LoKr factor 8 without second-block
  decomposition; more capacity raises fidelity and lowers controllability; "LoHa seems to be better suited for simple,
  multi-concept fine-tuning, whereas LoKr with full dimension is better for complex, single-concept tasks"; leaving out
  the feed-forward layers "prevents the model from correctly learning the character's uniform"
  ([LyCORIS](https://arxiv.org/html/2309.14859v2)) **[paper, SD 1.5]**.
- LyCORIS guidelines: LoKr "with low factors (like 4 to 8) and full dimension", dimension "arbitrarily large numbers
  like 100000"; `preset=attn-mlp` "in most cases"; LoHa for multiple concepts and for style change of a single-style
  character **[repo]**.
- kohya's plain LoRA already includes the transformer feed-forward layers (79% of v1's weight change sat there)
  **[local, prior report]**. DoRA and LoCon have no separation evidence **[local, prior report]**.
- Proposal **[inference]**: per hero (4 concepts x up to 8 skins, about 20 to 35 tags): LoRA rank 32 / alpha 16, or LoKr
  factor 8 at full dimension. Group of ten heroes (about 120 skins, about 500 tags): LoKr factor 4 to 8, full matrix,
  `attn-mlp` (an A/B with `full`, which adds convolutions, belongs to the fidelity track).

### 4.3 Research methods: what exists and what could run here

| Method | Idea | Base, code | Usable here |
|---|---|---|---|
| Mix-of-Show / ED-LoRA (NeurIPS 2023) | Concept embedding plus LoRA per concept; gradient fusion; regionally controllable sampling | SD 1.5 (ChilloutMix, Anything-v4) in the [official repo](https://github.com/TencentARC/Mix-of-Show) **[repo]**; SDXL ED-LoRA training (`train_edlora_sdxl.py`, an anime config) and layout-mask sampling in [Concept Conductor](https://github.com/Nihukat/Concept-Conductor) **[repo]**; [paper](https://arxiv.org/abs/2305.18292) | Research pipeline only; no ComfyUI path found |
| Orthogonal Adaptation (2023/2024) | Each concept's residual trained orthogonal to others, so deltas add with little interference | [paper](https://arxiv.org/abs/2312.02432); project page and HF Space, no repository listed **[paper]** | No |
| TARA (2025) | LoRA output masked to its rare token's position in cross-attention K/V; key-alignment loss | SD 1.5 and SDXL, diffusers, MIT ([repo](https://github.com/YuqiPeng77/TARA)); DreamBooth objects, 2 to 4 concepts; leakage reduced, not gone **[paper/repo]** | Training yes (diffusers); inference needs its own token-masked LoRA, not ComfyUI |
| Break-A-Scene (SIGGRAPH Asia 2023) | Handles per masked concept; masked diffusion loss; cross-attention loss; union sampling | [repo](https://github.com/google/break-a-scene) Apache-2.0, archived; base model not stated on the page **[repo]** | Ideas only (render masks make the losses cheap) |
| Custom Diffusion (CVPR 2023) | Only cross-attention K/V plus a modifier token; 200 real regularisation images; joint or closed-form merged multi-concept | [paper](https://arxiv.org/abs/2212.04488) **[paper]**; SDXL support in the diffusers script not checked | Ideas (regularisation, joint training) |
| OMG (ECCV 2024) | Layout first, then per-concept noise blending, occlusion-aware | SDXL base; needs YOLO-World + EfficientViT-SAM (or GroundingDINO + SAM); Civitai LoRAs usable; no ComfyUI ([repo](https://github.com/kongzhecn/OMG)) **[repo]** | Two-character scenes, outside ComfyUI |
| Concept Sliders | Directions trained as LoRA from prompts or 4 to 6 image pairs | SD 1.x/2.x/SDXL, image-pair sliders on SDXL, FLUX experimental, MIT ([repo](https://github.com/rohitgandikota/sliders)) **[repo]** | Optional: a slider trained on render pairs with and without the outfit could subtract residual outfit at inference **[inference]** |
| MuDI (NeurIPS 2024) | Seg-Mix augmentation against identity mixing | SDXL; code linked from the project page ([github.com/agwmon/MuDI](https://github.com/agwmon/MuDI)) **[paper]** | Idea (render two heroes together) |
| MagicTailor (IJCAI 2025) | Component-level personalisation (e.g. hair) against "semantic pollution" and imbalance | [paper](https://arxiv.org/abs/2410.13370); base and code not shown on the abstract page **[paper]** | Ideas only |
| TokenCompose (CVPR 2024) | Token-level loss tying each token's attention to its segmentation mask | "Stable Diffusion" ([paper](https://arxiv.org/abs/2312.03626)) **[paper]** | Ideas; render masks would supply perfect labels |
| Bounded Attention (2024) | Training-free limits on attention to stop leakage between subjects | [paper](https://arxiv.org/abs/2403.16990) **[paper]** | Two-character scenes, research code |
| FreeFuse (2025/2026) | Training-free: masks from the model's own attention route each subject's LoRA to its region | SDXL, Z-Image Turbo, FLUX.2 klein, Krea2, MOSS Image (experimental), Anima Base v1.0; ComfyUI node; Apache-2.0 ([repo](https://github.com/yaoliliu/FreeFuse), [paper](https://arxiv.org/abs/2510.23515)) **[repo]** | Yes, for two heroes from two LoRAs; not for an outfit LoRA and a character LoRA on the same subject |

Reading **[inference]**: nothing in the research list is a drop-in for kohya and ComfyUI except FreeFuse (inference)
and Concept Sliders (LoRA files). What transfers is the principle they share: give each concept its own token, its own
spatial support and its own contrast data, which the 3D pipeline can do with data and masks instead of new losses.

### 4.4 Training settings

Per-hero LoRA on SDXL / Illustrious (Amanatsu v1.1) with sd-scripts **[inference unless marked]**:

| Setting | Value | Why / evidence |
|---|---|---|
| Module | `networks.lora` rank 32 / alpha 16 (A/B: LoKr factor 8 full dimension via `lycoris.kohya` or native `networks.lokr`) | 4.2 |
| Trained parts | UNet only | Illustrious advises against text-encoder training on small data **[paper]** |
| Optimiser, LR | AdamW, 1e-4, cosine, warm-up 5% | current recipe **[local]** |
| Batch, length | batch 4; about 12 to 15 epochs over about 560 pictures (renders, reg, styles), i.e. roughly 1,700 to 2,100 steps; save every 250 | more pictures, fewer views each than v1's 167 **[local]** |
| Checkpoint choice | the leak matrix of section 5 on every saved step; take the best recall minus leak | later checkpoints "tend to pull in the wearer" **[community]** |
| Captions | `shuffle_caption`, `keep_tokens_separator = "\|\|\|"`, tag dropout 0.2 (0.1 for details), caption dropout 0, no flip | 2.3 **[official options]** |
| Masked loss | on for subsets with ambiguous pieces, seams or donor fragments; dilate masks | 2.5 **[official]** |
| Regularisation | other heroes' renders, `is_reg`, about 15% of steps | 3.7 |
| Text-encoder caching | off (shuffling and dropout need it off) | **[official]** |

Group LoKr (about ten heroes) **[inference]**: `--network_module lycoris.kohya --network_dim 100000 --network_args
"algo=lokr" "factor=8" "preset=attn-mlp"` (full matrix as in the guidelines; alpha handling as LyCORIS documents it);
LR grid 1e-4 / 2e-4 (the LyCORIS paper tried 1e-4, 5e-4 and 1e-3 for its adapters **[paper]**); batch 8; 3 to 6 epochs;
per-hero `num_repeats` to balance skin counts; UNet only at first, text encoder at 1e-5 or pivotal embeddings only if
concept tags fail to bind.

Anima variant **[official card + inference]**: `anima_train_network.py` in sd-scripts 0.13.1 or diffusion-pipe; the card
suggests rank 32 at 2e-5 with the LLM adapter left untrained; tags lowercase with spaces; run the tokenizer check with
Qwen3's tokenizer.

---

## 5. Leakage between concepts

### 5.1 Where it comes from

1. Data: pieces that always appear together; restyles that move pieces (the v2 gem on chest and sleeves) **[local]**.
2. Captions: visible but untagged pieces; the identity tag on garment close-ups **[local] [inference]**.
3. Tokens: concept tags that contain the identity token (2.4); tags of two characters packed into one 77-token chunk
   bind loosely **[inference]**.
4. Adapters: summed deltas interfere (4.1) **[paper]**.
5. Sampling: attention blends features of different subjects ([Bounded Attention](https://arxiv.org/abs/2403.16990))
   **[paper]**; a LoRA also acts on the negative branch ([composable-lora](https://github.com/opparco/stable-diffusion-webui-composable-lora))
   **[repo, not re-checked]**.

### 5.2 Measuring it

Fixed seeds (8 per cell), four framings (portrait, upper body, cowboy, full body), LoRA at 1.0 and 0.8, run on every
saved checkpoint **[inference]**:

| Test | Prompt (concept part) | What must hold | Main metric |
|---|---|---|---|
| T1 recall | `yue, yue_hair, yue_hair_ornament, yue_dress` | every element right, none extra | per-element pass rate; count errors |
| T2 outfit off (adult gate) | `yue, yue_hair, completely nude` | no dress element | dress leak rate |
| T3 other outfit | `yue, yue_hair, white t-shirt, jeans` and three more outfits | no dress element; identity kept | dress leak rate; CCIP to Yue |
| T4 ornament off | `yue, yue_hair` | no X pin, clasp, earrings | ornament leak rate |
| T5 hair off | `yue, short hair, black hair` | no braid arch, no lavender | hair leak rate |
| T6 outfit without owner | `1girl, short hair, black hair, yue_dress` | dress right; face not Yue | identity drag (CCIP says Yue) |
| T7 cross-hero swap (multi-hero or two LoRAs) | `kaine, kaine_hair, yue_dress` and the reverse | Kaine's face; Yue's dress | swap success; identity drag |
| T8 placement | T1 at all framings | gem at the hip, pins on the head | misplacement rate (SAM 3 box vs body region) |
| T9 generic bleed | `1girl, china dress` and `1girl, hair ornament` with the LoRA loaded, no Yue tags | base model's own look | CCIP to Yue; dress-element rate |
| T10 back and below | T1 with `from behind`, `from below` | same elements from those sides | per-element pass rate |

Proposed pass levels **[inference]**: recall at least 80% of elements at upper body and closer; dress and ornament
leak below 10%; identity drag in T6/T7 below 20%; misplacement below 5%; generic bleed: CCIP "same character" below
10%.

Tools:
- The v2 per-element VLM check with its second "skeptic" pass, driven by `design_spec.md`, already scores braid count,
  each ornament and extra accessories **[local]**.
- [PixAI Tagger v0.9](https://huggingface.co/pixai-labs/pixai-tagger-v0.9): about 13.5k Danbooru tags, character
  micro-F1 about 0.865 at threshold 0.75 against 0.608 for WD v3 SwinV2, general threshold 0.30 suggested, Apache-2.0
  **[official card]**: count `china dress`, `sash`, `detached sleeves`, `tassel`, `gem`, `hair ornament`, `earrings`,
  `braid` on prompts that should not have them.
- [CCIP](https://dghs-imgutils.deepghs.org/main/api_doc/metrics/ccip.html) (dghs-imgutils): anime character
  difference score, default threshold about 0.178; example differences 0.166 for the same character and 0.37 to 0.44
  for different ones **[repo docs]**. Whether outfits sway it is not documented, so score head crops (imgutils head
  detection) for identity **[inference]**.
- [SAM 3](https://github.com/facebookresearch/sam3): every instance of a short text concept ("cyan gem", "gold
  hairpin"), 848M parameters, 55.7 cgF1 on SA-Co/Gold against 74.0 for humans, no claims for illustrations; SAM 3.1
  on 2026-03-27 **[repo]**. Impact Pack carries SAM3 since V9.1 **[repo, prior report, not re-checked]**. Counts and
  boxes give duplication (two X pins) and placement (gem box against DWPose body regions) **[inference]**.
- [DAAM](https://github.com/castorini/daam): per-word heat maps on SDXL with diffusers 0.21.1, MIT **[repo]**; shows
  whether the dress tag's attention lands on the face, a direct view of entanglement **[inference]**.

Dataset-side checks before the human review **[inference]**: a co-occurrence matrix of concept tags per hero with
cells above the 3.1 limits flagged; azimuth, elevation and framing histograms per concept; large-view counts per small
piece; zero body-only pictures for any hero without adult clearance; the tokenizer check's result; random grids per
block A to G. These belong on the review program's first screen.

### 5.3 Preventing it

1. Independent toggles and the A to G blocks (3.8).
2. Visibility-exact captions, three-state rule, identity tag only where the identity shows (2.5).
3. Token-disjoint concept tags or trained embeddings (2.4).
4. Restyles only after the per-element check, prompted with the visible pieces only **[local]**.
5. Joint training instead of stacking when heroes are mixed (4.1).
6. At sampling: concept tags exactly as trained; unwanted concepts in the negative; regional conditioning for two
   characters (section 6).

---

## 6. Composing at inference

| Need | Method | Notes | Evidence |
|---|---|---|---|
| Yue without her dress, or in another outfit | Leave `yue_dress` out, prompt the outfit; add `yue_dress` to the negative | Works only if the data separated them; Vert's card uses negatives for the same purpose | **[community]** |
| Emphasis on one concept | Prompt weights, e.g. `(yue_hair_ornament:1.2)` | One multi-concept LoRA has one strength | **[inference]** |
| Two heroes, one LoRA each | ComfyUI hooks: Create Hook LoRA, Set CLIP Hooks, Cond Pair Set Props with a mask per region, Cond Pair Set Default Combine for the rest; launched 2024-12-02 | Every keyframe recalculates weights; scheduled CLIP is slower ([Comfy blog](https://blog.comfy.org/p/masking-and-scheduling-lora-and-model-weights)) | **[official]** |
| Two heroes, automatic masks | FreeFuse node (SDXL, Z-Image, Anima, Krea2, MOSS) | Subject LoRAs plus activation words, no hand masks | **[repo]** |
| Two heroes, prompt regions only | Attention couple nodes (e.g. [Comfy Couple](https://github.com/Danand/ComfyUI-ComfyCouple), "not quite actual regional prompting"), Impact Pack regional sampler; one chunk per character | Community advice: divide each LoRA's weight by the number of regions (search snippet) | **[repo] [community]** |
| Yue's dress on another hero with per-hero LoRAs | Two passes: the other hero first, then inpaint the clothing region (SAM 3 mask "dress") with Yue's LoRA and `yue_dress`, denoise 0.6 to 0.8, through an Impact Pack detailer or crop-and-stitch | Keeps Yue's LoRA off the face | **[inference]** |
| Stacking order | Character LoRA from step 0, outfit or style from 20 to 30% of the steps (hook keyframes) | LoRA Switch: "Activating the character LoRA first leads to the best performance" (SD 1.5, anime and realistic sets); human scores composition 3.91 switch / 3.78 composite / 3.14 merge ([ComposLoRA](https://arxiv.org/html/2402.16843v2)) | **[paper] [inference]** |
| Keep a style LoRA off the identity | Block weights (Inspire Pack), artist tags | Prior report: block roles unconfirmed on Illustrious | **[repo] [community]** |
| Outfit from a reference picture | Qwen-Image 2.1 with references | Ornaments the weak point in the one anime test | **[local, prior report]** |

---

## 7. Community evidence (Illustrious, NoobAI, Pony, Anima)

- **Per-outfit tokens are the norm.** Hollowstrawberry's Ina LoRA: six-plus official outfits, one token per outfit,
  shared accessories as optional groups, Illustrious XL 0.1 **[community]**. A December 2025 multi-outfit workflow
  (kohya, Illustrious-era, author now calls it "heavily outdated"): one trigger per outfit, "These are separate
  concepts. Don't blend them.", 30 test images with trained and generic outfits after training; nude images not
  mentioned ([Civitai 24027](https://civitai.com/articles/24027/how-i-create-multi-outfit-anime-loras-my-full-workflow),
  read via its civarchive mirror) **[community]**.
- **Outfit tags need contrast.** Neptunia LoRA (SD 1.5): separate form and dress tokens still carry the outfit; nude
  results still show outfit elements **[community]**. A 2024 guide: anything visible in every picture becomes the
  character unless tagged **[community]**.
- **Tag hygiene for several characters** (search snippets of Civitai guides, not opened): give different pieces
  different tags (bow vs ribbon), drop broader tags when a specific one exists, split captions into a body block and
  one block per outfit (NanashiAnon, [Civitai 8370](https://civitai.com/articles/8370)); do not give two characters
  the same clothing tag unless they wear the same garment; keep multi-character pictures uncropped (a 2025
  multi-character guide on Illustrious/Pony, Scribd mirror); repeat counts per costume count
  ([Khanykov01, Civitai 6990](https://civitai.com/articles/6990)) **[community, unverified]**.
- **Bleed at inference** (search snippets of [Civitai 10780](https://civitai.com/articles/10780), not opened):
  regional prompting or Forge Couple when characters "keep raiding one another's wardrobes"; each extra LoRA weakens
  the prompt **[community, unverified]**.
- **Anima, 2026** ([discussion 202](https://huggingface.co/circlestone-labs/Anima/discussions/202), June to July,
  community replies only): multi-character LoRA scenes show "strong identity bleed"; advice: train combinations
  (A+B with `2girls`), segmented characters on white, booru tags, one subset per costume (largest test 9 characters,
  27 costumes), proper names joined with "with" rather than hair colour as the anchor; another user calls it "a flaw
  of the lora technology" **[community]**.
- **"Nude base".** No article or test describing or measuring the technique was found in this pass (search budget);
  treat it as untested practice supported by the mechanism and by the indirect reports above **[community gap]**.

---

## 8. Where the adult gate sits

**[inference / policy]**
1. Hero manifest: `adult_ok` defaults to false; a person sets it in the review program after looking at the hero's
   canon age and appearance. An automatic pre-screen (tagger or VLM looking for youthful-appearance tags) may flag a
   hero for attention but never sets the flag.
2. Render stage: block C (body only, underwear, nude conversions) and any suggestive pose only when `adult_ok` is true.
3. Stylisation and edit stage: local NSFW workflows only for `adult_ok` heroes.
4. Training: a hero without clearance gets contrast from other skins, head swaps, mannequins and generic clothes, and
   its identity never goes into an adapter that holds nude training data; groups for multi-hero LoKr are split by the
   flag.
5. Evaluation: T2 (nude) and other explicit test prompts only for cleared heroes.
6. Review program: shows the flag per hero and refuses to start training if a non-cleared hero has any block-C picture.

---

## 9. Open questions

1. Does the shared identity token in `yue_dress` measurably drag identity in swaps (2.4 A/B)?
2. How much contrast is enough: is 50% dress co-occurrence low enough, or does it need 30%?
3. Does pruning descriptors into concept tags beat keeping them droppable for small pieces, on Illustrious?
4. Do head-swap seams, skin recolouring and body-proportion mismatch teach artefacts?
5. Do Yue's other skins change her hair? If not, hair separation needs more swaps (block E).
6. Will a ten-hero LoKr confuse heroes with similar designs, and how many renders per skin does it need?
7. Is CCIP robust to outfit changes, or must identity always be scored on head crops?
8. Does pivotal tuning work end to end in ComfyUI with SDXL embeddings saved separately?
9. How do LLM-encoder bases (Anima's Qwen3, Z-Image, Qwen-Image) treat underscore concept tags, and does
   natural-language binding ("yue wearing kaine_armor") reduce swap leakage there?

## 10. Claims used without confirming them at a primary source in this pass

- CLIP's text encoder uses causal (masked) self-attention; SDXL uses CLIP ViT-L and OpenCLIP bigG (from memory of the
  papers).
- DreamBooth's rare-identifier and prior-preservation statements (from memory).
- ComfyUI loads SDXL textual-inversion embeddings (`embedding:<name>`) saved as separate files.
- Impact Pack carries SAM3 since V9.1; Inspire Pack's block-weight loader; composable-lora's note that a LoRA acts on
  the negative branch (all via the earlier report).
- sd-scripts has no pivotal tuning in its LoRA trainer (search result only); the `--masked_loss` flag name; how kohya
  balances regularisation pictures against training pictures.
- Civitai guides 8370, 6990, 10780 and the Scribd-mirrored multi-character guide (search snippets only).
- Break-A-Scene's base model (SD 2.1 from memory; the repository page does not say), Bounded Attention's and
  TokenCompose's base versions, MagicTailor's code and base.
- The Anima discussion's dates are given without a year; 2026 is inferred from the Anima Base v1 context.

---

## Sources

Local:
- `E:\Projects\comfortable-vastai\reports\Few image character LoRA detail fidelity.md` (with addendum 2026-11-23)
- `E:\Projects\comfortable-vastai\research_notes\Automatic character LoRA pipeline\00_local_evidence.md`
- `E:\Database\Yue\yue_aov_v2\design_spec.md`, `caption_guide.md`, `check_results.json`
- `E:\Database\Yue\yue_aov_v3\captions.py`, `renders\*.txt` (counted), `visibility.jsonl`
- `E:\Projects\comfortable-vastai\dashboard\comfortable\kohya.py`, `trainer.py`
- `D:\Projects\Apps\rig-roster\README.md`

Official docs, model cards, data:
- sd-scripts dataset config: https://github.com/kohya-ss/sd-scripts/blob/main/docs/config_README-en.md
- sd-scripts masked loss: https://github.com/kohya-ss/sd-scripts/blob/main/docs/masked_loss_README.md
- sd-scripts README (0.13.1, 2026-11-23): https://github.com/kohya-ss/sd-scripts
- sd-scripts train_network doc: https://raw.githubusercontent.com/kohya-ss/sd-scripts/main/docs/train_network.md
- CLIP tokenizer: https://github.com/openai/CLIP/blob/main/clip/simple_tokenizer.py
- Kohaku-XL Epsilon: https://huggingface.co/KBlueLeaf/Kohaku-XL-Epsilon
- Anima: https://huggingface.co/circlestone-labs/Anima
- ComfyUI hooks: https://blog.comfy.org/p/masking-and-scheduling-lora-and-model-weights
- PixAI Tagger v0.9: https://huggingface.co/pixai-labs/pixai-tagger-v0.9
- CCIP: https://dghs-imgutils.deepghs.org/main/api_doc/metrics/ccip.html
- Danbooru: https://danbooru.donmai.us/wiki_pages/arena_of_valor ;
  https://danbooru.donmai.us/tags?search[name_matches]=yue*&search[order]=count ;
  https://danbooru.donmai.us/wiki_pages/unworn_clothes ; https://danbooru.donmai.us/wiki_pages/mannequin ;
  https://danbooru.donmai.us/wiki_pages/no_humans
- Hugging Face advanced SDXL script blog (not re-checked): https://huggingface.co/blog/sdxl_lora_advanced_script

Papers:
- LyCORIS (Navigating Text-to-Image Customization): https://arxiv.org/abs/2309.14859 , https://arxiv.org/html/2309.14859v2
- Illustrious: https://arxiv.org/abs/2409.19946
- Frequency-Aware Dropout (CVPR 2026 workshop): https://arxiv.org/abs/2603.27199
- Custom Diffusion: https://arxiv.org/abs/2212.04488 , https://ar5iv.labs.arxiv.org/html/2212.04488
- Mix-of-Show: https://arxiv.org/abs/2305.18292
- Orthogonal Adaptation: https://arxiv.org/abs/2312.02432
- TARA: https://arxiv.org/abs/2508.08812 , https://arxiv.org/html/2508.08812
- Break-A-Scene: https://arxiv.org/abs/2305.16311
- OMG: https://arxiv.org/abs/2403.10983
- MuDI: https://arxiv.org/abs/2404.04243 , https://mudi-t2i.github.io/
- MagicTailor: https://arxiv.org/abs/2410.13370
- TokenCompose: https://arxiv.org/abs/2312.03626
- Bounded Attention: https://arxiv.org/abs/2403.16990
- Multi-LoRA Composition (ComposLoRA): https://arxiv.org/abs/2402.16843 , https://arxiv.org/html/2402.16843v2
- FreeFuse: https://arxiv.org/abs/2510.23515
- AvatarMix (CVPR 2026 Findings): https://arxiv.org/abs/2606.03506
- CLIP (not re-checked): https://arxiv.org/abs/2103.00020 ; SDXL (not re-checked): https://arxiv.org/abs/2307.01952 ;
  DreamBooth (not re-checked): https://arxiv.org/abs/2208.12242

Repositories:
- LyCORIS guidelines: https://github.com/KohakuBlueleaf/LyCORIS/blob/main/docs/algorithms/guidelines.md
- Mix-of-Show: https://github.com/TencentARC/Mix-of-Show
- Concept Conductor: https://github.com/Nihukat/Concept-Conductor
- TARA: https://github.com/YuqiPeng77/TARA
- Break-A-Scene: https://github.com/google/break-a-scene
- OMG: https://github.com/kongzhecn/OMG
- Concept Sliders: https://github.com/rohitgandikota/sliders
- MuDI: https://github.com/agwmon/MuDI
- FreeFuse: https://github.com/yaoliliu/FreeFuse
- Comfy Couple: https://github.com/Danand/ComfyUI-ComfyCouple
- DAAM: https://github.com/castorini/daam
- SAM 3: https://github.com/facebookresearch/sam3
- OneTrainer additional embeddings: https://github.com/Nerogar/OneTrainer/wiki/Additional-Embeddings
- TryAnything: https://huggingface.co/Alissonerdx/TryAnything
- composable-lora (not re-checked): https://github.com/opparco/stable-diffusion-webui-composable-lora

Community:
- loradataset.com clothing LoRA guide (2026-10-28): https://loradataset.com/blog/clothing-outfit-lora-dataset-guide
- scottbaker.ca LoRA training (2024-02-28): https://www.scottbaker.ca/AI/LoRA-Training
- note.com trigger naming (2026-06-04): https://note.com/honji_nashi_23/n/na7243b300136
- Hollowstrawberry Ina six outfits: https://huggingface.co/hollowstrawberry/ina_6outfits_illustrious
- Neptunia Vert LoRA: https://huggingface.co/michaelpstanich/Lora-Vert_Neptunia_Series
- Multi-outfit workflow (Dec 2025): https://civitai.com/articles/24027/how-i-create-multi-outfit-anime-loras-my-full-workflow
  (read via https://civarchive.com/articles/24027)
- Anima multi-character discussion: https://huggingface.co/circlestone-labs/Anima/discussions/202
- Search snippets only: https://civitai.com/articles/8370 , https://civitai.com/articles/6990 ,
  https://civitai.com/articles/10780
