# LoRA training

How the dashboard trains LoRAs on the instance: SDXL-family checkpoints with kohya's sd-scripts, the
training bundles the LoRA pipeline uploads, every option a run may set, run control, and the routes.
Code: `dashboard/comfortable/kohya.py` (sd-scripts runs), `bundles.py` (bundles), `trainer.py`
(datasets and runs), routes in `api_serene.py`, installer `lib/kohya-setup.sh`, tests in
`tests/test_kohya.py`.

What sd-scripts does with each setting was read in its v0.13.1 source:
[`08_verify_sd_scripts.md`](../research_notes/Automatic%20character%20LoRA%20pipeline/08_verify_sd_scripts.md)
("notes §n" below). The design comes from section 8 of
[the pipeline report](../reports/Automatic%20character%20LoRA%20pipeline.md).

## Engines

| Models | Trained with |
|---|---|
| SDXL family: Illustrious, NoobAI, Pony, merges such as Amanatsu | sd-scripts `sdxl_train_network.py`, a process of its own next to ComfyUI |
| Z-Image, Krea 2 | ComfyUI's training nodes, queued as a normal job |

ComfyUI's nodes burn SDXL LoRAs (they weight every noise level equally, see `kohya.py`) and cannot
train Anima in ComfyUI 0.46. Training bundles train with sd-scripts only.

## The sd-scripts install

`lib/kohya-setup.sh` runs before every SDXL training; it takes about 5 minutes the first time and only
checks afterwards.

- **Pinned to tag `v0.13.1`, commit `88ff6b5391e89822d0463df8769591273d0d28b1`** (the same pair is
  `kohya.SD_SCRIPTS`; a test keeps them equal). After cloning, the commit is checked; if the tag ever
  points elsewhere the run stops. Earlier versions cloned the `sd3` branch, which is frozen at v0.11.0
  and has neither `--run_control` nor the post-hoc EMA script (notes §8).
- **Stamps.** `/workspace/sd-scripts/.comfortable-version` and
  `/workspace/.comfortable/kohya/.comfortable-version` say what is installed. When the pin or the
  install recipe changes, the checkout is cloned again and the Python environment is rebuilt from
  scratch, because releases move their libraries by major versions (v0.11.0 to v0.13.1:
  transformers 4.54 to 5.17, diffusers 0.32 to 0.40, accelerate 1.6 to 1.15). An instance that still
  has the old `sd3` install has no stamp, so its next training replaces it.
- **Environment.** ComfyUI's own PyTorch build when it is 2.6 or later (sd-scripts v0.13 needs 2.6),
  otherwise `torch>=2.6` from the same CUDA index; sd-scripts' `requirements.txt`; and
  `lycoris-lora==4.1.3` for the LyCORIS networks (not in sd-scripts' requirements; if it fails to
  install, everything else still works).
- **Overrides** (environment of the dashboard): `KOHYA_REF` (another tag or branch; then the commit
  is only checked if `KOHYA_COMMIT` is set), `KOHYA_COMMIT`, `KOHYA_LYCORIS` (empty skips LyCORIS),
  `COMFY_PY`.

`GET /api/train` reports `defaults.sdxl.installed`: whether the pinned version is already there.

## A run

One sd-scripts run at a time; ComfyUI's models are unloaded first so the GPU is free.

```
/workspace/.comfortable/train/
  <run id>.log                      console output: errors, and progress before run control starts
  <run id>/
    dataset.toml                    the sd-scripts dataset file
    run.sh                          install check, training, then the post-hoc EMA merge
    sample_prompts.txt              copied from the bundle, when it has one
    <name>-step00000250.safetensors checkpoints, every save_every steps
    sample/                         sample pictures
    <name>_run/                     --run_control: status.json, events.jsonl, loss.jsonl, manifest.json, commands/
```

| State | Meaning |
|---|---|
| `running` | Installing, loading, training, paused, or merging the checkpoints; `note` says which |
| `done` | Finished: the LoRA moved to `models/loras/<name>.safetensors`, the EMA average to `models/loras/<name>-ema.safetensors` |
| `stopped` | Ended by the run-control `stop` command, which saves `<name>-step<N>.safetensors` and never the final file (notes §6); that step file is copied to `models/loras` |
| `failed` | The error from `status.json` (type and message) or the log's last lines |
| `cancelled` | Killed by `.../cancel`; nothing saved |

- **Progress** comes from `status.json` (step, maximum, average loss, `eta` in seconds), which
  sd-scripts rewrites about every 5 seconds, or from the log's `steps:` bar when that is further
  along. The `validation steps:` and `epoch validation steps:` bars never count (they used to show
  e.g. 3/4 during validation).
- **Finished means** `status.json` says `finished` and the final file exists. The process is the
  shell script, so a run survives a dashboard restart; the next `GET /api/train` finishes it.
- **The checkpoint pin is checked at the end too.** sd-scripts writes the SHA256 of the checkpoint it
  loaded into every LoRA (`ss_new_sd_model_hash`). For a pinned run, a LoRA naming another hash fails
  the run and stays in the run folder.
- **Provenance.** Every LoRA's `ss_training_comment` reads
  `comfortable id=<run id> bundle=<name> bundle_sha256=<...> manifest_sha256=<...> model_sha256=<...>`
  (the parts that apply).

## Run options

`POST /api/train/run` with `dataset` (a dashboard dataset) or `bundle` (a training bundle), plus:

| Option | Dataset run | Bundle run | Notes |
|---|---|---|---|
| `model` | | | A file in `models/checkpoints` (sub-folders allowed) |
| `model_sha256` | | | Pin: the full SHA256 of the checkpoint; refused if the file differs. Hashed once, then remembered by path, size and modification time |
| `name`, `trigger` | dataset name | bundle name | The LoRA gets a name nothing in `models/loras` has yet (`-v2` ...) |
| `steps` | 1000 | 1000 | 1-100000 |
| `views` | | | Length as views per picture (a picture with `num_repeats` 1 is seen that often): steps = views x samples per epoch / batch size, rounded up. Wins over `steps` |
| `batch_size` | 2 | 2 | 1-16 |
| `learning_rate` | 1e-4 | 1e-4 | |
| `network` | `lora` | `lora` | `lora` (`networks.lora`), `lokr` (`networks.lokr`), `loha` (`networks.loha`), `lycoris` (`lycoris.kohya`) |
| `rank` | 16 | 16 | Up to 128 for `lora`/`loha`; up to 10000 for `lokr`/`lycoris` (full-matrix LoKr needs 1024-10000; 100000 becomes an infinite alpha in fp16, notes §5) |
| `alpha` | rank / 2 | rank / 2 | Separate from rank |
| `network_args` | | | `lora`: `conv_dim`, `conv_alpha`. `lokr`: those plus `factor`, `use_tucker`. `loha`: `conv_dim`, `conv_alpha`, `use_tucker`. `lycoris`: `algo` (`lokr` by default, `locon`, `loha`), `conv_dim`, `conv_alpha`, `factor`, `use_tucker`, `full_matrix`, `decompose_both`. Booleans are passed only when true |
| `optimizer` | `AdamW` | `AdamW` | `AdamW8bit`, `Prodigy` (learning rate 1.0, the default for it; below 0.1 is refused; `--optimizer_args decouple=True weight_decay=0.01 use_bias_correction=True safeguard_warmup=True d_coef=1`), `Adafactor` (`scale_parameter=False relative_step=False warmup_init=False`, so our rate and scheduler stay), `Lion` (default rate 3e-5). A rate above 0.01 is refused for all but Prodigy |
| `lr_scheduler` | `cosine` | `cosine` | or `constant`, `constant_with_warmup`, `linear`, `cosine_with_restarts` (`lr_restarts`, default 3) |
| `lr_warmup` | min(100, steps / 20) steps | 0.05 | Below 1: a share of the steps |
| `max_token_length` | 75 | 225 | 75, 150 or 225. At 75 a long caption loses its fixed tail first (notes §2) |
| `save_every` | 0 (none) | 10% of the steps | Checkpoint interval in steps |
| `ema` | off | `sigma_rel` 0.2 | `true`, `false` or `{"sigma_rel": 0.1}`. Post-hoc EMA over the run's scheduled checkpoints in step order, after the run finishes; the final file only when no step file already holds the last step. Needs `save_every`. Not after a stop |
| `loss` | `min_snr` | `min_snr` | `min_snr` (`min_snr_gamma`, default 5), `debiased`, which leaves min-SNR out: given both, sd-scripts applies both (notes §7), or `none` |
| `noise_offset` | off | off | 0-0.2 |
| `network_dropout`, `scale_weight_norms` | off | off | `networks.lora` only (0-0.5, 0-10) |
| `network_weights` | | | Keep training a LoRA from `models/loras` (its network type and rank must match) |
| `checkpoints` | | | How many step checkpoints, evenly spread: sets `save_every` when that is not given; 0 also turns `ema` off |
| `sample_first` | off | off | Samples before the first step too (`--sample_at_first`) |
| `num_repeats`, `shuffle_caption`, `keep_tokens`, `caption_tag_dropout_rate`, `caption_dropout_rate`, `flip_aug` | | | Dataset runs only: the subset's caption options, and mirroring (allowed here, never in a bundle). `views` counts repeats |
| `sample_prompts` | | | Dataset runs only: one prompt per line; lines without `--w/--h/--s/--l/--d` get the run's size, 28 steps, CFG 6, seed 1234 |
| `resolution` | 1024 | | Dataset runs: the training size, 512-2048 |
| `validate_every` | | `save_every` or 200 | Validation loss every N steps, when the bundle has a validation block. sd-scripts also validates at every epoch end |
| `sample_every` | 0 | 0 | Sample pictures every N steps from the bundle's prompts |
| `gradient_checkpointing` | true | true | |
| `text_encoder`, `text_encoder_lr` | off | off | Train both text encoders too: `text_encoder: true` at 2e-5 (the Yue v2 run's rate), or `text_encoder_lr` for another rate. The UNet keeps `learning_rate` |
| `seed` | from the clock | from the clock | |
| `prediction` | | | `epsilon` or `v` (the older `v_pred: true/false` still works); see below |
| `bundle_sha256`, `manifest_sha256` | | pins | Refused if the bundle or its manifest differs |
| `general`, `subsets`, `validation` | | | Changes for this run only: `general` (caption options for every subset), `subsets` (`{name: options}`; `num_repeats: 0` leaves a subset out), `validation: false` |

Always the same: UNet only unless `text_encoder` is on, bf16 with fp16 files, SDPA, latents cached in memory (nothing is written
into the dataset), text-encoder outputs not cached (with caching, shuffling or tag dropout would stop
the run with an error, notes §1), `flip_aug` off, buckets in the pictures' own shape and never
enlarged (`bucket_no_upscale`; `min/max_bucket_reso` would be ignored with it, so they are not
written, notes §7), `--run_control` on.

### v-prediction

Decided in this order and recorded in the run as `prediction: {type, zsnr, basis}`:

1. A checkpoint known by its SHA256 is epsilon: Amanatsu (Illustrious) v1.1
   `0842c2a1d8b8982d042169a8646fe675c4be7ff3374d5b32c775beda71ded935` and v2
   `190dec1694ad327926c2d867a3fda5ecf8fbcfcd76a11d5ac2803ada9a7fab80`. A request for v-prediction
   on either is refused.
2. The request's `prediction` (or `v_pred`).
3. The checkpoint's header: a `v_pred` key means v-prediction (ComfyUI switches on the same key), a
   `ztsnr` key adds zero terminal SNR; `modelspec.prediction_type` in the metadata also counts.
4. "vpred" in the file name (not the folder), only for runs that did not pin the checkpoint, and only
   after hashing the file shows it is not one of the known ones.
5. Otherwise epsilon.

## The Train screen

A dataset page offers presets by what the LoRA should learn (`trainer.PRESETS`: character, art style, outfit
or object, hands-off Prodigy, quick test; community starting points, not measured here) and every option
above in groups under the model and length. The form is kept per dataset in the browser, and "Train again"
on a run puts that run's `settings` back into it. Each sd-scripts run opens into its details: Save now,
Pause/Resume, Stop and keep, Sample now (a prompt or the run's own), the loss curve and the pictures with the
highest average loss (`kohya.loss_summary`, from `loss.jsonl`), samples by step, and the step checkpoints,
each of which `POST /api/train/runs/<id>/publish {"file"}` copies into `models/loras` as
`<name>-step<N>.safetensors`.

Datasets: pictures may come with their `.txt` captions (picked together, or one zip streamed to
`POST /api/train/datasets/<name>/import`), `GET .../zip` gives pictures and captions back as one zip, and
`POST .../captions/edit` adds tags to every caption or swaps or removes one tag. Each picture's size is listed,
and pictures under 512 pixels on a side are flagged.

## Training bundles

The LoRA pipeline's datasets: several subsets with their own repeats, resolution and caption
options, loss masks in the alpha channel, a validation set that is never trained on, sample prompts
and the pipeline's manifest, uploaded as one zip or tar and kept byte for byte.

```
yue-v4.zip                      (may also be wrapped in one top folder)
  bundle.json
  manifest.json                 the pipeline's manifest, any JSON; its SHA256 is recorded
  sample_prompts.txt            optional: sd-scripts' prompt file
  full/       r0001.png  r0001.txt  ...
  closeups/   ...
  others/     ...
  val/        ...
```

### bundle.json

```json
{
  "schema": "comfortable.train-bundle/1",
  "trigger": "yue",
  "caption_extension": ".txt",
  "general": {"shuffle_caption": true, "keep_tokens_separator": "|||", "caption_tag_dropout_rate": 0.2},
  "subsets": [
    {"name": "full", "image_dir": "full", "num_repeats": 1, "resolution": 1024, "alpha_mask": true},
    {"name": "closeups", "image_dir": "closeups", "num_repeats": 2, "resolution": 1024, "alpha_mask": true,
     "caption_tag_dropout_rate": 0.1},
    {"name": "others", "image_dir": "others", "num_repeats": 1}
  ],
  "validation": {"validation_seed": 1234, "subsets": [{"image_dir": "val", "alpha_mask": true}]},
  "sample_prompts": "sample_prompts.txt",
  "manifest": "manifest.json"
}
```

Subset options use sd-scripts' own names: `num_repeats`, `shuffle_caption`, `keep_tokens_separator`,
`keep_tokens`, `caption_tag_dropout_rate`, `caption_dropout_rate`, `alpha_mask`, and
`custom_attributes: {"diff_output_preservation": true}` (per subset: the base model's own prediction
becomes the target for those pictures; undocumented in sd-scripts, a pilot arm, notes §4), plus
`name`, `image_dir` (a folder in the bundle) and `resolution` (a number or `[width, height]`, default
1024). `general` holds options for every subset (not `custom_attributes`). Any other key is an error,
so a typo never trains silently with a default.

Refused, with the reason in the error:

| Key | Why |
|---|---|
| `is_reg` | It always balances regularisation pictures to about half of all samples, whatever `num_repeats` says; a share such as 15% of other heroes is a normal subset sized with `num_repeats` (notes §4) |
| `validation_split` on a subset | sd-scripts' schema rejects it ("extra keys not allowed", checked), and a split of the training folder overlaps training unless seeded (notes §6); use the validation block |
| `flip_aug` | Characters are not mirror images |
| `conditioning_data_dir` | Mask images need `--masked_loss`, a dataset block of their own and lose validation (notes §3); put the mask in the alpha channel |
| `metadata_file` | Fine-tuning subsets are not supported |
| the same `image_dir` twice | sd-scripts ignores the second subset (notes §7) |

### Checks on upload

The whole list of problems comes back at once; nothing is stored unless all pass.

- Every subset folder exists and holds pictures directly (sd-scripts does not look into sub-folders):
  `.png .jpg .jpeg .webp .bmp` in lower or upper case. Mixed case such as `.Png` is refused, since
  sd-scripts would skip those pictures.
- Every picture opens in Pillow and has a caption file whose first line (the only line sd-scripts
  reads) is not empty (an empty caption file stops sd-scripts); captions are UTF-8 without a
  byte-order mark (it would become part of the first tag).
- `|||` rules, from sd-scripts' caption processing (notes §2): a caption containing the separator
  needs `shuffle_caption` or `caption_tag_dropout_rate` on its subset, or the separator reaches the
  text encoder as text; a caption containing `|||` needs `keep_tokens_separator` set; with shuffling
  or dropout on, every caption needs the separator, or it is shuffled whole with its trigger (unless
  the subset sets `keep_tokens`); more than two separators are refused (the rest would stay as text).
  The same checks run again when a run's overrides change these options. Put the rating tag in the
  fixed head or after a second `|||`, or tag dropout can drop it.
- `sample_prompts` and `manifest` files exist when named.
- Warning only: `alpha_mask` on a subset whose pictures have no alpha channel (they count fully).

About masks: transparent pixels give no loss, grey ones partial loss. The RGB under transparent pixels
still goes into the VAE, so render a plain background under the alpha. The masked loss is averaged
over the whole picture, so a picture whose mask covers 10% of it gives about 10% of the gradient
(notes §3); raise its subset's repeats or frame the item larger.

### Hashes

- `bundle_sha256`: SHA256 of the UTF-8 text made of one line `<path>\t<sha256 of the file>\n` per
  file, sorted by path, paths relative to the bundle's top with `/`. Files and folders whose name
  starts with `.` and the `__MACOSX`, `Thumbs.db` and `desktop.ini` that archivers add are left out
  (and not stored). The pipeline can compute it before uploading.
- `manifest_sha256`: SHA256 of the manifest file's bytes.
- Before every run the stored files are hashed again; a changed, added or missing file refuses the
  run. A run's `bundle_sha256` / `manifest_sha256` pins must match, so a run trains only on the
  approved data. Both hashes go into the run record and the LoRA's `ss_training_comment`.

### Review before training

The phone hub's Review screen (`tools/lora_review.py`, routes `/hub/review/*`) is where a person
approves a dataset on the PC before it is uploaded. It reads a pipeline folder (`dataset/` in this
bundle layout plus `captions.jsonl`, and the renderer's `raw/<block>/<name>/` when there) and never
changes it:

- Every keep / reject / undecided and every caption edit is one line appended to
  `review/events.jsonl`; the last line per picture wins. Edits may change the middle (droppable)
  part of the caption; changing a fixed part needs the explicit unlock and is logged as such.
- **Approve** builds the bundle with the decisions applied (rejected pictures and their files left
  out, edited captions in place of their `.txt`, `manifest.json` with a `review` block and the
  counts), computes `bundle_sha256` the same way as above, writes `<name>-approved.zip` next to
  `dataset/`, checks the zip against that hash and records both hashes in `review/approval.json`
  and the log. Undecided pictures are kept.
- The screen shows the approval as out of date as soon as a decision or a file changes the hash.
  Upload the approved zip and start the run with `bundle_sha256` set to the approved hash: the
  trainer then refuses anything else.

### Upload

On the Train screen: **Upload a bundle (.zip)** under *Bundles from the LoRA pipeline*. The name comes from the
file (`aoi-aov-mine.zip` or `aoi-aov-mine-approved.zip` -> `aoi-aov-mine`). **Train** on a bundle starts it with
the pipeline's settings (`trainer.PIPELINE`, the same as rig2lora's `instance/train_all.py`): 20 views per
picture, rank 32 / alpha 16, conv 16 / 8, lr 2e-4, batch 4, AdamW8bit, cosine, 5% warm-up, 225 tokens, a
checkpoint every 250 steps, post-hoc EMA 0.2, min-SNR. The checkpoint is pinned by SHA256 only when it is the
pipeline's (`amanatsuIllustrious_v11.safetensors`). A finished run's **Card** button opens the LoRA's card
(thumbnail and default prompt). From a script:

```bash
curl --data-binary @yue-v4.zip -H "Content-Type: application/zip" http://<dashboard>/api/train/bundles/yue-v4
curl -F file=@yue-v4.zip http://<dashboard>/api/train/bundles/yue-v4
```

The body is streamed to disk (the phone hub streams `/api/*` bodies through too). Limits: 16 GB
archive, 32 GB unpacked, 100,000 files; links and devices are refused, as are paths leaving the
bundle. Stored in `/workspace/.comfortable/train-bundles/<name>/`, with
`.comfortable-bundle.json` beside the files (hashes, counts, picture sizes, warnings, the plan). A
name holds one content: the same content again returns `"unchanged": true`, other content is a 409.
Delete a bundle to reuse its name; a bundle a running training uses cannot be deleted.

### The dataset file it becomes

Training subsets are grouped into one `[[datasets]]` block per resolution (resolution and batches
are per block in sd-scripts); each validation resolution gets a block of its own with
`validation_split = 1.0` and `validation_seed`, so all its pictures are validation pictures and none
is trained on (checked by building the datasets with sd-scripts). For the example above, at batch 4:

```toml
[general]
enable_bucket = true
bucket_no_upscale = true
flip_aug = false
caption_extension = ".txt"
shuffle_caption = true
keep_tokens_separator = "|||"
caption_tag_dropout_rate = 0.2

[[datasets]]
resolution = 1024
batch_size = 4

  [[datasets.subsets]]
  image_dir = "/workspace/.comfortable/train-bundles/yue-v4/full"
  num_repeats = 1
  alpha_mask = true

  [[datasets.subsets]]
  image_dir = "/workspace/.comfortable/train-bundles/yue-v4/closeups"
  num_repeats = 2
  alpha_mask = true
  caption_tag_dropout_rate = 0.1

  [[datasets.subsets]]
  image_dir = "/workspace/.comfortable/train-bundles/yue-v4/others"
  num_repeats = 1

[[datasets]]
resolution = 1024
batch_size = 4
validation_split = 1.0
validation_seed = 1234

  [[datasets.subsets]]
  image_dir = "/workspace/.comfortable/train-bundles/yue-v4/val"
  alpha_mask = true
```

The run record's `plan` lists per subset its pictures, repeats, samples and share of an epoch, and
the samples and approximate steps per epoch (each batch comes from one bucket, so a few more in
practice).

### Sample prompts

sd-scripts' prompt file (`--w`, `--h`, `--d` seed, `--l` CFG, `--s` steps, `--n` negative; one per
line), sampled with Euler a. A prompt with `--s 0` is reserved: never sampled on schedule, but
available to the `sample` command by its index (notes §6). With `sample_every` the others are sampled
every N steps into the run's `sample/` folder.

## Auto-tag

A Train-screen dataset can be captioned by the WD tagger (`autotag.py`, `lib/wd_tagger.py`): SmilingWolf's
`wd-eva02-large-tagger-v3` (another v3 model with `TAGGER_REPO`). It runs on the CPU with ONNX Runtime in an
environment of its own (`lib/tagger-setup.sh` into `/workspace/.comfortable/tagger`, about half a minute the first
time), so it never takes the GPU from a generation or a training; the model (about 1.2 GB) is downloaded once into
`/workspace/.comfortable/tagger-models`. Pictures are prepared as in the model's own demo (onto white, padded to a
square, 448 px, BGR).

- Each caption is written as its picture is tagged: `trigger, tag, tag, ...`, best first, underscores as spaces
  (kaomoji kept). Modes: `replace` (the trigger word and the tags), `add` (tags the caption lacks go after it),
  `empty` (only empty captions).
- Threshold 0.35 for general tags; character tags (names of existing characters) only with `characters`, at
  0.85. Rating tags are never written. `leave_out` tags are never written.
- The screen lists every tag with the number of pictures that have it; a click takes it out of every caption
  (`/tags/remove`) and adds it to *Never write these*. What is always true of the character (hair and eye colour,
  a fixed outfit piece) belongs to the trigger word; what changes from picture to picture stays in the captions.
- One tagging job at a time for the whole dashboard; a stopped job keeps the captions it wrote.

## Run control

| Route | What |
|---|---|
| `GET /api/train/runs/<id>` | The run with its live `status.json`, last 50 events, command results, files and the end of its log |
| `POST /api/train/runs/<id>/command` | `{"command": "sample", "prompts": [...], "indices": [0], "overrides": {"seed": 5}}`, `save`, `stop` (`save` true and `save_state` false by default), `pause` (frees the GPU memory), `resume` |
| `GET /api/train/runs/<id>/files/<path>` | Any file of the run's folder: step checkpoints, `sample/...png`, `<name>_run/loss.jsonl` (the loss of every picture at every step) |
| `POST /api/train/runs/<id>/cancel` | Kill now; nothing is saved |
| `POST /api/train/runs/<id>/forget` | Off the list; `{"delete_files": true}` also deletes its folder and log (the LoRAs in `models/loras` stay) |

A command is a file sd-scripts reads after its next optimizer step; its result appears in
`status.last_command` and in the run's command results. Commands are refused until sd-scripts has
written `status.json` (while it installs or loads the model), since it expires every command that was
waiting before its run control started.

## Routes

| Route | What |
|---|---|
| `GET /api/train` | Datasets, bundles, runs (open ones brought up to date), defaults, the pipeline's run settings (`pipeline`) |
| `GET /api/train/bundles`, `POST /api/train/bundles/<name>`, `GET/DELETE /api/train/bundles/<name>` | Training bundles |
| `POST /api/train/run` | Start a run (options above) |
| `GET /api/train/runs/<id>`, `POST .../command`, `GET .../files/<path>`, `POST .../cancel`, `POST .../forget` | A run |
| `POST /api/train/datasets`, `POST /api/train/datasets/<name>/pictures`, `PUT .../caption`, `POST .../delete`, `DELETE .../<name>` | Dashboard datasets (pictures sized on upload, flattened onto white) |
| `POST /api/train/datasets/<name>/autotag`, `GET .../autotag`, `POST .../autotag/stop` | Auto-tag: `{mode, trigger, leave_out, threshold, characters, character_threshold, files}`; GET for progress (`done`, `total`, `note`, `failed`) |
| `POST /api/train/datasets/<name>/tags/remove` | `{"tags": [...]}` out of every caption |

## How this was checked

- `tests/test_autotag.py` (offline): caption modes, tag removal, a whole tagging job with a stand-in
  tagger, and the worker's picture preparation and tag picking. Not yet run against the real model.
- `tests/test_kohya.py` (offline, in CI): the option whitelist, commands, dataset files, caption
  rules, bundles (byte-for-byte storage, hash, retries, refusals, tar and zip), run states from
  `status.json`, the EMA command, pins, v-prediction and the installer's pin.
- With an sd-scripts v0.13.1 checkout and its Python, the same file also runs sd-scripts' own
  config test on the generated files:
  `SD_SCRIPTS_DIR=<checkout> SD_SCRIPTS_PYTHON=<python> python -m unittest tests/test_kohya.py`.
  It accepts them and refuses a per-subset `validation_split` with "extra keys not allowed".
- On 2026-11-26, on a CPU with sd-scripts v0.13.1 (commit 88ff6b5; PyTorch 2.15 CPU, transformers
  5.17, diffusers 0.40, accelerate 1.15): the generated bundle file built the intended datasets (one
  block per resolution, repeats, alpha masks, inherited caption options, `diff_output_preservation`;
  the validation block's pictures all in validation and none in training); sd-scripts'
  `RunController` executed the dashboard's command files and wrote the `status.json` the dashboard
  reads, and a stopped run ended as `stopped`; `networks/lora_post_hoc_ema.py` ran with the
  dashboard's command (fp16 kept, the checkpoint hash kept in the metadata); `lycoris-lora` 4.1.3
  installed and imported beside it.
- Not checked yet, needs a GPU instance: a whole training through `run.sh`, the reinstall over an old
  `sd3` install, `AdamW8bit` (bitsandbytes) on an RTX 5090, LyCORIS training with transformers 5,
  and ComfyUI loading LoKr files without "lora key not loaded" warnings.
