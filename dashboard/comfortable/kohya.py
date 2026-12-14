"""SDXL-family LoRA training with kohya's sd-scripts, run as its own process next to ComfyUI.

Why not ComfyUI's training nodes here (measured on an RTX 5090, ComfyUI 0.46, 2026-11-22): they compare
the model's predicted clean picture with the real one at every noise level with equal weight. For
SDXL-type models (noise up to sigma 14.6) the noisiest steps then outweigh everything else by a factor
of hundreds, and the LoRA comes out burnt: garbage at strength 1, nothing learned at 0.5. sd-scripts
trains the noise prediction with min-SNR weighting, the way SDXL LoRAs are normally made.

A run is `accelerate launch sdxl_train_network.py` in sd-scripts' own Python environment
(lib/kohya-setup.sh installs sd-scripts v0.13.1 on first use, about 5 minutes, and again whenever the pin
changes). Every run has its own folder, RUN_DIR/<run id>/: the dataset file, the sample prompts, the step
checkpoints, the sample pictures and `<name>_run/`, where sd-scripts' `--run_control` keeps status.json
(state, step, loss, ETA), events.jsonl, loss.jsonl (the loss of every picture) and commands/ (sample,
save, stop, pause, resume). Progress and the end state come from status.json; the console log
(RUN_DIR/<run id>.log) is the fallback and holds the error text. When the training finishes, the LoRA,
and its post-hoc EMA average when asked for, move into models/loras. The process runs on its own, so a
run survives a dashboard restart.

Two kinds of data become an sd-scripts dataset file here: a dashboard dataset (one folder, one subset)
and a training bundle (bundles.py: subsets with their own repeats, resolution and caption options,
alpha-channel loss masks, a separate validation block, sample prompts). Everything a request may set is
whitelisted; what sd-scripts v0.13.1 would silently get wrong (read in its source, see
research_notes/Automatic character LoRA pipeline/08_verify_sd_scripts.md) is refused with the reason.
"""
import asyncio
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import signal
import struct
import time
from pathlib import Path

from . import config
from .util import log

VENV = config.DATA_DIR / "kohya"
SCRIPTS = config.WORKSPACE / "sd-scripts"
RUN_DIR = config.DATA_DIR / "train"
SETUP = Path(__file__).resolve().parents[2] / "lib" / "kohya-setup.sh"
SD_SCRIPTS = ("v0.13.1", "88ff6b5391e89822d0463df8769591273d0d28b1")  # tag and commit; lib/kohya-setup.sh pins the same
DEFAULTS = {"steps": 1000, "rank": 16, "learning_rate": 1e-4, "batch_size": 2, "resolution": 1024}
_procs = {}  # run id -> asyncio process (this dashboard's lifetime)
# The training bar only ("steps:  12%|#  | 120/1000 [03:10<22:00, 1.58s/it, avr_loss=0.0417]"): not the latent-caching
# bar, and not sd-scripts' "validation steps:" / "epoch validation steps:" bars, which would read e.g. 3/4.
_STEP = re.compile(r"(?<!validation )steps:[^\n]*?(\d+)/(\d+) \[(?:[^\]]*?avr_loss=([0-9.]+))?[^\]]*\]")

# Checkpoints known by the SHA256 of the whole file (sd-scripts writes the same hash into every LoRA as
# ss_new_sd_model_hash). Their prediction type is settled: no request or file-name guess can change it.
KNOWN_MODELS = {
    "0842c2a1d8b8982d042169a8646fe675c4be7ff3374d5b32c775beda71ded935": ("Amanatsu (Illustrious) v1.1", "epsilon"),
    "190dec1694ad327926c2d867a3fda5ecf8fbcfcd76a11d5ac2803ada9a7fab80": ("Amanatsu (Illustrious) v2", "epsilon"),
}
# Network types a run may ask for: sd-scripts module, the network_args it may set (type, or the allowed
# values), and the largest network_dim (LoKr's full-matrix arm needs 1024-10000; 100000 gives an infinite
# alpha in fp16). LyCORIS comes from lycoris-lora 4.1.3, installed next to sd-scripts.
NETWORKS = {
    "lora": ("networks.lora", {"conv_dim": int, "conv_alpha": float}, 128),
    "lokr": ("networks.lokr", {"conv_dim": int, "conv_alpha": float, "factor": int, "use_tucker": bool}, 10000),
    "loha": ("networks.loha", {"conv_dim": int, "conv_alpha": float, "use_tucker": bool}, 128),
    "lycoris": ("lycoris.kohya", {"algo": ("lokr", "locon", "loha"), "conv_dim": int, "conv_alpha": float, "factor": int,
                                  "use_tucker": bool, "full_matrix": bool, "decompose_both": bool}, 10000),
}
OPTIMIZERS = ("AdamW", "AdamW8bit", "Prodigy", "Adafactor", "Lion")
# What each optimizer gets in --optimizer_args (sd-scripts v0.13.1 library/optimizer.py; the packages are in its
# requirements.txt). Prodigy finds its own step size: the learning rate is a multiplier, 1.0. Adafactor with
# relative_step off keeps our learning rate and scheduler (on, sd-scripts swaps in its own schedule).
OPTIMIZER_ARGS = {"Prodigy": ("decouple=True", "weight_decay=0.01", "use_bias_correction=True", "safeguard_warmup=True", "d_coef=1"),
                  "Adafactor": ("scale_parameter=False", "relative_step=False", "warmup_init=False")}
OPTIMIZER_LR = {"Prodigy": 1.0, "Lion": 3e-5}  # the usual learning rate when none is given (Lion: about a third of AdamW's)
SCHEDULERS = ("cosine", "constant", "constant_with_warmup", "linear", "cosine_with_restarts")
COMMANDS = ("sample", "save", "stop", "pause", "resume")
ENDED = ("finished", "stopped", "failed", "interrupted", "aborted")  # status.json states after the process ends

# What a bundle (or a run's overrides) may set on a subset, in sd-scripts' own names.
SUBSET_OPTIONS = {"num_repeats": int, "shuffle_caption": bool, "keep_tokens": int, "keep_tokens_separator": str,
                  "caption_tag_dropout_rate": float, "caption_dropout_rate": float, "alpha_mask": bool,
                  "custom_attributes": dict}
CUSTOM_ATTRIBUTES = ("diff_output_preservation",)  # per subset: the base model's own prediction is the target
REFUSED = {
    "is_reg": "is_reg always balances regularisation pictures to about half of all samples, whatever num_repeats "
              "says: make them a normal subset and size its share with num_repeats",
    "validation_split": "sd-scripts rejects validation_split on a subset, and a split of the training pictures "
                        "overlaps them: put validation pictures in the bundle's validation block",
    "validation_seed": "the validation block sets validation_seed",
    "flip_aug": "flip_aug stays off: characters are not mirror images (accessories, partings, one-sided outfits)",
    "conditioning_data_dir": "mask images are not supported: put the loss mask in the picture's alpha channel and "
                             "set alpha_mask (grey = partial weight)",
    "metadata_file": "fine-tuning (metadata) subsets are not supported here",
}
CAPTION_EXTS = (".txt", ".caption")
SD_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp")  # what sd-scripts globs, in lower or upper case only


def ready():
    """sd-scripts at the pinned version and its environment are installed."""
    try:
        code = (SCRIPTS / ".comfortable-version").read_text(encoding="utf-8").split()
        env = (VENV / ".comfortable-version").read_text(encoding="utf-8").split()
    except OSError:
        return False
    return (VENV / "bin" / "accelerate").is_file() and code[:2] == list(SD_SCRIPTS) and env[:2] == list(SD_SCRIPTS)


# ---- small helpers ---------------------------------------------------------------------------------------
def _num(v):
    """A number as sd-scripts reads it: 8 not 8.0, 0.0001 not 1e-04."""
    v = float(v)
    return str(int(v)) if v.is_integer() else repr(v)


def _clamp(value, kind, lo, hi):
    return max(lo, min(hi, kind(value)))


def _pick(value, allowed, default, what):
    if value in (None, ""):
        return default
    for a in allowed:
        if str(value).lower() == a.lower():
            return a
    raise ValueError(f"{what} is one of {', '.join(allowed)}, not {value!r}")


def _toml_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v) if not v.is_integer() else f"{v:.1f}"  # sd-scripts types some keys as float: 1 is refused, 1.0 is not
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_toml_value(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{k} = {_toml_value(x)}" for k, x in v.items()) + " }"
    s = str(v)
    return '"' + "".join(c if c not in '"\\' and ord(c) >= 32 else ("\\" + c if c in '"\\' else f"\\u{ord(c):04x}") for c in s) + '"'


def _toml_table(header, values, indent=""):
    lines = [f"{indent}{header}"] if header else []
    lines += [f"{indent}{k} = {_toml_value(v)}" for k, v in values.items() if v is not None]
    return lines


def safetensors_header(path, limit=64 * 1024 * 1024):
    """The JSON header of a .safetensors file (tensor names, and "__metadata__"); {} when unreadable."""
    try:
        with open(path, "rb") as f:
            n = struct.unpack("<Q", f.read(8))[0]
            return json.loads(f.read(n)) if 0 < n <= limit else {}
    except (OSError, ValueError, struct.error):
        return {}


def lora_metadata(path):
    return safetensors_header(path).get("__metadata__") or {}


def file_sha256(path, cache_file=None):
    """SHA256 of a whole file, as sd-scripts and Civitai compute it. Remembered per path, size and modification
    time, since a 7 GB checkpoint takes a while; the LoRA's own ss_new_sd_model_hash is checked again at the end."""
    path = Path(path)
    cache_file = cache_file or RUN_DIR / "hashes.json"
    st = path.stat()
    key = f"{path}|{st.st_size}|{st.st_mtime_ns}"
    try:
        cache = json.loads(cache_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    if key in cache:
        return cache[key]
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    cache = {k: v for k, v in cache.items() if not k.startswith(f"{path}|")}
    cache[key] = h.hexdigest()
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps(cache, indent=1), encoding="utf-8")
    return cache[key]


def sha256_pin(value, what="model_sha256"):
    """A full 64-character SHA256 from a request, lower case, or None."""
    if value in (None, ""):
        return None
    v = str(value).strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", v):
        raise ValueError(f"{what} must be the full 64-character SHA256")
    return v


def prediction(model_path, req, sha256=None, pinned=False):
    """How the checkpoint predicts: {"type": "epsilon" | "v", "zsnr": bool, "basis": why}.

    In order: a checkpoint known by its hash (the Amanatsu files are epsilon, and a request saying otherwise is
    refused); the request ("prediction", or the older "v_pred" switch); the file's own header (ComfyUI switches
    to v-prediction on a `v_pred` key, and so does this); a guess from the file name, never for a run that
    pinned the checkpoint by SHA256 and never for a known file (the guess hashes the file first); epsilon, the
    SDXL default."""
    asked = req.get("prediction")
    if asked in (None, "") and req.get("v_pred") is not None:
        asked = "v" if req.get("v_pred") else "epsilon"
    if asked not in (None, "", "epsilon", "v"):
        raise ValueError("prediction is 'epsilon' or 'v'")

    def known(digest):
        name, kind = KNOWN_MODELS[digest]
        if asked == "v":
            raise ValueError(f"{name} is an epsilon model: a v-prediction LoRA trained on it would not work")
        return {"type": kind, "zsnr": False, "basis": f"known checkpoint: {name}"}

    if (sha256 or "").lower() in KNOWN_MODELS:
        return known(sha256.lower())
    if asked:
        return {"type": asked, "zsnr": asked == "v", "basis": "set by the request"}
    head = safetensors_header(model_path)
    if "v_pred" in head:
        return {"type": "v", "zsnr": "ztsnr" in head, "basis": "the checkpoint has a v_pred key"}
    kind = str((head.get("__metadata__") or {}).get("modelspec.prediction_type") or "").lower()
    if kind in ("v", "epsilon"):
        return {"type": kind, "zsnr": False, "basis": f"the checkpoint's metadata says {kind}"}
    if not pinned and re.search(r"v[-_ ]?pred", Path(str(model_path)).name, re.I):
        digest = (sha256 or file_sha256(model_path)).lower()
        if digest in KNOWN_MODELS:
            return known(digest)
        return {"type": "v", "zsnr": True, "basis": "guessed from the file name"}
    return {"type": "epsilon", "zsnr": False, "basis": "no v_pred key in the checkpoint"}


# ---- what a run trains with ------------------------------------------------------------------------------
def network_args(network, args):
    """The whitelisted network_args of a network type, checked; booleans are only passed when true (LyCORIS
    reads some of them with plain truthiness, so "false" would switch them on)."""
    allowed = NETWORKS[network][1]
    out = {}
    for k, v in (args or {}).items():
        kind = allowed.get(k)
        if kind is None:
            raise ValueError(f"network_args for {network} may set {', '.join(allowed)}; not {k}")
        if isinstance(kind, tuple):
            out[k] = _pick(v, kind, None, f"network_args {k}")
        elif kind is bool:
            if v not in (True, False):
                raise ValueError(f"network_args {k} is true or false")
            if v:
                out[k] = True
        elif kind is int:
            out[k] = _clamp(v, int, -1 if k == "factor" else 1, 10000)
        else:
            out[k] = _clamp(v, float, 0.0001, 10000)
    if network == "lycoris":
        out.setdefault("algo", "lokr")
    return out


def train_options(req, bundle=False):
    """Everything a run may set, checked, with its defaults. A pipeline (bundle) run defaults to the report's
    fixed settings: 225-token captions, 5% warm-up, a checkpoint every 10% of the steps and the post-hoc EMA."""
    d = DEFAULTS
    o = {"steps": _clamp(req.get("steps") or d["steps"], int, 1, 100000),
         "batch_size": _clamp(req.get("batch_size") or d["batch_size"], int, 1, 16)}
    o["optimizer"] = _pick(req.get("optimizer"), OPTIMIZERS, "AdamW", "optimizer")
    o["learning_rate"] = _clamp(req.get("learning_rate") or OPTIMIZER_LR.get(o["optimizer"], d["learning_rate"]), float, 1e-7, 10.0)
    if o["optimizer"] == "Prodigy" and o["learning_rate"] < 0.1:
        raise ValueError("Prodigy sets its own step size: give it learning rate 1.0 (0.5-2 makes it slower or faster), not "
                         f"{o['learning_rate']}")
    if o["optimizer"] != "Prodigy" and o["learning_rate"] > 0.01:
        raise ValueError(f"A learning rate of {o['learning_rate']} would wreck the LoRA: the usual is 0.0001 (Prodigy alone takes 1.0)")
    o["network"] = _pick(req.get("network"), tuple(NETWORKS), "lora", "network")
    o["rank"] = _clamp(req.get("rank") or d["rank"], int, 1, NETWORKS[o["network"]][2])
    alpha = req.get("alpha", req.get("network_alpha"))
    o["alpha"] = max(1, o["rank"] // 2) if alpha in (None, "") else _clamp(alpha, float, 0.0001, 100000)
    o["network_args"] = network_args(o["network"], req.get("network_args"))
    o["lr_scheduler"] = _pick(req.get("lr_scheduler"), SCHEDULERS, "cosine", "lr_scheduler")
    o["lr_restarts"] = _clamp(req.get("lr_restarts") or 3, int, 1, 20) if o["lr_scheduler"] == "cosine_with_restarts" else None
    warm = req.get("lr_warmup")
    if warm in (None, ""):
        o["lr_warmup"] = 0.05 if bundle else min(100, o["steps"] // 20)
    else:
        o["lr_warmup"] = float(warm) if 0 <= float(warm) < 1 else _clamp(warm, int, 0, o["steps"])
    tokens = req.get("max_token_length", 225 if bundle else None)
    if tokens not in (None, "", 75, 150, 225):
        raise ValueError("max_token_length is 75, 150 or 225")
    o["max_token_length"] = None if tokens in (None, "", 75) else int(tokens)
    save = req.get("save_every")
    o["save_every"] = (max(1, round(o["steps"] / 10)) if bundle else 0) if save in (None, "") else _clamp(save, int, 0, o["steps"])
    ema = req.get("ema", bundle)
    sigma = ema.get("sigma_rel", 0.2) if isinstance(ema, dict) else 0.2
    o["ema"] = _clamp(sigma, float, 0.01, 1.0) if ema and o["save_every"] else None
    o["loss"] = _pick(req.get("loss"), ("min_snr", "debiased", "none"), "min_snr", "loss")
    o["min_snr_gamma"] = _clamp(req.get("min_snr_gamma") or 5, float, 0.1, 20)
    o["validate_every"] = _clamp(req.get("validate_every") or o["save_every"] or 200, int, 1, o["steps"])
    o["sample_every"] = _clamp(req.get("sample_every") or 0, int, 0, o["steps"])
    o["gradient_checkpointing"] = req.get("gradient_checkpointing", True) is not False
    # Text encoders too (both of SDXL's, one rate): off unless asked. `text_encoder: true` trains them at 2e-5,
    # the rate of the Yue v2 run that scored best on small details on Amanatsu v2 (report, addendum);
    # `text_encoder_lr` sets another rate and turns them on.
    te_lr, te = req.get("text_encoder_lr"), req.get("text_encoder")
    if te_lr not in (None, "", 0):
        o["text_encoder_lr"] = _clamp(te_lr, float, 1e-8, 1.0)
    elif te is True:
        o["text_encoder_lr"] = 2e-5
    elif te not in (None, False):
        raise ValueError("text_encoder is true or false")
    else:
        o["text_encoder_lr"] = None
    if o["text_encoder_lr"] and o["optimizer"] == "Prodigy":
        o["text_encoder_lr"] = o["learning_rate"]  # Prodigy only uses the first group's rate: give both the same
    # Against overfitting and for contrast; off unless asked. Dropout and the norm cap are networks.lora features.
    o["noise_offset"] = _clamp(req["noise_offset"], float, 0.0, 0.2) if req.get("noise_offset") else None
    for key, hi in (("network_dropout", 0.5), ("scale_weight_norms", 10.0)):
        o[key] = _clamp(req[key], float, 0.0, hi) if req.get(key) else None
        if o[key] and o["network"] != "lora":
            raise ValueError(f"{key} works with network lora only")
    o["sample_first"] = req.get("sample_first") is True
    o["seed"] = _clamp(req.get("seed") or int(time.time()) % 2 ** 31, int, 0, 2 ** 31 - 1)
    return o


def command(model_path, toml_path, out_dir, name, o, *, pred=None, sample_prompts=None, validation=False, comment=None,
            network_weights=None):
    """The training command: UNet only (or the text encoders too, at their own rate, when `text_encoder_lr` is
    set), cached latents, bf16, SDPA, min-SNR 5 (or debiased estimation, never both), with run control on, from
    the checked options `o` (train_options)."""
    pred = pred or {"type": "epsilon", "zsnr": False}
    warm = o["lr_warmup"]
    cmd = [str(VENV / "bin" / "accelerate"), "launch", "--num_cpu_threads_per_process", "4", "sdxl_train_network.py",
           "--pretrained_model_name_or_path", str(model_path), "--dataset_config", str(toml_path),
           "--output_dir", str(out_dir), "--output_name", name, "--save_model_as", "safetensors",
           "--network_module", NETWORKS[o["network"]][0], "--network_dim", str(o["rank"]), "--network_alpha", _num(o["alpha"]),
           *(["--unet_lr", repr(float(o["learning_rate"])), "--text_encoder_lr", repr(float(o["text_encoder_lr"]))]
             if o.get("text_encoder_lr") else ["--network_train_unet_only"]),
           "--learning_rate", repr(float(o["learning_rate"])), "--optimizer_type", o["optimizer"],
           "--lr_scheduler", o["lr_scheduler"], "--lr_warmup_steps", repr(warm) if isinstance(warm, float) else str(warm),
           "--max_train_steps", str(o["steps"]), "--mixed_precision", "bf16", "--save_precision", "fp16", "--sdpa",
           "--cache_latents", "--no_half_vae", "--seed", str(o["seed"]), "--run_control"]
    if OPTIMIZER_ARGS.get(o["optimizer"]):
        cmd += ["--optimizer_args", *OPTIMIZER_ARGS[o["optimizer"]]]
    if o.get("lr_restarts"):
        cmd += ["--lr_scheduler_num_cycles", str(o["lr_restarts"])]
    for key in ("noise_offset", "network_dropout", "scale_weight_norms"):
        if o.get(key):
            cmd += [f"--{key}", _num(o[key])]
    if network_weights:
        cmd += ["--network_weights", str(network_weights)]
    if o["network_args"]:
        cmd += ["--network_args", *(f"{k}={'true' if v is True else _num(v) if isinstance(v, (int, float)) else v}"
                                    for k, v in o["network_args"].items())]
    if o["gradient_checkpointing"]:
        cmd.append("--gradient_checkpointing")
    if o["loss"] != "none":
        cmd += ["--debiased_estimation_loss"] if o["loss"] == "debiased" else ["--min_snr_gamma", _num(o["min_snr_gamma"])]
    if o["max_token_length"]:
        cmd += ["--max_token_length", str(o["max_token_length"])]
    if o["save_every"]:
        cmd += ["--save_every_n_steps", str(o["save_every"])]
    if sample_prompts:
        cmd += ["--sample_prompts", str(sample_prompts), "--sample_sampler", "euler_a"]
        if o["sample_every"]:
            cmd += ["--sample_every_n_steps", str(o["sample_every"])]
        if o.get("sample_first"):
            cmd.append("--sample_at_first")
    if validation:
        cmd += ["--validate_every_n_steps", str(o["validate_every"])]
    if comment:
        cmd += ["--training_comment", comment]
    if pred["type"] == "v":
        cmd.append("--v_parameterization")
        if pred.get("zsnr"):
            cmd.append("--zero_terminal_snr")
    return cmd


def ema_command(out_dir, name, steps, save_every, sigma_rel=0.2):
    """The post-hoc EMA merge of a finished run's checkpoints, oldest first. The final file holds the last step's
    weights: it is left out when a step file already has them, or that state would count twice. None with fewer
    than two files. Checkpoints saved by a `save` command are not part of it."""
    if not save_every:
        return None
    out_dir = Path(out_dir)
    files = [out_dir / f"{name}-step{s:08d}.safetensors" for s in range(save_every, steps + 1, save_every)]
    if steps % save_every:
        files.append(out_dir / f"{name}.safetensors")
    if len(files) < 2:
        return None
    return [str(VENV / "bin" / "python"), "networks/lora_post_hoc_ema.py", *map(str, files), "--no_sort",
            "--sigma_rel", _num(sigma_rel), "--output_file", str(out_dir / f"{name}-ema.safetensors")]


# ---- dataset files -----------------------------------------------------------------------------------------
_GENERAL = {"enable_bucket": True, "bucket_no_upscale": True, "flip_aug": False}  # buckets = the pictures' own shape, never enlarged


DATASET_OPTIONS = ("num_repeats", "shuffle_caption", "keep_tokens", "caption_dropout_rate", "caption_tag_dropout_rate", "flip_aug")


def dataset_options(req):
    """The caption and picture options a dashboard dataset run may set (top-level keys of the request, sd-scripts'
    names). Unlike a bundle, a dataset may mirror its pictures (flip_aug): right for styles and symmetric things,
    wrong for a character with a one-sided outfit, so it is off unless asked."""
    out = _subset_options({k: req[k] for k in DATASET_OPTIONS if k in req and k != "flip_aug" and req[k] not in (None, "")}, "dataset")
    out["num_repeats"] = max(1, out.get("num_repeats", 1))
    if req.get("flip_aug") not in (None, False, True):
        raise ValueError("flip_aug is true or false")
    if req.get("flip_aug"):
        out["flip_aug"] = True
    return out


def dataset_toml(folder, resolution, batch_size, options=None):
    """sd-scripts' dataset file for a dashboard dataset: one folder, pictures kept at their own shape (buckets),
    never enlarged. (min/max_bucket_reso would be ignored with bucket_no_upscale, so they are not written.)
    `options` come from dataset_options."""
    options = dict(options or {})
    general = {**_GENERAL, "caption_extension": ".txt", "flip_aug": bool(options.pop("flip_aug", False))}
    lines = _toml_table("[general]", general) + [""]
    lines += _toml_table("[[datasets]]", {"resolution": int(resolution), "batch_size": int(batch_size)})
    lines += [""] + _toml_table("[[datasets.subsets]]", {"image_dir": Path(folder).as_posix(), "num_repeats": 1, **options}, "  ")
    return "\n".join(lines) + "\n"


def sample_prompt_file(lines, resolution=1024):
    """sd-scripts' prompt file from one-line prompts. A line without its own --w/--h/--s/--l/--d gets the run's
    picture size, 28 steps, CFG 6 and seed 1234, so samples from step to step are comparable."""
    out = []
    for line in lines if isinstance(lines, list) else str(lines or "").splitlines():
        line = str(line).strip()
        if not line or line.startswith("#"):
            continue
        if len(line) > 2000:
            raise ValueError("A sample prompt is longer than 2000 characters")
        have = set(re.findall(r"--([a-z]+) ", line + " "))
        res = resolution if isinstance(resolution, int) else 1024
        extra = [f"--{k} {v}" for k, v in (("w", res), ("h", res), ("s", 28), ("l", 6), ("d", 1234)) if k not in have]
        out.append(" ".join([line, *extra]))
    if len(out) > 20:
        raise ValueError("At most 20 sample prompts")
    return "\n".join(out) + "\n" if out else ""


def _subset_options(raw, where, extra=(), general=False):
    """The whitelisted sd-scripts options in `raw`, checked. `extra` names keys the caller reads itself; any other
    key is an error, so a typo never trains silently with a default."""
    if raw is not None and not isinstance(raw, dict):
        raise ValueError(f"{where} must be an object")
    out = {}
    for k, v in (raw or {}).items():
        if k in REFUSED:
            raise ValueError(f"{where}: {k} is not accepted: {REFUSED[k]}")
        if k in extra:
            continue
        kind = SUBSET_OPTIONS.get(k)
        if kind is None or (general and k == "custom_attributes"):
            allowed = [o for o in (*extra, *SUBSET_OPTIONS) if not (general and o == "custom_attributes")]
            raise ValueError(f"{where} may set {', '.join(allowed)}; not {k}")
        if kind is bool:
            if v not in (True, False):
                raise ValueError(f"{where}: {k} is true or false")
            out[k] = v
        elif kind is int:
            out[k] = _clamp(v, int, 0, 1000)
        elif kind is float:
            out[k] = _clamp(v, float, 0.0, 1.0)
        elif kind is str:
            if not isinstance(v, str) or len(v) > 16 or "\n" in v:
                raise ValueError(f"{where}: {k} is a short text")
            out[k] = v
        else:  # custom_attributes
            if not isinstance(v, dict) or any(a not in CUSTOM_ATTRIBUTES or not isinstance(x, bool) for a, x in v.items()):
                raise ValueError(f"{where}: custom_attributes may only set {', '.join(CUSTOM_ATTRIBUTES)} (true/false)")
            out[k] = {a: x for a, x in v.items() if x}
    return out


def _resolution(v, where):
    if v in (None, ""):
        return DEFAULTS["resolution"]
    if isinstance(v, (list, tuple)) and len(v) == 2:
        return [_clamp(v[0], int, 256, 2048), _clamp(v[1], int, 256, 2048)]
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return _clamp(v, int, 256, 2048)
    raise ValueError(f"{where}: resolution is a number or [width, height]")


def _rel_dir(v, where):
    p = str(v or "").replace("\\", "/").strip("/")
    if not p or p.startswith(".") or any(part in ("", ".", "..") for part in p.split("/")):
        raise ValueError(f"{where}: image_dir must be a folder inside the bundle")
    return p


def normalize_bundle(spec):
    """bundle.json, checked: {caption_extension, general, subsets, validation, sample_prompts, manifest, trigger}.
    Subset options use sd-scripts' own names (num_repeats, shuffle_caption, keep_tokens_separator,
    caption_tag_dropout_rate, caption_dropout_rate, keep_tokens, alpha_mask, custom_attributes) plus name,
    image_dir and resolution. `general` holds options for every subset; validation is
    {validation_seed, subsets: [...]} with pictures that are not trained on."""
    if not isinstance(spec, dict):
        raise ValueError("bundle.json must be a JSON object")
    schema = spec.get("schema", "comfortable.train-bundle/1")
    if schema != "comfortable.train-bundle/1":
        raise ValueError(f"bundle.json schema {schema!r} is not comfortable.train-bundle/1")
    ext = spec.get("caption_extension") or ".txt"
    if ext not in CAPTION_EXTS:
        raise ValueError(f"caption_extension is one of {', '.join(CAPTION_EXTS)}")
    unknown = set(spec) - {"schema", "caption_extension", "general", "trigger", "subsets", "validation", "sample_prompts", "manifest", "name", "notes"}
    if unknown:
        raise ValueError(f"bundle.json has keys this trainer does not know: {', '.join(sorted(unknown))}")
    out = {"caption_extension": ext, "general": _subset_options(spec.get("general"), "general", general=True),
           "trigger": str(spec.get("trigger") or "").strip()[:64], "subsets": [], "validation": None}
    for key in ("sample_prompts", "manifest"):
        v = spec.get(key)
        out[key] = _rel_dir(v, key) if v else None
    seen = set()

    def subset(raw, i, kind):
        where = f"{kind} {i + 1}"
        if not isinstance(raw, dict):
            raise ValueError(f"{where} must be an object")
        s = {"name": str(raw.get("name") or raw.get("image_dir") or "").strip()[:48], "image_dir": _rel_dir(raw.get("image_dir"), where),
             "resolution": _resolution(raw.get("resolution"), where),
             **_subset_options(raw, raw.get("name") or where, extra=("name", "image_dir", "resolution"))}
        if s["image_dir"] in seen:
            raise ValueError(f"{where}: {s['image_dir']} is used twice (sd-scripts ignores a second subset with the same folder)")
        seen.add(s["image_dir"])
        return s

    subsets = spec.get("subsets")
    if not isinstance(subsets, list) or not subsets:
        raise ValueError("bundle.json needs a non-empty subsets list")
    out["subsets"] = [subset(raw, i, "subset") for i, raw in enumerate(subsets)]
    names = [s["name"] for s in out["subsets"]]
    if len(set(names)) != len(names):
        raise ValueError("every subset needs its own name")
    val = spec.get("validation")
    if val:
        if not isinstance(val, dict) or not isinstance(val.get("subsets"), list) or not val["subsets"]:
            raise ValueError("validation is {validation_seed, subsets: [...]}")
        if set(val) - {"validation_seed", "subsets"}:
            raise ValueError("validation is {validation_seed, subsets: [...]}")
        seed = val.get("validation_seed")
        out["validation"] = {"validation_seed": _clamp(1234 if seed is None else seed, int, 0, 2 ** 31 - 1),
                             "subsets": [subset(raw, i, "validation subset") for i, raw in enumerate(val["subsets"])]}
    return out


def with_overrides(spec, req):
    """A run's changes to a bundle without uploading it again: "general" (options for every subset), "subsets"
    ({name: options}; num_repeats 0 leaves a subset out) and "validation": false."""
    spec = json.loads(json.dumps(spec))
    spec["general"].update(_subset_options(req.get("general"), "general", general=True))
    changes = req.get("subsets") or {}
    if not isinstance(changes, dict):
        raise ValueError("subsets is {subset name: {options}}")
    known = {s["name"]: s for s in spec["subsets"]}
    for name, opts in changes.items():
        if name not in known:
            raise ValueError(f"The bundle has no subset called {name} (it has {', '.join(known)})")
        known[name].update(_subset_options(opts, name))
    spec["subsets"] = [s for s in spec["subsets"] if effective(spec, s).get("num_repeats", 1) > 0]
    if not spec["subsets"]:
        raise ValueError("Every subset has num_repeats 0: nothing to train on")
    if req.get("validation") is False:
        spec["validation"] = None
    return spec


def effective(spec, s):
    """A subset's options with the bundle's general ones under them."""
    return {**spec.get("general", {}), **{k: v for k, v in s.items() if k in SUBSET_OPTIONS}}


def caption_problems(spec, s, captions):
    """What sd-scripts would get wrong with these captions (file -> first line, None if missing) under this
    subset's options, as messages. The rules come from its process_caption: `|||` only acts while shuffling or
    tag dropout is on, a caption without it is shuffled whole (trigger included), and only the first two act."""
    o, where, out = effective(spec, s), s["image_dir"], []

    def say(files, text):
        if files:
            out.append(f"{where}: {len(files)} caption(s) {text}: {', '.join(sorted(files)[:5])}{' ...' if len(files) > 5 else ''}")

    say([f for f, c in captions.items() if not c], "are missing or have an empty first line (sd-scripts stops on an empty caption file)")
    sep = o.get("keep_tokens_separator") or ""
    active = o.get("shuffle_caption") or (o.get("caption_tag_dropout_rate") or 0) > 0
    if not sep:
        say([f for f, c in captions.items() if c and "|||" in c], "contain '|||' but keep_tokens_separator is not set, so it would be trained as text")
        return out
    if not active:
        say([f for f, c in captions.items() if c and sep in c], f"contain '{sep}' but neither shuffle_caption nor caption_tag_dropout_rate is on, so it would reach the text encoder as text")
        return out
    if not o.get("keep_tokens"):
        say([f for f, c in captions.items() if c and sep not in c], f"have no '{sep}', so they would be shuffled whole, trigger included (add it, or set keep_tokens)")
    say([f for f, c in captions.items() if c and c.count(sep) > 2], f"have more than two '{sep}': only the first two act, the rest stays as text")
    return out


def plan(spec, counts, batch_size):
    """What an epoch is made of: per subset its pictures, repeats, samples and share; samples and about how many
    steps an epoch takes (each batch comes from one bucket, so a few more in practice)."""
    rows, total = [], 0
    for s in spec["subsets"]:
        o = effective(spec, s)
        n, r = counts.get(s["image_dir"], 0), o.get("num_repeats", 1)
        rows.append({"name": s["name"], "image_dir": s["image_dir"], "pictures": n, "num_repeats": r, "samples": n * r,
                     "resolution": s["resolution"], "alpha_mask": bool(o.get("alpha_mask")),
                     "preserve_base": bool((o.get("custom_attributes") or {}).get("diff_output_preservation"))})
        total += n * r
    for row in rows:
        row["share"] = round(row["samples"] / total, 4) if total else 0.0
    val = spec.get("validation") or {}
    return {"subsets": rows, "pictures": sum(r["pictures"] for r in rows), "samples_per_epoch": total,
            "steps_per_epoch": math.ceil(total / max(1, batch_size)),
            "validation_pictures": sum(counts.get(v["image_dir"], 0) for v in val.get("subsets", []))}


def bundle_toml(root, spec, batch_size):
    """sd-scripts' dataset file for a bundle. Training subsets are grouped into one [[datasets]] block per
    resolution (resolution and batches are per block); the validation pictures get blocks of their own with
    validation_split 1.0 and validation_seed, so none of them is trained on and the split is the same every time."""
    root = Path(root)
    lines = _toml_table("[general]", {**_GENERAL, "caption_extension": spec["caption_extension"], **spec["general"]})

    def blocks(subsets, extra):
        groups = {}
        for s in subsets:
            groups.setdefault(json.dumps(s["resolution"]), []).append(s)
        for group in groups.values():
            lines.extend(["", *_toml_table("[[datasets]]", {"resolution": group[0]["resolution"], "batch_size": int(batch_size), **extra})])
            for s in group:  # [general] carries the shared options; a subset only what it sets itself
                opts = {k: v for k, v in s.items() if k in SUBSET_OPTIONS and v != {}}
                lines.extend(["", *_toml_table("[[datasets.subsets]]", {"image_dir": (root / s["image_dir"]).as_posix(), **opts}, "  ")])

    blocks(spec["subsets"], {})
    val = spec.get("validation")
    if val:
        blocks(val["subsets"], {"validation_split": 1.0, "validation_seed": val["validation_seed"]})
    return "\n".join(lines) + "\n"


# ---- running ---------------------------------------------------------------------------------------------
def log_path(run_id):
    return RUN_DIR / f"{run_id}.log"


def run_dir(run):
    return Path(run["run_dir"])


def control_dir(run):
    return run_dir(run) / f"{run['output']}_run"


def script(cmd, ema=None, final=None):
    """The shell script of a run: install or check sd-scripts, train, then the EMA merge if the run finished
    (a run-control stop writes no final file, and then there is nothing to merge)."""
    q = shlex.quote
    lines = ["set -uo pipefail", f"bash {q(str(SETUP))} {q(str(VENV))} {q(str(SCRIPTS))} || exit $?", f"cd {q(str(SCRIPTS))} || exit 1",
             " ".join(map(q, cmd)) + "; code=$?",
             'if [ "$code" -ne 0 ]; then echo "[comfortable] the trainer exited with code $code"; exit "$code"; fi']
    if ema:
        lines.append(f"if [ -f {q(str(final))} ]; then echo '[comfortable] post-hoc EMA'; {' '.join(map(q, ema))} || echo '[comfortable] the EMA merge failed'; fi")
    lines.append("echo '[comfortable] trainer finished'")
    return "\n".join(lines) + "\n"


async def start(run, model_path, source, opts):
    """Write the run's folder (dataset file, sample prompts, script) and start its process. `source` is a
    dashboard dataset {"kind": "dataset", "folder", "resolution"} or a bundle {"kind": "bundle", "dir", "spec",
    "sample_prompts"}. Fills run["pid"]."""
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    out = RUN_DIR / run["id"]
    out.mkdir(parents=True, exist_ok=True)
    run["run_dir"] = str(out)
    toml = out / "dataset.toml"
    prompts = None
    if source["kind"] == "bundle":
        toml.write_text(bundle_toml(source["dir"], source["spec"], opts["batch_size"]), encoding="utf-8")
        if source.get("sample_prompts"):
            prompts = out / ("sample_prompts" + Path(source["sample_prompts"]).suffix)
            shutil.copyfile(source["sample_prompts"], prompts)
    else:
        res = int(source.get("resolution") or DEFAULTS["resolution"])
        toml.write_text(dataset_toml(source["folder"], res, opts["batch_size"], source.get("options")), encoding="utf-8")
        text = sample_prompt_file(source.get("sample_prompts") or "", res)
        if text:
            prompts = out / "sample_prompts.txt"
            prompts.write_text(text, encoding="utf-8")
    # Lands in the LoRA as ss_training_comment: which run, data and checkpoint made it.
    comment = " ".join(f"{k}={run[k]}" for k in ("id", "bundle", "bundle_sha256", "manifest_sha256", "model_sha256") if run.get(k))
    cmd = command(model_path, toml, out, run["output"], opts, pred=run.get("prediction"), sample_prompts=prompts,
                  validation=bool(source["kind"] == "bundle" and source["spec"].get("validation")), comment=f"comfortable {comment}",
                  network_weights=source.get("network_weights"))
    ema = ema_command(out, run["output"], opts["steps"], opts["save_every"], opts["ema"]) if opts.get("ema") else None
    (out / "run.sh").write_text(script(cmd, ema, out / f"{run['output']}.safetensors"), encoding="utf-8")
    log_file = open(log_path(run["id"]), "ab")
    proc = await asyncio.create_subprocess_exec("bash", str(out / "run.sh"), stdout=log_file, stderr=asyncio.subprocess.STDOUT,
                                                stdin=asyncio.subprocess.DEVNULL, start_new_session=True)
    log_file.close()
    _procs[run["id"]] = proc
    run["pid"] = proc.pid
    log.info("train: kohya run %s started (pid %s, %s steps)", run["output"], proc.pid, opts["steps"])


def _tail(run_id, size=6000):
    try:
        with open(log_path(run_id), "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - size))
            return f.read().decode("utf-8", "replace").replace("\r", "\n")
    except OSError:
        return ""


def _alive(run):
    proc = _procs.get(run["id"])
    if proc is not None:
        return proc.returncode is None
    try:  # started by an earlier dashboard process
        pid = int(run.get("pid") or 0)
        if pid <= 0:
            return False
        os.kill(pid, 0)
        return True
    except (OSError, ValueError):
        return False


def read_status(run):
    """sd-scripts' status.json of the run, or None (not started yet, or a run from before run control)."""
    if not run.get("run_dir"):
        return None
    try:
        return json.loads((control_dir(run) / "status.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _progress(run, st, tail):
    """Progress and the line under it, from status.json (written about every 5 s) and the log's progress bar."""
    p = (st or {}).get("progress") or {}
    bars = _STEP.findall(tail)
    value, total, loss = (int(bars[-1][0]), int(bars[-1][1]), float(bars[-1][2]) if bars[-1][2] else None) if bars else (0, 0, None)
    if p.get("max_train_steps"):
        avg = ((st.get("loss") or {}).get("average"))
        if int(p.get("global_step") or 0) >= value or total != int(p["max_train_steps"]):
            value, loss = int(p.get("global_step") or 0), round(avg, 4) if isinstance(avg, (int, float)) else loss
        total = int(p["max_train_steps"])
    if total:
        run["progress"] = {"value": value, "max": total, "loss": loss}
        eta = ((st or {}).get("speed") or {}).get("eta_sec")
        if isinstance(eta, (int, float)):
            run["progress"]["eta"] = int(eta)
    state = (st or {}).get("state")
    if state == "paused":
        run["note"] = "Paused: the GPU memory is free until it resumes"
    elif state == "finished":
        run["note"] = "Averaging the checkpoints (post-hoc EMA)" if "[comfortable] post-hoc EMA" in tail else "Saving"
    elif state == "stopped":
        run["note"] = "Stopping: saving the current weights"
    elif state == "starting":
        run["note"] = "Loading the model and caching the pictures"
    elif not total:
        run["note"] = ("Installing the trainer (first time: about 5 minutes)" if "[kohya]" in tail and "[kohya] ready" not in tail
                       else "Loading the model and the pictures")
    else:
        run["note"] = ""


def _publish(src, name, copy=False):
    """Move (or copy) a finished file into models/loras under `name` (name-v2 ... if taken). Returns the file name."""
    dest_dir = config.MODELS_DIR / "loras"
    dest_dir.mkdir(parents=True, exist_ok=True)
    stem, dest, n = Path(name).stem, dest_dir / name, 1
    while dest.exists():
        n += 1
        dest = dest_dir / f"{stem}-v{n}.safetensors"
    (shutil.copy2 if copy else shutil.move)(str(src), str(dest))
    return dest.name


def checkpoints(run):
    """The step checkpoints in the run's folder, oldest first."""
    if not run.get("run_dir"):
        return []
    return sorted(p.name for p in run_dir(run).glob(f"{run['output']}-step*.safetensors"))


def _error(st, tail, code):
    err = (st or {}).get("error") or {}
    if err.get("message"):
        return f"{err.get('type') or 'Error'}: {err['message']}"[:500]
    lines = [s.strip() for s in tail.splitlines() if s.strip() and not _STEP.search(s) and "steps:" not in s]
    return f"The trainer stopped (exit {'?' if code is None else code}): {' | '.join(lines[-3:])[:500]}"


def _finish(run, st, tail, code):
    """The process has ended: decide done / stopped / failed from status.json and the files, and move the LoRA
    (and its EMA) into models/loras. For a run pinned to a checkpoint, the LoRA must name that checkpoint."""
    out, name = run_dir(run), run["output"]
    state = (st or {}).get("state")
    final = out / f"{name}.safetensors"
    run["checkpoints"] = checkpoints(run)
    if final.is_file() and state in (None, "finished"):
        base = str(lora_metadata(final).get("ss_new_sd_model_hash") or "").lower()
        run["trained_on_sha256"] = base or None
        if run.get("model_sha256") and base != run["model_sha256"]:
            run.update(state="failed", error=f"The LoRA says it was trained on {base or 'an unknown checkpoint'}, not the pinned "
                                             f"{run['model_sha256']}: it was left in the run folder")
            return
        ema = out / f"{name}-ema.safetensors"
        run.update(state="done", note="", lora=_publish(final, f"{name}.safetensors"))
        if ema.is_file():
            run["ema_lora"] = _publish(ema, f"{name}-ema.safetensors")
        elif run.get("ema"):
            run["note"] = "The post-hoc EMA merge did not run or failed: see the log"
    elif state == "stopped":  # the stop command saved <name>-step<N>; there is no final file by design
        saved = Path(((st.get("last_checkpoint") or {}).get("path")) or "").name
        if not saved or not (out / saved).is_file():
            saved = run["checkpoints"][-1] if run["checkpoints"] else ""
        run.update(state="stopped", note="Stopped by a run-control command" + ("" if saved else ": no weights were saved"),
                   lora=_publish(out / saved, saved, copy=True) if saved else None)
    else:
        run.update(state="failed", error=_error(st, tail, code))


def poll(run):
    """Bring a run up to date from its process, status.json and log: state, progress, the LoRA file or the error."""
    tail = _tail(run["id"])
    st = read_status(run)
    _progress(run, st, tail)
    if _alive(run):
        run["state"] = "running"
        return run
    proc = _procs.pop(run["id"], None)
    code = proc.returncode if proc is not None else None
    if run.get("state") == "cancelled":
        return run
    if run.get("run_dir"):
        _finish(run, st, tail, code)
        return run
    made = config.MODELS_DIR / "loras" / f"{run['output']}.safetensors"  # a run started before run control
    if made.is_file() and made.stat().st_mtime >= run["at"] - 5:
        run.update(state="done", lora=made.name, note="")
    else:
        run.update(state="failed", error=_error(None, tail, code))
    return run


def cancel(run):
    """Kill the run's process group now (nothing is saved; `send(run, "stop")` saves the current weights first)."""
    run["state"] = "cancelled"
    try:
        os.killpg(int(run["pid"]), signal.SIGTERM)
    except (OSError, ValueError, KeyError):
        pass
    return run


def send(run, command_name, body=None):
    """Give a running training a run-control command, executed after its next optimizer step: sample (prompts
    in the prompt-file syntax and/or indices into the run's sample prompts, overrides of seed / width / height /
    sample_steps / scale), save, stop (saves the current weights; save_state: also the optimizer state), pause
    (frees the GPU memory) or resume. Returns the command file's name; the result appears in status.json's
    last_command and in commands/done/."""
    body = body or {}
    if command_name not in COMMANDS:
        raise ValueError(f"command is one of {', '.join(COMMANDS)}")
    st = read_status(run)
    if not st:  # sd-scripts expires every command that was there before its run control started
        raise ValueError("sd-scripts has not started the training yet (no status.json): commands work once it has")
    if st.get("state") in ENDED:
        raise ValueError(f"The training has ended ({st['state']})")
    cmd = {"command": command_name}
    if command_name == "sample":
        prompts = body.get("prompts") or ([body["prompt"]] if body.get("prompt") else [])
        if not isinstance(prompts, list) or any(not isinstance(p, str) or "\n" in p or len(p) > 2000 for p in prompts):
            raise ValueError("prompts is a list of one-line prompts")
        indices = [_clamp(i, int, 0, 999) for i in body.get("indices") or []]
        overrides = {k: v for k, v in (body.get("overrides") or {}).items() if k in ("seed", "width", "height", "sample_steps", "scale")
                     and isinstance(v, (int, float)) and not isinstance(v, bool)}
        cmd.update({k: v for k, v in (("prompts", prompts), ("indices", indices), ("overrides", overrides)) if v})
    elif command_name == "stop":
        cmd.update(save=body.get("save", True) is not False, save_state=body.get("save_state") is True)
    d = control_dir(run) / "commands"
    d.mkdir(parents=True, exist_ok=True)
    name = f"{time.time_ns()}_{command_name}"
    tmp = d / f".{name}.tmp"
    tmp.write_text(json.dumps(cmd), encoding="utf-8")
    os.replace(tmp, d / f"{name}.json")  # sd-scripts reads *.json only: it never sees a half-written file
    return {"sent": cmd, "file": f"{name}.json"}


def _jsonl_tail(path, n):
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 200 * 1024))
            rows = f.read().decode("utf-8", "replace").splitlines()[-n:]
    except OSError:
        return []
    out = []
    for r in rows:
        try:
            out.append(json.loads(r))
        except ValueError:
            pass
    return out


_SAMPLE = re.compile(r"_(e?)(\d{6})_(\d{2})_[^/]*\.(?:png|jpg|webp)$", re.I)


def samples(run):
    """The run's sample pictures, oldest step first: {path (in the run folder), step (or epoch), index}."""
    if not run.get("run_dir"):
        return []
    out = []
    for p in (run_dir(run) / "sample").glob("*"):
        m = _SAMPLE.search(p.name)
        if m and p.is_file():
            out.append({"path": f"sample/{p.name}", "step": int(m.group(2)), "epoch": bool(m.group(1)), "index": int(m.group(3)),
                        "time": int(p.stat().st_mtime)})
    return sorted(out, key=lambda x: (x["time"], x["index"]))


def loss_summary(run, points=200, limit=64 * 1024 * 1024):
    """From --run_control's loss.jsonl (one line per picture per step): the loss per step averaged into at most
    `points` points, and the pictures with the highest average loss (the ones the LoRA finds hardest: often a
    bad crop, a wrong caption or a picture unlike the rest). Each picture's loss depends on the noise level it
    drew, so a picture's average only means something after it has been seen a few times."""
    if not run.get("run_dir"):
        return None
    path = control_dir(run) / "loss.jsonl"
    try:
        if path.stat().st_size > limit:
            return None
        rows = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    steps, pics = {}, {}
    for r in rows:
        try:
            d = json.loads(r)
            step, loss = int(d["step"]), float(d["loss"])
        except (ValueError, KeyError, TypeError):
            continue
        if not math.isfinite(loss):
            continue
        a = steps.setdefault(step, [0.0, 0])
        a[0] += loss
        a[1] += 1
        if d.get("image"):
            b = pics.setdefault(Path(str(d["image"])).name, [0.0, 0])
            b[0] += loss
            b[1] += 1
    if not steps:
        return None
    order = sorted(steps)
    size = max(1, math.ceil(len(order) / points))
    curve = []
    for i in range(0, len(order), size):
        chunk = order[i:i + size]
        total, n = sum(steps[s][0] for s in chunk), sum(steps[s][1] for s in chunk)
        curve.append([chunk[-1], round(total / n, 5)])
    seen = [(name, t / n, n) for name, (t, n) in pics.items() if n >= 3]
    hard = sorted(seen, key=lambda x: -x[1])[:8]
    mean = sum(x[1] for x in seen) / len(seen) if seen else None
    return {"curve": curve, "pictures": [{"image": name, "loss": round(v, 5), "seen": n} for name, v, n in hard],
            "picture_average": round(mean, 5) if mean is not None else None}


def publish_checkpoint(run, file):
    """Copy one of the run's step checkpoints into models/loras as <name>-step<N>.safetensors, to try it in Serene
    while the run goes on or after it ended. Returns the file name in models/loras."""
    if file not in checkpoints(run):
        raise FileNotFoundError(file)
    src = run_dir(run) / file
    if time.time() - src.stat().st_mtime < 3:
        raise ValueError("That checkpoint is still being written: try again in a moment")
    m = re.search(r"-step0*(\d+)\.safetensors$", file)
    return _publish(src, f"{run['output']}-step{m.group(1) if m else 'x'}.safetensors", copy=True)


def details(run, events=50):
    """A run with what its folder says now: status.json, the last events, command results, its files, the
    samples, the loss summary and the end of its log."""
    out = {**run, "log": _tail(run["id"], 4000).splitlines()[-40:]}
    if run.get("run_dir"):
        ctl = control_dir(run)
        out["status"] = read_status(run)
        out["events"] = _jsonl_tail(ctl / "events.jsonl", events)
        done = sorted((ctl / "commands" / "done").glob("*.json"))[-10:]
        out["commands"] = [json.loads(p.read_text(encoding="utf-8")) for p in done]
        root = run_dir(run)
        out["files"] = [{"path": p.relative_to(root).as_posix(), "size": p.stat().st_size}
                        for p in sorted(root.rglob("*")) if p.is_file()] if root.is_dir() else []
        out["checkpoints"] = checkpoints(run)
        out["samples"] = samples(run)
        out["loss"] = loss_summary(run)
    return out
