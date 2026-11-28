# 08 - sd-scripts v0.13.1 behaviour, read from the source

Verification pass, 2026-11-26. Scope: the SDXL LoRA recipe of `01_base_models.md` section 6 and `02_concept_separation.md`
section 4.4, checked against the code that will run it.

**Method.** `git ls-remote` on 2026-11-26: tag `v0.13.1` = commit `88ff6b5` = head of `main` (so tag and main are
identical today); `sd3` = tag `v0.11.0` = `b8d1eb0`; `dev` = `6e89666` (ahead, not read). Source files were read raw from
`raw.githubusercontent.com/kohya-ss/sd-scripts/v0.13.1/...` with line numbers (`curl | awk`), nothing saved or run.
ComfyUI read at tag `v0.46.3` (latest tag; `comfy/weight_adapter/lokr.py` last changed 2026-01-25, `weight_adapter/lora.py`
2026-02-16). LyCORIS read at tag `v4.1.3` (PyPI `lycoris-lora` 4.1.3, uploaded 2026-10-19).

**Tags used below.** [code] = read in the source at the tag named; [doc] = sd-scripts `docs/` at v0.13.1; [local] = the
Comfortable repo; [inference] = my reasoning, not tested. No training, GPU or ComfyUI load was run: every behaviour below
is from reading code, and the "not verified" list at the end says what still needs a run.

**Paths.** sd-scripts paths are relative to `https://github.com/kohya-ss/sd-scripts/blob/v0.13.1/`; line anchors work as
`...#L852-L885`. The 2026 refactor moved most of `library/train_util.py` into `library/dataset.py`, `dreambooth_dataset.py`,
`controlnet_dataset.py`, `config_util.py`, `args.py`, `checkpoint_io.py` (train_util.py is now 218 lines of re-exports,
`library/train_util.py:51-77`), so older line references to train_util.py no longer apply.

---

## Verdict table

| # | Claim | Verdict | Key evidence |
|---|---|---|---|
| 1 | Caching TE outputs disables shuffle / tag dropout / caption dropout / keep_tokens | **Partly**: it is a hard **AssertionError** for shuffle, tag dropout, caption dropout and token warm-up, not a silent switch-off; `keep_tokens_separator` is **not** checked and its `|||` text is encoded literally; `caption_dropout_every_n_epochs` is silently ignored | `sdxl_train_network.py:37-40`, `library/dataset.py:852-885`, `598-619` |
| 2 | `|||`: head and tail fixed, middle shuffled and tag-dropped | **Confirmed**, with four conditions (below) | `library/dataset.py:626-731` |
| 3 | Masked loss: flags, styles, both masks, resizing | **Partly**: alpha route works on DreamBooth (and fine-tune) subsets; mask-image route needs `--masked_loss` plus `conditioning_data_dir` on **every** subset of that `[[datasets]]`, cannot be `is_reg`/`alpha_mask`, and breaks the validation split; mask image wins over alpha; area-downscaled to latent size; loss not renormalised by mask area | `config_util.py:222-240, 326-346`, `train_network.py:617-619, 1068`, `custom_train_functions.py:487-503`, `controlnet_dataset.py:57-111` |
| 4 | `is_reg`: balancing, prior_loss_weight, captions; normal subset better | **Confirmed**: reg count is forced up/down to the number of training images (about 50% of samples), `prior_loss_weight` is CLI-only, captions are processed like any subset; a normal subset (or the undocumented `diff_output_preservation` attribute) fits "15% other heroes" better | `dreambooth_dataset.py:291-363`, `dataset.py:1182`, `config_util.py:259-264`, `train_network.py:443-465` |
| 5 | Native `networks.lokr` vs `lycoris.kohya` keys; ComfyUI loads both; LoCon conv loads | **Confirmed at code level**: both write `lora_unet_<ldm path>.lokr_w1` / `.lokr_w2` or `.lokr_w2_a`+`.lokr_w2_b` (+`.lokr_t2`) + `.alpha` (LyCORIS may add `.lokr_w1_a/_b`, `.dora_scale`); ComfyUI's LoKr and LoRA adapters read all of them | `networks/lokr.py:139-187`, `networks/network_base.py:30-45, 196-203`, LyCORIS `lycoris/modules/lokr.py:32-43`, ComfyUI `comfy/weight_adapter/lokr.py:200-364`, `comfy/lora.py:196-215` |
| 6 | Validation split, `--run_control`, post-hoc EMA, step naming | **Partly**: all exist for `sdxl_train_network.py`; validation has three traps (TOML key only at dataset level although the doc shows it per subset; unseeded split overlaps train and val; masked datasets validate on training images) | `train_network.py:2289-2318`, `config_util.py:243-256, 484-531`, `dataset.py:108-144`, `run_control.py`, `networks/lora_post_hoc_ema.py`, `checkpoint_io.py:42-72` |
| 7 | Nothing in the trainer breaks the recipe | **Partly**: the network/optimizer/loss/batch settings are all supported; the breakers are `is_reg` at 15%, per-subset `validation_split`, the unseeded split, `|||` without shuffle, 75-token truncation of the fixed tail, and dashboard plumbing | section 7 |
| 8 | `lib/kohya-setup.sh` clones `sd3` = v0.11.0 | **Confirmed**; v0.11.0 has no `--run_control` and no post-hoc EMA script, and its pinned libraries are a major version behind | `git ls-remote`; `library/run_control.py` and `networks/lora_post_hoc_ema.py` 404 at v0.11.0 |

---

## 1. Text-encoder output caching against caption randomisation

**What the SDXL trainer does** [code]:

- `--cache_text_encoder_outputs_to_disk` switches on `--cache_text_encoder_outputs` with a warning
  (`library/sdxl_train_util.py:383-389`, called first in `sdxl_train_network.py:35`).
- Then `sdxl_train_network.py:37-40`: `assert train_dataset_group.is_text_encoder_output_cacheable()`, message "when caching
  Text Encoder output, either caption_dropout_rate, shuffle_caption, token_warmup_step or caption_tag_dropout_rate cannot be
  used". The run stops with an **AssertionError** before training starts.
- `library/dataset.py:852-885` (`is_text_encoder_output_cacheable`): a subset fails if `caption_dropout_rate > 0` (unless the
  trainer passes `cache_supports_dropout=True`, which SDXL does not), `shuffle_caption`, `token_warmup_step > 0` or
  `caption_tag_dropout_rate > 0`. Multi-candidate captions also fail (`858-864`); `enable_wildcard` only logs a warning that
  it has no effect (`869-873`).
- `sdxl_train_network.py:42-44`: caching plus a text-encoder LoRA is a second AssertionError.

**What is not checked, and what happens instead** [code]:

- `keep_tokens` and `keep_tokens_separator` are not in the check. With the cache, each caption is processed once by
  `process_caption_candidates_for_cache` (`library/dataset.py:598-619`), which only adds prefix/suffix and applies
  `apply_caption_replacements` (`204-218`, which replaces `secondary_separator` only). **The `|||` text is never removed, so
  it is encoded into the cached outputs as literal characters** [code; effect on CLIP not measured].
- `caption_dropout_every_n_epochs` is not in the check either and is silently ignored: the cached caption is fixed
  (`dataset.py:1309-1314` picks the cached caption, `process_caption` is not called) [code].
- The validation group is cached as well (`train_network.py:1184-1186`) but only the training group is asserted; both
  share subset settings, so this does not matter in practice [code].

**Comparison.** Anima and MOSS pass `cache_supports_dropout=True` (`anima_train_network.py:63-65`,
`moss_image_train_network.py:100-102`): whole-caption dropout works with the cache there, shuffle and tag dropout still
fail. FLUX and SD3 behave like SDXL [code].

**Implications.**
- `01_base_models.md:429` ("caption shuffling and tag dropout are silently off") is wrong for v0.13.1: it errors.
- The dashboard command does not pass `--cache_text_encoder_outputs` (`dashboard/comfortable/kohya.py:48-55`) [local], so
  the SDXL recipe can shuffle and drop tags. Keep it that way.
- The Anima recipe in `01_base_models.md:499-502` lists `--cache_text_encoder_outputs` together with captions that would
  normally be shuffled: with the cache on, Anima accepts caption dropout but **rejects `shuffle_caption` and tag dropout**.
  Either drop the cache or drop shuffling for Anima [code + inference].

## 2. `keep_tokens_separator = "|||"`

Code path: `process_caption`, `library/dataset.py:626-731` [code].

1. One candidate is chosen (first line by default, `636-638`).
2. `caption_prefix` / `caption_suffix` are added **with a single space**, before any splitting:
   `caption = prefix + " " + caption + " " + suffix` (`195-201`, called at `640`).
3. Whole-caption dropout (`caption_dropout_rate`, `caption_dropout_every_n_epochs`) is decided next and returns `""`:
   the fixed parts are dropped too (`643-651`).
4. Only if `shuffle_caption` or `token_warmup_step > 0` or `caption_tag_dropout_rate > 0` (`676-679`):
   - if the separator occurs, the text is split at the **first** separator into fixed head and rest, and the rest at the
     **next** separator into middle and fixed tail (`683-694`); further separators stay as literal text in the tail;
   - otherwise the whole caption is split on `caption_separator`, and the first `keep_tokens` tags are fixed (`695-700`):
     `keep_tokens` is ignored whenever `|||` is present;
   - token warm-up truncates the middle only (`702-711`); the middle is shuffled (`722-723`); tag dropout is applied to the
     middle only (`713-725`);
   - the result is `head + middle + tail` joined with `", "` (`727`).
5. `secondary_separator` is turned back into the separator and TI replacements are applied (`729`, `204-218`).

So: head and tail are kept fixed, the middle is shuffled and tag-dropped, as the docs say
(`docs/config_README-en.md:166-167, 465-470`). The conditions that are easy to miss:

- **No shuffle, no tag dropout, no warm-up = no processing.** Step 4 is skipped and `|||` goes to the text encoder as
  text (`676-679`, `729`). Every subset whose captions contain `|||` needs `shuffle_caption = true` or a tag-dropout rate.
- **A caption without `|||` is shuffled whole**, trigger included (`695-700`). Every caption must contain the separator
  (or set `keep_tokens` as a fallback).
- **Prefix/suffix placement.** A prefix lands in the fixed head (it is prepended before splitting). A suffix lands in the
  fixed tail only if the text then contains a second `|||`; with the one-separator captions of the recipe
  (`"<trigger>, <concepts> ||| 1girl, ..."`) a suffix goes into the shuffled, droppable middle. Because the join is a
  space, `caption_prefix = "yue"` fuses with the first caption tag into one tag `"yue yue_hair"`; end a prefix with `","`
  or `"|||"` (the doc example does: `caption_prefix = "1girl, hatsune miku, vocaloid |||"`,
  `caption_suffix = ", anime screencap ||| masterpiece, rating: general"`, `docs/config_README-en.md:439-443`).
- **Rating tag.** The recipe puts the rating tag on every caption (`01_base_models.md:473`) but its caption template has
  one separator, so the rating tag would sit in the middle and be dropped at the tag-dropout rate. Put it in the head or
  after a second `|||` [inference from code].
- **Truncation.** Default `--max_token_length` is None, i.e. 75 tokens (`library/args.py:288-294`,
  `library/strategy_sdxl.py:29-32`), and the tokenizer truncates (`library/strategy_base.py:245`). A fixed **tail** is the
  first thing cut from a long caption; use `--max_token_length 225` if captions can exceed 75 CLIP tokens.

## 3. Masked loss

**Flags** [code]:
- `--alpha_mask` (store_true, `library/args.py:1149-1153`) or `alpha_mask = true` per subset. In the TOML `alpha_mask` is a
  subset-only key (`config_util.py:222-226` DreamBooth, `228-232` fine-tune); it is not accepted in `[general]` or
  `[[datasets]]` (`357-363`). `--alpha_mask` on the command line reaches every DreamBooth/fine-tune subset through the
  argparse fallback (`config_util.py:450-452, 465-482`); a subset's own `alpha_mask = false` wins.
- `--masked_loss` (`args.py:631-635`). It does two things: it lets the config accept mask-image subsets
  (`train_network.py:1068` passes `args.masked_loss` as `support_controlnet` to `ConfigSanitizer`), and it calls
  `apply_masked_loss` on every batch (`train_network.py:617-618`; batches with alpha masks are masked even without the flag).
- `conditioning_data_dir` is a subset key of the ControlNet-style schema, required there with `image_dir`
  (`config_util.py:233-240`). The `--conditioning_data_dir` command-line option (`args.py:625-630`) has no effect in
  `train_network.py`: a dataset is mask-image style only if its subset dicts contain the key (`config_util.py:437`).

**Which dataset styles** [code]:
- Alpha masks: DreamBooth subsets, and in the code also fine-tune (metadata) subsets (`config_util.py:228-232`; the shared
  `BaseDataset.__getitem__` reads `subset.alpha_mask`, `dataset.py:1259-1267`). The doc still says "only the dataset in
  the DreamBooth method" (`docs/masked_loss_README.md:53`).
- Mask images: only when **all** subsets of that `[[datasets]]` have `conditioning_data_dir` (`config_util.py:331-332, 437`);
  a mix fails validation as a DreamBooth dataset with an unknown key. They run as `ControlNetDataset`, which wraps a
  DreamBooth dataset with `is_reg=False`, `alpha_mask=False`, `prior_loss_weight=1.0` and without `custom_attributes`
  (`controlnet_dataset.py:57-111`; `subset.py:274`). Without `--masked_loss` the key is rejected.

**Both given** [code]: in the TOML a subset cannot carry both (the mask-image schema has no `alpha_mask`,
`config_util.py:233-240`; voluptuous rejects unknown keys, only the argparse validator allows extras, `365-379`), and
`--alpha_mask` is not passed to mask-image subsets (`ControlNetSubset` hard-codes `alpha_mask=False`, `subset.py:274`). If a
batch ever had both, `apply_masked_loss` uses the mask image first (`custom_train_functions.py:488-495`). One batch always
comes from one dataset, so different datasets can use different routes.

**Resizing and weighting** [code]:
- Alpha: read with the image (RGBA), cropped/resized with it to the bucket, `alpha/255` (`library/caching.py:88-110` when
  caching latents; `dataset.py:1259-1267` otherwise); cached in the latent `.npz` (`library/strategy_base.py:524, 700-701`),
  re-cached when the alpha setting changes (`docs/masked_loss_README.md:56`).
- Mask image: same file stem as the image, must have **exactly the original image size** (assertion
  `controlnet_dataset.py:201-204`), trimmed/resized to the bucket like the image (`206-212`), flipped with it (`228-229`),
  then only the **R channel** is used, mapped back from [-1, 1] to [0, 1] (`custom_train_functions.py:488-491`).
- Both are downscaled with `F.interpolate(..., mode="area")` to the loss tensor, i.e. the latent grid, 1/8 of the bucket
  for SDXL (`custom_train_functions.py:500-502`): a latent cell's weight is the mean of its 8x8 pixels.
- The masked loss is then averaged over **all** latent cells (`train_network.py:619`), not divided by the mask area. A
  close-up whose mask covers 10% of the frame contributes about 10% of the gradient of an unmasked picture. After that come
  `loss_weights` (`623-624`) and min-SNR (`626`).
- With an alpha mask, the RGB under transparent pixels is fed to the VAE unchanged (`library/utils.py:188-201`,
  `caching.py:112`); latents at the edge mix in whatever colour is stored there. Render a sensible background colour under
  the alpha [inference from code].

## 4. `is_reg` subsets

**Counting and balancing** [code], `library/dreambooth_dataset.py:291-363`:
- Training images count `num_repeats x images` per non-reg subset; reg images likewise (`316-319`).
- Reg images are then registered until their repeat total reaches the training total: first pass adds each reg image with
  its subset's `num_repeats`, stopping as soon as the total is reached; if they run out, later passes add 1 repeat per image
  round-robin (`345-361`). Result: **reg samples = training samples per epoch, about 50% of all samples**, whatever the
  reg subset's `num_repeats`. Surplus reg images are never used, always the same ones (the last in glob order), with the
  warning "some of reg images are not used" (`342-343`); a `num_repeats > 1` on the reg subset only reduces how many
  distinct reg images are used.
- Balancing is **per `[[datasets]]` block**: a reg subset in a block with no training subsets registers nothing
  (`num_train_images = 0`, the loop never runs) [code; consequence inferred].
- The epoch doubles, so with a fixed `max_train_steps` each training picture gets half the views.
- Validation never splits reg subsets and drops them from the validation set (`211-227`).

**Loss** [code]: per-sample weight `prior_loss_weight if is_reg else 1.0` (`dataset.py:1182`), multiplied after masking and
before min-SNR (`train_network.py:623-626`). `--prior_loss_weight` defaults to 1.0 (`args.py:619-621`) and is
**command-line only**: it is in the argparse-only schema (`config_util.py:259-264`) and not in any TOML section.

**Captions** [code]: reg images are ordinary `ImageInfo`s with their caption (`dreambooth_dataset.py:322`); `__getitem__`
has no reg branch, so shuffle, `|||`, tag dropout and caption dropout apply exactly as configured for that subset
(`dataset.py:1300-1341`). `class_tokens` is only used when a caption file is missing (`dreambooth_dataset.py:246-255`).

**Normal subset or `is_reg` for "other heroes"** [code + inference]:
- `is_reg` cannot give "about 15% of steps" (`02_concept_separation.md:497`): it always gives about half the samples; only
  their gradient can be scaled down with `--prior_loss_weight` (about 0.18 for a 15% gradient share, at 50% of the compute).
- A **normal subset** (no `is_reg`) of other heroes' renders with their own captions gives an exact share through
  `num_repeats` (15% of samples: other-hero repeats x images = 0.18 x hero total), full loss weight, and the same caption
  processing. It is the better fit. Keep it out of the `[[datasets]]` block that carries `validation_split`, or 5% of it is
  held out too.
- Both variants still teach the LoRA the other heroes' look under generic tags. v0.13.1 also has an **undocumented
  alternative**: `custom_attributes = { diff_output_preservation = true }` on a subset (the key is accepted per subset,
  `config_util.py:207`). For those samples the target becomes the base model's own prediction with the network multiplier
  at 0, same noisy latent, timestep and caption (`train_network.py:443-465`; SDXL supports the index subset,
  `sdxl_train_network.py:156-160`). That trains "leave prompts without the hero's tags alone" rather than "learn other
  heroes". Costs one extra no-grad UNet pass for those samples; not in `docs/` (searched `config_README-en.md`,
  `train_network.md`, `train_network_advanced.md`, README); no test of its effect found. Not available on mask-image
  subsets (`controlnet_dataset.py:62-90` drops `custom_attributes`).

## 5. LoKr formats and ComfyUI

**Native `networks.lokr`** (sd-scripts v0.10.2, PR #2275 "Support LoKr/LoHa for SDXL and Anima", release 2026-03-29) [code]:
- Module names: `AdditionalNetwork` with the SDXL arch config, prefix `lora_unet` / `lora_te1` / `lora_te2`, targets
  `Transformer2DModel`, plus `ResnetBlock2D`, `Downsample2D`, `Upsample2D` when `conv_dim` is given
  (`networks/network_base.py:30-45, 280-288`); key = `lora_unet_<module path with dots as underscores>`
  (`network_base.py:202-203`). sd-scripts' SDXL UNet uses LDM names (`input_blocks`, `in_layers`, `op`, `conv`:
  `library/sdxl_original_unet.py:308-326, 362, 770, 857-952`).
- Tensors: `lokr_w1` always full (`networks/lokr.py:138-139`); `lokr_w2` full when `network_dim >= max(out_k, in_n)/2`,
  else `lokr_w2_a` + `lokr_w2_b`; Tucker conv adds `lokr_t2`; non-Tucker 3x3 conv flattens the kernel into `lokr_w2_b`
  (`lokr.py:141-178`); buffer `alpha`, forced to `network_dim` (scale 1) in full mode (`180-187`). No `lokr_w1_a/_b`.
- `--network_args "factor=8"` sets the split (`lokr.py:463`, `docs/loha_lokr.md:178-187`); `conv_dim`/`conv_alpha` add
  3x3 convs (`lokr.py:447-455`). For "factor 8, full dimension" any `network_dim >= 640` is full on every SDXL layer
  (largest case: `ff.net.0.proj` 1280->10240 gives w2 1280x160) [inference from `factorization`, `lokr.py:24-56`].
- All tensors, `alpha` included, are cast to `--save_precision` (`network_base.py:505-515`): `network_dim 100000` stores
  `alpha = inf` in fp16. ComfyUI ignores alpha when both factors are full (below), but its bypass path computes
  `alpha / rank` with `rank = alpha` there (`comfy/weight_adapter/lokr.py:409-411`) = inf/inf. Use `network_dim 10000`
  or 1024 for the native full-matrix arm [code; bypass case not run].

**LyCORIS `lycoris.kohya` LoKr** (v4.1.3) [code]: modules registered with `add_module(lora.lora_name, ...)`
(`lycoris/kohya.py:735-737`), prefix `lora_unet` / `lora_te` (`305-306`); tensor names from `weight_list`: `lokr_w1`,
`lokr_w1_a`, `lokr_w1_b`, `lokr_w2`, `lokr_w2_a`, `lokr_w2_b`, `lokr_t2`, `alpha`, `dora_scale`
(`lycoris/modules/lokr.py:32-43`; `lokr_t1` is listed but never created in 4.1.3); `alpha` forced to `lora_dim` when both
factors are full (`207-220`). So the same key scheme as native, plus `w1_a/w1_b` (`decompose_both`) and `dora_scale`
(`weight_decompose`). **`lycoris-lora` is not in sd-scripts' `requirements.txt`** and must be installed separately.

**ComfyUI v0.46.3** [code]:
- `model_lora_keys_unet` maps every `diffusion_model.*.weight` to `lora_unet_<path with underscores>`
  (`comfy/lora.py:200-204`); ComfyUI's SDXL keys are LDM-style, the same names sd-scripts writes.
- `load_lora` reads `.alpha` and `.dora_scale` and tries every adapter (`comfy/lora.py:41-62`); unknown keys only log
  "lora key not loaded" (`99-102`).
- `LoKrAdapter.load` reads `lokr_w1`, `lokr_w2`, `lokr_w1_a/_b`, `lokr_w2_a/_b`, `lokr_t2` (`comfy/weight_adapter/lokr.py:200-273`);
  `calculate_weight` rebuilds w1/w2 (Tucker einsum with the same index order as `networks/lokr.py:71-76`), unsqueezes w1 for
  4-D w2, applies `alpha/rank` only when a factor is decomposed, else scale 1, and reshapes `kron(w1, w2)` to the weight
  shape (`275-364`). The flattened-kernel layout of native non-Tucker conv gives the same tensor after `reshape` as
  native `get_diff_weight` (`networks/lokr.py:229-233`) [code + inference].
- **LoCon conv from `networks.lora` with `conv_dim`**: `lora_down` is a 3x3 `Conv2d(in, rank)`, `lora_up` a 1x1
  `Conv2d(rank, out)` (`networks/lora.py:63-67`); 3x3 convs of the conv target blocks get `conv_dim`/`conv_alpha`, 1x1 and
  Linear layers in them get `network_dim`/`network_alpha` (`networks/lora.py:992-997, 1037-1042`). ComfyUI's
  `LoRAAdapter` takes `lora_up.weight`/`lora_down.weight` (+`lora_mid`) (`comfy/weight_adapter/lora.py:160-213`), scales by
  `alpha / down.shape[0]` and reshapes `up.flatten(1) @ down.flatten(1)` to the 4-D conv weight (`248-251, 267-270`). Loads.

## 6. Validation, run control, post-hoc EMA, step names

**Validation (works in `sdxl_train_network.py`, with traps)** [code]:
- Options: `--validation_split` (default 0.0), `--validate_every_n_steps`, `--validate_every_n_epochs`,
  `--max_validation_steps`, `--validation_seed` (`train_network.py:2289-2318`). TOML keys `validation_split` and
  `validation_seed` exist **only at `[general]` / `[[datasets]]` level** (`config_util.py:243-256`); the TOML value wins
  over the command line (fallback order `config_util.py:455-457`).
- **Trap 1, per-subset key.** `docs/validation.md:45-72, 132` shows `validation_split = 1.0` / `0.1` inside
  `[[datasets.subsets]]`. The subset schema has no such key (`config_util.py:189-240`) and the user-config validator does
  not allow extras (`365-370`, contrast `379`), so that TOML should fail with "Invalid user config". The split code uses
  the dataset's value anyway (`dreambooth_dataset.py:111, 219-231`). PR #2190 ("Fix validation split for subsets") was
  closed unmerged in Sept 2025 ("it looks like it needs some additional changes to work"); PR #2196, "Fix validation dataset
  documentation to not use subsets", was merged into `sd3` on 2025-09-09, yet the v0.13.1 doc shows subset keys again.
  To hold out only full shots: put the full-shot subset in its own `[[datasets]]` with `validation_split = 0.05`.
- **Trap 2, unseeded split.** Train and validation datasets are built one after the other (`config_util.py:487-504`, then
  `507-531`), each calling `split_train_val`, which shuffles with `random.seed(validation_seed)` only when a seed is set
  and otherwise with the running global RNG (`dataset.py:124-131`). Nothing defaults the dataset-level seed to `--seed`
  (`config_util.py:113`, `accelerator_setup.py:42-77`); `--seed` is only used to seed the validation noise later
  (`train_network.py:1982, 2033`). **Without `validation_seed`, the two shuffles differ, so most validation images are also
  training images.** Always set `validation_seed`. (Docs say the training seed is used, `docs/validation.md:136`, which
  holds for the validation noise, not for the split.)
- **Trap 3, rounding.** Train takes `ceil(n x (1 - s))`, validation `round(n x s)` (`dataset.py:139, 143`): when `n x s`
  has a fractional part above 0.5 (or .5 rounding up), one image is in both, e.g. n = 30 or 110 at s = 0.05.
- **Trap 4, other dataset styles.** Mask-image (`conditioning_data_dir`) datasets build their validation copy through a
  delegate that is always `is_training_dataset=True` (`controlnet_dataset.py:93-111`), so their "validation" set is the
  training split; fine-tune (metadata) datasets never split (`finetuning_dataset.py` has no `split_train_val`), so their
  validation set is the whole dataset. Only DreamBooth-style datasets split correctly.
- Mechanics: validation repeats are 1 (`dreambooth_dataset.py:296`); fixed timesteps 200/400/600/800
  (`train_network.py:1679-1682`); RNG switched to `validation_seed` or `--seed` and restored (`1982, 2010`); validation also
  runs **every epoch by default** (`2026-2030`); masked loss, loss weights and min-SNR apply (`process_batch`, `609-628`).
  Validation captions use the subset's shuffle/dropout settings. Logged as `loss/validation/step_average` and
  `.../step_divergence` (`943-944`).

**`--run_control`** (v0.13.0, released 2026-11-21) [code + doc]:
- Flag at `library/run_control.py:97-105`; run directory `<output_dir>/<output_name>_run` (`108-110`) with `manifest.json`,
  `status.json` (rewritten about every 5 s, `265`), `events.jsonl`, `loss.jsonl`, `commands/` and `commands/done/`
  (`51-56`; `docs/run_control.md:11-19`).
- Commands: `sample`, `save`, `save_state`, `stop`, `pause`, `resume` (`train_network.py:1816-1823`), executed after the next
  optimizer step; sent by `python tools/run_control_cli.py <run dir> <command>` or by writing a JSON file into `commands/`
  (temp name, then rename to `*.json`) (`docs/run_control.md:71-117, 209-223`). Disabled with multi-process training
  (`train_network.py:1565-1567`).
- `stop` saves `<name>-step<N>.safetensors` and a state, and **never writes `<name>.safetensors`**; `state` becomes
  `stopped` (`train_network.py:1774-1782, 2110-2115`; `docs/agent_guide.md:94-95, 117`).
- With SDXL and no text-encoder cache, `sample --prompt "..."` works for any prompt (the cache check at
  `train_network.py:1724-1742` only applies when TE outputs are cached).
- `status.json` does not change during sampling, saving or validation; a killed process stays `running`
  (`docs/run_control.md:296-298`). Reusing `output_dir` + `output_name` overwrites `status.json`/`manifest.json` and appends
  the `.jsonl` files (`docs/run_control.md:63`, `docs/agent_guide.md:27`).
- `loss.jsonl` has per-sample loss with dataset/subset index, timestep and `loss_weight`; masked loss included, min-SNR
  not (`docs/run_control.md:356-379`); `tools/analyze_run_loss.py` summarises it (`405-443`).

**Post-hoc EMA** (`networks/lora_post_hoc_ema.py`, v0.13.1, PR #2510) [code + doc]:
- Usage: `python networks/lora_post_hoc_ema.py A.safetensors B.safetensors ... --output_file out.safetensors`
  `[--beta 0.95] [--beta2 X] [--sigma_rel S] [--no_sort]` (`128-168`). Run inside the sd-scripts environment (it imports
  `library.*`); no GPU, no base model.
- Files are sorted by **modification time** unless `--no_sort` (`41-43`); metadata comes from the last file with new
  hashes (`46-53, 116-120`); alpha must match across files (`90-96`); merged in float32, saved in the first file's dtypes
  (`63-65, 110-113`). `lora_up` and `lora_down` (or LoKr factors) are averaged separately (`docs/lora_post_hoc_ema.md:99`).
- `--sigma_rel` ignores `--beta`; its beta at the second file is `(1 - 1/1)^(g+1) = 0`, so the first file gets zero weight
  (`78-82`). The doc recommends `--sigma_rel 0.2` over all checkpoints (try 0.05-0.25) and, with fixed beta, only the
  last part such as the last quarter (`docs/lora_post_hoc_ema.md:65, 85`). This matches `01_base_models.md:466`.
- Do not pass both the last step file and the final `<name>.safetensors` when `max_train_steps` is a multiple of
  `save_every_n_steps`: they hold the same weights and the last state would count twice [inference from
  `train_network.py:1922-1934, 2130-2141`].

**Step file names** [code]: `STEP_FILE_NAME = "{}-step{:08d}"` (`library/checkpoint_io.py:52`), e.g.
`yue_v4-step00000250.safetensors` (`65-67`; `"at"` if no `--output_name`); epochs `{}-{:06d}` (`44, 60-62`); final file
`<output_name>.safetensors` (`70-72`). `--save_last_n_steps` deletes older step files (`85-95`); files saved by the `save`
or `stop` commands are not rotated (`docs/run_control.md:113`). This confirms `05_qa_eval.md:565-567`.

## 7. The planned SDXL recipe against v0.13.1

Supported as planned [code]:
- `--network_module networks.lora --network_dim 32 --network_alpha 16 --network_args "conv_dim=16" "conv_alpha=8"`
  (`networks/lora.py:416-442, 992-997, 1037-1042`).
- `--optimizer_type AdamW8bit --learning_rate 2e-4` -> `bitsandbytes.optim.AdamW8bit` (`library/optimizer.py:100-108`);
  `--lr_warmup_steps 0.05` is accepted as a ratio (`args.py:134-138`).
- `--min_snr_gamma 5`: weight `min(SNR, 5) / SNR` for epsilon models (`custom_train_functions.py:68-76`, applied in
  `train_network.py:469-478`).
- Batch 4 via `batch_size` per `[[datasets]]` (each batch comes from one bucket of one dataset; the DataLoader batch is 1,
  `train_network.py:1309-1316`); several subsets with different `num_repeats`; `flip_aug` defaults to false
  (`config_util.py:69`); `--network_train_unet_only`.

Breakers and traps (fix before the pilot):
1. **`is_reg` at 15%**: impossible; use a normal subset with chosen `num_repeats`, or `diff_output_preservation` (section 4).
   If `is_reg` is kept, it must share a `[[datasets]]` block with the training subsets and `--prior_loss_weight` must go on
   the command line.
2. **`validation_split` on one subset**: not accepted per subset; give the full shots their own `[[datasets]]`, set
   `validation_seed`, and never use `validation_split` on a mask-image dataset (section 6).
3. **Captions**: every subset with `|||` needs `shuffle_caption = true` (or tag dropout) and every caption needs the
   separator; put the rating tag in the fixed head or after a second `|||`; end any `caption_prefix` with `,` or `|||`;
   add `--max_token_length 225` if captions run past 75 tokens (section 2).
4. **Masked close-ups**: prefer `alpha_mask = true` per subset (keeps DreamBooth features, validation split and
   `custom_attributes`); mask images need `--masked_loss`, a dataset block of their own, same-size masks, and lose `is_reg`,
   `custom_attributes` and validation. Small masks give small gradients; raise `num_repeats` or frame the item larger.
5. **`--min_snr_gamma` and `--debiased_estimation_loss`** are both applied if both are given (`train_network.py:469-478`);
   the debiased arm must drop min-SNR.
6. **`bucket_no_upscale = true`** makes `min_bucket_reso`/`max_bucket_reso` ignored (warning `dataset.py:779-784`); buckets
   are the image size, downscaled to the 1024x1024 area if larger and floored to 64 px (`dataset.py:347-381`). Fine for
   fixed render sizes; the "min 512, max 1536" line of the recipe has no effect.
7. **One folder per subset per dataset**: a second subset with the same `image_dir` in one `[[datasets]]` is ignored
   (`dreambooth_dataset.py:303-307`, equality by `image_dir`, `subset.py:162-165`).
8. The native LoKr arm: use `network_dim` 1024-10000 rather than 100000 (fp16 alpha, section 5); the LyCORIS arm needs
   `pip install lycoris-lora==4.1.3` (not in `requirements.txt`).

Dataset file sketch for v0.13.1 [inference; keys from `config_util.py:56-145, 189-256`]:

```toml
[general]
enable_bucket = true
bucket_no_upscale = true
caption_extension = ".txt"
shuffle_caption = true            # also makes ||| take effect
keep_tokens_separator = "|||"
caption_tag_dropout_rate = 0.2
caption_dropout_rate = 0.0
flip_aug = false
validation_seed = 1234            # without it the split overlaps training

[[datasets]]                      # A: full / cowboy shots, the only held-out data
resolution = 1024
batch_size = 4
validation_split = 0.05
  [[datasets.subsets]]
  image_dir = "yue/full"

[[datasets]]                      # B: everything else, no split
resolution = 1024
batch_size = 4
  [[datasets.subsets]]
  image_dir = "yue/closeups"
  num_repeats = 2
  caption_tag_dropout_rate = 0.1
  alpha_mask = true               # transparent = no loss
  [[datasets.subsets]]
  image_dir = "yue/body"          # adult gate applies
  [[datasets.subsets]]
  image_dir = "reg/other_heroes"  # normal subset; set num_repeats for the share
  # custom_attributes = { diff_output_preservation = true }   # arm: preserve base output instead
```

Command additions: `--network_args "conv_dim=16" "conv_alpha=8"`, `--optimizer_type AdamW8bit`, `--lr_warmup_steps 0.05`,
`--max_token_length 225` (if needed), `--save_every_n_steps <10%>`, `--validate_every_n_steps 200`, `--run_control`,
`--output_dir <per-run folder>`. Check the TOML offline with the config test entry point
`python -m library.config_util --support_dreambooth --support_finetuning --support_dropout ds.toml` (add
`--support_controlnet` for mask images) in the sd-scripts environment (`config_util.py:718-758`) [code; not run].

## 8. The dashboard: what has to change

`lib/kohya-setup.sh` [local + repo]:
- Line 10 `REF="${KOHYA_REF:-sd3}"` installs v0.11.0 (`sd3` = tag v0.11.0 = `b8d1eb0`, dated 2026-06-12). The comment "the
  branch with current PyTorch / RTX 50 support" is stale: `sd3` was merged into `main` in v0.10.2 (PR #2268, "merge sd3 to
  main"), and v0.11.0 lacks `library/run_control.py` and `networks/lora_post_hoc_ema.py` (both 404 at that tag). Set
  `REF=v0.13.1`; `git clone --depth 1 -b v0.13.1` accepts a tag. Check `git rev-parse HEAD` = `88ff6b5...` after cloning.
- Lines 12-16 only clone when `sdxl_train_network.py` is missing, so instances that already hold the `sd3` checkout keep
  v0.11.0. Write the ref to a stamp file and re-clone when it differs.
- Lines 18-28 only build the venv when `accelerate` is missing. v0.11.0 pins transformers 4.54.1, diffusers 0.32.1,
  accelerate 1.6.0, safetensors 0.4.5, huggingface-hub 0.34.3; v0.13.1 pins transformers 5.17.0, diffusers 0.40.0,
  accelerate 1.15.0, safetensors 0.8.0, huggingface-hub 1.32.0 (`requirements.txt` at both tags). The README says older
  versions "still work" but recommends `pip install --upgrade -r requirements.txt` (`README.md:118-127`); reinstall the
  requirements when the stamp changes. PyTorch 2.6+ is required (`README.md:120, 280`); Python 3.10 is tested, 3.11/3.12
  "will work but not tested" (`README.md:221-226`). Optionally add `lycoris-lora==4.1.3` for the LyCORIS arm.

`dashboard/comfortable/kohya.py` [local + code]:
- `--output_dir` is `models/loras` (line 72): samples go to `<output_dir>/sample` (`library/run_control.py:250-252`), the run
  directory to `<output_dir>/<name>_run`, and every step file next to them, all inside ComfyUI's LoRA folder. Use a
  per-run folder and copy the chosen or EMA file into `models/loras`.
- `poll()` decides "done" by `loras/<output>.safetensors` (lines 125-128). After a run-control `stop` that file never exists,
  so a stopped run would show as failed; read `<run dir>/status.json` `state` instead (`finished`, `stopped`, `failed`, ...).
- The progress regex `steps:...` (line 31) also matches the validation bars `validation steps:` and
  `epoch validation steps:` (`train_network.py:941, 947`), so progress would jump to e.g. 3/4 during validation. Anchor it,
  or read `status.json` `progress`.
- `dataset_toml()` (lines 38-42): `min_bucket_reso`/`max_bucket_reso` are ignored with `bucket_no_upscale`; one subset,
  no shuffle. `command()` (lines 45-60): fixed module/alpha, `AdamW`, no `network_args`, no `--run_control`, no
  validation, no `--max_token_length`, no `--prior_loss_weight`/`--masked_loss` passthrough.
- The auto v-pred switch on the file name (line 76) must never fire on library runs (already noted in `01_base_models.md:419-420`).

## 9. Corrections to earlier notes

- `01_base_models.md:429`: "If text-encoder outputs are cached, caption shuffling and tag dropout are silently off" ->
  they raise an AssertionError at start on SDXL; what is silent is `caption_dropout_every_n_epochs` and the literal `|||`.
- `01_base_models.md:376-377` ("validation ... works for `sdxl_train_network.py`") -> works, with the four traps of section 6.
- `01_base_models.md:467` (min 512 / max 1536 with `bucket_no_upscale`) -> min/max ignored.
- `01_base_models.md:470-473` -> the rating tag needs a fixed position; see section 2.
- `01_base_models.md:478` ("validation_split 0.05 on the full-shot subset") -> only as its own `[[datasets]]` block, with
  `validation_seed`.
- `01_base_models.md:499-502` (Anima, `--cache_text_encoder_outputs`) -> caption dropout yes, shuffle/tag dropout no.
- `02_concept_separation.md:205` and `:497` (`is_reg`, about 15% of steps) -> `is_reg` gives about 50%; use a normal subset.
- `02_concept_separation.md:256-259` and `04_render_stage.md:374-375` (masked loss) -> correct, plus: `--masked_loss` is
  required for `conditioning_data_dir`, mask-image subsets need a dataset block of their own and lose `is_reg` and
  validation, and the loss is not renormalised by mask area.
- `02_concept_separation.md:665` (open: "the `--masked_loss` flag name") -> settled: `--masked_loss`, `args.py:631-635`.
- `05_qa_eval.md:565-567` (step file names) and `06_review_orchestration.md:755` (status.json about every 5 s) -> confirmed.

## 10. Not verified (needs a run)

1. Nothing was executed: the TOML rejections (per-subset `validation_split`, `prior_loss_weight` in TOML) follow from the
   schema and voluptuous' default of rejecting unknown keys; run the config test entry point to see the actual error.
2. The train/validation overlap without `validation_seed` follows from the order of construction and the RNG use; confirm
   on a pilot by comparing the image keys of the validation set (`ss_num_validation_images`, `loss.jsonl`) with training.
3. Loading a native `networks.lokr` file and a `lycoris.kohya` LoKr file in ComfyUI 0.46 with no "lora key not loaded"
   warnings, and matching sd-scripts `gen_img.py` output, was not tested; the match is at code level.
4. LyCORIS 4.1.3 with sd-scripts 0.13.1 (transformers 5.x) was not tried.
5. `bitsandbytes` (unpinned) on the RTX 5090 inside the kohya venv, and the Python version of ComfyUI's venv against
   sd-scripts' tested 3.10, were not checked.
6. Whether a literal `|||` in the text encoder input harms anything, and whether `diff_output_preservation` lowers the
   per-element leak metrics better than a normal other-heroes subset: no evidence found; both are pilot arms.
7. GitHub API rate limit stopped the history check of `docs/validation.md`; when the per-subset example came back after
   PR #2196 was not traced.

## Sources

sd-scripts (all at tag v0.13.1 unless stated, `https://github.com/kohya-ss/sd-scripts/blob/v0.13.1/<path>`):
- `sdxl_train_network.py`, `train_network.py`, `anima_train_network.py`, `moss_image_train_network.py`,
  `flux_train_network.py`, `sd3_train_network.py`
- `library/dataset.py`, `library/dreambooth_dataset.py`, `library/controlnet_dataset.py`, `library/finetuning_dataset.py`,
  `library/subset.py`, `library/config_util.py`, `library/args.py`, `library/accelerator_setup.py`,
  `library/custom_train_functions.py`, `library/checkpoint_io.py`, `library/run_control.py`, `library/caching.py`,
  `library/strategy_base.py`, `library/strategy_sdxl.py`, `library/sdxl_train_util.py`, `library/sdxl_original_unet.py`,
  `library/optimizer.py`, `library/utils.py`, `library/train_util.py`
- `networks/lora.py`, `networks/lokr.py`, `networks/network_base.py`, `networks/lora_post_hoc_ema.py`
- `docs/validation.md`, `docs/masked_loss_README.md`, `docs/config_README-en.md`, `docs/run_control.md`,
  `docs/agent_guide.md`, `docs/lora_post_hoc_ema.md`, `docs/loha_lokr.md`, `README.md`, `requirements.txt`
- `requirements.txt` at v0.11.0: https://github.com/kohya-ss/sd-scripts/blob/v0.11.0/requirements.txt
- Releases v0.10.2 (PR #2268 merge sd3 to main, PR #2275 LoKr/LoHa for SDXL) and v0.13.1 (PR #2510 post-hoc EMA):
  https://github.com/kohya-ss/sd-scripts/releases ; release dates from the GitHub releases API
- PR #2190 (closed unmerged): https://github.com/kohya-ss/sd-scripts/pull/2190 ; PR #2196:
  https://github.com/kohya-ss/sd-scripts/pull/2196
- `git ls-remote https://github.com/kohya-ss/sd-scripts` (2026-11-26): main = v0.13.1 = 88ff6b5; sd3 = v0.11.0 = b8d1eb0

ComfyUI (tag v0.46.3, `https://github.com/Comfy-Org/ComfyUI/blob/v0.46.3/<path>`): `comfy/lora.py`,
`comfy/weight_adapter/__init__.py`, `comfy/weight_adapter/lokr.py`, `comfy/weight_adapter/lora.py`, `comfyui_version.py`.

LyCORIS (tag v4.1.3, `https://github.com/KohakuBlueleaf/LyCORIS/blob/v4.1.3/<path>`): `lycoris/modules/lokr.py`,
`lycoris/kohya.py`; PyPI https://pypi.org/project/lycoris-lora/ (4.1.3, 2026-10-19).

Local: `E:\Projects\comfortable-vastai\lib\kohya-setup.sh` (lines 10, 12-16, 18-29);
`E:\Projects\comfortable-vastai\dashboard\comfortable\kohya.py` (lines 28-31, 38-60, 67-85, 112-133);
earlier notes `01_base_models.md`, `02_concept_separation.md`, `04_render_stage.md`, `05_qa_eval.md`,
`06_review_orchestration.md` (lines cited in section 9).
