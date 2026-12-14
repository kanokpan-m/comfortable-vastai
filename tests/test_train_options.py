"""Offline tests for the Train screen's wider sd-scripts options (kohya.py, trainer.py): optimizers and their
arguments, regularisation, dataset caption options and mirroring, sample prompts, starting from a LoRA, presets,
the loss summary and samples of a run, step checkpoints published as LoRAs, and dataset zips in and out."""
import asyncio
import io
import json
import os
import tomllib
import unittest
import zipfile
from pathlib import Path

from test_kohya import FakeProc, Temp, png, safetensors  # sets the workspace and the import path
from comfortable import config, kohya, trainer


def pairs(cmd):
    return dict(zip(cmd, cmd[1:]))


class Options(unittest.TestCase):
    def test_optimizers_get_their_arguments_and_rates(self):
        o = kohya.train_options({"optimizer": "prodigy"})
        self.assertEqual((o["optimizer"], o["learning_rate"]), ("Prodigy", 1.0))
        cmd = kohya.command("m", "t", "o", "n", o)
        i = cmd.index("--optimizer_args")
        self.assertEqual(cmd[i + 1:i + 6], list(kohya.OPTIMIZER_ARGS["Prodigy"]))
        with self.assertRaises(ValueError):  # Prodigy's rate is a multiplier: 1e-4 would never learn
            kohya.train_options({"optimizer": "Prodigy", "learning_rate": 1e-4})
        with self.assertRaises(ValueError):  # and an AdamW run at 1.0 would wreck the LoRA
            kohya.train_options({"learning_rate": 1.0})
        te = kohya.train_options({"optimizer": "Prodigy", "text_encoder": True})
        self.assertEqual(te["text_encoder_lr"], 1.0)  # only the first group's rate counts with Prodigy
        self.assertIn("relative_step=False", kohya.command("m", "t", "o", "n", kohya.train_options({"optimizer": "Adafactor"})))
        self.assertEqual(kohya.train_options({"optimizer": "Lion"})["learning_rate"], 3e-5)
        self.assertNotIn("--optimizer_args", kohya.command("m", "t", "o", "n", kohya.train_options({})))

    def test_scheduler_restarts_noise_and_regularisation(self):
        o = kohya.train_options({"lr_scheduler": "cosine_with_restarts", "lr_restarts": 4, "noise_offset": 0.5,
                                 "network_dropout": 0.1, "scale_weight_norms": 1, "loss": "none", "sample_first": True})
        cmd = kohya.command("m", "t", "o", "n", o, sample_prompts="/r/p.txt", network_weights="/models/loras/old.safetensors")
        p = pairs(cmd)
        self.assertEqual((p["--lr_scheduler_num_cycles"], p["--noise_offset"], p["--network_dropout"], p["--scale_weight_norms"]),
                         ("4", "0.2", "0.1", "1"))  # noise offset is capped at 0.2
        self.assertEqual(p["--network_weights"], "/models/loras/old.safetensors")
        self.assertIn("--sample_at_first", cmd)
        self.assertNotIn("--min_snr_gamma", cmd)
        self.assertNotIn("--debiased_estimation_loss", cmd)
        self.assertNotIn("--lr_scheduler_num_cycles", kohya.command("m", "t", "o", "n", kohya.train_options({})))
        with self.assertRaises(ValueError):  # LyCORIS has no --network_dropout of networks.lora
            kohya.train_options({"network": "lokr", "network_dropout": 0.1})

    def test_dataset_options_and_mirroring(self):
        o = kohya.dataset_options({"shuffle_caption": True, "keep_tokens": 1, "caption_dropout_rate": 0.05, "num_repeats": 0,
                                   "flip_aug": True, "steps": 5})
        self.assertEqual(o, {"shuffle_caption": True, "keep_tokens": 1, "caption_dropout_rate": 0.05, "num_repeats": 1, "flip_aug": True})
        t = tomllib.loads(kohya.dataset_toml("/in/train-fox", 1024, 2, o))
        self.assertTrue(t["general"]["flip_aug"])
        self.assertEqual(t["datasets"][0]["subsets"][0], {"image_dir": "/in/train-fox", "num_repeats": 1, "shuffle_caption": True,
                                                          "keep_tokens": 1, "caption_dropout_rate": 0.05})
        self.assertEqual(kohya.dataset_options({}), {"num_repeats": 1})
        for bad in ({"flip_aug": "yes"}, {"keep_tokens": "two"}):
            with self.assertRaises(ValueError, msg=bad):
                kohya.dataset_options(bad)

    def test_sample_prompt_file(self):
        text = kohya.sample_prompt_file("fox girl, smiling\n# a note\n\nfox girl, running --w 832 --h 1216 --d 7", 768)
        self.assertEqual(text.splitlines(), ["fox girl, smiling --w 768 --h 768 --s 28 --l 6 --d 1234",
                                             "fox girl, running --w 832 --h 1216 --d 7 --s 28 --l 6"])
        self.assertEqual(kohya.sample_prompt_file(""), "")
        with self.assertRaises(ValueError):
            kohya.sample_prompt_file("\n".join(["x"] * 21))

    def test_presets_are_valid_options(self):
        for key, preset in trainer.PRESETS.items():
            s = preset["settings"]
            kohya.train_options(s)
            kohya.dataset_options(s)
            self.assertTrue(set(s) <= set(trainer.SETTING_KEYS), key)


class RunsAndFiles(Temp):
    def dataset(self, n=4, caption="fox"):
        d = trainer.create_dataset("fox")
        folder = trainer._folder("fox")
        for i in range(n):
            (folder / f"p{i}.png").write_bytes(png(rgba=False))
            (folder / f"p{i}.txt").write_text(f"{caption}, tag{i}", encoding="utf-8")
        return d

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

    def test_dataset_run_with_options_prompts_and_a_start_lora(self):
        self.dataset()
        (config.MODELS_DIR / "checkpoints").mkdir(parents=True)
        safetensors(config.MODELS_DIR / "checkpoints" / "illu.safetensors")
        (config.MODELS_DIR / "loras").mkdir(parents=True)
        safetensors(config.MODELS_DIR / "loras" / "fox-old.safetensors")
        req = {"dataset": "fox", "model": "illu.safetensors", "folder": "checkpoints", "family": "sdxl", "views": 10, "batch_size": 2,
               "num_repeats": 2, "shuffle_caption": True, "keep_tokens": 1, "flip_aug": True, "checkpoints": 4, "ema": True,
               "sample_prompts": "fox, sitting", "sample_every": 20, "network_weights": "fox-old.safetensors", "resolution": 768}
        with self.assertRaises(ValueError):
            self.start({**req, "network_weights": "missing.safetensors"})
        run = self.start(req)
        self.assertEqual(run["steps"], 40)  # 10 views x 4 pictures x 2 repeats / 2 per step
        self.assertEqual((run["save_every"], run["ema"]), (10, 0.2))  # 4 checkpoints
        self.assertEqual((run["network_weights"], run["resolution"], run["sample_prompts"]), ("fox-old.safetensors", 768, True))
        self.assertEqual(run["settings"]["num_repeats"], 2)  # remembered for "Train again"
        out = Path(run["run_dir"])
        t = tomllib.loads((out / "dataset.toml").read_text(encoding="utf-8"))
        self.assertEqual((t["general"]["flip_aug"], t["datasets"][0]["resolution"], t["datasets"][0]["subsets"][0]["num_repeats"]), (True, 768, 2))
        self.assertIn("--w 768", (out / "sample_prompts.txt").read_text(encoding="utf-8"))
        sh = (out / "run.sh").read_text(encoding="utf-8")
        for words in ("--network_weights", "fox-old.safetensors", "--sample_every_n_steps", "--save_every_n_steps"):
            self.assertIn(words, sh)

    def test_loss_summary_samples_and_publishing_a_checkpoint(self):
        out = kohya.RUN_DIR / "kohya-1-fox"
        run = {"id": "kohya-1-fox", "output": "fox", "run_dir": str(out), "engine": "kohya", "state": "running", "at": 0}
        (out / "fox_run").mkdir(parents=True)
        rows = [{"step": s, "epoch": 1, "image": f"/in/train-fox/p{i}", "timestep": 500, "loss": 0.1 + (0.5 if i == 3 else 0) + s / 1000}
                for s in range(1, 11) for i in range(4)]
        rows.append({"step": 11, "image": "/in/p0", "loss": "nan"})
        (out / "fox_run" / "loss.jsonl").write_text("\n".join(map(json.dumps, rows)) + "\nnot json\n", encoding="utf-8")
        loss = kohya.loss_summary(run, points=5)
        self.assertEqual(len(loss["curve"]), 5)
        self.assertEqual(loss["curve"][-1][0], 10)
        self.assertEqual(loss["pictures"][0]["image"], "p3")  # the picture with the highest loss comes first
        (out / "sample").mkdir()
        for f in ("fox_000020_00_20261207120000_1234.png", "fox_000010_01_20261207110000_1234.png", "notes.txt"):
            (out / "sample" / f).write_bytes(b"x")
        os.utime(out / "sample" / "fox_000010_01_20261207110000_1234.png", (1, 1))
        self.assertEqual([(x["step"], x["index"]) for x in kohya.samples(run)], [(10, 1), (20, 0)])
        safetensors(out / "fox-step00000250.safetensors")
        os.utime(out / "fox-step00000250.safetensors", (1, 1))
        trainer._save_runs([run])
        self.assertEqual(trainer.publish_checkpoint("kohya-1-fox", "fox-step00000250.safetensors")["lora"], "fox-step250.safetensors")
        self.assertTrue((out / "fox-step00000250.safetensors").is_file())  # copied, not moved
        with self.assertRaises(FileNotFoundError):
            trainer.publish_checkpoint("kohya-1-fox", "../../models/x.safetensors")

    def test_zip_in_with_captions_and_out(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("fox/a.png", png(rgba=False))
            z.writestr("fox/a.txt", "fox, red scarf\nsecond line")
            z.writestr("fox/b.png", png(rgba=False))
            z.writestr("__MACOSX/fox/._a.png", b"junk")
        loose = [("c.png", png(rgba=False)), ("c.txt", b"fox, sitting")]
        d = asyncio.run(trainer.add_pictures("fox", [("set.zip", buf.getvalue()), *loose], 1024, "fox"))
        caps = {i["file"]: i["caption"] for i in d["items"]}
        self.assertEqual(caps, {"a.png": "fox, red scarf", "b.png": "fox", "c.png": "fox, sitting"})
        self.assertTrue(all(i["width"] > 0 for i in d["items"]))
        path = trainer.zip_dataset("fox")
        with zipfile.ZipFile(path) as z:
            self.assertEqual(sorted(z.namelist()), ["fox/a.png", "fox/a.txt", "fox/b.png", "fox/b.txt", "fox/c.png", "fox/c.txt"])

    def test_bulk_caption_edits(self):
        self.dataset(3)
        self.assertEqual(trainer.edit_captions("fox", add="solo, 1girl", where="front")["changed"], 3)
        self.assertEqual(trainer.dataset("fox")["items"][0]["caption"], "fox, solo, 1girl, tag0")
        self.assertEqual(trainer.edit_captions("fox", find="TAG1", replace="red scarf")["changed"], 1)
        self.assertEqual(trainer.dataset("fox")["items"][1]["caption"], "fox, solo, 1girl, red scarf")
        trainer.edit_captions("fox", find="solo")
        self.assertNotIn("solo", trainer.dataset("fox")["items"][2]["caption"])
        with self.assertRaises(ValueError):
            trainer.edit_captions("fox")


if __name__ == "__main__":
    unittest.main()
