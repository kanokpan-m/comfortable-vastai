"""Tags pictures with one of SmilingWolf's WD tagger v3 models (ONNX), the Danbooru tagger LoRA datasets are
usually captioned with. Runs in the tagger's own environment (lib/tagger-setup.sh), started by
dashboard/comfortable/autotag.py:

    python wd_tagger.py --repo SmilingWolf/wd-eva02-large-tagger-v3 --models DIR [--threshold 0.35]
                        [--character-threshold 0.85] picture.png ...

Prints one JSON object per line: {"note": ...} while it downloads or loads the model, then per picture
{"file", "general": [[tag, score], ...], "character": [...]} (tags as Danbooru writes them, with underscores, best
first) or {"file", "error"}, and {"done": true} at the end. Rating tags are left out.

Preparation as in the models' own demo (huggingface.co/spaces/SmilingWolf/wd-tagger): transparency onto white,
padded to a white square, resized to the model's size (448) with bicubic, float32 0-255, BGR, NHWC. The model's
outputs are already probabilities.
"""
import argparse
import csv
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

GENERAL, CHARACTER = 0, 4  # selected_tags.csv categories (9 is the rating)


def say(**kw):
    print(json.dumps(kw), flush=True)


def fetch(repo, name, dest):
    """A model file from Hugging Face, once; a cut-off download is never left under the real name."""
    if dest.is_file() and dest.stat().st_size:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": "comfortable-tagger"}
    if os.environ.get("HF_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['HF_TOKEN']}"
    req = urllib.request.Request(f"https://huggingface.co/{repo}/resolve/main/{name}", headers=headers)
    part = dest.with_name(dest.name + ".part")
    with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as f:
        total, got, last = int(r.headers.get("Content-Length") or 0), 0, 0.0
        while chunk := r.read(1 << 20):
            f.write(chunk)
            got += len(chunk)
            if total > 50 << 20 and time.time() - last > 1:
                say(note=f"Downloading the tagger: {got >> 20} of {total >> 20} MB")
                last = time.time()
    part.replace(dest)


def labels(path):
    """(names, categories) in the model's output order."""
    names, cats = [], []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            names.append(row["name"])
            cats.append(int(row["category"]))
    return names, cats


def prepare(path, size):
    import numpy as np
    from PIL import Image
    with Image.open(path) as im:
        im = im.convert("RGBA")
        flat = Image.new("RGBA", im.size, (255, 255, 255, 255))
        flat.alpha_composite(im)
        img = flat.convert("RGB")
    side = max(img.size)
    square = Image.new("RGB", (side, side), (255, 255, 255))
    square.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
    if side != size:
        square = square.resize((size, size), Image.BICUBIC)
    arr = np.asarray(square, dtype=np.float32)[:, :, ::-1]  # RGB -> BGR
    return np.ascontiguousarray(arr)[None]


def pick(probs, names, cats, category, threshold):
    found = [(names[i], round(float(p), 3)) for i, p in enumerate(probs) if cats[i] == category and p >= threshold]
    return sorted(found, key=lambda t: -t[1])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="SmilingWolf/wd-eva02-large-tagger-v3")
    ap.add_argument("--models", required=True)
    ap.add_argument("--threshold", type=float, default=0.35)
    ap.add_argument("--character-threshold", type=float, default=0.85)
    ap.add_argument("pictures", nargs="+")
    a = ap.parse_args(argv)
    folder = Path(a.models) / a.repo.replace("/", "__")
    say(note="Getting the tagger")
    fetch(a.repo, "selected_tags.csv", folder / "selected_tags.csv")
    fetch(a.repo, "model.onnx", folder / "model.onnx")
    names, cats = labels(folder / "selected_tags.csv")
    say(note="Loading the tagger")
    import onnxruntime as ort
    providers = [p for p in ("CUDAExecutionProvider", "CPUExecutionProvider") if p in ort.get_available_providers()]
    session = ort.InferenceSession(str(folder / "model.onnx"), providers=providers)
    inp = session.get_inputs()[0]
    size = inp.shape[1] if isinstance(inp.shape[1], int) else 448
    for path in a.pictures:
        name = Path(path).name
        try:
            probs = session.run(None, {inp.name: prepare(path, size)})[0][0]
        except Exception as exc:  # one bad picture doesn't stop the rest
            say(file=name, error=str(exc)[:200])
            continue
        say(file=name, general=pick(probs, names, cats, GENERAL, a.threshold),
            character=pick(probs, names, cats, CHARACTER, a.character_threshold))
    say(done=True)


if __name__ == "__main__":
    sys.exit(main())
