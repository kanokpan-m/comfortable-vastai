"""Offline tests for the Serene screen's graph builder (dashboard/comfortable/serene.py) and the LoRA
trainer (trainer.py): which nodes a request turns into and how they are wired. ComfyUI is not needed.
"""
import asyncio
import io
import json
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
        # several at once: pasted onto as many copies of the picture, or only the first would come back
        many, _ = serene.build({**SDXL, "image": "in.png", "mask": "m.png", "count": 3}, HAVE)
        self.assertEqual(many["paste-onto"]["inputs"], {"image": ["image", 0], "amount": 3})
        self.assertEqual(many["paste"]["inputs"]["destination"], ["paste-onto", 0])
        reachable(many)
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


class LoraCardTests(unittest.TestCase):
    """A LoRA's thumbnail and default prompt (lora_cards.py)."""

    def setUp(self):
        from comfortable import lora_cards, store
        self.lc = lora_cards
        self.store = store.Store(os.path.join(tempfile.mkdtemp(), "cards.db"))

    def png(self, size=(832, 1216), color=(200, 30, 30)):
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", size, color).save(buf, "PNG")
        return buf.getvalue()

    def test_a_card_is_found_by_file_name_in_any_folder_and_by_its_ema(self):
        self.lc.save(self.store, "aov/Aoi-aov-v1.safetensors", {"prompt": " 1girl, aoi ", "strength": "0.65"})
        for name in ("aoi-aov-v1.safetensors", "other/AOI-aov-v1.safetensors", "aoi-aov-v1-ema.safetensors"):
            self.assertEqual(self.lc.find(self.store, name)["prompt"], "1girl, aoi")
        self.assertIsNone(self.lc.find(self.store, "aoi-aov-v2.safetensors"))
        self.assertEqual(self.lc.listing(self.store)["aoi-aov-v1"]["strength"], 0.65)

    def test_saving_one_field_keeps_the_rest_and_an_ema_card_starts_as_a_copy(self):
        self.lc.save(self.store, "a.safetensors", {"prompt": "p", "negative": "n", "strength": 0.7}, self.png())
        self.lc.save(self.store, "a.safetensors", {"strength": 0.9})
        card = self.lc.find(self.store, "a.safetensors")
        self.assertEqual((card["prompt"], card["negative"], card["strength"]), ("p", "n", 0.9))
        self.assertTrue(card["picture"])
        self.lc.save(self.store, "a-ema.safetensors", {"strength": 1})
        self.assertEqual(self.lc.find(self.store, "a-ema.safetensors")["prompt"], "p")
        self.assertEqual(self.lc.find(self.store, "a.safetensors")["strength"], 0.9)

    def test_the_picture_is_a_small_webp_kept_out_of_the_list_and_can_be_taken_off(self):
        from PIL import Image
        self.lc.save(self.store, "a.safetensors", {}, self.png())
        with Image.open(io.BytesIO(self.lc.picture(self.store, "a-ema.safetensors"))) as im:
            self.assertEqual((im.format, im.size), ("WEBP", self.lc.PICTURE_SIZE))
        listed = self.lc.listing(self.store)["a"]["picture"]
        self.assertTrue(listed and isinstance(listed, int))
        self.lc.save(self.store, "a.safetensors", {}, b"")
        self.assertEqual(self.lc.listing(self.store)["a"]["picture"], 0)
        with self.assertRaises(FileNotFoundError):
            self.lc.picture(self.store, "a.safetensors")

    def test_bad_values_are_refused_and_change_nothing(self):
        self.lc.save(self.store, "a.safetensors", {"prompt": "p"})
        for changes, pic in (({"strength": 9}, None), ({"strength": "nan"}, None), ({"prompt": "x" * 5000}, None), ({}, b"not a picture")):
            with self.assertRaises(ValueError):
                self.lc.save(self.store, "a.safetensors", changes, pic)
        with self.assertRaises(ValueError):
            self.lc.save(self.store, "", {"prompt": "p"})
        self.assertEqual(self.lc.find(self.store, "a.safetensors")["prompt"], "p")

    def test_starter_prompt_leaves_out_what_only_describes_the_dataset(self):
        out = self.lc.starter([["3d", 203], ["simple background", 203], ["1girl", 201], ["solo", 201], ["aoi_hair", 163],
                               ["blonde hair", 163], ["grey background", 107], ["full body", 90], ["from behind", 36]])
        self.assertEqual(out, "1girl, solo, aoi_hair, blonde hair, cowboy shot, looking at viewer")
        self.assertEqual(self.lc.starter([]), "")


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

    def test_each_job_picks_its_own_pool_tags(self):
        pools = [{"tags": "red hair, blue hair, green hair", "pick": 1}]
        s = self.turbo_with({"model": "m.safetensors", "prompt": "1girl", "modifiers": {"pools": pools, "seed_jump": True}}, max_pictures=12)
        self.assertEqual(s["phase"], "done")
        picked = self.prompts[1:]
        self.assertTrue(picked and all(p in ("1girl, red hair", "1girl, blue hair", "1girl, green hair") for p in picked))
        self.assertGreater(len(set(picked)), 1)

    def turbo_with(self, req, **kw):
        async def go():
            await self.turbo.start(req, highvram=False, **kw)
            await asyncio.wait_for(self.turbo._task, 60)
            return self.turbo.status()
        return asyncio.run(go())


class DetailerTests(unittest.TestCase):
    """The face detailer: Impact Pack's FaceDetailer after the decode, redrawing with the model and its LoRAs."""

    def test_face_pass_after_the_decode_with_the_lora_model_and_plain_prompt(self):
        g, used = serene.build({**SDXL, "prompt": "1girl", "loras": [{"name": "a.safetensors"}], "seed": 5,
                                "controls": [{"image": "c.png", "model": "cn.safetensors"}],
                                "detailers": [{"detector": "bbox/face_yolov8m.pt", "denoise": 0.35}]}, HAVE)
        d = g["detail1"]
        self.assertEqual(d["class_type"], "FaceDetailer")
        self.assertEqual(d["inputs"]["image"], ["decode", 0])
        self.assertEqual(g["save"]["inputs"]["images"], ["detail1", 0])
        self.assertEqual(d["inputs"]["model"], ["lora1", 0])
        self.assertEqual(d["inputs"]["clip"], ["lora1", 1])
        self.assertEqual(d["inputs"]["positive"], ["pos", 0])  # not the ControlNet's conditioning
        self.assertEqual(d["inputs"]["negative"], ["neg", 0])
        self.assertEqual(d["inputs"]["vae"], ["model", 2])
        self.assertEqual((d["inputs"]["denoise"], d["inputs"]["seed"], d["inputs"]["steps"]), (0.35, 5, 25))
        self.assertEqual(g["detail1-detector"]["inputs"], {"model_name": "bbox/face_yolov8m.pt"})
        self.assertNotIn("segm_detector_opt", d["inputs"])
        self.assertEqual(used["detailers"], 1)
        reachable(g)

    def test_passes_chain_and_a_pass_prompt_is_added_to_the_prompt(self):
        g, _ = serene.build({**SDXL, "prompt": "1girl, smile", "detailers": [
            {"detector": "bbox/face_yolov8m.pt"}, {"detector": "segm/person_yolov8m-seg.pt", "prompt": "detailed hands", "steps": 12}]}, HAVE)
        self.assertEqual(g["detail2"]["inputs"]["image"], ["detail1", 0])
        self.assertEqual(g["detail2-pos"]["inputs"]["text"], "1girl, smile, detailed hands")
        self.assertEqual(g["detail2"]["inputs"]["segm_detector_opt"], ["detail2-detector", 1])
        self.assertEqual(g["detail2"]["inputs"]["steps"], 12)
        reachable(g)

    def test_inpaint_keeps_the_outside_and_unet_families_get_their_own_conditioning(self):
        g, _ = serene.build({**SDXL, "image": "in.png", "mask": "m.png", "detailers": [{}]}, HAVE)
        self.assertEqual(g["paste"]["inputs"]["source"], ["detail1", 0])
        g, _ = serene.build({"model": "z_image_turbo_bf16.safetensors", "prompt": "x", "detailers": [{}]}, HAVE)
        self.assertEqual(g["detail1"]["inputs"]["negative"], ["neg", 0])  # Z-Image's zeroed negative
        self.assertEqual(g["detail1"]["inputs"]["model"], ["shift", 0])
        self.assertEqual(g["detail1"]["inputs"]["vae"], ["vae", 0])
        reachable(g)

    def test_not_for_drafts_ideas_edits_or_fixed_step_models(self):
        have = {**HAVE, "vae_approx": {"taesdxl_encoder.safetensors", "taesdxl_decoder.safetensors"}}
        g, _ = serene.build({**SDXL, "draft": True, "detailers": [{}]}, have)
        self.assertNotIn("detail1", g)
        g, _ = serene.build({**SDXL, "quick": True, "detailers": [{}]}, HAVE)
        self.assertNotIn("detail1", g)
        g, _ = serene.build({**SDXL, "detailers": [{"on": False}]}, HAVE)
        self.assertNotIn("detail1", g)
        with self.assertRaises(ValueError):
            serene.build({"model": QWEN, "prompt": "x", "detailers": [{}]}, HAVE)
        with self.assertRaises(ValueError):
            serene.build({**SDXL, "detailers": [{"detector": "../../etc/passwd"}]}, HAVE)


class PlanTests(unittest.TestCase):
    """One press: any number of pictures, in batches, or one job each when the batch modifiers vary them."""

    def test_any_count_in_batches_of_eight(self):
        jobs = serene.plan({**SDXL, "count": 20, "seed": 100})
        self.assertEqual([n for _, n, _ in jobs], [8, 8, 4])
        self.assertEqual([r["seed"] for r, _, _ in jobs], [100, 101, 102])
        self.assertEqual([r["count"] for r, _, _ in jobs], [8, 8, 4])
        self.assertEqual([n for _, n, _ in serene.plan({**SDXL, "count": 20, "batch": 16})], [16, 4])
        self.assertEqual(len(serene.plan({**SDXL, "count": 10 ** 9})), serene.MAX_COUNT // serene.BATCH)
        g, _ = serene.build({**SDXL, "count": 40}, HAVE)  # one job may hold more than eight
        self.assertEqual(g["latent"]["inputs"]["batch_size"], 40)

    def test_seed_jumper_spreads_seeds_far_apart_the_same_way_for_the_same_seed(self):
        req = {**SDXL, "count": 6, "seed": 7, "modifiers": {"seed_jump": True}}
        seeds = [r["seed"] for r, _, _ in serene.plan(req)]
        self.assertEqual(len(seeds), 6)
        self.assertEqual(seeds[0], 7)
        self.assertTrue(all(abs(b - a) >= 10 ** 9 for a, b in zip(seeds, seeds[1:])))
        self.assertTrue(all(0 <= s < serene.SEED_RANGE for s in seeds))
        self.assertEqual(seeds, [r["seed"] for r, _, _ in serene.plan(req)])

    def test_tag_pools_pick_for_each_picture(self):
        pools = [{"tags": "red hair, blue hair, green hair", "pick": 1}, {"tags": ["beach", "forest", "city", "night"], "pick": 1, "pick_max": 2},
                 {"tags": "", "pick": 3}, {"tags": "x, y", "on": False}]
        jobs = serene.plan({**SDXL, "prompt": "1girl, solo,", "count": 30, "seed": 1, "source": {"prompt": "typed"}, "modifiers": {"pools": pools}})
        self.assertEqual(len(jobs), 30)
        seen = set()
        for r, n, what in jobs:
            self.assertEqual(n, 1)
            self.assertTrue(r["prompt"].startswith("1girl, solo, "))
            tags = r["prompt"].split(", ")[2:]
            self.assertEqual(tags, what["tags"])
            self.assertEqual(len([t for t in tags if t.endswith("hair")]), 1)
            self.assertIn(len(tags) - 1, (1, 2))
            self.assertNotIn("x", tags)
            self.assertTrue(what["varied"])
            self.assertNotIn("source", serene.stamp(r, {"seed": 1, "family": "sdxl"}, what))  # the typed prompt isn't this one
            seen.add(tags[0])
        self.assertEqual(seen, {"red hair", "blue hair", "green hair"})

    def test_sweep_shapes_and_choices(self):
        jobs = serene.plan({**SDXL, "count": 5, "modifiers": {"sweep": {"param": "cfg", "from": 4, "to": 8}}})
        self.assertEqual([r["cfg"] for r, _, _ in jobs], [4, 5, 6, 7, 8])
        jobs = serene.plan({**SDXL, "count": 3, "loras": [{"name": "a", "strength": 1}], "modifiers": {"sweep": {"param": "lora:0", "from": 0, "to": 1}}})
        self.assertEqual([r["loras"][0]["strength"] for r, _, _ in jobs], [0, 0.5, 1])
        jobs = serene.plan({**SDXL, "count": 3, "modifiers": {"sweep": {"param": "steps", "from": 10, "to": 31}}})
        self.assertEqual([r["steps"] for r, _, _ in jobs], [10, 20, 31])
        with self.assertRaises(ValueError):
            serene.plan({**SDXL, "count": 3, "modifiers": {"sweep": {"param": "model", "from": 0, "to": 1}}})
        jobs = serene.plan({**SDXL, "count": 12, "modifiers": {"shapes": [[832, 1216], [1216, 832]]}})
        self.assertEqual({(r["width"], r["height"]) for r, _, _ in jobs}, {(832, 1216), (1216, 832)})
        jobs = serene.plan({**SDXL, "prompt": "{red|blue} dress", "count": 20})
        self.assertEqual(len(jobs), 20)
        self.assertEqual({r["prompt"] for r, _, _ in jobs}, {"red dress", "blue dress"})
        self.assertEqual(len(serene.plan({**SDXL, "runs": 6, "count": 1})), 6)  # Ideate: one job a draft

    def test_run_queues_each_job_and_stamps_its_pictures(self):
        from unittest import mock
        posted = []

        async def comfy(method, path, **kw):
            if path == "/prompt":
                posted.append(kw["json"])
                return 200, {"prompt_id": f"p{len(posted)}"}
            return 200, {"queue_pending": [], "queue_running": []}

        with mock.patch.object(serene.create, "comfy", comfy), mock.patch.object(serene.create, "object_info", mock.AsyncMock(return_value={})), \
                mock.patch.object(serene, "_installed", lambda: HAVE):
            r = asyncio.run(serene.run({**SDXL, "prompt": "a fox", "count": 12, "seed": 9, "source": {"prompt": "<g a fox"}, "replace": True}))
        self.assertEqual(r["prompt_ids"], ["p1", "p2"])
        self.assertEqual([j["count"] for j in r["jobs"]], [8, 4])
        self.assertEqual(r["seeds"], [9, 10])
        stamp = posted[1]["extra_data"]["extra_pnginfo"]["serene"]
        self.assertEqual((stamp["seed"], stamp["prompt"], stamp["family"], stamp["model"]), (10, "a fox", "sdxl", "wai.safetensors"))
        self.assertEqual(stamp["source"], {"prompt": "<g a fox"})
        self.assertEqual(stamp["used"]["steps"], 25)
        self.assertNotIn("replace", stamp)
        self.assertEqual(posted[1]["prompt"]["latent"]["inputs"]["batch_size"], 4)
        self.assertEqual(r["jobs"][1]["request"]["count"], 4)

    def test_a_big_press_answers_at_once_and_feeds_the_rest_in_order(self):
        from unittest import mock
        posted = []

        async def comfy(method, path, **kw):
            if path == "/prompt":
                posted.append(kw["json"])
                return 200, {"prompt_id": kw["json"].get("prompt_id") or f"p{len(posted)}"}
            return 200, {"queue_pending": [], "queue_running": []}

        async def go():
            r = await serene.run({**SDXL, "prompt": "x", "count": 6, "seed": 3, "modifiers": {"seed_jump": True}})
            self.assertEqual(len(posted), 2)  # INLINE: queued before it answered
            ids = r["prompt_ids"]
            self.assertEqual(len(ids), 6)
            self.assertEqual(serene.feeding(ids), ids[2:])
            self.assertEqual(serene.unfeed([ids[3]]), {ids[3]})  # cancelled before it was fed
            await asyncio.wait_for(serene._feed["task"], 10)
            return ids
        with mock.patch.object(serene.create, "comfy", comfy), mock.patch.object(serene.create, "object_info", mock.AsyncMock(return_value={})), \
                mock.patch.object(serene, "_installed", lambda: HAVE), mock.patch.object(serene, "INLINE", 2):
            ids = asyncio.run(go())
        self.assertEqual([p.get("prompt_id") for p in posted], [None, None, ids[2], ids[4], ids[5]])
        self.assertEqual(serene.feeding(ids), [])
        seeds = [p["extra_data"]["extra_pnginfo"]["serene"]["seed"] for p in posted]
        self.assertEqual(len(set(seeds)), 5)


class PictureSettingsTests(unittest.TestCase):
    """Load settings: from Serene's stamp, a ComfyUI graph, or A1111 parameters, matched to installed files."""

    HAVE = {**HAVE, "checkpoints": {"Illustrious/WAI-Nsfw-Illustrious-17.safetensors"},
            "loras": {"style/veera.safetensors", "speed/dmd2_sdxl_4step_lora.safetensors"}}

    @staticmethod
    def png(**chunks):
        from PIL import Image
        from PIL.PngImagePlugin import PngInfo
        info = PngInfo()
        for k, v in chunks.items():
            info.add_text(k, v)
        buf = io.BytesIO()
        Image.new("RGB", (32, 48)).save(buf, "PNG", pnginfo=info)
        return buf.getvalue()

    def read(self, data):
        from comfortable import picture_settings
        return picture_settings.read(data, "x.png", self.HAVE, [])

    def test_serene_stamp_gives_the_request_back(self):
        import json
        stamp = {"model": "WAI-Nsfw-Illustrious-17.safetensors", "prompt": "1girl", "negative": "bad", "seed": 42, "steps": 30,
                 "loras": [{"name": "veera.safetensors", "strength": 0.7}], "source": {"prompt": "<a 1girl"}, "used": {"cfg": 6}, "v": 1}
        r = self.read(self.png(serene=json.dumps(stamp), prompt="{}"))
        s = r["settings"]
        self.assertEqual(r["source"], "serene")
        self.assertEqual(s["model"], "Illustrious/WAI-Nsfw-Illustrious-17.safetensors")  # found in its sub-folder
        self.assertEqual(s["folder"], "checkpoints")
        self.assertEqual(s["loras"], [{"name": "style/veera.safetensors", "strength": 0.7}])
        self.assertEqual((s["seed"], s["steps"], s["source"]), (42, 30, {"prompt": "<a 1girl"}))
        self.assertEqual(r["notes"], [])
        self.assertEqual(r["size"], "32x48")

    def test_serene_stamp_keeps_its_controlnets(self):
        import json
        from comfortable import picture_settings
        inputs = Path(tempfile.mkdtemp())
        (inputs / "pose.png").write_bytes(b"x")
        controls = [{"image": "pose.png", "model": "openpose_xl.safetensors", "preprocessor": "pose", "strength": 0.7, "end": 0.8},
                    {"image": "../outside.png", "model": "gone.safetensors"}]
        stamp = {"model": "WAI-Nsfw-Illustrious-17.safetensors", "prompt": "1girl", "seed": 1, "controls": controls, "v": 1}
        have = {**self.HAVE, "controlnet": {"sdxl/openpose_xl.safetensors"}}
        r = picture_settings.read(self.png(serene=json.dumps(stamp)), "x.png", have, [], inputs)
        self.assertEqual(r["settings"]["controls"], [{**controls[0], "model": "sdxl/openpose_xl.safetensors"}, {}])
        self.assertEqual(len(r["notes"]), 2)  # the second's ControlNet and its picture aren't here

    def test_metadata_only_png_and_jpeg(self):
        from PIL import Image
        # The browser removes IDAT chunks, keeping the metadata and IEND.
        data = self.png(serene=json.dumps({"prompt": "a hillside", "seed": 0}))
        head = data[:data.index(b"IDAT") - 4] + data[-12:]
        self.assertEqual(self.read(head), self.read(data))
        self.assertEqual(self.read(head)["settings"]["seed"], 0)
        data = self.png()
        with self.assertRaisesRegex(ValueError, "carries no settings"):
            self.read(data[:data.index(b"IDAT") - 4] + data[-12:])
        # JPEG uploads stop at the scan, after the EXIF UserComment.
        exif = Image.Exif()
        params = "clouds\nSteps: 20, Sampler: Euler, CFG scale: 6, Seed: 99, Size: 320x256"
        exif.get_ifd(0x8769)[0x9286] = b"UNICODE\x00" + params.encode("utf-16-be")
        buf = io.BytesIO()
        Image.new("RGB", (320, 256)).save(buf, "JPEG", exif=exif)
        data = buf.getvalue()
        head = data[:data.index(b"\xff\xda") + 2] + b"\x00\x02\xff\xd9"
        self.assertEqual(self.read(head), self.read(data))
        self.assertEqual(self.read(head)["settings"]["seed"], 99)

    def test_replay_old_and_new_batches_with_defaults_and_large_seed(self):
        req = {"model": "Illustrious/WAI-Nsfw-Illustrious-17.safetensors", "folder": "checkpoints",
               "prompt": "rain over the hills", "seed": 2 ** 64 - 3, "count": 4, "width": 832, "height": 1216,
               "loras": [{"name": "style/veera.safetensors", "strength": 0.35}]}
        graph, used = serene.build(req, self.HAVE)
        stamp = serene.stamp(req, used, {})
        self.assertEqual(stamp["used"]["count"], 4)
        for old in (False, True):
            chunks = {}
            if old:
                stamp["used"].pop("count")
                chunks["prompt"] = json.dumps(graph)
            data = self.read(self.png(serene=json.dumps(stamp), **chunks))
            s = data["settings"]
            self.assertEqual(s["count"], 4)
            self.assertIn("batch of 4", data["notes"][0])
            self.assertEqual(s["seed"], str(req["seed"]))
            for key in ("cfg", "steps", "sampler", "scheduler"):
                self.assertEqual(s[key], used[key])
            replay = serene.plan({**s, "batch": s["count"]})[0][0]
            self.assertEqual(serene.build(replay, self.HAVE)[0], graph)

    def test_start_mask_and_references_must_still_exist(self):
        from comfortable import picture_settings
        stamp = {"image": "photo.png", "mask": "mask.png", "mask_grow": 0, "seed": 13, "references": ["ref.png"],
                 "denoise": 0.4, "used": {"denoise": 0.55, "width": 896, "height": 1024}}
        data = self.png(serene=json.dumps(stamp))
        with tempfile.TemporaryDirectory() as temp:
            for name in ("photo.png", "mask.png", "ref.png"):
                (Path(temp) / name).touch()
            s = picture_settings.read(data, have=self.HAVE, inputs=temp)["settings"]
            self.assertEqual((s["image"], s["mask"], s["mask_grow"], s["references"]), ("photo.png", "mask.png", 0, ["ref.png"]))
            self.assertEqual(s["denoise"], 0.55)
        missing = picture_settings.read(data, have=self.HAVE, inputs=temp)
        self.assertNotIn("image", missing["settings"])
        self.assertNotIn("mask", missing["settings"])
        self.assertFalse(missing["settings"]["references"])
        self.assertEqual(len(missing["notes"]), 3)

    def test_comfy_workflow_keeps_batch_and_separate_clip_strength(self):
        g = self.plain_graph(controlnet=False)
        g["5"]["inputs"]["batch_size"] = 3
        g["2"]["inputs"]["strength_clip"] = 0.25
        s = self.read(self.png(prompt=json.dumps(g)))["settings"]
        self.assertEqual((s["count"], s["loras"][0]["strength_clip"]), (3, 0.25))

    def test_comfyui_graph_followed_back_from_the_sampler(self):
        import json
        g, _ = serene.build({"model": "WAI-Nsfw-Illustrious-17.safetensors", "folder": "checkpoints", "prompt": "1girl, beach", "negative": "bad",
                             "fast": True, "loras": [{"name": "style/veera.safetensors", "strength": 0.6}, {"name": "gone.safetensors"}],
                             "seed": 77, "width": 832, "height": 1216, "detailers": [{"denoise": 0.3}]}, self.HAVE)
        r = self.read(self.png(prompt=json.dumps(g)))
        s = r["settings"]
        self.assertEqual(r["source"], "comfyui")
        self.assertEqual((s["prompt"], s["negative"], s["seed"], s["width"], s["height"]), ("1girl, beach", "bad", 77, 832, 1216))
        self.assertEqual((s["steps"], s["cfg"], s["sampler"]), (8, 1.5, "euler"))
        self.assertTrue(s["fast"])  # the speed LoRA is Fast again, not a LoRA
        self.assertEqual([l["name"] for l in s["loras"]], ["style/veera.safetensors"])
        self.assertEqual(s["detailers"], [{"detector": "bbox/face_yolov8m.pt", "denoise": 0.3}])
        self.assertTrue(any("gone" in n for n in r["notes"]))

    @staticmethod
    def plain_graph(controlnet=True):
        """A graph as ComfyUI saves one: checkpoint, LoRA, two prompts, (a ControlNet on both,) the sampler."""
        g = {
            "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "WAI-Nsfw-Illustrious-17.safetensors"}},
            "2": {"class_type": "LoraLoader", "inputs": {"model": ["1", 0], "clip": ["1", 1], "lora_name": "veera.safetensors",
                                                         "strength_model": 0.8, "strength_clip": 0.8}},
            "3": {"class_type": "CLIPTextEncode", "inputs": {"text": "pixel art knight", "clip": ["2", 1]}},
            "4": {"class_type": "CLIPTextEncode", "inputs": {"text": "blurry, 3d", "clip": ["2", 1]}},
            "5": {"class_type": "EmptyLatentImage", "inputs": {"width": 1024, "height": 1024, "batch_size": 1}},
            "9": {"class_type": "KSampler", "inputs": {"model": ["2", 0], "positive": ["3", 0], "negative": ["4", 0], "latent_image": ["5", 0],
                                                       "seed": 11, "steps": 28, "cfg": 6.0, "sampler_name": "euler_ancestral",
                                                       "scheduler": "normal", "denoise": 1.0}},
            "10": {"class_type": "VAEDecode", "inputs": {"samples": ["9", 0], "vae": ["1", 2]}},
            "11": {"class_type": "SaveImage", "inputs": {"images": ["10", 0], "filename_prefix": "sprite"}},
        }
        if controlnet:
            g["6"] = {"class_type": "ControlNetLoader", "inputs": {"control_net_name": "openpose_xl.safetensors"}}
            g["7"] = {"class_type": "LoadImage", "inputs": {"image": "pose.png"}}
            g["8"] = {"class_type": "ControlNetApplyAdvanced", "inputs": {
                "positive": ["3", 0], "negative": ["4", 0], "control_net": ["6", 0], "image": ["7", 0], "vae": ["1", 2],
                "strength": 0.45, "start_percent": 0.0, "end_percent": 0.4}}
            g["9"]["inputs"].update(positive=["8", 0], negative=["8", 1])
        return g

    PLAIN = {"steps": 28, "cfg": 6.0, "sampler": "euler_ancestral", "scheduler": "normal", "denoise": 1.0, "seed": 11,
             "prompt": "pixel art knight", "negative": "blurry, 3d", "model": "WAI-Nsfw-Illustrious-17.safetensors", "folder": "checkpoints",
             "loras": [{"name": "veera.safetensors", "strength": 0.8}], "width": 1024, "height": 1024}
    CONTROL = {"model": "openpose_xl.safetensors", "strength": 0.45, "start": 0.0, "end": 0.4, "preprocessor": "none", "image": "pose.png"}

    def test_a_graph_without_controlnet_reads_as_before(self):
        from comfortable import picture_settings
        self.assertEqual(picture_settings.from_graph(self.plain_graph(controlnet=False)), self.PLAIN)

    def test_a_controlnet_between_the_prompts_and_the_sampler(self):
        import json
        from comfortable import picture_settings
        g = self.plain_graph()
        # the negative is the ControlNet's output 1, not its positive again; the ControlNet comes back as a control
        self.assertEqual(picture_settings.from_graph(g), {**self.PLAIN, "controls": [self.CONTROL]})
        # matched to this instance's file, like a LoRA; one that isn't here keeps its numbers and says so
        have = {**self.HAVE, "controlnet": {"sdxl/openpose_xl.safetensors"}}
        inputs = Path(tempfile.mkdtemp())  # ComfyUI's input folder, with the control picture in it
        (inputs / "pose.png").write_bytes(b"x")
        r = picture_settings.read(self.png(prompt=json.dumps(g)), "x.png", have, [], inputs)
        self.assertEqual(r["settings"]["controls"], [{**self.CONTROL, "model": "sdxl/openpose_xl.safetensors"}])
        self.assertEqual(r["notes"], [])
        r = picture_settings.read(self.png(prompt=json.dumps(g)), "x.png", self.HAVE, [], inputs)
        self.assertEqual(r["settings"]["controls"], [{k: v for k, v in self.CONTROL.items() if k != "model"}])
        self.assertEqual((r["settings"]["negative"], len(r["notes"])), ("blurry, 3d", 1))
        self.assertIn("openpose_xl", r["notes"][0])
        # a control picture that isn't in the input folder (the picture was made elsewhere) is left out and said
        (inputs / "pose.png").unlink()
        r = picture_settings.read(self.png(prompt=json.dumps(g)), "x.png", have, [], inputs)
        self.assertEqual(r["settings"]["controls"], [{**{k: v for k, v in self.CONTROL.items() if k != "image"}, "model": "sdxl/openpose_xl.safetensors"}])
        self.assertEqual(len(r["notes"]), 1)
        self.assertIn("pose.png", r["notes"][0])
        # other nodes that pass both prompts on: output 1 is the negative there too
        g["12"] = {"class_type": "InpaintModelConditioning", "inputs": {"positive": ["8", 0], "negative": ["8", 1], "vae": ["1", 2],
                                                                        "pixels": ["7", 0], "mask": ["7", 1]}}
        g["9"]["inputs"].update(positive=["12", 0], negative=["12", 1])
        s = picture_settings.from_graph(g)
        self.assertEqual((s["prompt"], s["negative"], s["controls"]), ("pixel art knight", "blurry, 3d", [self.CONTROL]))
        # the plain ControlNetApply (one prompt, no range), and a picture this can't follow to a file
        g = self.plain_graph()
        g["7b"] = {"class_type": "SomeDepthPreprocessor", "inputs": {"image": ["7", 0]}}
        g["8"] = {"class_type": "ControlNetApply", "inputs": {"conditioning": ["3", 0], "control_net": ["6", 0], "image": ["7b", 0], "strength": 0.7}}
        g["9"]["inputs"].update(positive=["8", 0], negative=["4", 0])
        s = picture_settings.from_graph(g)
        self.assertEqual(s["controls"], [{"model": "openpose_xl.safetensors", "strength": 0.7, "start": 0.0, "end": 1.0, "preprocessor": "none"}])
        self.assertEqual((s["prompt"], s["negative"]), ("pixel art knight", "blurry, 3d"))

    def test_chained_controlnets_each_come_back_in_order(self):
        from comfortable import picture_settings
        controls = [{"image": "photo.png", "model": "union.safetensors", "preprocessor": "canny", "strength": 0.7, "end": 0.8},
                    {"image": "depth.png", "model": "depth.safetensors", "start": 0.1},
                    {"image": "ink.png", "model": "union.safetensors", "preprocessor": "lineart", "low": 0.2, "high": 0.5},
                    {"image": "dancer.png", "model": "union.safetensors", "preprocessor": "pose"}]
        g, _ = serene.build({**SDXL, "prompt": "a fox", "negative": "blurry", "seed": 5, "controls": controls}, HAVE)
        s = picture_settings.from_graph(g)
        self.assertEqual((s["prompt"], s["negative"]), ("a fox", "blurry"))
        self.assertEqual(s["controls"], [
            {"model": "union.safetensors", "strength": 0.7, "start": 0.0, "end": 0.8, "preprocessor": "canny", "low": 0.15, "high": 0.4, "image": "photo.png"},
            {"model": "depth.safetensors", "strength": 0.85, "start": 0.1, "end": 1.0, "preprocessor": "none", "image": "depth.png"},
            {"model": "union.safetensors", "strength": 0.85, "start": 0.0, "end": 1.0, "preprocessor": "lineart", "low": 0.2, "high": 0.5, "image": "ink.png"},
            {"model": "union.safetensors", "strength": 0.85, "start": 0.0, "end": 1.0, "preprocessor": "pose", "image": "dancer.png"}])
        g2, _ = serene.build({**SDXL, "prompt": "a fox", "negative": "blurry", "seed": 5, "controls": s["controls"]}, HAVE)
        self.assertEqual(g2, g)  # what was read builds the same graph again

    def test_a1111_parameters_in_a_png_and_a_jpeg(self):
        text = ("masterpiece, 1girl, <lora:veera:0.8> smile, <lora:missing_one>\n"
                "Negative prompt: worst quality, bad hands\n"
                'Steps: 28, Sampler: DPM++ 2M, Schedule type: Karras, CFG scale: 6.5, Seed: 123456, Size: 832x1216, '
                'Model hash: abc123, Model: WAI-Nsfw-Illustrious-17, Lora hashes: "veera: 0123456789ab", Version: f2.0.1')
        r = self.read(self.png(parameters=text))
        s = r["settings"]
        self.assertEqual(r["source"], "a1111")
        self.assertEqual(s["prompt"], "masterpiece, 1girl, smile")
        self.assertEqual(s["negative"], "worst quality, bad hands")
        self.assertEqual((s["steps"], s["cfg"], s["seed"], s["width"], s["height"]), (28, 6.5, 123456, 832, 1216))
        self.assertEqual((s["sampler"], s["scheduler"]), ("dpmpp_2m", "karras"))
        self.assertEqual(s["model"], "Illustrious/WAI-Nsfw-Illustrious-17.safetensors")
        self.assertEqual(s["loras"], [{"name": "style/veera.safetensors", "strength": 0.8}])
        self.assertEqual(len(r["notes"]), 1)
        from PIL import Image
        im = Image.new("RGB", (16, 16))
        exif = im.getexif()
        exif.get_ifd(0x8769)[0x9286] = b"UNICODE\x00" + "1girl, <lora:veera:1>\nSteps: 20, Sampler: Euler a, CFG scale: 7, Seed: 5".encode("utf-16-be")
        buf = io.BytesIO()
        im.save(buf, "JPEG", exif=exif)
        s = self.read(buf.getvalue())["settings"]
        self.assertEqual((s["prompt"], s["sampler"], s["seed"]), ("1girl", "euler_ancestral", 5))
        r = self.read(self.png(parameters="x\nSteps: 20, Sampler: Euler, CFG scale: 7, Model: someOtherModel_v2"))
        self.assertNotIn("model", r["settings"])
        self.assertTrue(any("someOtherModel_v2" in n for n in r["notes"]))
        from comfortable import picture_settings
        self.assertEqual(picture_settings.from_a1111("x\nSteps: 20, Sampler: DPM++ 2M Karras, CFG scale: 7")["scheduler"], "karras")

    def test_a_picture_without_settings(self):
        with self.assertRaises(ValueError):
            self.read(self.png())
        with self.assertRaises(ValueError):
            self.read(b"not a picture")


class MissingModelTests(unittest.TestCase):
    """Install missing: what a loaded picture needs and isn't here, and where each file can be downloaded."""

    CATALOG = {"packs": [
        {"id": "anima-core", "title": "Anima core", "base_model": "Anima", "files": [
            {"filename": "qwen_3_06b_base.safetensors", "category": "text_encoders", "url": "https://huggingface.co/a/b/resolve/main/te.safetensors", "size": 10},
            {"filename": "qwen_image_vae.safetensors", "category": "vae", "url": "https://huggingface.co/a/b/resolve/main/vae.safetensors", "size": 20}]},
        {"id": "dmd2", "title": "DMD2", "files": [
            {"filename": "dmd2_sdxl_4step_lora.safetensors", "category": "loras", "url": "https://huggingface.co/a/b/resolve/main/dmd2.safetensors", "size": 5}]}]}
    LIBRARY = [{"id": "w1", "name": "WAI Illustrious v17", "filename": "WAI-Nsfw-Illustrious-17.safetensors", "category": "checkpoints",
                "url": "https://civitai.com/api/download/models/1", "size": 100, "sha256": "abcdef0123456789", "base_model": "Illustrious"},
               {"id": "own", "name": "my lora", "filename": "my_lora.safetensors", "category": "loras", "url": "", "size": 1}]
    NONE = {"checkpoints": set(), "loras": set(), "vae": set(), "text_encoders": set()}

    def setUp(self):
        from comfortable import fixer, picture_models, sources
        self.pm, self.fixer, self.sources = picture_models, fixer, sources
        self.saved = (fixer.find_model, sources.civitai_by_hash)
        self.searched = []
        fixer.find_model = lambda name, category, *a, **k: self.searched.append((name, category)) or None

        def by_hash(h, *a, **k):
            raise LookupError("404")
        sources.civitai_by_hash = by_hash

    def tearDown(self):
        self.fixer.find_model, self.sources.civitai_by_hash = self.saved

    def missing(self, have=None, library=(), **chunks):
        from comfortable import picture_settings
        return picture_settings.read(PictureSettingsTests.png(**chunks), "x.png", have or self.NONE, library)

    def find(self, entries, have=None, **k):
        return self.pm.find(entries, self.LIBRARY, self.CATALOG, {}, have or self.NONE, **k)["files"]

    def stamp(self, **k):
        import json
        return json.dumps({"prompt": "a knight", "seed": 1, "v": 1, **k})

    def test_a_new_instance_lists_every_file_the_picture_needs(self):
        r = self.missing(serene=self.stamp(model="sub/animaYume_v1.safetensors", folder="diffusion_models", family="anima",
                                           loras=[{"name": "pixel/knight.safetensors", "strength": 0.8}]))
        self.assertEqual([(m["kind"], m["name"], m["category"]) for m in r["missing"]], [
            ("model", "sub/animaYume_v1.safetensors", "diffusion_models"), ("lora", "pixel/knight.safetensors", "loras"),
            ("text_encoder", "qwen_3_06b_base.safetensors", "text_encoders"), ("vae", "qwen_image_vae.safetensors", "vae")])
        self.assertEqual([m["note"] for m in r["missing"] if m["note"]], r["notes"])  # the screen shows the list instead of these
        self.assertNotIn("model", r["settings"])

    def test_nothing_is_missing_when_it_is_all_here(self):
        have = {**self.NONE, "checkpoints": {"WAI-Nsfw-Illustrious-17.safetensors"}}
        self.assertEqual(self.missing(have, serene=self.stamp(model="WAI-Nsfw-Illustrious-17.safetensors", folder="checkpoints"))["missing"], [])

    def test_the_speed_lora_is_asked_for_only_when_fast_was_on(self):
        have = {**self.NONE, "checkpoints": {"WAI-Nsfw-Illustrious-17.safetensors"}}
        for fast in (True, False):
            r = self.missing(have, serene=self.stamp(model="WAI-Nsfw-Illustrious-17.safetensors", folder="checkpoints", family="sdxl", fast=fast))
            self.assertEqual([m["name"] for m in r["missing"]], ["dmd2_sdxl_4step_lora.safetensors"] if fast else [])

    def test_library_first_then_the_catalog_and_the_pictures_own_path_is_kept(self):
        files = self.find([self.pm.entry("model", "Illustrious/WAI-Nsfw-Illustrious-17.safetensors", "checkpoints", family="sdxl"),
                           self.pm.entry("lora", "speed/dmd2_sdxl_4step_lora.safetensors", "loras")])
        self.assertEqual([(x["status"], x["origin"], x["size"]) for x in files], [("found", "library", 100), ("found", "catalog", 5)])
        self.assertEqual(files[0]["fix"]["candidate"]["filename"], "Illustrious/WAI-Nsfw-Illustrious-17.safetensors")
        self.assertEqual(files[0]["fix"]["candidate"]["library_id"], "w1")
        self.assertEqual(files[1]["fix"]["candidate"]["filename"], "speed/dmd2_sdxl_4step_lora.safetensors")
        self.assertEqual(self.searched, [])  # nothing was looked for online

    def test_a_lora_without_an_address_is_not_found(self):
        x, = self.find([self.pm.entry("lora", "my_lora.safetensors", "loras")])
        self.assertEqual((x["status"], "fix" in x), ("unknown", False))
        self.assertEqual(self.searched, [("my_lora.safetensors", "loras")])

    def test_an_a1111_picture_is_found_by_its_hash_and_read_again_once_installed(self):
        text = "1girl <lora:knight_v2:0.7>\nSteps: 20, Sampler: Euler, CFG scale: 7, Model hash: 11aa22bb33, Model: yume_v1"
        entries = self.missing(parameters=text)["missing"]
        self.assertEqual([(e["kind"], e["name"], e.get("hash")) for e in entries], [("model", "yume_v1", "11aa22bb33"), ("lora", "knight_v2", None)])
        self.sources.civitai_by_hash = lambda h, *a, **k: {"name": "Anima Yume", "filename": "somethingElse.safetensors", "category": "checkpoints",
                                                           "url": "https://civitai.com/api/download/models/9", "size": 7, "base_model": "Anima"}
        files = self.find(entries)
        self.assertEqual(files[0]["fix"]["candidate"]["filename"], "yume_v1.safetensors")
        self.assertEqual(files[0]["family"], "anima")
        # Anima by what was found: its text encoder and VAE come along
        self.assertEqual([x["name"] for x in files[2:]], ["qwen_3_06b_base.safetensors", "qwen_image_vae.safetensors"])
        have = {**self.NONE, "checkpoints": {"yume_v1.safetensors"}, "loras": {"knight_v2.safetensors"}}
        again = self.missing(have, parameters=text)
        self.assertEqual(again["settings"]["model"], "yume_v1.safetensors")
        self.assertEqual(again["settings"]["loras"], [{"name": "knight_v2.safetensors", "strength": 0.7}])
        self.assertNotIn("model", [m["kind"] for m in again["missing"]])

    def test_a_library_model_named_by_hash_keeps_its_own_file_name(self):
        x = self.find([self.pm.entry("model", "renamed model", "", hash="abcdef0123")])[0]
        self.assertEqual((x["origin"], x["fix"]["candidate"]["filename"], x["category"]), ("library", "WAI-Nsfw-Illustrious-17.safetensors", "checkpoints"))
        have = {**self.NONE, "checkpoints": {"WAI-Nsfw-Illustrious-17.safetensors"}}
        text = "1girl\nSteps: 20, Sampler: Euler, CFG scale: 7, Model hash: abcdef0123, Model: renamed model"
        self.assertEqual(self.missing(have, self.LIBRARY, parameters=text)["missing"], [])

    def test_lookalikes_and_licensed_files_wait_for_a_yes(self):
        cand = {"name": "Knight", "filename": "knight_v3.safetensors", "url": "https://civitai.com/api/download/models/3", "size": 3, "category": "loras"}
        for confidence, extra, status in (("likely", {}, "check"), ("exact", {"gated": True}, "check"), ("exact", {}, "found")):
            self.fixer.find_model = lambda *a, **k: {"origin": "civitai", "confidence": confidence, "candidate": {**cand, **extra}}  # noqa: B023
            x, = self.find([self.pm.entry("lora", "knight_v2.safetensors", "loras")])
            self.assertEqual((x["status"], x["title"]), (status, "Knight"))

    def test_junk_is_ignored_and_a_failed_search_is_not_the_end(self):
        def boom(*a, **k):
            raise OSError("offline")
        self.fixer.find_model = boom
        files = self.find([{"kind": "virus", "name": "x"}, {"kind": "lora"}, "y", self.pm.entry("lora", "a.safetensors", "loras")])
        self.assertEqual([(x["name"], x["status"]) for x in files], [("a.safetensors", "unknown")])
        self.assertTrue(files[0]["search_note"])
        self.assertEqual(self.find([]), [])


class PresetTests(unittest.TestCase):
    def test_presets_are_danbooru_lists_without_minors_or_real_people(self):
        import json
        from comfortable import prompt_tags
        lists = prompt_tags.presets()
        self.assertGreaterEqual(len(lists), 20)
        self.assertTrue(any(l["nsfw"] for l in lists))
        ids = [l["id"] for l in lists]
        self.assertEqual(len(ids), len(set(ids)))
        raw = json.loads(prompt_tags.PRESETS_FILE.read_text(encoding="utf-8"))["lists"]
        self.assertEqual(len(lists), len(raw))  # none was dropped for a forbidden tag
        for l in lists:
            for t in l["tags"]:
                self.assertNotRegex(t.replace("_", " "), prompt_tags.NOT_IN_PRESETS)
                self.assertNotIn(" ", t)  # Danbooru names: underscores
        for bad in ("loli", "shota", "flat_chest", "school_uniform", "aged_down", "petite", "child", "serafuku", "real_life"):
            self.assertRegex(bad.replace("_", " "), prompt_tags.NOT_IN_PRESETS)

    def test_a_list_with_a_forbidden_tag_is_not_served(self):
        import json
        from unittest import mock
        from comfortable import prompt_tags
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "p.json"
            p.write_text(json.dumps({"lists": [{"id": "a", "label": "A", "tags": ["smile"]},
                                               {"id": "b", "label": "B", "nsfw": True, "tags": ["nude", "aged_down"]}]}), encoding="utf-8")
            with mock.patch.object(prompt_tags, "PRESETS_FILE", p), mock.patch.dict(prompt_tags._presets, {}, clear=True):
                self.assertEqual([l["id"] for l in prompt_tags.presets()], ["a"])

    def test_quality_tags_by_model(self):
        q = serene.quality_of
        self.assertEqual(q("WAI-Nsfw-Illustrious-17.safetensors", "sdxl"), "illustrious")
        self.assertEqual(q("cyberrealisticPony_v8.safetensors", "sdxl"), "pony")
        self.assertEqual(q("hassaku.safetensors", "sdxl", "NoobAI"), "illustrious")
        self.assertEqual(q("juggernautXL.safetensors", "sdxl", "SDXL 1.0"), "")
        self.assertEqual(q("anima-base.safetensors", "anima"), "anima")
        self.assertEqual(q("z_image_turbo.safetensors", "zimage"), "")
        o = serene.options({}, [])
        self.assertIn("illustrious", o["quality"])
        self.assertTrue(o["presets"])
        self.assertIsNone(o["detail"]["nodes"])  # ComfyUI not answering: not known


class PreviewTests(unittest.TestCase):
    """Previews know their job: a new job never shows the last one's picture; a batch comes as one grid."""

    def setUp(self):
        from comfortable import system
        self.system = system
        system.preview.update(at=0.0, type="", data=b"", prompt_id=None, node=None, grid=None)

    def test_plain_preview_is_of_the_job_whose_progress_came_before(self):
        s = self.system
        s._comfy_state.update(running="job-2", progress={"value": 3, "max": 20, "node": "sample"})
        s._keep_preview((1).to_bytes(4, "big") + (1).to_bytes(4, "big") + b"\xff\xd8jpeg")
        p = s.preview
        self.assertEqual((p["prompt_id"], p["node"], p["type"], p["data"]), ("job-2", "sample", "image/jpeg", b"\xff\xd8jpeg"))
        self.assertIsNone(p["grid"])

    def test_preview_with_metadata_and_a_batch_grid(self):
        import json
        s = self.system
        s._comfy_state.update(running="other", progress=None)
        meta = json.dumps({"prompt_id": "job-3", "node_id": "sample", "image_type": "image/jpeg",
                           "comfortable_grid": {"count": 5, "cols": 3, "rows": 2}}).encode()
        s._keep_preview((4).to_bytes(4, "big") + len(meta).to_bytes(4, "big") + meta + b"pic")
        self.assertEqual((s.preview["prompt_id"], s.preview["grid"], s.preview["data"]), ("job-3", {"count": 5, "cols": 3, "rows": 2}, b"pic"))
        bad = json.dumps({"prompt_id": "j", "comfortable_grid": {"count": 9, "cols": 2, "rows": 2}}).encode()
        s._keep_preview((4).to_bytes(4, "big") + len(bad).to_bytes(4, "big") + bad + b"pic")
        self.assertIsNone(s.preview["grid"])  # 9 pictures don't fit 2 x 2
        s._keep_preview((3).to_bytes(4, "big") + b"text frames are not previews")
        self.assertEqual(s.preview["prompt_id"], "j")

    def test_the_newest_of_a_burst_is_sent_after_the_interval(self):
        from comfortable.events import EventBus

        async def go():
            bus = EventBus()
            q = asyncio.Queue()
            bus._subscribers.add(q)
            for i in range(5):
                bus.publish("preview", {"i": i}, throttle_key="p", min_interval=0.05)
            got = [q.get_nowait()]
            await asyncio.sleep(0.12)
            while not q.empty():
                got.append(q.get_nowait())
            return got
        got = asyncio.run(go())
        self.assertEqual(len(got), 2)
        self.assertIn('"i": 0', got[0])
        self.assertIn('"i": 4', got[1])  # the last one arrives; the ones between are dropped


class BatchPreviewTests(unittest.TestCase):
    """comfyui_ext/batch_preview.py with a stand-in ComfyUI: every picture of a batch in one grid."""

    def test_grid_of_every_picture_for_the_dashboards_jobs_only(self):
        import importlib.util
        import types
        from unittest import mock
        from PIL import Image
        sent = []
        server = types.SimpleNamespace(client_id="comfortable-monitor", last_prompt_id="job-1", last_node_id="sample",
                                       send_image_with_metadata=True, send_sync=lambda *a: sent.append(a))
        fake_server = types.ModuleType("server")
        fake_server.PromptServer = types.SimpleNamespace(instance=server)

        class LatentPreviewer:
            def decode_latent_to_preview(self, x0):
                return Image.new("RGB", (20, 30), (x0.i * 40, 0, 0))

            def decode_latent_to_preview_image(self, fmt, x0):
                return ("JPEG", self.decode_latent_to_preview(x0), 512)
        fake_lp = types.ModuleType("latent_preview")
        fake_lp.LatentPreviewer, fake_lp.MAX_PREVIEW_RESOLUTION = LatentPreviewer, 512

        class X0:  # the four-dimensional latent of a batch of n
            def __init__(self, n, i=0):
                self.i, self.ndim, self.shape = i, 4, (n, 4, 8, 8)

            def __getitem__(self, s):
                return X0(1, s.start)
        path = Path(__file__).resolve().parent.parent / "comfyui_ext" / "batch_preview.py"
        spec = importlib.util.spec_from_file_location("comfortable_batch_preview", path)
        bp = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bp)
        with mock.patch.dict(sys.modules, {"server": fake_server, "latent_preview": fake_lp}):
            self.assertTrue(bp.install())
            self.assertTrue(bp.install())  # wraps once only
            p = LatentPreviewer()
            self.assertIsNone(p.decode_latent_to_preview_image("JPEG", X0(5)))
            self.assertEqual(len(sent), 1)
            event, ((kind, grid, size), meta), sid = sent[0]
            self.assertEqual((event, kind, size, sid), (4, "JPEG", None, "comfortable-monitor"))
            self.assertEqual(meta["comfortable_grid"], {"count": 5, "cols": 3, "rows": 2})
            self.assertEqual((meta["prompt_id"], meta["node_id"]), ("job-1", "sample"))
            self.assertEqual(grid.size, (60, 60))
            self.assertEqual(grid.getpixel((45, 5))[0], 80)  # the third picture, top right
            self.assertIsNone(p.decode_latent_to_preview_image("JPEG", X0(5)))  # too soon after: skipped, not sent
            self.assertEqual(len(sent), 1)
            self.assertEqual(p.decode_latent_to_preview_image("JPEG", X0(1))[0], "JPEG")  # one picture: ComfyUI's own
            server.client_id = "a-browser-tab"
            self.assertEqual(p.decode_latent_to_preview_image("JPEG", X0(4))[0], "JPEG")  # ComfyUI's own tab: left alone
        self.assertEqual(bp.layout(8), (3, 3))
        self.assertEqual(bp.layout(2), (2, 1))


class TurboDownloadTests(unittest.TestCase):
    def test_files_of_a_run_oldest_first_and_since(self):
        import time as _t
        from comfortable import config, turbo
        root = config.OUTPUT_DIR / "turbo" / "20261129-120000"
        root.mkdir(parents=True, exist_ok=True)
        for i, name in enumerate(("img_00001_.png", "img_00002_.png", "img_00003_.png")):
            (root / name).write_bytes(b"x")
            os.utime(root / name, (1000 + i, 1000 + i))
        self.assertEqual(turbo.files("20261129-120000"), [f"turbo/20261129-120000/img_0000{i}_.png" for i in (1, 2, 3)])
        self.assertEqual(turbo.files("20261129-120000", since=1000.5),
                         ["turbo/20261129-120000/img_00002_.png", "turbo/20261129-120000/img_00003_.png"])
        self.assertEqual(turbo.files("20261129-130000"), [])
        with self.assertRaises(ValueError):
            turbo.files("../../etc")
        self.assertLess(abs(turbo.status()["now"] - _t.time()), 5)

    def test_bulk_cancel_looks_at_the_queue_once(self):
        from unittest import mock
        from comfortable import create
        calls = []

        async def comfy(method, path, **kw):
            calls.append((method, path, kw.get("json")))
            return 200, {"queue_running": [[0, "a"]], "queue_pending": [[1, "b"], [2, "c"]]}
        with mock.patch.object(create, "comfy", comfy):
            asyncio.run(create.cancel(["a", "b", "c"]))
        self.assertEqual(calls, [("GET", "/queue", None), ("POST", "/interrupt", {"prompt_id": "a"}), ("POST", "/queue", {"delete": ["b", "c"]})])
