"""Offline tests for auto-tagging Train-screen datasets (dashboard/comfortable/autotag.py) and the tagger worker
(lib/wd_tagger.py): caption modes, bulk tag removal, a whole job with a stand-in tagger, and the worker's picture
preparation and tag picking. No model, ONNX Runtime or network is needed."""
import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("COMFORTABLE_WORKSPACE", tempfile.mkdtemp())
REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "dashboard"))
sys.path.insert(0, str(REPO / "lib"))
from comfortable import autotag, trainer  # noqa: E402
import wd_tagger  # noqa: E402


def dataset(name, captions):
    """A dataset folder with one small picture per caption (None: no caption file)."""
    from PIL import Image
    folder = trainer._folder(name)
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.iterdir():
        old.unlink()
    for i, cap in enumerate(captions):
        Image.new("RGB", (64, 96), (200, 30, 30)).save(folder / f"p{i}.png")
        if cap is not None:
            (folder / f"p{i}.txt").write_text(cap, encoding="utf-8")
    return folder


def captions(name):
    return [i["caption"] for i in trainer.dataset(name)["items"]]


class Captions(unittest.TestCase):
    def test_tag_text(self):
        self.assertEqual(autotag.tag_text("long_hair"), "long hair")
        self.assertEqual(autotag.tag_text("^_^"), "^_^")

    def test_replace_puts_the_trigger_first_once(self):
        tags = ["1girl", "long hair", "ohwx", "smile"]
        self.assertEqual(autotag.caption("old, stuff", tags, "ohwx", "replace"), "ohwx, 1girl, long hair, smile")
        self.assertEqual(autotag.caption("", tags[:2], "", "replace"), "1girl, long hair")

    def test_leave_out(self):
        out = autotag.caption("", ["1girl", "blue hair", "smile"], "ohwx", "replace", autotag.leave_out_keys("blue_hair"))
        self.assertEqual(out, "ohwx, 1girl, smile")

    def test_add_keeps_the_caption_and_adds_what_is_new(self):
        self.assertEqual(autotag.caption("ohwx, Long_Hair", ["long hair", "smile"], "ohwx", "add"), "ohwx, Long_Hair, smile")
        self.assertEqual(autotag.caption("ohwx, smile", ["smile"], "ohwx", "add"), "ohwx, smile")
        self.assertEqual(autotag.caption("", ["smile"], "ohwx", "add"), "ohwx, smile")

    def test_empty_only_fills_empty_captions(self):
        self.assertEqual(autotag.caption("mine", ["smile"], "ohwx", "empty"), "mine")
        self.assertEqual(autotag.caption("", ["smile"], "ohwx", "empty"), "ohwx, smile")


class RemoveTags(unittest.TestCase):
    def test_removes_from_every_caption(self):
        dataset("rm", ["ohwx, blue hair, smile", "ohwx, blue_hair", "ohwx, standing", None])
        self.assertEqual(autotag.remove_tags("rm", ["blue hair"]), {"changed": 2})
        self.assertEqual(captions("rm"), ["ohwx, smile", "ohwx", "ohwx, standing", ""])
        with self.assertRaises(ValueError):
            autotag.remove_tags("rm", [])


class Job(unittest.TestCase):
    def setUp(self):
        autotag._job = None
        self._commands = autotag._commands

    def tearDown(self):
        autotag._commands = self._commands
        autotag._job = None

    def run_job(self, name, opts, lines, code=0):
        script = "import sys\n" + "".join(f"print({json.dumps(line)}, flush=True)\n" for line in lines) + f"sys.exit({code})\n"
        autotag._commands = lambda files, t, c: [[sys.executable, "-c", script]]

        async def go():
            job = await autotag.start(name, opts)
            self.assertEqual(job["state"], "running")
            with self.assertRaises(ValueError):  # one job at a time
                await autotag.start(name, opts)
            for _ in range(400):
                if autotag.status(name)["state"] != "running":
                    break
                await asyncio.sleep(0.025)
            return autotag.status(name)
        return asyncio.run(go())

    def test_a_job_writes_captions_as_lines_come(self):
        dataset("job", ["ohwx", None, "keep me"])
        lines = ["[tagger] creating its Python environment", json.dumps({"note": "Loading the tagger"}),
                 json.dumps({"file": "p0.png", "general": [["long_hair", 0.9], ["blue_hair", 0.8]], "character": [["someone", 0.9]]}),
                 json.dumps({"file": "p1.png", "general": [["smile", 0.5]], "character": []}),
                 json.dumps({"file": "p2.png", "error": "broken"}),
                 json.dumps({"done": True})]
        job = self.run_job("job", {"trigger": "ohwx", "leave_out": "blue hair"}, lines)
        self.assertEqual(job["state"], "done", job)
        self.assertEqual((job["done"], job["total"]), (3, 3))
        self.assertEqual([f["file"] for f in job["failed"]], ["p2.png"])
        self.assertEqual(captions("job"), ["ohwx, long hair", "ohwx, smile", "keep me"])

    def test_character_tags_only_when_asked(self):
        dataset("chars", [None])
        lines = [json.dumps({"file": "p0.png", "general": [["smile", 0.5]], "character": [["hatsune_miku", 0.95]]})]
        self.run_job("chars", {"characters": True}, lines)
        self.assertEqual(captions("chars"), ["hatsune miku, smile"])

    def test_a_failing_tagger_is_reported(self):
        dataset("fail", [None])
        job = self.run_job("fail", {}, ["Traceback: no space left"], code=3)
        self.assertEqual(job["state"], "failed")
        self.assertIn("no space left", job["error"])

    def test_bad_options_are_refused(self):
        dataset("bad", [None])
        for opts in ({"mode": "nope"}, {"threshold": 2}):
            with self.assertRaises(ValueError):
                asyncio.run(autotag.start("bad", opts))
        with self.assertRaises(KeyError):
            asyncio.run(autotag.start("no-such-dataset", {}))


class Worker(unittest.TestCase):
    def test_prepare_pads_white_and_gives_bgr(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "red.png"
            Image.new("RGBA", (40, 80), (255, 0, 0, 255)).save(p)
            arr = wd_tagger.prepare(p, 448)
        self.assertEqual(arr.shape, (1, 448, 448, 3))
        self.assertEqual(str(arr.dtype), "float32")
        self.assertEqual(arr[0, 224, 224].tolist(), [0.0, 0.0, 255.0])     # red, as BGR
        self.assertEqual(arr[0, 224, 5].tolist(), [255.0, 255.0, 255.0])   # the white padding at the side

    def test_transparency_goes_on_white(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "clear.png"
            Image.new("RGBA", (448, 448), (0, 0, 0, 0)).save(p)
            self.assertEqual(wd_tagger.prepare(p, 448)[0, 10, 10].tolist(), [255.0, 255.0, 255.0])

    def test_labels_and_pick(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "selected_tags.csv"
            p.write_text("tag_id,name,category,count\n1,general,9,1\n2,long_hair,0,1\n3,smile,0,1\n4,someone,4,1\n", encoding="utf-8")
            names, cats = wd_tagger.labels(p)
        probs = [0.99, 0.5, 0.9, 0.9]
        self.assertEqual(wd_tagger.pick(probs, names, cats, wd_tagger.GENERAL, 0.35), [("smile", 0.9), ("long_hair", 0.5)])
        self.assertEqual(wd_tagger.pick(probs, names, cats, wd_tagger.CHARACTER, 0.95), [])


if __name__ == "__main__":
    unittest.main()
