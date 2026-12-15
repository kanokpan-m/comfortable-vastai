"""Offline tests for Install here on the Serene screen (dashboard/comfortable/serene_tools.py): which catalog
files each tool asks for, how their state reads, and what Install queues. ComfyUI is not needed.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("COMFORTABLE_WORKSPACE", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "dashboard"))
from comfortable import catalog, manager, serene, serene_tools  # noqa: E402


class Store:
    def get(self, *_):
        return None

    def all(self, *_):
        return []


class Downloads:
    def __init__(self, active=()):
        self.active, self.added = list(active), []

    def snapshot(self):
        return [{"category": c, "filename": f, "status": "downloading"} for c, f in self.active]

    def add(self, spec):
        self.added.append(spec)
        return {"id": f"t{len(self.added)}", "status": "queued", **spec}


def names(options):
    return [o["id"] for o in options]


def files(option):
    return [f"{f['category']}/{f['filename']}" for f, _ in option["files"]]


class SpecTests(unittest.TestCase):
    def setUp(self):
        self.specs = serene_tools.specs(catalog.bundled())

    def test_every_tool_serene_can_ask_for_has_something_to_install(self):
        for key in ("detail", "pose", "upscale", "control:sdxl", "control:anima", "control:zimage", "reference:sdxl",
                    "reference:krea2", "reference:moss", "fast:sdxl", "fast:anima", "fast:krea2", "core:anima", "core:zimage"):
            self.assertTrue(self.specs.get(key), key)

    def test_the_detailer_is_its_kit_with_both_node_packs(self):
        kit = self.specs["detail"][0]
        self.assertEqual(kit["id"], serene.DETAIL_PACK)
        self.assertIn(f"ultralytics/{serene.DETECTOR}", files(kit))
        self.assertEqual(len(kit["nodes"]), 2)

    def test_the_pose_reader_has_the_model_serene_looks_for(self):
        self.assertIn(f"checkpoints/{serene.POSE_MODEL}", files(self.specs["pose"][0]))

    def test_controlnets_are_the_family_s_own_in_the_folder_serene_reads(self):
        sdxl = self.specs["control:sdxl"]
        self.assertTrue({"noob-openpose", "controlnet-union-sdxl"} <= set(names(sdxl)))
        self.assertNotIn("noob-inpaint", names(sdxl))  # an inpainting ControlNet is not a pose control
        self.assertTrue(all(f.startswith("controlnet/") for o in sdxl for f in files(o)))
        for fid in ("anima", "zimage"):
            self.assertTrue(all(f.startswith("model_patches/") for o in self.specs[f"control:{fid}"] for f in files(o)), fid)
        self.assertNotIn("control:qwen21", self.specs)  # Serene has no ControlNet for it

    def test_a_controlnet_is_installed_without_the_base_model_its_pack_requires(self):
        zimage = self.specs["control:zimage"][0]
        self.assertEqual(files(zimage), ["model_patches/Z-Image-Turbo-Fun-Controlnet-Union.safetensors"])

    def test_a_family_s_own_files_are_single_files_not_whole_packs(self):
        self.assertEqual(files(self.specs["core:anima"][0]), ["text_encoders/qwen_3_06b_base.safetensors", "vae/qwen_image_vae.safetensors"])
        self.assertEqual(files(self.specs["fast:sdxl"][0]), ["loras/dmd2_sdxl_4step_lora.safetensors"])
        self.assertEqual(files(self.specs["reference:krea2"][0]), ["loras/krea2_style_reference.safetensors"])
        self.assertEqual(self.specs["reference:sdxl"][0]["id"], serene_tools.IPADAPTER_PACK)


class StateTests(unittest.TestCase):
    def overview(self, disk=(), active=(), info={"KSampler": {}}, flavor="v2", packs_on_disk=(), busy=False, queue=None):
        with mock.patch.object(catalog, "disk_index", lambda: set(disk)), mock.patch.object(manager, "flavor", lambda: flavor), \
                mock.patch.object(manager, "is_installed", lambda cnr, repo="": cnr in packs_on_disk), \
                mock.patch.object(manager, "queue_status", lambda: queue or {"is_processing": busy}):
            return serene_tools.overview(Store(), Downloads(active), info)

    KIT = [("ultralytics", "bbox/face_yolov8m.pt"), ("ultralytics", "bbox/hand_yolov8s.pt"),
           ("ultralytics", "segm/person_yolov8m-seg.pt"), ("sams", "sam_vit_b_01ec64.pth")]
    NODE_PACKS = ("comfyui-impact-pack", "comfyui-impact-subpack")

    def test_nothing_installed(self):
        o = self.overview()
        kit = o["tools"]["detail"]["options"][0]
        self.assertFalse(kit["installed"] or kit["restart"] or kit["downloading"])
        self.assertEqual(kit["bytes"], sum(f["size"] for f in kit["files"]))
        self.assertTrue(o["manager"])
        self.assertFalse(o["nodes_busy"])

    def test_a_download_running_and_the_manager_at_work(self):
        o = self.overview(disk=self.KIT[:1], active=self.KIT[1:2], busy=True)
        kit = o["tools"]["detail"]["options"][0]
        self.assertTrue(kit["downloading"])
        self.assertTrue(o["nodes_busy"])
        self.assertEqual([f["installed"] for f in kit["files"]], [True, False, False, False])

    def test_a_queue_that_was_never_started_is_not_at_work(self):
        stalled = {"total_count": 2, "done_count": 0, "in_progress_count": 0, "is_processing": False}
        self.assertFalse(self.overview(queue=stalled)["nodes_busy"])
        self.assertTrue(self.overview(queue={**stalled, "is_processing": True})["nodes_busy"])
        self.assertTrue(self.overview(queue={**stalled, "in_progress_count": 1})["nodes_busy"])

    def test_node_packs_on_disk_but_not_loaded_wait_for_a_restart(self):
        info = {"KSampler": {}}
        kit = self.overview(disk=self.KIT, packs_on_disk=self.NODE_PACKS, info=info)["tools"]["detail"]["options"][0]
        self.assertTrue(kit["installed"] and kit["restart"])
        loaded = {**info, **{n: {} for n in serene.DETAIL_NODES}}
        kit = self.overview(disk=self.KIT, packs_on_disk=self.NODE_PACKS, info=loaded)["tools"]["detail"]["options"][0]
        self.assertTrue(kit["installed"])
        self.assertFalse(kit["restart"])

    def test_comfyui_not_answering_says_nothing_about_a_restart(self):
        for how in ({"flavor": None}, {"info": None, "packs_on_disk": self.NODE_PACKS}):  # no Manager; ComfyUI restarting
            o = self.overview(disk=self.KIT, **how)
            kit = o["tools"]["detail"]["options"][0]
            self.assertFalse(kit["installed"] or kit["restart"] or o["manager"])
            self.assertEqual([n["installed"] for n in kit["nodes"]], [None, None])

    def test_a_file_counts_in_any_sub_folder(self):
        o = self.overview(disk=[("loras", "speed/dmd2_sdxl_4step_lora.safetensors")])
        self.assertTrue(o["tools"]["fast:sdxl"]["options"][0]["installed"])


class InstallTests(unittest.TestCase):
    def install(self, key, option, disk=(), results=None, queue=None, started=None):
        dl = Downloads()
        with mock.patch.object(catalog, "disk_index", lambda: set(disk)), \
                mock.patch.object(catalog, "install_nodes", lambda cat, ids: results if results is not None else {i: "queued" for i in ids}), \
                mock.patch.object(manager, "queue_status", lambda: queue or {"is_processing": False}), \
                mock.patch.object(manager, "start_queue", lambda kind=None: (started.append(1) if started is not None else None) or ""):
            return serene_tools.install(Store(), dl, key, option), dl

    def test_node_packs_queued_before_and_never_started_are_started(self):
        stalled = {"total_count": 2, "done_count": 0, "in_progress_count": 0, "is_processing": False}
        started = []
        r, _ = self.install("detail", serene.DETAIL_PACK, results={}, queue=stalled, started=started)
        self.assertEqual((len(started), r["errors"]), (1, []))
        started = []
        self.install("detail", serene.DETAIL_PACK, queue=stalled, started=started)  # newly queued: manager.install starts it
        self.assertEqual(started, [])

    def test_only_the_missing_files_are_queued_and_node_packs_ask_for_a_restart(self):
        r, dl = self.install("detail", serene.DETAIL_PACK, disk=[("ultralytics", "bbox/face_yolov8m.pt")])
        self.assertEqual(len(dl.added), 3)
        self.assertNotIn("bbox/face_yolov8m.pt", [s["filename"] for s in dl.added])
        self.assertTrue(r["restart_needed"])
        self.assertEqual(r["errors"], [])

    def test_a_single_file_option_needs_no_restart(self):
        r, dl = self.install("fast:sdxl", "fast")
        self.assertEqual([s["filename"] for s in dl.added], ["dmd2_sdxl_4step_lora.safetensors"])
        self.assertFalse(r["restart_needed"])

    def test_a_node_pack_the_manager_refuses_is_an_error(self):
        r, _ = self.install("detail", serene.DETAIL_PACK, results={"comfyui-impact-pack": "queued", "comfyui-impact-subpack": "ComfyUI-Manager is not available"})
        self.assertEqual([e["filename"] for e in r["errors"]], ["comfyui-impact-subpack"])

    def test_an_unknown_tool_or_option_is_refused(self):
        with self.assertRaises(FileNotFoundError):
            self.install("control:sdxl", "noob-inpaint")
        with self.assertRaises(FileNotFoundError):
            self.install("nothing", "x")


class ManagerQueueTests(unittest.TestCase):
    """manager.start_queue: the Manager refuses a POST that isn't JSON, and that must not pass for "queued"."""

    class Answer:
        def __init__(self, code, text=""):
            self.status_code, self.text, self.ok = code, text, code < 400

    def test_the_start_is_sent_as_json_and_a_refusal_is_said(self):
        sent = []

        def post(url, **kw):
            sent.append((url, kw))
            return self.Answer(200 if kw.get("json") == {} else 400, "Invalid Content-Type for this endpoint. Use application/json.")
        with mock.patch.object(manager.requests, "post", post):
            self.assertEqual(manager.start_queue("legacy"), "")
            self.assertTrue(sent[0][0].endswith("/manager/queue/start"))
            self.assertEqual(manager.start_queue("v2"), "")
            self.assertTrue(sent[1][0].endswith("/v2/manager/queue/start"))
        with mock.patch.object(manager.requests, "post", lambda url, **kw: self.Answer(400, "no")):
            self.assertIn("didn't start (400)", manager.start_queue("legacy"))
        with mock.patch.object(manager.requests, "post", lambda url, **kw: self.Answer(201)):  # running already
            self.assertEqual(manager.start_queue("legacy"), "")
        with mock.patch.object(manager.requests, "post", lambda url, **kw: self.Answer(405)), \
                mock.patch.object(manager.requests, "get", lambda url, **kw: self.Answer(200)):
            self.assertEqual(manager.start_queue("v2"), "")

    def test_install_says_when_the_queue_did_not_start(self):
        info = {"id": "impact", "state": "not-installed", "version": "1.0", "key": "impact"}
        with mock.patch.object(manager, "flavor", lambda: "legacy"), mock.patch.object(manager, "pack_info", lambda pid: dict(info)), \
                mock.patch.object(manager.requests, "post", lambda url, **kw: self.Answer(200 if url.endswith("/install") else 400, "no")):
            r = manager.install(["impact"])
        self.assertTrue(r["impact"].startswith("queued, but ComfyUI-Manager's queue didn't start (400)"))

    def test_a_stalled_queue(self):
        q = {"total_count": 2, "done_count": 0, "in_progress_count": 0, "is_processing": False}
        self.assertTrue(manager.queue_stalled(q))
        for other in ({**q, "is_processing": True}, {**q, "done_count": 2}, {**q, "in_progress_count": 1}, {"error": "x"}, None,
                      {"total_count": 2, "done_count": 0}):  # (a Manager that doesn't say whether it works: not known)
            self.assertFalse(manager.queue_stalled(other), other)


if __name__ == "__main__":
    unittest.main()
