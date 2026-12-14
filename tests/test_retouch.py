"""Offline tests for Retouch (dashboard/comfortable/retouch.py): spots cut out, redrawn and blended back, with a
stand-in for ComfyUI that keeps the files it is given.

Run: python -m unittest tests/test_retouch.py   (needs: pip install pillow aiohttp)
"""
import asyncio
import base64
import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("COMFORTABLE_WORKSPACE", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "dashboard"))
from PIL import Image, ImageDraw  # noqa: E402
from PIL.PngImagePlugin import PngInfo  # noqa: E402

from comfortable import config, picture_settings, retouch, serene  # noqa: E402

HAVE = {"loras": {"dmd2_sdxl_4step_lora.safetensors", "a.safetensors"}, "checkpoints": {"wai.safetensors"}, "controlnet": {"canny.safetensors"},
        "diffusion_models": {"anima-base-v1.0.safetensors"}, "text_encoders": {"qwen_3_06b_base.safetensors"},
        "vae": {"qwen_image_vae.safetensors"}, "model_patches": {"anima-lllite-inpainting-v2.safetensors"}}
MADE = {"model": "wai.safetensors", "folder": "checkpoints", "prompt": "1girl, ชุดแดง", "negative": "blurry", "seed": 5, "width": 832, "height": 1216,
        "loras": [{"name": "a.safetensors", "strength": 0.7}], "steps": 20, "cfg": 5.0}
REQUEST = {"model": "wai.safetensors", "folder": "checkpoints", "prompt": "detailed face, 1girl", "negative": "blurry", "denoise": 0.5, "seed": 7}


def png(im, **texts):
    info = PngInfo()
    for k, v in texts.items():
        info.add_itxt(k, v)
    out = io.BytesIO()
    im.save(out, "PNG", pnginfo=info)
    return out.getvalue()


def noise(w, h):
    return Image.merge("RGB", [Image.effect_noise((w, h), 90) for _ in range(3)])


class Comfy:
    """Keeps uploads as ComfyUI's input folder does, and the prompts queued."""

    def __init__(self):
        self.files, self.prompts = {}, []

    async def comfy(self, method, path, **kw):
        if path == "/upload/image":
            f = {x[0]["name"]: (x[0].get("filename"), x[2]) for x in kw["data"]._fields}
            sub = f.get("subfolder", (None, ""))[1]
            self.files[("input", sub, f["image"][0])] = f["image"][1]
            return 200, {"name": f["image"][0], "subfolder": sub, "type": "input"}
        if path == "/prompt":
            self.prompts.append(kw["json"])
            return 200, {"prompt_id": f"p{len(self.prompts)}"}
        raise AssertionError(path)

    async def view(self, v):
        key = (v.get("type", "output"), v.get("subfolder", ""), v["filename"])
        if key not in self.files:
            raise FileNotFoundError(v["filename"])
        return "image/png", self.files[key]

    def picture(self, value):
        sub, _, name = value.rpartition("/")
        return Image.open(io.BytesIO(self.files[("input", sub, name)]))


class RetouchTests(unittest.TestCase):
    def setUp(self):
        self.c = Comfy()
        self.out = Path(tempfile.mkdtemp())
        for p in (mock.patch.object(retouch.create, "comfy", self.c.comfy), mock.patch.object(retouch.create, "view", self.c.view),
                  mock.patch.object(retouch.create, "object_info", mock.AsyncMock(return_value={})),
                  mock.patch.object(serene, "_installed", lambda: HAVE), mock.patch.object(config, "OUTPUT_DIR", self.out)):
            p.start()
            self.addCleanup(p.stop)

    def put(self, name, data, kind="input", sub=""):
        self.c.files[(kind, sub, name)] = data
        return f"{sub}/{name}" if sub else name

    def spot(self, area, box, w=1024, h=1024):
        key = ("x", "y", "w", "h")
        return {"area": dict(zip(key, area)), "box": dict(zip(key, box)), "width": w, "height": h}

    def test_start_copies_a_gallery_picture_and_reads_its_settings(self):
        original = png(noise(320, 400), serene=json.dumps({**MADE, "v": 1}))
        (self.out / "serene").mkdir()
        (self.out / "serene" / "sdxl_00001_.png").write_bytes(original)
        r = asyncio.run(retouch.start({"path": "serene/sdxl_00001_.png"}))
        self.assertEqual((r["width"], r["height"], r["name"]), (320, 400, "sdxl_00001_".rstrip("_")))
        self.assertEqual((r["settings"]["model"], r["settings"]["prompt"], r["source"]), ("wai.safetensors", MADE["prompt"], "serene"))
        self.assertTrue(r["value"].startswith(retouch.FOLDER + "/"))
        copy = self.c.picture(r["value"])
        self.assertEqual(copy.convert("RGB").tobytes(), Image.open(io.BytesIO(original)).convert("RGB").tobytes())
        self.assertEqual(json.loads(copy.info["serene"])["prompt"], MADE["prompt"])
        self.assertEqual((self.out / "serene" / "sdxl_00001_.png").read_bytes(), original)

    def test_start_takes_a_picture_without_settings_and_flattens_transparency(self):
        self.put("phone-0a1b2c3d-my cat.png", png(Image.new("RGBA", (300, 300), (255, 0, 0, 0))))
        r = asyncio.run(retouch.start({"view": {"filename": "phone-0a1b2c3d-my cat.png", "subfolder": "", "type": "input"}}))
        self.assertIsNone(r["settings"])
        self.assertEqual(r["name"], "my cat")
        self.assertEqual(self.c.picture(r["value"]).getpixel((5, 5)), (255, 255, 255))
        self.put("x.png", b"not a picture")
        with self.assertRaises(ValueError):
            asyncio.run(retouch.start({"view": {"filename": "x.png", "type": "input"}}))
        with self.assertRaises(ValueError):
            asyncio.run(retouch.start({}))

    def run_spots(self, request=REQUEST, **more):
        base = noise(1200, 900)
        mask = Image.new("RGB", base.size)
        d = ImageDraw.Draw(mask)
        d.ellipse((200, 200, 300, 320), fill="white")
        d.rectangle((420, 210, 470, 260), fill="white")
        value, m = self.put("base.png", png(base)), "data:image/png;base64," + base64.b64encode(png(mask.resize((600, 450)))).decode()
        spots = [self.spot((200, 200, 101, 121), (50, 60, 400, 400)), self.spot((420, 210, 51, 51), (317, 107, 256, 256))]
        r = asyncio.run(retouch.run({"value": value, "mask": m, "spots": spots, "request": request, "count": 3, "soft": 12, **more}))
        return base, value, r

    def test_run_makes_a_job_per_spot_from_serenes_graph(self):
        base, _, r = self.run_spots()
        self.assertEqual([s["prompt_id"] for s in r["spots"]], ["p1", "p2"])
        self.assertEqual([s["seed"] for s in r["spots"]], [7, 8])
        self.assertEqual(r["spots"][0]["box"], {"x": 50, "y": 60, "w": 400, "h": 400})
        g = self.c.prompts[0]["prompt"]
        self.assertEqual(g["save"]["class_type"], "PreviewImage")  # nothing lands in the gallery
        self.assertEqual(g["save"]["inputs"]["images"], ["decode", 0])
        self.assertNotIn("paste", g)
        self.assertNotIn("paste-onto", g)
        self.assertEqual(g["masked"]["inputs"]["mask"], ["mask", 0])  # its edge is soft already
        self.assertEqual(g["batch"]["inputs"]["amount"], 3)
        self.assertEqual((g["sample"]["inputs"]["denoise"], g["sample"]["inputs"]["seed"]), (0.5, 7))
        self.assertEqual((g["image"]["inputs"]["width"], g["image"]["inputs"]["height"]), (1024, 1024))
        for n in g.values():
            for v in n["inputs"].values():
                if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str):
                    self.assertIn(v[0], g)
        crop = self.c.picture(g["image-file"]["inputs"]["image"])
        self.assertEqual(crop.size, (1024, 1024))
        self.assertEqual(crop.convert("RGB").tobytes(), base.crop((50, 60, 450, 460)).resize((1024, 1024), Image.LANCZOS).tobytes())

    def test_a_spots_mask_is_its_own_whole_inside_and_fades_outside(self):
        _, _, r = self.run_spots()
        m = self.c.picture(r["spots"][0]["mask"])
        self.assertEqual((m.mode, m.size), ("LA", (1024, 1024)))
        grey, alpha = m.split()
        self.assertEqual(grey.tobytes(), alpha.tobytes())
        k = 1024 / 400
        at = lambda x, y: grey.getpixel((int((x - 50) * k), int((y - 60) * k)))  # noqa: E731
        self.assertEqual((at(250, 260), at(203, 260)), (255, 255))
        self.assertTrue(0 < grey.getpixel((int((200 - 50) * k) - 5, int((260 - 60) * k))) < 255)
        self.assertEqual(at(180, 260), 0)
        self.assertEqual(at(440, 235), 0)  # the other spot, in this one's surroundings
        self.assertEqual(self.c.picture(r["spots"][1]["mask"]).getchannel(0).getpixel((512, 512)), 255)

    def test_run_says_what_is_wrong_before_queueing(self):
        for bad in ({"spots": []}, {"spots": [{}] * 30}, {"spots": [{"width": 1024, "height": 1024}], "request": {}},
                    {"spots": [self.spot((0, 0, 9, 9), (5000, 5000, 9, 9))], "request": REQUEST},
                    {"spots": [self.spot((0, 0, 9, 9), (0, 0, 256, 256))], "request": REQUEST, "mask": "data:image/png;base64,!!"}):
            value = self.put("base.png", png(noise(500, 500)))
            with self.assertRaises(ValueError):
                asyncio.run(retouch.run({"value": value, "mask": value, **bad}))
        self.assertEqual(self.c.prompts, [])

    def test_anima_uses_its_inpainting_patch_only_for_big_changes(self):
        req = {"model": "anima-base-v1.0.safetensors", "prompt": "x"}
        g, _, _ = retouch.spot_graph({**req, "denoise": 0.4}, "c.png", "m.png", (1024, 1024), 2, 1, have=HAVE)
        self.assertNotIn("inpaint-patch", g)
        self.assertEqual(g["sample"]["inputs"]["denoise"], 0.4)
        g, _, _ = retouch.spot_graph({**req, "denoise": 0.95}, "c.png", "m.png", (1024, 1024), 2, 1, have=HAVE)
        self.assertIn("inpaint-patch", g)

    def test_hold_reads_the_cut_out_and_the_pictures_own_tools_are_left_out(self):
        req = {**REQUEST, "controls": [{"image": "pose.png", "model": "canny.safetensors"}], "detailers": [{}], "edit": True,
               "upscaler": "x.pth", "references": ["r.png"], "draft": True}
        g, _, r = retouch.spot_graph(req, "c.png", "m.png", (1024, 1024), 1, 1, {"model": "canny.safetensors", "strength": 0.5}, HAVE)
        self.assertEqual(g["control1-img-file"]["inputs"]["image"], "c.png")
        self.assertEqual((g["control1"]["inputs"]["strength"], g["control1"]["inputs"]["end_percent"]), (0.5, 0.7))
        self.assertFalse({"FaceDetailer", "ImageUpscaleWithModel", "IPAdapter"} & {n["class_type"] for n in g.values()})
        self.assertNotIn("edit", r)

    def test_apply_changes_only_the_spot_and_keeps_the_settings(self):
        base, value, r = self.run_spots()
        value = self.put("base.png", png(base, serene=json.dumps(MADE)))
        s = r["spots"][0]
        self.put("v1.png", png(Image.new("RGB", (1024, 1024), (0, 255, 0))), "temp")
        done = asyncio.run(retouch.apply({"value": value, "name": "base", "patches": [{"view": {"filename": "v1.png", "subfolder": "", "type": "temp"}, "mask": s["mask"], "box": s["box"]}]}))
        self.assertNotEqual(done["value"], value)
        after = self.c.picture(done["value"])
        self.assertEqual(json.loads(after.info["serene"])["prompt"], MADE["prompt"])
        self.assertEqual(after.getpixel((250, 260)), (0, 255, 0))
        # outside the spot and its soft edge, every pixel is the picture's own
        a, b = after.convert("RGB").copy(), base.copy()
        for im in (a, b):
            ImageDraw.Draw(im).rectangle((190, 190, 310, 330), fill="black")
        self.assertEqual(a.tobytes(), b.tobytes())
        half = asyncio.run(retouch.apply({"value": value, "opacity": 0, "patches": [{"view": {"filename": "v1.png", "type": "temp"}, "mask": s["mask"], "box": s["box"]}]}))
        self.assertEqual(self.c.picture(half["value"]).tobytes(), base.tobytes())
        with self.assertRaises(ValueError):
            asyncio.run(retouch.apply({"value": value, "patches": []}))

    def test_save_never_overwrites_and_load_settings_still_reads_it(self):
        value = self.put("w.png", png(noise(300, 300), serene=json.dumps({**MADE, "v": 1})), sub=retouch.FOLDER)
        a = asyncio.run(retouch.save({"value": value, "name": "sdxl_00001"}))
        b = asyncio.run(retouch.save({"value": value, "name": "sdxl_00001-retouched-1.png"}))
        self.assertEqual((a["path"], b["path"]), ("serene/sdxl_00001-retouched-1.png", "serene/sdxl_00001-retouched-2.png"))
        back = picture_settings.read((self.out / b["path"]).read_bytes(), "b.png")
        self.assertEqual((back["source"], back["settings"]["prompt"]), ("serene", MADE["prompt"]))
        c = asyncio.run(retouch.save({"value": value, "name": "../../evil"}))
        self.assertEqual(c["path"], "serene/evil-retouched-1.png")

    def test_find_builds_a_mask_job(self):
        self.assertEqual(asyncio.run(retouch.find({"value": "a/b.png", "detector": "bbox/face_yolov8m.pt"})), {"prompt_id": "p1"})
        g = self.c.prompts[0]["prompt"]
        self.assertEqual((g["found"]["class_type"], g["found"]["inputs"]["bbox_detector"]), ("BboxDetectorSEGS", ["detector", 0]))
        self.assertEqual({n["class_type"] for n in g.values()} & set(retouch.FIND_NODES), set(retouch.FIND_NODES) - {"SegmDetectorSEGS"})
        g = retouch.find_graph("a.png", "segm/person_yolov8m-seg.pt")
        self.assertEqual(g["found"]["inputs"]["segm_detector"], ["detector", 1])
        for bad in ("../x.pt", "/etc/x.pt", "face.txt", ""):
            with self.assertRaises(ValueError):
                retouch.find_graph("a.png", bad)
        with mock.patch.object(retouch.create, "object_info", mock.AsyncMock(return_value={"LoadImage": {}})), self.assertRaises(ValueError):
            asyncio.run(retouch.find({"value": "b.png", "detector": "bbox/face_yolov8m.pt"}))

    def test_old_working_files_are_removed(self):
        root = Path(tempfile.mkdtemp())
        folder = root / "input" / retouch.FOLDER
        folder.mkdir(parents=True)
        for name, days in (("old.png", 9), ("new.png", 1)):
            (folder / name).write_bytes(b"x")
            os.utime(folder / name, (time.time() - days * 86400,) * 2)
        (root / "input" / "mine.png").write_bytes(b"x")
        os.utime(root / "input" / "mine.png", (0, 0))
        with mock.patch.object(config, "COMFY_DIR", root):
            self.assertEqual(retouch.clean(), 1)
        self.assertEqual(sorted(p.name for p in (root / "input").rglob("*.png")), ["mine.png", "new.png"])


if __name__ == "__main__":
    unittest.main()
