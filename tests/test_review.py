"""Offline tests for the LoRA dataset review (tools/lora_review.py) and its hub routes: the append-only decision
log, caption edits with the fixed parts protected, and the approval hash, checked against the trainer's own
bundle code (dashboard/comfortable/bundles.py). The dataset is made up here; no game pictures are used.
Run: python -m unittest tests/test_review.py   (needs: pip install pillow aiohttp "mcp>=2.3,<3" requests)
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.environ.setdefault("COMFORTABLE_WORKSPACE", tempfile.mkdtemp())
os.environ.setdefault("COMFORTABLE_HUB_HOME", tempfile.mkdtemp())
os.environ.pop("COMFORTABLE_DASHBOARD_URL", None)
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "dashboard"))

import lora_review as R  # noqa: E402
from comfortable import bundles  # noqa: E402

try:
    from PIL import Image
except ImportError:  # pragma: no cover - CI installs Pillow
    Image = None

SPEC = {
    "schema": "comfortable.train-bundle/1", "trigger": "hero", "caption_extension": ".txt",
    "general": {"shuffle_caption": True, "keep_tokens_separator": "|||", "caption_tag_dropout_rate": 0.2},
    "subsets": [{"name": "full", "image_dir": "full", "num_repeats": 1, "resolution": 64, "alpha_mask": True},
                {"name": "closeups", "image_dir": "closeups", "num_repeats": 2, "resolution": 64}],
    "validation": {"validation_seed": 1, "subsets": [{"image_dir": "val", "resolution": 64}]},
    "sample_prompts": "sample_prompts.txt", "manifest": "manifest.json",
}
CAP = "1girl, solo, hero, hero_dress ||| sash, standing ||| full body, from side, 3d, simple background, general"


def png(path, shade):
    path.parent.mkdir(parents=True, exist_ok=True)
    if Image:
        Image.new("RGBA", (64, 64), (shade, 40, 90, 255)).save(path)
    else:
        path.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes([shade]) * 32)


def make_dataset(root):
    """A small dataset in the pipeline's layout: three subsets, captions.jsonl, a manifest, one raw record."""
    data = root / "dataset"
    rows = []
    for i, (sub, block) in enumerate([("full", "A")] * 4 + [("closeups", "G")] * 2 + [("val", "VAL")]):
        name = f"{block}_{i:03d}"
        png(data / sub / f"{name}.png", 10 + i)
        (data / sub / f"{name}.txt").write_text(CAP, encoding="utf-8")
        rows.append({"name": name, "subset": sub, "block": block, "caption": CAP, "look": ["toon", "cel"][i % 2],
                     "framing": "full", "azimuth": -90.0 + 30 * i, "elevation": 3.0, "clip": "Standby", "time": 1.0,
                     "hide": ["2"] if i == 1 else [], "focus": "2:1" if block == "G" else None, "skin": None,
                     "hero": None, "concepts": ["dress"], "eyes": None})
    (data / "captions.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (data / "bundle.json").write_text(json.dumps(SPEC), encoding="utf-8")
    (data / "sample_prompts.txt").write_text("1girl, hero --w 64 --h 64\n", encoding="utf-8")
    (data / "manifest.json").write_text(json.dumps({"dataset": "hero-test-v1", "hero": "Hero", "counts": {},
                                                    "pictures": rows}), encoding="utf-8")
    raw = root / "raw" / "A" / "A_000"
    png(raw / "r.png", 99)
    png(raw / "r_ids.png", 5)
    (raw / "r.json").write_text(json.dumps({
        "name": "r", "size": [64, 64], "camera": {"azimuth": -90.0, "elevation": 3.0, "lens_mm": 50.0},
        "files": {"picture": "r.png", "ids": "r_ids.png", "openpose_picture": "missing.png"},
        "pieces": {"2:1": {"box": [1, 2, 30, 40], "fraction": 0.5, "id": 7, "pixels": 300, "px": 30.0}},
        "visible": ["2:1"]}), encoding="utf-8")
    (raw / "pieces.json").write_text(json.dumps({"background": 0, "ids": {
        "7": {"part": "Hero_Body", "joint": "Spine", "piece": "2:1", "triangles": 10}}}), encoding="utf-8")
    return root


def tree_hashes(folder):
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = make_dataset(self.tmp / "Hero" / "hero_test_v1")
        self.ds = R.Dataset(self.root, "Hero/hero_test_v1")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class DecisionLog(Base):
    def test_found_and_listed(self):
        self.assertEqual(list(R.find_datasets([self.tmp])), ["Hero/hero_test_v1"])
        self.assertEqual(list(R.find_datasets([self.root])), ["hero_test_v1"])  # a review folder that is a dataset
        listing = self.ds.listing()
        self.assertEqual(len(listing["items"]), 7)
        self.assertEqual(listing["training"], ["full", "closeups"])
        it = listing["items"][0]
        self.assertEqual(it["parts"]["droppable"], ["sash", "standing"])
        self.assertEqual((it["state"], it["edited"]), ("undecided", False))

    def test_log_is_append_only_and_the_last_decision_wins(self):
        self.ds.decide(["A_000", "A_001"], "reject", by="test")
        first = self.ds.events_file.read_bytes()
        self.ds.decide("A_000", "accept")
        self.ds.decide(["A_001"], "undecided")
        after = self.ds.events_file.read_bytes()
        self.assertTrue(after.startswith(first))  # earlier lines are never rewritten
        self.assertEqual(len(after.splitlines()), 3)
        self.assertEqual(self.ds.state()["decisions"], {"A_000": "accept"})
        self.assertEqual(json.loads(first.splitlines()[0])["names"], ["A_000", "A_001"])  # one line for a bulk decision
        self.assertEqual(json.loads(first.splitlines()[0])["by"], "test")

    def test_bad_decisions_are_refused_and_write_nothing(self):
        for names, state in ((["A_000"], "maybe"), (["nope"], "accept"), ([], "accept")):
            with self.assertRaises(R.ReviewError):
                self.ds.decide(names, state)
        self.assertFalse(self.ds.events_file.exists())

    def test_a_torn_last_line_is_skipped(self):
        self.ds.decide(["A_000"], "reject")
        with open(self.ds.events_file, "a", encoding="utf-8") as f:
            f.write('{"kind": "decide", "state": "acc')
        self.assertEqual(self.ds.state()["decisions"], {"A_000": "reject"})

    def test_caption_edits_keep_the_fixed_parts_protected(self):
        parts = R.split_caption(CAP)
        with self.assertRaises(R.ReviewError):  # a fixed tag removed without unlocking
            self.ds.edit_caption("A_000", {**parts, "fixed_a": parts["fixed_a"][:-1]})
        ev = self.ds.edit_caption("A_000", {**parts, "droppable": ["sash", "arms up"]})
        self.assertNotIn("fixed_changed", ev)
        self.assertEqual(self.ds.state()["captions"]["A_000"],
                         "1girl, solo, hero, hero_dress ||| sash, arms up ||| full body, from side, 3d, simple background, general")
        ev = self.ds.edit_caption("A_001", {**parts, "fixed_b": ["full body", "3d", "simple background", "general"]},
                                  unlock_fixed=True)
        self.assertTrue(ev["fixed_changed"])
        for bad in ("a, b", "x ||| y", "", "x" * 81):
            with self.assertRaises(R.ReviewError):
                self.ds.edit_caption("A_002", {**parts, "droppable": [bad]})
        with self.assertRaises(R.ReviewError):  # the same tag twice
            self.ds.edit_caption("A_002", {**parts, "droppable": ["solo"]})
        self.ds.edit_caption("A_002", {**parts, "droppable": [" arms \n up "]})
        self.assertIn("||| arms up |||", self.ds.state()["captions"]["A_002"])  # white space tidied
        self.ds.edit_caption("A_000", parts)  # edited back: no longer an edit
        self.assertNotIn("A_000", self.ds.state()["captions"])
        self.assertEqual(self.ds.card("A_001")["history"][-1]["kind"], "caption")

    def test_review_never_touches_the_dataset_files(self):
        before = tree_hashes(self.root / "dataset"), tree_hashes(self.root / "raw")
        self.ds.decide(["A_000"], "reject")
        self.ds.edit_caption("A_001", {**R.split_caption(CAP), "droppable": ["sash"]})
        self.ds.approve()
        self.assertEqual((tree_hashes(self.root / "dataset"), tree_hashes(self.root / "raw")), before)

    def test_card_has_the_record_and_its_pieces(self):
        c = self.ds.card("A_000")
        self.assertEqual(c["raw"]["camera"]["lens_mm"], 50.0)
        self.assertEqual(c["raw"]["passes"], ["picture", "ids"])  # the missing OpenPose picture isn't offered
        self.assertEqual(c["raw"]["pieces"][0]["part"], "Hero_Body")
        self.assertEqual(self.ds.card("A_001")["raw"], None)  # no raw folder
        self.assertEqual(self.ds.raw_file("A_000", "ids").name, "r_ids.png")
        with self.assertRaises(R.ReviewError):
            self.ds.raw_file("A_000", "../../dataset/bundle.json")

    @unittest.skipUnless(Image, "needs Pillow")
    def test_id_pass_is_coloured_with_a_clear_background(self):
        src = self.tmp / "ids16.png"
        im = Image.new("I;16", (4, 1))
        im.putdata([0, 1, 2, 300])
        im.save(src)
        out = R.ids_colored(src, self.tmp / "cache")
        with Image.open(out) as c:
            px = list(c.convert("RGBA").getdata())
        self.assertEqual(px[0][3], 0)  # background: transparent
        self.assertTrue(all(p[3] == 255 for p in px[1:]))
        self.assertNotEqual(px[1][:3], px[2][:3])  # neighbouring pieces get different colours
        self.assertIsNone(R.ids_colored(self.root / "raw" / "A" / "A_000" / "r_ids.png", self.tmp / "cache"))  # RGBA: as it is


class Approval(Base):
    def test_approved_zip_matches_the_trainers_hash(self):
        self.ds.decide(["A_002"], "reject")
        self.ds.edit_caption("A_003", {**R.split_caption(CAP), "droppable": ["arms up"]})
        status = self.ds.status()
        self.assertFalse(status["approved"])
        rec = self.ds.approve(by="test", expected=status["bundle_sha256"])
        self.assertEqual(rec["bundle_sha256"], status["bundle_sha256"])
        z = self.root / rec["zip"]
        with zipfile.ZipFile(z) as zf:
            names = set(zf.namelist())
            self.assertNotIn("full/A_002.png", names)
            self.assertNotIn("full/A_002.txt", names)
            self.assertIn("arms up", zf.read("full/A_003.txt").decode())
            manifest = json.loads(zf.read("manifest.json"))
        self.assertEqual(manifest["review"]["rejected"], ["A_002"])
        self.assertEqual(manifest["counts"], {"full": 3, "closeups": 2, "val": 1})
        self.assertNotIn("A_002", [p["name"] for p in manifest["pictures"]])
        # The trainer's bundle code, given the zip, records the same hashes the approval holds.
        saved = bundles.ROOT
        bundles.ROOT = self.tmp / "train-bundles"
        try:
            index = bundles.install("hero-test-v1", z)
            self.assertEqual(index["bundle_sha256"], rec["bundle_sha256"])
            self.assertEqual(index["manifest_sha256"], rec["manifest_sha256"])
        finally:
            bundles.ROOT = saved
        status = self.ds.status()
        self.assertTrue(status["approved"])
        self.assertFalse(status["approval_stale"])
        self.assertEqual(json.loads(self.ds.approval_file.read_text())["bundle_sha256"], rec["bundle_sha256"])
        self.assertEqual(self.ds.state()["approvals"][-1]["bundle_sha256"], rec["bundle_sha256"])

    def test_same_decisions_give_the_same_hash_and_bytes(self):
        self.ds.decide(["A_000"], "reject")
        a = self.ds.approve()
        b = R.Dataset(self.root, "x").approve()
        self.assertEqual((a["bundle_sha256"], a["zip_sha256"]), (b["bundle_sha256"], b["zip_sha256"]))

    def test_any_change_after_approval_makes_it_stale(self):
        rec = self.ds.approve()
        self.ds.decide(["A_001"], "reject")
        st = self.ds.status()
        self.assertTrue(st["approval_stale"])
        self.assertFalse(st["approved"])
        self.assertNotEqual(st["bundle_sha256"], rec["bundle_sha256"])
        self.ds.decide(["A_001"], "undecided")  # undone: the same bundle as approved again
        self.assertTrue(self.ds.status()["approved"])
        png(self.root / "dataset" / "full" / "A_003.png", 200)  # a picture re-rendered on disk
        self.assertTrue(self.ds.status()["approval_stale"])

    def test_approval_refuses_a_changed_or_empty_dataset(self):
        status = self.ds.status()
        self.ds.decide(["A_000"], "reject")
        with self.assertRaises(R.ReviewError):
            self.ds.approve(expected=status["bundle_sha256"])
        self.ds.decide(["G_004", "G_005"], "reject")  # every close-up rejected
        st = self.ds.status()
        self.assertIn("Subset closeups has no pictures left", st["problems"])
        with self.assertRaises(R.ReviewError):
            self.ds.approve()
        self.assertFalse(self.ds.approval_file.exists())


class Http(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        import comfortable_hub as hub
        from aiohttp.test_utils import TestClient, TestServer
        self.hub = hub
        self.tmp = Path(tempfile.mkdtemp())
        self.root = make_dataset(self.tmp / "Hero" / "hero_test_v1")
        hub.M.STATE["conn"] = None
        cfg = {"review_dirs": [str(self.tmp)]}
        hub.set_pin(cfg, "2468")
        app = hub.make_app(cfg)
        app["backup"] = hub.Backup(tempfile.mkdtemp())
        app["review"].cache = self.tmp / "thumbs"
        self.client = TestClient(TestServer(app))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    async def test_review_over_the_hub(self):
        c, d = self.client, "Hero/hero_test_v1"
        r = await c.get("/hub/review/datasets")
        self.assertEqual(r.status, 401)  # behind the PIN like everything else
        await c.post("/hub/login", json={"pin": "2468"})
        r = await c.get("/hub/review/datasets")
        self.assertEqual([x["id"] for x in (await r.json())["datasets"]], [d])
        r = await c.get("/hub/review/items", params={"d": d})
        self.assertEqual(len((await r.json())["items"]), 7)
        r = await c.get("/hub/review/picture", params={"d": d, "name": "A_000", "kind": "thumb"})
        self.assertEqual(r.status, 200)
        if Image:
            self.assertEqual(r.headers["Content-Type"], "image/webp")
            self.assertEqual(len(list((self.tmp / "thumbs").iterdir())), 1)  # cached outside the dataset
        for name in ("../dataset/bundle.json", "nope"):
            r = await c.get("/hub/review/picture", params={"d": d, "name": name})
            self.assertEqual(r.status, 400)
        r = await c.get("/hub/review/picture", params={"d": d, "name": "A_000", "kind": "ids"})
        self.assertEqual(r.status, 200)
        r = await c.post("/hub/review/decide", json={"names": ["A_000"], "state": "reject"}, params={"d": d})
        self.assertEqual(r.status, 200)
        r = await c.post("/hub/review/decide", data="state=reject", params={"d": d},
                         headers={"Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(r.status, 415)
        r = await c.post("/hub/review/caption", params={"d": d},
                         json={"name": "A_001", "parts": {**R.split_caption(CAP), "fixed_a": ["1girl"]}})
        self.assertEqual(r.status, 400)  # fixed part without the unlock
        st = await (await c.get("/hub/review/status", params={"d": d})).json()
        self.assertEqual(st["rejected"], 1)
        r = await c.post("/hub/review/approve", params={"d": d}, json={"bundle_sha256": st["bundle_sha256"]})
        self.assertEqual(r.status, 400)  # no confirmation
        r = await c.post("/hub/review/approve", params={"d": d}, json={"confirm": True, "bundle_sha256": "0" * 64})
        self.assertEqual(r.status, 409)  # not what the dialog showed
        r = await c.post("/hub/review/approve", params={"d": d}, json={"confirm": True, "bundle_sha256": st["bundle_sha256"]})
        self.assertEqual(r.status, 200)
        self.assertEqual((await r.json())["bundle_sha256"], st["bundle_sha256"])
        st = await (await c.get("/hub/review/status", params={"d": d})).json()
        self.assertTrue(st["approved"])
        ev = [json.loads(line) for line in (self.root / "review" / "events.jsonl").read_text().splitlines()]
        self.assertEqual([e["kind"] for e in ev], ["decide", "approve"])
        self.assertTrue(ev[0]["by"].endswith(" pc"))


if __name__ == "__main__":
    unittest.main()
