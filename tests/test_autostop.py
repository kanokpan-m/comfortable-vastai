"""Offline tests for auto-stop's idea of busy (dashboard/comfortable/autostop.py): training runs, uploads
coming in to the dashboard and file transfers over SSH keep an instance running, as ComfyUI jobs, downloads
and GPU load always did. On 2026-11-27 an instance stopped halfway through receiving a training bundle.
Run: python -m unittest tests/test_autostop.py   (needs: pip install aiohttp)
"""
import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.environ.setdefault("COMFORTABLE_WORKSPACE", tempfile.mkdtemp())
sys.path.insert(0, str(REPO / "dashboard"))

from aiohttp import web  # noqa: E402
from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from comfortable import autostop, trainer  # noqa: E402


class Downloads:
    def __init__(self, running=False, tasks=None):
        self.running, self.tasks = running, tasks or {}


IDLE = {"comfy": {"running": None, "queue_remaining": 0}, "gpus": [{"util": 0}]}


def fake_proc(names):
    root = tempfile.mkdtemp()
    for pid, name in enumerate(names, start=100):
        os.makedirs(os.path.join(root, str(pid)))
        Path(root, str(pid), "comm").write_text(name + "\n", encoding="utf-8")
    os.makedirs(os.path.join(root, "self"))          # not a process number: skipped
    return root


class Busy(unittest.TestCase):
    def setUp(self):
        self.runs = trainer.RUNS_FILE
        self.runs.parent.mkdir(parents=True, exist_ok=True)
        self.runs.write_text("[]", encoding="utf-8")
        self.empty = fake_proc(["bash", "python3", "sshd"])

    def test_an_idle_instance_has_no_reasons(self):
        self.assertEqual(autostop.busy_reasons(IDLE, Downloads(), self.empty), [])

    def test_a_training_run_keeps_it_running_even_with_the_gpu_idle(self):
        for state, busy in (("running", True), ("queued", True), ("done", False), ("failed", False)):
            self.runs.write_text(json.dumps([{"id": "r1", "engine": "kohya", "state": state}]), encoding="utf-8")
            self.assertEqual("training" in autostop.busy_reasons(IDLE, Downloads(), self.empty), busy, state)

    def test_an_scp_or_sftp_copy_keeps_it_running(self):
        proc = fake_proc(["bash", "sshd", "scp", "sftp-server"])
        self.assertEqual(autostop.busy_reasons(IDLE, Downloads(), proc), ["transfer: scp, sftp-server"])

    def test_a_missing_proc_is_no_transfer(self):
        self.assertEqual(autostop.transfers(os.path.join(self.empty, "nowhere")), [])

    def test_old_reasons_still_count(self):
        snap = {"comfy": {"running": "x", "queue_remaining": 2}, "gpus": [{"util": 55}]}
        why = autostop.busy_reasons(snap, Downloads(tasks={"a": {"status": "downloading"}}), self.empty)
        self.assertEqual(why, ["ComfyUI", "downloads", "GPU"])


class FinishedRun(unittest.TestCase):
    """A kohya run whose process has ended stops counting as training once auto-stop refreshes the runs, and
    its LoRA is published, with nobody opening the Train screen (2026-11-27: "running" for an hour after)."""

    def test_refresh_finishes_an_ended_run(self):
        from comfortable import config, kohya
        out = kohya.RUN_DIR / "kohya-1-k"
        (out / "k_run").mkdir(parents=True, exist_ok=True)
        header = json.dumps({"__metadata__": {"ss_new_sd_model_hash": "ab" * 32}}).encode()
        (out / "k.safetensors").write_bytes(len(header).to_bytes(8, "little") + header)
        (out / "k_run" / "status.json").write_text(json.dumps({"state": "finished"}), encoding="utf-8")
        run = {"id": "kohya-1-k", "engine": "kohya", "state": "running", "at": 1, "output": "k",
               "run_dir": str(out), "pid": 2 ** 22 + 12345}  # no such process
        trainer.RUNS_FILE.parent.mkdir(parents=True, exist_ok=True)
        trainer.RUNS_FILE.write_text(json.dumps([run]), encoding="utf-8")
        self.assertTrue(autostop.training())
        asyncio.run(autostop.refresh_training())
        self.assertFalse(autostop.training())
        done = trainer._load_runs()[0]
        self.assertEqual((done["state"], done["lora"]), ("done", "k.safetensors"))
        self.assertTrue((config.MODELS_DIR / "loras" / "k.safetensors").is_file())


class Uploads(unittest.TestCase):
    def test_a_big_body_counts_while_it_arrives(self):
        seen = {}

        async def receive(request):
            seen["during"] = autostop._uploads["open"]
            await request.read()
            return web.json_response({"ok": True})

        async def small(request):
            seen["small"] = autostop._uploads["open"]
            return web.json_response({"ok": True})

        async def go():
            app = web.Application(middlewares=[autostop.track_uploads], client_max_size=64 << 20)
            app.router.add_post("/api/train/bundles/x", receive)
            app.router.add_get("/api/status", small)
            async with TestClient(TestServer(app)) as client:
                r = await client.post("/api/train/bundles/x", data=b"z" * (3 << 20))
                self.assertEqual(r.status, 200)
                await client.get("/api/status")
            self.assertEqual(seen["during"], 1)
            self.assertEqual(seen["small"], 0)
            self.assertEqual(autostop._uploads["open"], 0)
            self.assertIn("upload", (autostop._uploads.__setitem__("open", 1), autostop.busy_reasons(IDLE, Downloads(), fake_proc([])))[1])
            autostop._uploads["open"] = 0

        asyncio.run(go())

    def test_gallery_files_going_out_count_for_a_while(self):
        async def send(request):
            return web.Response(body=b"png")

        async def go():
            app = web.Application(middlewares=[autostop.track_uploads])
            app.router.add_get("/api/gallery/file", send)
            app.router.add_get("/api/gallery", send)
            autostop._sends.update(open=0, last=0.0)
            async with TestClient(TestServer(app)) as client:
                await client.get("/api/gallery")  # the listing alone isn't a copy
                self.assertEqual(autostop.busy_reasons(IDLE, Downloads(), fake_proc([])), [])
                await client.get("/api/gallery/file", params={"path": "turbo/x/img_00001_.png"})
            self.assertEqual(autostop._sends["open"], 0)
            self.assertIn("copying outputs", autostop.busy_reasons(IDLE, Downloads(), fake_proc([])))
            autostop._sends["last"] -= autostop.SEND_GRACE + 1  # the hub went quiet
            self.assertEqual(autostop.busy_reasons(IDLE, Downloads(), fake_proc([])), [])

        asyncio.run(go())


if __name__ == "__main__":
    unittest.main()
