"""Offline tests for the sd-scripts trainer (dashboard/comfortable/kohya.py), training bundles (bundles.py) and
their runs in trainer.py: the option whitelist, the training command, the dataset TOML, caption checks, the
run states read from --run_control's status.json, the post-hoc EMA step, checkpoint pinning and v-prediction.

No GPU, model or sd-scripts is needed. With SD_SCRIPTS_DIR (an sd-scripts v0.13.1 checkout) and
SD_SCRIPTS_PYTHON (a Python with its requirements) set, the generated dataset files are also checked with
sd-scripts' own config test: python -m library.config_util --support_dreambooth --support_finetuning
--support_dropout <file>.
"""
import asyncio
import hashlib
import io
import json
import os
import re
import struct
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path, PurePosixPath

os.environ.setdefault("COMFORTABLE_WORKSPACE", tempfile.mkdtemp())
REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "dashboard"))
from comfortable import bundles, config, kohya, trainer  # noqa: E402

AMANATSU_V2 = "190dec1694ad327926c2d867a3fda5ecf8fbcfcd76a11d5ac2803ada9a7fab80"
CAPTION = "yue, yue_hair ||| 1girl, solo, standing"


def png(size=(64, 96), rgba=True):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGBA" if rgba else "RGB", size, (200, 30, 30, 90) if rgba else (30, 30, 200)).save(buf, "PNG")
    return buf.getvalue()


def safetensors(path, tensors=None, metadata=None):
    """A .safetensors file with only a header (enough for header reads)."""
    head = dict(tensors or {})
    if metadata is not None:
        head["__metadata__"] = metadata
    data = json.dumps(head).encode()
    Path(path).write_bytes(struct.pack("<Q", len(data)) + data)


SPEC = {
    "schema": "comfortable.train-bundle/1", "trigger": "yue",
    "general": {"shuffle_caption": True, "keep_tokens_separator": "|||", "caption_tag_dropout_rate": 0.2},
    "subsets": [
        {"name": "full", "image_dir": "full", "num_repeats": 1, "resolution": 1024, "alpha_mask": True},
        {"name": "closeups", "image_dir": "closeups", "num_repeats": 2, "resolution": 768, "alpha_mask": True, "caption_tag_dropout_rate": 0.1},
        {"name": "others", "image_dir": "others", "num_repeats": 1, "custom_attributes": {"diff_output_preservation": True}},
    ],
    "validation": {"validation_seed": 1234, "subsets": [{"image_dir": "val", "alpha_mask": True}]},
    "sample_prompts": "sample_prompts.txt",
    "manifest": "manifest.json",
}


def bundle_files(spec=SPEC, caption=CAPTION, counts=(("full", 4), ("closeups", 3), ("others", 2), ("val", 2))):
    """{path: bytes} of a small bundle."""
    files = {"bundle.json": json.dumps(spec).encode(), "manifest.json": b'{"schema": "charlora.dataset/1", "id": "aov-yue"}',
             "sample_prompts.txt": b"yue, yue_hair ||| 1girl, solo --w 832 --h 1216 --d 1 --s 0\n"}
    for folder, n in counts:
        for i in range(n):
            files[f"{folder}/p{i}.png"] = png(rgba=folder != "others")
            files[f"{folder}/p{i}.txt"] = (caption if folder != "others" else "other_hero ||| 1boy, solo").encode()
    return files


def zip_of(files, top=""):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for name, data in files.items():
            z.writestr(top + name, data)
    return buf.getvalue()


class Temp(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.saved = (trainer.INPUT_DIR, trainer.RUNS_FILE, config.OUTPUT_DIR, config.MODELS_DIR, kohya.RUN_DIR, bundles.ROOT)
        trainer.INPUT_DIR, trainer.RUNS_FILE = self.dir / "input", self.dir / "train.json"
        config.OUTPUT_DIR, config.MODELS_DIR = self.dir / "output", self.dir / "models"
        kohya.RUN_DIR, bundles.ROOT = self.dir / "train", self.dir / "train-bundles"

    def tearDown(self):
        trainer.INPUT_DIR, trainer.RUNS_FILE, config.OUTPUT_DIR, config.MODELS_DIR, kohya.RUN_DIR, bundles.ROOT = self.saved
        kohya._procs.clear()

    def upload(self, name, data):
        tmp = bundles.upload_path()
        tmp.write_bytes(data)
        try:
            return bundles.install(name, tmp)
        finally:
            tmp.unlink(missing_ok=True)


class OptionsAndCommand(unittest.TestCase):
    def test_defaults_whitelist_and_clamps(self):
        o = kohya.train_options({})
        self.assertEqual((o["network"], o["rank"], o["alpha"], o["optimizer"], o["max_token_length"], o["save_every"], o["ema"]),
                         ("lora", 16, 8, "AdamW", None, 0, None))
        self.assertEqual(o["lr_warmup"], 50)  # the dashboard's old rule: min(100, steps // 20)
        b = kohya.train_options({"steps": 1800}, bundle=True)  # the pipeline's fixed settings
        self.assertEqual((b["max_token_length"], b["lr_warmup"], b["save_every"], b["ema"]), (225, 0.05, 180, 0.2))
        o = kohya.train_options({"network": "LyCORIS", "rank": 100000, "alpha": 0.5, "optimizer": "adamw8bit",
                                 "network_args": {"factor": 8, "full_matrix": True, "decompose_both": False}})
        self.assertEqual((o["network"], o["rank"], o["alpha"], o["optimizer"]), ("lycoris", 10000, 0.5, "AdamW8bit"))
        self.assertEqual(o["network_args"], {"factor": 8, "full_matrix": True, "algo": "lokr"})  # false booleans are not passed
        self.assertEqual(kohya.train_options({"rank": 999})["rank"], 128)
        self.assertEqual(kohya.train_options({"ema": {"sigma_rel": 0.1}, "save_every": 100})["ema"], 0.1)
        self.assertIsNone(kohya.train_options({"ema": True})["ema"])  # nothing to average without step checkpoints
        for bad in ({"network": "dora"}, {"optimizer": "Prodigy"}, {"lr_scheduler": "rex"}, {"max_token_length": 300},
                    {"network_args": {"dropout": 0.1}}, {"network": "lycoris", "network_args": {"algo": "glora"}},
                    {"network_args": {"conv_dim": 16, "use_tucker": "yes"}}, {"loss": "huber"}):
            with self.assertRaises(ValueError, msg=bad):
                kohya.train_options(bad)

    def test_command(self):
        o = kohya.train_options({"steps": 1800, "rank": 32, "alpha": 16, "learning_rate": 2e-4, "batch_size": 4, "seed": 7,
                                 "optimizer": "AdamW8bit", "network_args": {"conv_dim": 16, "conv_alpha": 8}, "sample_every": 250}, bundle=True)
        cmd = kohya.command("/m/a.safetensors", "/r/dataset.toml", "/r", "yue", o, sample_prompts="/r/sample_prompts.txt",
                            validation=True, comment="comfortable id=x")
        pairs = dict(zip(cmd, cmd[1:]))
        self.assertEqual((pairs["--network_module"], pairs["--network_dim"], pairs["--network_alpha"], pairs["--optimizer_type"]),
                         ("networks.lora", "32", "16", "AdamW8bit"))
        i = cmd.index("--network_args")
        self.assertEqual(cmd[i + 1:i + 3], ["conv_dim=16", "conv_alpha=8"])
        self.assertEqual((pairs["--lr_warmup_steps"], pairs["--max_token_length"], pairs["--save_every_n_steps"], pairs["--min_snr_gamma"]),
                         ("0.05", "225", "180", "5"))
        self.assertEqual((pairs["--validate_every_n_steps"], pairs["--sample_every_n_steps"], pairs["--training_comment"]),
                         ("180", "250", "comfortable id=x"))
        for flag in ("--run_control", "--network_train_unet_only", "--cache_latents", "--gradient_checkpointing"):
            self.assertIn(flag, cmd)
        for flag in ("--v_parameterization", "--zero_terminal_snr", "--cache_text_encoder_outputs", "--debiased_estimation_loss"):
            self.assertNotIn(flag, cmd)
        d = kohya.command("m", "t", "o", "n", kohya.train_options({"loss": "debiased", "gradient_checkpointing": False}))
        self.assertIn("--debiased_estimation_loss", d)  # min-SNR and debiased estimation both apply if both are given
        self.assertNotIn("--min_snr_gamma", d)
        self.assertNotIn("--gradient_checkpointing", d)
        self.assertNotIn("--validate_every_n_steps", d)
        v = kohya.command("m", "t", "o", "n", kohya.train_options({}), pred={"type": "v", "zsnr": True})
        self.assertEqual(v[-2:], ["--v_parameterization", "--zero_terminal_snr"])
        lokr = kohya.command("m", "t", "o", "n", kohya.train_options({"network": "lycoris", "rank": 10000, "network_args": {"factor": 8}}))
        self.assertIn("lycoris.kohya", lokr)
        self.assertEqual(lokr[lokr.index("--network_args") + 1:][:2], ["factor=8", "algo=lokr"])

    def test_text_encoders_only_when_asked(self):
        self.assertIsNone(kohya.train_options({}, bundle=True)["text_encoder_lr"])
        on = kohya.train_options({"text_encoder": True, "learning_rate": 2e-4}, bundle=True)
        self.assertEqual(on["text_encoder_lr"], 2e-5)
        cmd = kohya.command("m", "t", "o", "n", on)
        pairs = dict(zip(cmd, cmd[1:]))
        self.assertNotIn("--network_train_unet_only", cmd)
        self.assertEqual((pairs["--unet_lr"], pairs["--text_encoder_lr"], pairs["--learning_rate"]), ("0.0002", "2e-05", "0.0002"))
        self.assertEqual(kohya.train_options({"text_encoder_lr": 1e-5})["text_encoder_lr"], 1e-5)
        self.assertIsNone(kohya.train_options({"text_encoder": False})["text_encoder_lr"])
        with self.assertRaises(ValueError):
            kohya.train_options({"text_encoder": "yes"})

    def test_ema_merges_step_files_oldest_first_without_the_final_twice(self):
        cmd = kohya.ema_command(Path("/r"), "yue", 1000, 250, 0.2)
        files = [c for c in cmd if c.endswith(".safetensors")]
        self.assertEqual([Path(f).name for f in files], [f"yue-step{s:08d}.safetensors" for s in (250, 500, 750, 1000)] + ["yue-ema.safetensors"])
        self.assertEqual(cmd[1], "networks/lora_post_hoc_ema.py")
        self.assertEqual(dict(zip(cmd, cmd[1:]))["--sigma_rel"], "0.2")
        self.assertIn("--no_sort", cmd)  # in step order, not by modification time
        odd = [Path(c).name for c in kohya.ema_command(Path("/r"), "yue", 1100, 250) if c.endswith(".safetensors")]
        self.assertEqual(odd[-2:], ["yue.safetensors", "yue-ema.safetensors"])  # the final file holds step 1100
        self.assertIsNone(kohya.ema_command(Path("/r"), "yue", 250, 250))  # one step file, the same as the final: nothing to average
        self.assertIsNone(kohya.ema_command(Path("/r"), "yue", 300, 0))

    def test_script_runs_the_merge_only_after_a_finished_run(self):
        s = kohya.script(["accelerate", "launch"], ["python", "networks/lora_post_hoc_ema.py"], PurePosixPath("/r/yue.safetensors"))
        self.assertIn("kohya-setup.sh", s)
        self.assertIn("if [ -f /r/yue.safetensors ]; then", s.replace("'", ""))
        self.assertNotIn("post-hoc", kohya.script(["accelerate"]))


class Prediction(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def test_known_checkpoints_header_and_name(self):
        f = self.dir / "amanatsuIllustrious_v2.safetensors"
        safetensors(f)
        p = kohya.prediction(f, {}, AMANATSU_V2, pinned=True)
        self.assertEqual((p["type"], p["basis"]), ("epsilon", "known checkpoint: Amanatsu (Illustrious) v2"))
        with self.assertRaises(ValueError):  # a known epsilon file is never trained as v-prediction
            kohya.prediction(f, {"v_pred": True}, AMANATSU_V2, pinned=True)
        v = self.dir / "noob.safetensors"
        safetensors(v, {"v_pred": {"dtype": "F32", "shape": [0], "data_offsets": [0, 0]}, "ztsnr": {"dtype": "F32", "shape": [0], "data_offsets": [0, 0]}})
        self.assertEqual((kohya.prediction(v, {})["type"], kohya.prediction(v, {})["zsnr"]), ("v", True))
        self.assertEqual(kohya.prediction(v, {"prediction": "epsilon"})["type"], "epsilon")  # the request decides for unknown files
        named = self.dir / "someMix-vpred-1.0.safetensors"
        safetensors(named)
        self.assertEqual(kohya.prediction(named, {})["basis"], "guessed from the file name")
        self.assertEqual(kohya.prediction(named, {}, "0" * 64, pinned=True)["type"], "epsilon")  # pinned runs never guess
        self.assertEqual(kohya.prediction(named, {"v_pred": False})["type"], "epsilon")  # an explicit false wins now
        saved, kohya.file_sha256 = kohya.file_sha256, lambda p, c=None: AMANATSU_V2
        try:  # even renamed, an Amanatsu file is recognised before any guess
            self.assertEqual(kohya.prediction(named, {})["basis"], "known checkpoint: Amanatsu (Illustrious) v2")
        finally:
            kohya.file_sha256 = saved
        plain = self.dir / "amanatsuV1_1.safetensors"
        safetensors(plain, metadata={"modelspec.prediction_type": "epsilon"})
        self.assertEqual(kohya.prediction(plain, {})["type"], "epsilon")
        with self.assertRaises(ValueError):
            kohya.prediction(plain, {"prediction": "x"})

    def test_file_hash_is_cached_and_pins_are_full_hashes(self):
        f = self.dir / "m.safetensors"
        f.write_bytes(b"checkpoint")
        cache = self.dir / "hashes.json"
        self.assertEqual(kohya.file_sha256(f, cache), hashlib.sha256(b"checkpoint").hexdigest())
        self.assertEqual([k.split("|")[0] for k in json.loads(cache.read_text())], [str(f)])
        self.assertEqual(kohya.sha256_pin(AMANATSU_V2.upper()), AMANATSU_V2)
        self.assertIsNone(kohya.sha256_pin(""))
        with self.assertRaises(ValueError):
            kohya.sha256_pin("190dec16")


class DatasetFiles(unittest.TestCase):
    def test_simple_dataset_file(self):
        t = tomllib.loads(kohya.dataset_toml("/workspace/ComfyUI/input/train-fox", 1024, 2))
        self.assertEqual(t["general"], {"enable_bucket": True, "bucket_no_upscale": True, "flip_aug": False, "caption_extension": ".txt"})
        self.assertEqual(t["datasets"], [{"resolution": 1024, "batch_size": 2,
                                          "subsets": [{"image_dir": "/workspace/ComfyUI/input/train-fox", "num_repeats": 1}]}])

    def test_bundle_file_blocks_and_validation(self):
        spec = kohya.normalize_bundle(SPEC)
        t = tomllib.loads(kohya.bundle_toml("/b/yue", spec, 4))
        self.assertEqual(t["general"], {"enable_bucket": True, "bucket_no_upscale": True, "flip_aug": False, "caption_extension": ".txt",
                                        "shuffle_caption": True, "keep_tokens_separator": "|||", "caption_tag_dropout_rate": 0.2})
        train1024, train768, val = t["datasets"]
        self.assertEqual((train1024["resolution"], train1024["batch_size"]), (1024, 4))  # full and others: one block per resolution
        self.assertEqual([s["image_dir"] for s in train1024["subsets"]], ["/b/yue/full", "/b/yue/others"])
        self.assertEqual(train1024["subsets"][1]["custom_attributes"], {"diff_output_preservation": True})
        self.assertNotIn("is_reg", json.dumps(t))
        self.assertEqual(train768["subsets"], [{"image_dir": "/b/yue/closeups", "num_repeats": 2, "alpha_mask": True, "caption_tag_dropout_rate": 0.1}])
        self.assertEqual((val["validation_split"], val["validation_seed"]), (1.0, 1234))  # a float: sd-scripts refuses 1
        self.assertIsInstance(val["validation_split"], float)
        self.assertEqual(val["subsets"], [{"image_dir": "/b/yue/val", "alpha_mask": True}])
        self.assertNotIn("validation_split", train1024)

    def test_refused_keys_and_mistakes(self):
        def with_subset(**extra):
            return {**SPEC, "subsets": [{**SPEC["subsets"][0], **extra}]}
        for spec, words in ((with_subset(is_reg=True), "about half"), (with_subset(validation_split=0.1), "validation block"),
                            (with_subset(flip_aug=True), "mirror"), (with_subset(num_repeat=2), "not num_repeat"),
                            (with_subset(conditioning_data_dir="m"), "alpha channel"), (with_subset(image_dir="../x"), "inside the bundle"),
                            ({**SPEC, "subsets": SPEC["subsets"] + [{"name": "again", "image_dir": "full"}]}, "used twice"),
                            ({**SPEC, "general": {"custom_attributes": {"diff_output_preservation": True}}}, "not custom_attributes"),
                            ({**SPEC, "validation": {"validation_split": 0.05, "subsets": [{"image_dir": "v"}]}}, "validation is"),
                            ({**SPEC, "datasets": []}, "does not know"), ({**SPEC, "schema": "other/2"}, "schema")):
            with self.assertRaises(ValueError, msg=spec) as e:
                kohya.normalize_bundle(spec)
            self.assertIn(words, str(e.exception))

    def test_overrides_and_plan(self):
        spec = kohya.normalize_bundle(SPEC)
        s = kohya.with_overrides(spec, {"subsets": {"others": {"num_repeats": 0}, "closeups": {"num_repeats": 3}},
                                        "general": {"caption_tag_dropout_rate": 0.0}, "validation": False})
        self.assertEqual([x["name"] for x in s["subsets"]], ["full", "closeups"])
        self.assertIsNone(s["validation"])
        self.assertEqual(spec["subsets"][1]["num_repeats"], 2)  # the bundle's own spec is untouched
        p = kohya.plan(s, {"full": 10, "closeups": 5}, 4)
        self.assertEqual([(r["samples"], r["share"]) for r in p["subsets"]], [(10, 0.4), (15, 0.6)])
        self.assertEqual((p["samples_per_epoch"], p["steps_per_epoch"]), (25, 7))
        self.assertEqual(trainer._views_to_steps({"views": 30}, 25, 4)["steps"], 188)  # 30 views x 25 samples / batch 4
        for bad in ({"subsets": {"nope": {}}}, {"subsets": {"full": {"is_reg": True}}}, {"subsets": {"full": {"resolution": 512}}},
                    {"subsets": {n: {"num_repeats": 0} for n in ("full", "closeups", "others")}}):
            with self.assertRaises(ValueError, msg=bad):
                kohya.with_overrides(spec, bad)

    def test_caption_rules(self):
        spec = kohya.normalize_bundle(SPEC)
        full = spec["subsets"][0]
        self.assertEqual(kohya.caption_problems(spec, full, {"a.png": CAPTION}), [])
        msgs = kohya.caption_problems(spec, full, {"a.png": None, "b.png": "", "c.png": "yue, 1girl", "d.png": "a ||| b ||| c ||| d"})
        self.assertTrue(any("missing or have an empty" in m and "a.png, b.png" in m for m in msgs))
        self.assertTrue(any("shuffled whole, trigger included" in m and "c.png" in m for m in msgs))
        self.assertTrue(any("more than two" in m and "d.png" in m for m in msgs))
        off = kohya.with_overrides(spec, {"general": {"shuffle_caption": False, "caption_tag_dropout_rate": 0.0}})
        self.assertIn("reach the text encoder as text", kohya.caption_problems(off, off["subsets"][0], {"a.png": CAPTION})[0])
        bare = kohya.normalize_bundle({**SPEC, "general": {"shuffle_caption": True}})
        self.assertIn("keep_tokens_separator is not set", kohya.caption_problems(bare, bare["subsets"][0], {"a.png": CAPTION})[0])
        kept = kohya.with_overrides(spec, {"subsets": {"full": {"keep_tokens": 1}}})
        self.assertEqual(kohya.caption_problems(kept, kept["subsets"][0], {"c.png": "yue, 1girl"}), [])  # the documented fallback

    @unittest.skipUnless(os.environ.get("SD_SCRIPTS_DIR") and os.environ.get("SD_SCRIPTS_PYTHON"), "needs an sd-scripts checkout")
    def test_sd_scripts_accepts_the_files_and_refuses_a_subset_split(self):
        out = Path(tempfile.mkdtemp())
        spec = kohya.normalize_bundle(SPEC)
        files = {"bundle": kohya.bundle_toml(out, spec, 4), "simple": kohya.dataset_toml(out / "full", 1024, 2)}
        files["subset_split"] = files["bundle"].replace("  num_repeats = 1\n", "  num_repeats = 1\n  validation_split = 0.1\n", 1)
        for name, text in files.items():
            (out / f"{name}.toml").write_text(text, encoding="utf-8")
            r = subprocess.run([os.environ["SD_SCRIPTS_PYTHON"], "-m", "library.config_util", "--support_dreambooth", "--support_finetuning",
                                "--support_dropout", str(out / f"{name}.toml")], cwd=os.environ["SD_SCRIPTS_DIR"], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            if name == "subset_split":
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("extra keys not allowed", r.stdout + r.stderr)
            else:
                self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])


class Bundles(Temp):
    def test_upload_keeps_files_byte_for_byte(self):
        files = bundle_files()
        files[".DS_Store"] = b"x"
        files["__MACOSX/full/._p0.png"] = b"x"
        r = self.upload("yue-v4", zip_of(files, top="yue-v4/"))  # wrapped in a folder, as zipping a folder does
        root = bundles.path("yue-v4")
        self.assertEqual((root / "full" / "p0.png").read_bytes(), files["full/p0.png"])  # RGBA kept, nothing resized or cropped
        self.assertFalse((root / ".DS_Store").exists())
        self.assertEqual(r["left_out"], 2)
        kept = {k: v for k, v in files.items() if not k.startswith((".", "__MACOSX"))}
        expect = hashlib.sha256("".join(f"{p}\t{hashlib.sha256(kept[p]).hexdigest()}\n" for p in sorted(kept)).encode()).hexdigest()
        self.assertEqual(r["bundle_sha256"], expect)  # the documented algorithm, so the pipeline can compute it first
        self.assertEqual(r["manifest_sha256"], hashlib.sha256(files["manifest.json"]).hexdigest())
        self.assertEqual(r["counts"], {"full": 4, "closeups": 3, "others": 2, "val": 2})
        self.assertEqual(r["sizes"]["full"], {"64x96": 4})
        self.assertEqual((r["plan"]["samples_per_epoch"], r["plan"]["validation_pictures"]), (12, 2))
        self.assertEqual(r["warnings"], [])
        self.assertTrue(self.upload("yue-v4", zip_of(files))["unchanged"])  # a retry changes nothing
        other = dict(files, **{"full/p0.txt": b"yue, yue_hair ||| 1girl, sitting"})
        with self.assertRaises(FileExistsError):
            self.upload("yue-v4", zip_of(other))
        self.assertEqual([b["name"] for b in bundles.listing()], ["yue-v4"])
        self.assertEqual(bundles.verify("yue-v4")["bundle_sha256"], expect)
        (root / "full" / "p0.txt").write_text("yue, edited ||| 1girl", encoding="utf-8")
        (root / "full" / "extra.png").write_bytes(png())
        with self.assertRaises(ValueError) as e:
            bundles.verify("yue-v4")
        self.assertIn("changed: full/p0.txt", str(e.exception))
        self.assertIn("added: full/extra.png", str(e.exception))

    def test_tar_and_refusals(self):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as t:
            for name, data in bundle_files().items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                t.addfile(info, io.BytesIO(data))
        self.assertEqual(self.upload("from-tar", buf.getvalue())["counts"]["val"], 2)
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as t:
            link = tarfile.TarInfo("full/link.png")
            link.type, link.linkname = tarfile.SYMTYPE, "/etc/passwd"
            t.addfile(link)
        with self.assertRaises(ValueError):
            self.upload("links", buf.getvalue())
        with self.assertRaises(ValueError):
            self.upload("escape", zip_of({**bundle_files(), "../evil.txt": b"x"}))
        with self.assertRaises(ValueError):
            self.upload("not-an-archive", b"hello")
        no_sep = bundle_files(caption="yue, 1girl, solo")
        with self.assertRaises(ValueError) as e:
            self.upload("bad-captions", zip_of(no_sep))
        self.assertIn("shuffled whole", str(e.exception))
        broken = bundle_files()
        broken["full/p1.txt"] = b""
        broken["closeups/p0.txt"] = b"\xef\xbb\xbf" + CAPTION.encode()
        del broken["sample_prompts.txt"]
        with self.assertRaises(ValueError) as e:
            self.upload("broken", zip_of(broken))
        for words in ("empty first line", "byte-order mark", "sample_prompts"):
            self.assertIn(words, str(e.exception))
        self.assertEqual([p.name for p in bundles.ROOT.iterdir() if p.name.startswith(".incoming")], [])  # nothing half-installed
        flat = bundle_files()
        flat["full/p0.png"] = png(rgba=False)
        self.assertIn("no alpha channel", self.upload("flat", zip_of(flat))["warnings"][0])


class FakeProc:
    pid, returncode = 4242, None


class Runs(Temp):
    def checkpoint(self, name="amanatsuIllustrious_v2.safetensors"):
        d = config.MODELS_DIR / "checkpoints"
        d.mkdir(parents=True, exist_ok=True)
        safetensors(d / name)
        return name, hashlib.sha256((d / name).read_bytes()).hexdigest()

    def start(self, req):
        async def spawn(*args, **kwargs):
            return FakeProc()

        async def no_comfy(*a, **k):
            raise OSError("no ComfyUI here")

        saved = (kohya.asyncio.create_subprocess_exec, trainer.create.comfy)
        kohya.asyncio.create_subprocess_exec, trainer.create.comfy = spawn, no_comfy
        try:
            return asyncio.run(trainer.start(req))
        finally:
            kohya.asyncio.create_subprocess_exec, trainer.create.comfy = saved

    def test_bundle_run_is_pinned_recorded_and_written(self):
        self.upload("yue-v4", zip_of(bundle_files()))
        info = bundles.info("yue-v4")
        model, digest = self.checkpoint()
        req = {"bundle": "yue-v4", "model": model, "model_sha256": digest, "manifest_sha256": info["manifest_sha256"],
               "bundle_sha256": info["bundle_sha256"], "name": "Yue v4 arm B", "views": 30, "batch_size": 4, "rank": 32,
               "network_args": {"conv_dim": 16, "conv_alpha": 8}, "optimizer": "AdamW8bit", "sample_every": 50,
               "subsets": {"others": {"num_repeats": 2}}}
        for key, value in (("model_sha256", "0" * 64), ("manifest_sha256", "1" * 64), ("bundle_sha256", "2" * 64)):
            with self.assertRaises(ValueError, msg=key):
                self.start({**req, key: value})
        with self.assertRaises(ValueError):  # the overrides switch tag handling off: the captions would be trained with '|||'
            self.start({**req, "general": {"shuffle_caption": False, "caption_tag_dropout_rate": 0.0}})
        run = self.start(req)
        self.assertEqual((run["output"], run["bundle"], run["model_sha256"], run["manifest_sha256"]),
                         ("yue-v4-arm-b", "yue-v4", digest, info["manifest_sha256"]))
        self.assertEqual(run["plan"]["samples_per_epoch"], 4 + 3 * 2 + 2 * 2)
        self.assertEqual((run["steps"], run["save_every"], run["ema"], run["max_token_length"]), (105, 10, 0.2, 225))  # 30 x 14 / 4
        self.assertEqual(run["prediction"]["type"], "epsilon")
        out = Path(run["run_dir"])
        toml = tomllib.loads((out / "dataset.toml").read_text(encoding="utf-8"))
        self.assertEqual(toml["datasets"][-1]["validation_split"], 1.0)
        self.assertEqual([s["num_repeats"] for s in toml["datasets"][0]["subsets"] if "num_repeats" in s], [1, 2])
        sh = (out / "run.sh").read_text(encoding="utf-8")
        for words in ("--run_control", "--validate_every_n_steps", "sample_prompts.txt", "lora_post_hoc_ema.py",
                      f"manifest_sha256={info['manifest_sha256']}", f"model_sha256={digest}", "conv_dim=16"):
            self.assertIn(words, sh)
        self.assertTrue((out / "sample_prompts.txt").is_file())
        with self.assertRaises(ValueError):  # one sd-scripts run at a time
            self.start(req)
        with self.assertRaises(ValueError):  # a bundle a run is using stays
            asyncio.run(trainer.bundle_delete("yue-v4"))

    def finished_run(self, state, files=(), error=None, **extra):
        run = {"id": "kohya-1-yue", "output": "yue", "at": 0, "pid": 0, "state": "running", "run_dir": str(kohya.RUN_DIR / "kohya-1-yue"), **extra}
        out = Path(run["run_dir"])
        (out / "yue_run").mkdir(parents=True, exist_ok=True)
        status = {"state": state, "progress": {"global_step": 1000, "max_train_steps": 1000}, "loss": {"average": 0.05}, "error": error,
                  "last_checkpoint": {"path": str(out / "yue-step00000420.safetensors"), "step": 420}}
        (out / "yue_run" / "status.json").write_text(json.dumps(status), encoding="utf-8")
        for f, meta in files:
            safetensors(out / f, metadata=meta)
        return run

    def test_states_from_status_json(self):
        meta = {"ss_new_sd_model_hash": AMANATSU_V2}
        run = self.finished_run("finished", [("yue-step00000500.safetensors", meta), ("yue.safetensors", meta), ("yue-ema.safetensors", meta)],
                                model_sha256=AMANATSU_V2, ema=0.2)
        kohya.poll(run)
        self.assertEqual((run["state"], run["lora"], run["ema_lora"], run["checkpoints"]),
                         ("done", "yue.safetensors", "yue-ema.safetensors", ["yue-step00000500.safetensors"]))
        self.assertTrue((config.MODELS_DIR / "loras" / "yue-ema.safetensors").is_file())
        self.assertEqual(run["progress"], {"value": 1000, "max": 1000, "loss": 0.05})

        run = self.finished_run("stopped", [("yue-step00000420.safetensors", meta)])  # a run-control stop: no final file by design
        kohya.poll(run)
        self.assertEqual((run["state"], run["lora"]), ("stopped", "yue-step00000420.safetensors"))
        self.assertTrue((Path(run["run_dir"]) / "yue-step00000420.safetensors").is_file())  # copied, the run keeps its checkpoints

        run = self.finished_run("failed", error={"type": "OutOfMemoryError", "message": "CUDA out of memory"})
        kohya.poll(run)
        self.assertEqual((run["state"], run["error"]), ("failed", "OutOfMemoryError: CUDA out of memory"))

        wrong = self.finished_run("finished", [("yue.safetensors", {"ss_new_sd_model_hash": "f" * 64})], model_sha256=AMANATSU_V2)
        kohya.poll(wrong)
        self.assertEqual(wrong["state"], "failed")
        self.assertIn("not the pinned", wrong["error"])
        self.assertTrue((Path(wrong["run_dir"]) / "yue.safetensors").is_file())  # left where it is

    def test_progress_and_notes(self):
        run = {"id": "r2", "output": "yue", "at": 0, "pid": 0, "state": "running"}
        kohya.RUN_DIR.mkdir(parents=True, exist_ok=True)
        kohya.log_path("r2").write_text("steps:  10%|#  | 100/1000 [01:40<15:00, 1.0s/it, avr_loss=0.07]\r"
                                        "validation steps:  75%|#######5  | 3/4 [00:01<00:00]\r", encoding="utf-8")
        kohya._alive, alive = (lambda r: True), kohya._alive
        try:
            kohya.poll(run)
            self.assertEqual(run["progress"], {"value": 100, "max": 1000, "loss": 0.07})  # not 3/4 from the validation bar
            run2 = self.finished_run("paused")
            run2["id"] = "r2"
            kohya.poll(run2)
            self.assertEqual((run2["state"], run2["progress"]["value"]), ("running", 1000))
            self.assertIn("Paused", run2["note"])
            kohya.log_path("r2").write_text("[kohya] downloading sd-scripts v0.13.1\n", encoding="utf-8")
            run3 = {"id": "r2", "output": "yue", "at": 0, "pid": 0, "state": "running"}
            kohya.poll(run3)
            self.assertIn("Installing the trainer", run3["note"])
        finally:
            kohya._alive = alive

    def test_commands_are_files_sd_scripts_reads(self):
        run = self.finished_run("running")
        r = kohya.send(run, "sample", {"prompts": ["yue, 1girl --w 832 --h 1216"], "indices": [0], "overrides": {"seed": 5, "bad": 1}})
        sent = json.loads((Path(run["run_dir"]) / "yue_run" / "commands" / r["file"]).read_text(encoding="utf-8"))
        self.assertEqual(sent, {"command": "sample", "prompts": ["yue, 1girl --w 832 --h 1216"], "indices": [0], "overrides": {"seed": 5}})
        self.assertTrue(re.fullmatch(r"\d+_sample\.json", r["file"]))
        stop = kohya.send(run, "stop")
        self.assertEqual(stop["sent"], {"command": "stop", "save": True, "save_state": False})
        for bad in (("restart", {}), ("sample", {"prompts": ["a\nb"]})):
            with self.assertRaises(ValueError):
                kohya.send(run, *bad)
        ended = self.finished_run("finished")
        with self.assertRaises(ValueError):
            kohya.send(ended, "save")
        fresh = {"id": "x", "output": "yue", "run_dir": str(self.dir / "nothing-yet")}
        with self.assertRaises(ValueError):  # sd-scripts expires commands sent before its first step
            kohya.send(fresh, "stop")

    def test_run_files_stay_inside_the_run_folder(self):
        run = self.finished_run("finished", [("yue-step00000500.safetensors", {})])
        trainer._save_runs([{**run, "engine": "kohya", "state": "done"}])
        self.assertEqual(trainer.run_file(run["id"], "yue-step00000500.safetensors").name, "yue-step00000500.safetensors")
        self.assertEqual(trainer.run_file(run["id"], "yue_run/status.json").name, "status.json")
        with self.assertRaises(ValueError):
            trainer.run_file(run["id"], "../../train.json")
        d = trainer.run_details(run["id"])
        self.assertEqual(d["status"]["state"], "finished")
        self.assertIn("yue-step00000500.safetensors", [f["path"] for f in d["files"]])
        self.assertEqual(asyncio.run(trainer.forget(run["id"], delete_files=True))["files_deleted"], True)
        self.assertFalse(Path(run["run_dir"]).exists())


class SetupScript(unittest.TestCase):
    def test_the_pin_matches_and_old_installs_are_replaced(self):
        sh = (REPO / "lib" / "kohya-setup.sh").read_text(encoding="utf-8")
        self.assertIn(f"PIN_REF={kohya.SD_SCRIPTS[0]}", sh)
        self.assertIn(f"PIN_COMMIT={kohya.SD_SCRIPTS[1]}", sh)
        self.assertNotIn("sd3", re.sub(r"#.*", "", sh))  # the frozen v0.11.0 branch is gone
        self.assertIn('rm -rf "$SCRIPTS"', sh)
        self.assertIn('rm -rf "$VENV"', sh)
        self.assertIn("lycoris-lora==4.1.3", sh)


if __name__ == "__main__":
    unittest.main()
