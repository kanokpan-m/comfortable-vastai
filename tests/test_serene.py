"""Offline tests for the Serene screen's graph builder (dashboard/comfortable/serene.py) and the LoRA
trainer (trainer.py): which nodes a request turns into and how they are wired. ComfyUI is not needed.
"""
import asyncio
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("COMFORTABLE_WORKSPACE", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "dashboard"))
from comfortable import kohya, serene, speedup, trainer  # noqa: E402

HAVE = {"loras": {"speed/dmd2_sdxl_4step_lora.safetensors", "a.safetensors", "krea2_style_reference.safetensors",
                  "moss_image_edit_lora_rank_64_bf16.safetensors"},
        "text_encoders": {"qwen_3_4b.safetensors", "sub/qwen_3_06b_base.safetensors"}, "vae": {"ae.safetensors"},
        "model_patches": {"anima-lllite-inpainting-v2.safetensors"}, "checkpoints": set(), "diffusion_models": set()}
SDXL = {"model": "wai.safetensors", "folder": "checkpoints"}
QWEN = "qwen_image_2.1_turbo_int8_convrot.safetensors"


def classes(g):
    return {n["class_type"] for n in g.values()}


def reachable(g, start="save"):
    """Node ids the output node depends on; every link must point at a node that exists."""
    seen, todo = set(), [start]
    while todo:
        nid = todo.pop()
        if nid in seen:
            continue
        seen.add(nid)
        for v in g[nid]["inputs"].values():
            if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str):
                assert v[0] in g, f"{nid} links to missing node {v[0]}"
                todo.append(v[0])
    return seen


class FamilyTests(unittest.TestCase):
    def test_family_from_name_folder_and_base_model(self):
        f = serene.family_of
        self.assertEqual(f("WAI-Nsfw-Illustrious-17.safetensors", "checkpoints"), "sdxl")
        self.assertEqual(f("anima-base-v1.0.safetensors", "diffusion_models"), "anima")
        self.assertEqual(f("PornMaster z-image Turbo V3.5_fp8.safetensors", "diffusion_models"), "zimage")
        self.assertEqual(f("snofs_krea_v1_4_TURBO_int8_convrot.safetensors", "diffusion_models", "Krea 2 Turbo"), "krea2")
        self.assertEqual(f(QWEN, "diffusion_models"), "qwen21")
        self.assertEqual(f("moss_image_sft_int8_convrot.safetensors", "diffusion_models"), "moss")
        self.assertIsNone(f("wan2.2_i2v_high.safetensors", "diffusion_models"))


class BuildTests(unittest.TestCase):
    def test_sdxl_text_to_image_with_many_loras_and_a_vae(self):
        loras = [{"name": f"l{i}.safetensors", "strength": 0.5} for i in range(12)]
        g, used = serene.build({**SDXL, "prompt": "a fox", "negative": "blurry", "loras": loras, "vae": "sdxl_vae.safetensors",
                                "count": 4, "seed": 7, "width": 830, "height": 1216}, HAVE)
        self.assertEqual(used["family"], "sdxl")
        self.assertEqual((used["seed"], used["steps"], used["sampler"]), (7, 25, "euler_ancestral"))
        self.assertEqual(g["lora12"]["inputs"]["model"], ["lora11", 0])
        self.assertEqual(g["lora12"]["inputs"]["clip"], ["lora11", 1])
        self.assertEqual(g["lora1"]["inputs"]["model"], ["model", 0])
        self.assertEqual(g["sample"]["inputs"]["model"], ["lora12", 0])
        self.assertEqual(g["pos"]["inputs"]["clip"], ["lora12", 1])
        self.assertEqual(g["decode"]["inputs"]["vae"], ["vae", 0])  # the chosen VAE, not the baked one
        self.assertEqual(g["latent"]["inputs"], {"width": 816, "height": 1216, "batch_size": 4})
        self.assertEqual(g["neg"]["inputs"]["text"], "blurry")
        reachable(g)

    def test_same_request_same_graph_except_the_seed(self):
        a, _ = serene.build({"model": "z_image_turbo_bf16.safetensors", "prompt": "x", "seed": 1}, HAVE)
        b, _ = serene.build({"model": "z_image_turbo_bf16.safetensors", "prompt": "x", "seed": 2}, HAVE)
        self.assertEqual([k for k in a if a[k] != b[k]], ["sample"])  # ComfyUI's cache keeps everything else

    def test_fast_mode_adds_the_speed_lora_first(self):
        g, used = serene.build({**SDXL, "fast": True, "loras": [{"name": "a.safetensors"}]}, HAVE)
        self.assertEqual(g["lora1"]["inputs"]["lora_name"], "speed/dmd2_sdxl_4step_lora.safetensors")  # found in its sub-folder
        self.assertEqual(g["lora2"]["inputs"]["lora_name"], "a.safetensors")
        self.assertEqual((used["steps"], used["cfg"], used["sampler"]), (8, 1.5, "euler"))
        with self.assertRaises(ValueError):
            serene.build({"model": "krea2_turbo_fp8_scaled.safetensors", "fast": True}, HAVE)  # its 4-step LoRA isn't installed

    def test_draft_decodes_with_the_tiny_vae_and_saves_nothing(self):
        have = {**HAVE, "vae_approx": {"taesdxl_encoder.safetensors", "taesdxl_decoder.safetensors"}}
        g, _ = serene.build({**SDXL, "draft": True}, have)
        self.assertEqual(g["decode"]["inputs"]["vae"], ["tiny-vae", 0])
        self.assertEqual(g["save"]["class_type"], "PreviewImage")
        g, _ = serene.build({**SDXL, "draft": True}, HAVE)  # not installed: a normal run
        self.assertEqual(g["save"]["class_type"], "SaveImage")

    def test_zimage_uses_its_own_loaders_and_a_zeroed_negative(self):
        g, used = serene.build({"model": "z_image_turbo_bf16.safetensors", "prompt": "x", "loras": [{"name": "a.safetensors", "strength": 0.6}]}, HAVE)
        self.assertEqual(g["clip"]["inputs"], {"clip_name": "qwen_3_4b.safetensors", "type": "lumina2", "device": "default"})
        self.assertEqual(g["lora1"]["class_type"], "LoraLoaderModelOnly")
        self.assertEqual(g["shift"]["inputs"]["model"], ["lora1", 0])
        self.assertEqual(g["neg"]["class_type"], "ConditioningZeroOut")
        self.assertEqual(g["latent"]["class_type"], "EmptySD3LatentImage")
        self.assertEqual((used["steps"], used["cfg"]), (8, 1.0))

    def test_image_to_image_and_inpaint(self):
        g, used = serene.build({**SDXL, "image": "in.png", "denoise": 0.5, "count": 2}, HAVE)
        self.assertEqual(g["encode"]["inputs"]["pixels"], ["image", 0])
        self.assertEqual(g["image"]["inputs"]["width"], 832)
        self.assertEqual(g["sample"]["inputs"]["latent_image"], ["batch", 0])
        self.assertEqual(used["denoise"], 0.5)
        self.assertNotIn("latent", g)
        g, used = serene.build({**SDXL, "image": "in.png", "mask": "m.png"}, HAVE)
        self.assertEqual(g["masked"]["inputs"], {"samples": ["encode", 0], "mask": ["mask-grow", 0]})
        self.assertEqual(g["paste"]["inputs"]["destination"], ["image", 0])
        self.assertEqual(g["save"]["inputs"]["images"], ["paste", 0])
        self.assertEqual(used["denoise"], 0.85)
        self.assertEqual(g["sample"]["inputs"]["model"], ["soft-mask", 0])
        reachable(g)
        with self.assertRaises(ValueError):
            serene.build({**SDXL, "mask": "m.png"}, HAVE)

    def test_upscale_redraws_a_result_bigger(self):
        have = {**HAVE, "upscale_models": {"4x-UltraSharp.pth"}}
        g, used = serene.build({**SDXL, "image": "serene-1.png", "width": 1248, "height": 1824, "denoise": 0.35,
                                "upscaler": "4x-UltraSharp.pth", "upscaled": True}, have)
        self.assertEqual(g["image-upscaled"]["inputs"]["upscale_model"], ["image-upscaler", 0])
        self.assertEqual(g["image"]["inputs"]["image"], ["image-upscaled", 0])
        self.assertEqual((g["image"]["inputs"]["width"], g["image"]["inputs"]["height"]), (1248, 1824))
        self.assertEqual(g["sample"]["inputs"]["denoise"], 0.35)
        self.assertTrue(g["save"]["inputs"]["filename_prefix"].endswith("-upscaled"))
        self.assertEqual((used["width"], used["height"]), (1248, 1824))
        reachable(g)
        g, _ = serene.build({**SDXL, "image": "serene-1.png", "width": 1248, "height": 1824}, have)  # no model: a plain resize
        self.assertNotIn("image-upscaler", g)
        with self.assertRaises(ValueError):
            serene.build({**SDXL, "image": "x.png", "upscaler": "missing.pth"}, have)

    def test_anima_inpaints_with_its_patch_when_installed(self):
        g, used = serene.build({"model": "anima-base-v1.0.safetensors", "image": "in.png", "mask": "m.png", "mask_grow": 0}, HAVE)
        self.assertEqual(g["inpaint-apply"]["inputs"]["mask"], ["mask", 0])
        self.assertEqual(g["clip"]["inputs"]["clip_name"], "sub/qwen_3_06b_base.safetensors")
        self.assertIn("latent", g)
        self.assertNotIn("encode", g)
        self.assertEqual(used["denoise"], 1.0)
        g, used = serene.build({"model": "anima-turbo-v1.1.safetensors"}, HAVE)
        self.assertEqual((used["steps"], used["cfg"]), (10, 1.0))  # a turbo build samples like one

    def test_controlnets_per_family(self):
        c = [{"image": "pose.png", "model": "union.safetensors", "preprocessor": "canny", "strength": 0.7, "end": 0.8},
             {"image": "d.png", "model": "depth.safetensors"}]
        g, _ = serene.build({**SDXL, "controls": c}, HAVE)
        self.assertEqual(g["control1"]["class_type"], "ControlNetApplyAdvanced")
        self.assertEqual(g["control1"]["inputs"]["image"], ["control1-canny", 0])
        self.assertEqual(g["control2"]["inputs"]["positive"], ["control1", 0])
        self.assertEqual(g["sample"]["inputs"]["negative"], ["control2", 1])
        reachable(g)
        g, _ = serene.build({"model": "z_image_turbo_bf16.safetensors", "controls": c[:1]}, HAVE)
        self.assertEqual(g["control1"]["class_type"], "QwenImageDiffsynthControlnet")
        self.assertEqual(g["shift"]["inputs"]["model"], ["model", 0])
        self.assertEqual(g["sample"]["inputs"]["model"], ["control1", 0])
        g, _ = serene.build({"model": "anima-base-v1.0.safetensors", "controls": [{**c[0], "preprocessor": "lineart"}]}, HAVE)
        self.assertEqual(g["control1"]["class_type"], "AnimaLLLiteApply")
        self.assertEqual(g["control1"]["inputs"]["image"], ["control1-invert", 0])
        g, _ = serene.build({**SDXL, "controls": [{**c[0], "preprocessor": "pose"}]}, HAVE)
        self.assertEqual(g["control1"]["inputs"]["image"], ["control1-pose", 0])
        reachable(g)
        with self.assertRaises(ValueError):
            serene.build({"model": "krea2_turbo_fp8_scaled.safetensors", "controls": c}, HAVE)

    def test_reference_pictures(self):
        g, _ = serene.build({"model": "krea2_turbo_fp8_scaled.safetensors", "prompt": "x", "references": ["style.png"]}, HAVE)
        self.assertEqual(g["lora1"]["inputs"]["lora_name"], "krea2_style_reference.safetensors")
        self.assertEqual(g["pos-text"]["inputs"]["image1"], ["ref1", 0])
        self.assertEqual(g["pos"]["class_type"], "FluxKontextMultiReferenceLatentMethod")
        self.assertEqual(g["flux-shift"]["inputs"]["model"], ["lora1", 0])
        reachable(g)
        g, _ = serene.build({**SDXL, "references": ["a.png", "b.png"]}, HAVE)
        self.assertEqual(g["ipadapter2"]["inputs"]["model"], ["ipadapter1", 0])
        self.assertEqual(g["sample"]["inputs"]["model"], ["ipadapter2", 0])
        info = {c: {} for c in classes(g) if not c.startswith("IPAdapter")}
        self.assertEqual(serene.check_nodes(g, info), ["IPAdapter", "IPAdapterUnifiedLoader"])
        with self.assertRaises(ValueError):
            serene.build({"model": "z_image_turbo_bf16.safetensors", "references": ["a.png"]}, HAVE)

    def test_qwen_edit_with_references(self):
        g, used = serene.build({"model": QWEN, "edit": True, "image": "in.png", "prompt": "make it night",
                                "references": ["r1.png", "r2.png"], "loras": [{"name": "a.safetensors"}]}, HAVE)
        enc = g["pos"]["inputs"]
        self.assertEqual((enc["images.image_1"], enc["images.image_2"], enc["images.image_3"]), (["image", 0], ["ref1", 0], ["ref2", 0]))
        self.assertEqual(g["sample"]["class_type"], "SamplerCustomAdvanced")
        self.assertEqual(g["sample"]["inputs"]["latent_image"], ["pos", 2])
        self.assertEqual(g["cache"]["inputs"]["model"], ["lora1", 0])
        self.assertEqual(g["guider"]["inputs"]["negative"], ["pos", 1])
        self.assertEqual(g["noise"]["inputs"]["noise_seed"], used["seed"])
        reachable(g)
        g, _ = serene.build({"model": QWEN, "prompt": "a cat", "count": 2}, HAVE)
        self.assertEqual(g["sample"]["inputs"]["latent_image"], ["latent", 0])
        with self.assertRaises(ValueError):  # a start picture without Edit
            serene.build({"model": QWEN, "image": "in.png"}, HAVE)
        with self.assertRaises(ValueError):  # a model that can't edit
            serene.build({**SDXL, "edit": True, "image": "in.png"}, HAVE)

    def test_moss_edit(self):
        g, used = serene.build({"model": "moss_image_sft_int8_convrot.safetensors", "edit": True, "image": "in.png", "prompt": "blue hair"}, HAVE)
        self.assertEqual(g["lora1"]["inputs"]["lora_name"], "moss_image_edit_lora_rank_64_bf16.safetensors")
        self.assertEqual(g["pos"]["inputs"]["images.image_0"], ["edit-size", 0])
        self.assertEqual(g["latent"]["inputs"]["width"], ["edit-dims", 0])
        self.assertEqual((used["steps"], used["cfg"], used["sampler"]), (30, 4.0, "euler"))
        reachable(g)

    def test_options_lists_models_by_family(self):
        saved = serene._installed
        serene._installed = lambda: {**HAVE, "checkpoints": {"wai.safetensors", serene.POSE_MODEL},
                                     "diffusion_models": {"z_image_turbo_bf16.safetensors", "qwen_image_2.1_turbo.safetensors"}}
        try:
            o = serene.options({"KSampler": {"input": {"required": {"sampler_name": [["euler"]], "scheduler": ["COMBO", {"options": ["simple"]}]}}}})
        finally:
            serene._installed = saved
        self.assertEqual([(m["name"], m["family"]) for m in o["models"]],
                         [("wai.safetensors", "sdxl"), ("qwen_image_2.1_turbo.safetensors", "qwen21"), ("z_image_turbo_bf16.safetensors", "zimage")])
        self.assertEqual(o["edit_model"]["family"], "qwen21")
        self.assertEqual((o["samplers"], o["schedulers"]), (["euler"], ["simple"]))
        fams = {f["id"]: f for f in o["families"]}
        self.assertTrue(fams["sdxl"]["fast"])
        self.assertEqual(fams["zimage"]["missing"], [])
        self.assertEqual(fams["krea2"]["missing"], ["text_encoders/qwen3vl_4b_fp8_scaled.safetensors", "vae/qwen_image_vae.safetensors"])
        self.assertIn("pose", o["preprocessors"])


class SpeedupTests(unittest.TestCase):
    def test_rewrite_keeps_other_lines_and_quotes_the_arguments(self):
        lines = ["FOO=1", r"COMFYUI_ARGS=--port\ 18188\ --lowvram\ --fast\ autotune # comfortable-boost", "OMP_NUM_THREADS=4 # comfortable-simple"]
        base = speedup._value(lines, "COMFYUI_ARGS")
        self.assertEqual(base, "--port 18188 --lowvram --fast autotune")
        out = speedup.rewrite(lines, base, True, 17.5)
        self.assertEqual(out[:2], lines[:2])
        self.assertEqual(out[2:], ["COMFYUI_ARGS='--port 18188 --fast autotune --highvram' # comfortable-simple",
                                   "OMP_NUM_THREADS=17 # comfortable-simple", "MKL_NUM_THREADS=17 # comfortable-simple"])
        self.assertEqual(speedup._value(out, "COMFYUI_ARGS"), "--port 18188 --fast autotune --highvram")  # the last one wins
        self.assertEqual(speedup.rewrite(out, base, False, None), lines[:2])


class TrainerTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.saved = (trainer.INPUT_DIR, trainer.RUNS_FILE, trainer.config.OUTPUT_DIR, trainer.config.MODELS_DIR)
        trainer.INPUT_DIR, trainer.RUNS_FILE = self.dir / "input", self.dir / "train.json"
        trainer.config.OUTPUT_DIR, trainer.config.MODELS_DIR = self.dir / "output", self.dir / "models"

    def tearDown(self):
        trainer.INPUT_DIR, trainer.RUNS_FILE, trainer.config.OUTPUT_DIR, trainer.config.MODELS_DIR = self.saved

    def _png(self, w, h):
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (w, h), (200, 30, 30)).save(buf, "PNG")
        return buf.getvalue()

    def test_fit_keeps_shape_and_never_enlarges(self):
        self.assertEqual(trainer.fit(4000, 3000), (1152, 864))
        self.assertEqual(trainer.fit(1024, 1024), (1024, 1024))
        self.assertEqual(trainer.fit(500, 700), (480, 672))
        self.assertEqual(trainer.fit(3000, 3000, 512), (512, 512))

    def test_dataset_pictures_and_captions(self):
        files = [("a b.jpg", self._png(2000, 1000)), ("a b.jpg", self._png(64, 64)), ("bad.png", b"nope")]
        r = asyncio.run(trainer.add_pictures("My Girl!", files, caption="mygirl"))
        self.assertEqual((r["name"], r["added"], [f["file"] for f in r["failed"]]), ("my-girl", ["a_b.png", "a_b-2.png"], ["bad.png"]))
        self.assertEqual([i["caption"] for i in r["items"]], ["mygirl", "mygirl"])
        from PIL import Image
        with Image.open(trainer.INPUT_DIR / "train-my-girl" / "a_b.png") as im:
            self.assertEqual(im.size, (1440, 704))
        trainer.set_caption("my-girl", "a_b.png", "mygirl, red dress")
        self.assertEqual(trainer.caption_all("my-girl", "ohwx")["changed"], 2)
        self.assertEqual(sorted(i["caption"] for i in trainer.dataset("my-girl")["items"]), ["ohwx, mygirl", "ohwx, mygirl, red dress"])
        with self.assertRaises(ValueError):
            trainer.set_caption("my-girl", "../x.png", "x")
        trainer.delete_picture("my-girl", "a_b-2.png")
        self.assertEqual(trainer.datasets()[0]["count"], 1)
        trainer.delete_dataset("my-girl")
        self.assertEqual(trainer.datasets(), [])

    def test_training_graph(self):
        trainer.create_dataset("fox")
        info = {"TrainLoraNode": {"input": {"required": {
            "model": ["MODEL", {}], "latents": ["LATENT", {}], "positive": ["CONDITIONING", {}], "batch_size": ["INT", {"default": 1}],
            "steps": ["INT", {"default": 16}], "learning_rate": ["FLOAT", {"default": 0.0005}], "rank": ["INT", {"default": 8}],
            "optimizer": ["COMBO", {"options": ["AdamW", "Adam"], "default": "AdamW"}], "algorithm": [["LoRA", "LoHa"]],
            "existing_lora": [["[None]", "a.safetensors"], {"default": "[None]"}], "bucket_mode": ["BOOLEAN", {"default": False}],
            "new_option": ["BOOLEAN", {"default": True}]}}}}
        g, used = trainer.build({"dataset": "fox", "model": "z_image_base.safetensors", "name": "Fox Style", "steps": 300, "rank": 999,
                                 "optimizer": "Adam"}, info, HAVE)
        t = g["train"]["inputs"]
        self.assertEqual((used["name"], used["family"], t["steps"], t["rank"], t["optimizer"]), ("fox-style", "zimage", 300, 128, "Adam"))
        self.assertEqual((t["algorithm"], t["existing_lora"], t["bucket_mode"], t["new_option"]), ("LoRA", "[None]", True, True))
        self.assertEqual((t["model"], t["latents"], t["positive"]), (["shift", 0], ["buckets", 0], ["buckets", 1]))
        self.assertEqual(g["dataset"]["inputs"]["folder"], "train-fox")
        self.assertEqual(g["encode"]["inputs"]["clip"], ["clip", 0])
        self.assertEqual(g["save"]["inputs"], {"lora": ["train", 0], "prefix": "loras/fox-style", "steps": ["train", 2]})
        reachable(g)
        reachable(g, "loss")
        g, _ = trainer.build({"dataset": "fox", **SDXL}, info, HAVE)
        self.assertEqual(g["encode"]["inputs"]["vae"], ["model", 2])
        with self.assertRaises(ValueError):
            trainer.build({"dataset": "fox", "model": "qwen_image_2.1_turbo.safetensors"}, info, HAVE)

    def test_sdxl_trains_with_kohya_and_anima_not_at_all(self):
        self.assertEqual(trainer.defaults()["sdxl"]["engine"], "kohya")
        self.assertNotIn("anima", trainer.defaults())
        with self.assertRaises(ValueError):
            trainer.build({"dataset": "fox", "model": "anima-base-v1.0.safetensors"}, {}, HAVE)
        (trainer.config.MODELS_DIR / "loras").mkdir(parents=True)
        (trainer.config.MODELS_DIR / "loras" / "fox.safetensors").write_bytes(b"x")
        run = trainer.kohya_run({"model": "wai.safetensors", "name": "Fox", "steps": 300, "rank": 999}, {"name": "fox", "items": [1, 2, 3]}, "sdxl")
        self.assertEqual((run["output"], run["steps"], run["rank"], run["batch_size"], run["pictures"]), ("fox-v2", 300, 128, 2, 3))

    def test_kohya_command_dataset_file_and_progress(self):  # more in test_kohya.py
        opts = kohya.train_options({"steps": 800, "rank": 16, "learning_rate": 1e-4, "seed": 7, "save_every": 200})
        cmd = kohya.command("/m/wai.safetensors", "/t/x.toml", "/m/loras", "fox", opts)
        pairs = dict(zip(cmd, cmd[1:]))
        self.assertEqual((pairs["--network_dim"], pairs["--network_alpha"], pairs["--max_train_steps"], pairs["--learning_rate"]),
                         ("16", "8", "800", "0.0001"))
        self.assertEqual((pairs["--output_name"], pairs["--save_every_n_steps"], pairs["--lr_warmup_steps"]), ("fox", "200", "40"))
        self.assertIn("sdxl_train_network.py", cmd)
        self.assertNotIn("--v_parameterization", cmd)
        self.assertIn("--v_parameterization", kohya.command("m", "t", "o", "n", kohya.train_options({}), pred={"type": "v", "zsnr": True}))
        toml = kohya.dataset_toml("/workspace/ComfyUI/input/train-fox", 1024, 2)
        self.assertIn('image_dir = "/workspace/ComfyUI/input/train-fox"', toml)
        self.assertIn("batch_size = 2", toml)
        saved, kohya.RUN_DIR = kohya.RUN_DIR, self.dir
        try:
            run = {"id": "r1", "output": "fox", "at": 0, "pid": 0, "state": "running"}
            (self.dir / "r1.log").write_text("[kohya] ready: torch 2.10\nsteps:  12%|#  | 120/1000 [03:10<22:00,  1.58s/it, avr_loss=0.0417]\r")
            kohya._alive, alive = (lambda r: True), kohya._alive
            try:
                kohya.poll(run)
            finally:
                kohya._alive = alive
            self.assertEqual((run["state"], run["progress"]), ("running", {"value": 120, "max": 1000, "loss": 0.0417}))
            kohya.poll(run)  # the process is gone and there is no LoRA: failed, with the log's last words
            self.assertEqual(run["state"], "failed")
            self.assertIn("ready: torch", run["error"])
            (trainer.config.MODELS_DIR / "loras").mkdir(parents=True, exist_ok=True)
            (trainer.config.MODELS_DIR / "loras" / "fox.safetensors").write_bytes(b"x")
            run["state"] = "running"
            kohya.poll(run)
            self.assertEqual((run["state"], run["lora"]), ("done", "fox.safetensors"))
        finally:
            kohya.RUN_DIR = saved

    def test_collect_moves_the_lora_into_models(self):
        out = trainer.config.OUTPUT_DIR / "loras"
        out.mkdir(parents=True)
        (out / "fox_300_steps_00001_.safetensors").write_bytes(b"x")
        run = {"name": "fox", "at": 0}
        self.assertEqual(trainer.collect(run), "fox.safetensors")
        self.assertTrue((trainer.config.MODELS_DIR / "loras" / "fox.safetensors").is_file())
        self.assertIsNone(trainer.collect(run))
        (out / "fox_300_steps_00002_.safetensors").write_bytes(b"y")
        self.assertEqual(trainer.collect(run), "fox-v2.safetensors")


if __name__ == "__main__":
    unittest.main()


class PromptTagTests(unittest.TestCase):
    """The prompt box's tags (prompt_tags.py): a LoRA's trained tags read from its file header."""

    def setUp(self):
        import json
        import struct
        from comfortable import prompt_tags
        self.pt = prompt_tags
        self.dir = Path(tempfile.mkdtemp())
        self.saved = prompt_tags.config.MODELS_DIR
        prompt_tags.config.MODELS_DIR = self.dir
        (self.dir / "loras" / "sub").mkdir(parents=True)
        freq = {"1_full": {"veera": 5, "veera_hair ||| pink hair": 3, "general": 5},
                "2_closeups": {"veera_wings": 2, "veera": 1, "veera_cuffs |||  ||| portrait": 1}}
        head = json.dumps({"__metadata__": {"ss_tag_frequency": json.dumps(freq), "ss_num_train_images": "9",
                                            "ss_sd_model_name": "amanatsu.safetensors"}}).encode()
        (self.dir / "loras" / "sub" / "veera.safetensors").write_bytes(struct.pack("<Q", len(head)) + head)
        (self.dir / "loras" / "bare.safetensors").write_bytes(struct.pack("<Q", 2) + b"{}")

    def tearDown(self):
        self.pt.config.MODELS_DIR = self.saved

    def test_tags_counted_across_folders_and_split_at_separators(self):
        out = self.pt.lora_tags("sub/veera.safetensors")
        tags = dict(out["tags"])
        self.assertEqual(tags["veera"], 6)
        self.assertEqual(tags["veera_hair"], 3)
        self.assertEqual(tags["pink hair"], 3)
        self.assertEqual(tags["veera_cuffs"], 1)
        self.assertNotIn("", tags)
        self.assertEqual(tuple(out["tags"][0]), ("veera", 6))  # the most common first
        self.assertEqual((out["pictures"], out["base"]), ("9", "amanatsu.safetensors"))

    def test_file_without_metadata(self):
        self.assertEqual(self.pt.lora_tags("bare.safetensors")["tags"], [])

    def test_only_files_inside_the_lora_folder(self):
        with self.assertRaises(ValueError):
            self.pt.lora_tags("../loras/sub/veera.safetensors/../../../x.safetensors")
        with self.assertRaises(ValueError):
            self.pt.lora_tags("sub/veera.ckpt")
        with self.assertRaises(FileNotFoundError):
            self.pt.lora_tags("nope.safetensors")


class TurboTests(unittest.TestCase):
    """Turbo mode (turbo.py) against a fake ComfyUI: batch timing, limits, the hub's hand-off."""

    def setUp(self):
        from unittest import mock
        from comfortable import create, system, turbo
        self.turbo, self.mock = turbo, mock
        self.jobs, self.n = {}, 0

        def per_batch_ms(b):  # bigger batches are cheaper per picture, with less to gain each time
            return 1000 * (0.5 + 0.8 * b)

        async def comfy(method, path, **kw):
            if path == "/prompt":
                self.n += 1
                pid = f"p{self.n}"
                g = kw["json"]["prompt"]
                b = g["latent"]["inputs"]["batch_size"]
                self.assertEqual(kw["json"]["extra_data"]["preview_method"], "none")
                self.prefixes.add(g["save"]["inputs"]["filename_prefix"])
                imgs = [{"filename": f"img_{self.n}_{i}.png", "subfolder": "turbo/x", "type": "output"} for i in range(b)]
                self.jobs[pid] = {"status": {"status_str": "success", "messages": [
                    ["execution_start", {"timestamp": 0}], ["execution_success", {"timestamp": per_batch_ms(b)}]]},
                    "outputs": {"save": {"images": imgs}}}
                return 200, {"prompt_id": pid}
            if path == "/queue":
                return 200, {"queue_running": [], "queue_pending": []}
            if path.startswith("/history/"):
                pid = path.split("/")[-1]
                return 200, {pid: self.jobs[pid]}
            return 200, {}

        def build(req, have=None):
            from comfortable.serene import Graph
            g = Graph()
            g.add("latent", "EmptyLatentImage", batch_size=req["count"], width=1024, height=1024)
            g.add("save", "SaveImage", filename_prefix="serene/sdxl")
            g["pos"] = {"class_type": "CLIPTextEncode", "inputs": {"text": req.get("prompt")}}
            self.prompts.append(req.get("prompt"))
            return g, {"family": "sdxl", "seed": 1, "steps": 25}

        async def gpus():
            return [{"mem_total": 24 * 2 ** 30}]

        self.prompts, self.prefixes = [], set()
        self.patches = [mock.patch.object(create, "comfy", comfy), mock.patch.object(create, "object_info", mock.AsyncMock(return_value={})),
                        mock.patch.object(turbo.serene, "build", build), mock.patch.object(turbo.serene, "check_nodes", lambda g, i: []),
                        mock.patch.object(system, "gpus", gpus)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.turbo._state.clear()
        self.turbo._state["phase"] = "idle"

    def run_turbo(self, **kw):
        async def go():
            await self.turbo.start({"model": "m.safetensors", "prompt": "1girl, {red|blue} dress"}, highvram=False, **kw)
            await asyncio.wait_for(self.turbo._task, 60)
            return self.turbo.status()
        return asyncio.run(go())

    def test_measures_batches_and_stops_at_the_picture_limit(self):
        s = self.run_turbo(max_pictures=40)
        self.assertEqual(s["phase"], "done")
        self.assertEqual(s["made"], 40)
        self.assertEqual(s["batch"], 8)  # the fastest per picture in the fake
        self.assertEqual(set(s["tune"]), {"1", "2", "4", "8"})
        self.assertEqual(self.prefixes, {f"turbo/{s['run']}/img"})
        self.assertTrue(all(p in ("1girl, red dress", "1girl, blue dress") for p in self.prompts[1:]))  # [0]: start()'s check
        self.assertFalse(self.turbo.active())

    def test_vary_picks_one_per_choice(self):
        import random
        rng = random.Random(3)
        out = {self.turbo.vary(r"a {x|y|z} b {only} \{p|q}", rng) for _ in range(50)}
        self.assertEqual({o.split()[1] for o in out}, {"x", "y", "z"})
        self.assertTrue(all("{only}" in o and r"\{p|q}" in o for o in out))  # escaped: left alone

    def test_stop_and_destroy_need_a_vast_instance(self):
        with self.mock.patch.object(self.turbo.config, "VAST_CONTAINER_ID", ""):
            with self.assertRaises(ValueError):
                asyncio.run(self.turbo.start({"model": "m"}, after="destroy"))

    def test_waits_for_the_hub_then_stops(self):
        t = self.turbo
        stopped = []

        async def stop_instance():
            stopped.append(1)

        async def go():
            with self.mock.patch.object(t.config, "VAST_CONTAINER_ID", "C.1"), self.mock.patch.object(t.config, "VAST_API_KEY", "k"), \
                    self.mock.patch.object(t.autostop, "stop_instance", stop_instance):
                await t.start({"model": "m", "prompt": "x"}, max_pictures=4, after="stop", highvram=False)
                for _ in range(200):
                    if t._state["phase"] == "waiting_download":
                        break
                    await asyncio.sleep(0.1)
                self.assertEqual(t._state["phase"], "waiting_download")
                self.assertTrue(t.active())
                with self.assertRaises(ValueError):
                    t.downloaded({"run": "someone-else", "count": 99})
                t.downloaded({"run": t._state["run"], "count": 3})  # not all yet
                self.assertFalse(t._state["downloaded"])
                t.downloaded({"run": t._state["run"], "count": t._state["made"]})
                await asyncio.wait_for(t._task, 30)
        asyncio.run(go())
        self.assertEqual(stopped, [1])
        self.assertEqual(t._state["phase"], "done")
