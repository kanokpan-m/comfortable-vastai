"""Training bundles: the LoRA pipeline's datasets, uploaded as one archive and kept byte for byte.

A bundle is a zip or tar (.tar.gz too) holding bundle.json and the folders it names. bundle.json (schema
"comfortable.train-bundle/1", checked by kohya.normalize_bundle, described in docs/training.md) lists the
subsets, each a folder of pictures with one caption file per picture and its own num_repeats, resolution
and caption options; a validation block of pictures that are never trained on; the sample prompts; the
pipeline's manifest file. Loss masks are the pictures' alpha channel (alpha_mask per subset).

Nothing is resized, cropped or flattened: files are stored as they arrive, in
<workspace>/.comfortable/train-bundles/<name>/. On upload every file is hashed, and
.comfortable-bundle.json next to them records the bundle hash (see bundle_hash), the manifest's SHA256,
the picture counts and sizes, and the warnings. A run checks the files against that record again, so it
trains on exactly what was uploaded (and approved), and both hashes go into the LoRA's metadata.

A name holds one content: other content under a used name is refused, the same content again changes
nothing, so an upload can be retried safely. Files and folders whose name starts with "." and the
__MACOSX, Thumbs.db and desktop.ini that archivers add are left out (and out of the hash).
"""
import hashlib
import json
import os
import re
import shutil
import stat
import tarfile
import time
import uuid
import zipfile

from . import config, kohya

ROOT = config.DATA_DIR / "train-bundles"
INDEX = ".comfortable-bundle.json"
MAX_ARCHIVE = 16 * 1024 ** 3  # bytes sent
MAX_TOTAL = 32 * 1024 ** 3  # bytes unpacked
MAX_FILES = 100000
JUNK = ("__MACOSX", "Thumbs.db", "desktop.ini")
_NAME = re.compile(r"[a-z0-9_-]{1,48}")


def _check_name(name):
    if not _NAME.fullmatch(str(name or "")):
        raise ValueError(f"Bad bundle name: {name!r}")
    return name


def path(name):
    return ROOT / _check_name(name)


def upload_path():
    ROOT.mkdir(parents=True, exist_ok=True)
    return ROOT / f".upload-{uuid.uuid4().hex}.part"


def file_sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def bundle_hash(files):
    """The hash of a bundle's content: SHA256 of the UTF-8 text with one line "<path>\\t<sha256>\\n" per file,
    sorted by path; paths relative to the bundle's top with "/". files: {path: {"sha256": ...}}."""
    return hashlib.sha256("".join(f"{p}\t{files[p]['sha256']}\n" for p in sorted(files)).encode("utf-8")).hexdigest()


def _skipped(parts):
    return any(p.startswith(".") or p in JUNK for p in parts)


def _safe(name):
    """An archive member's path, checked: relative, no "..", no drive letters. None for files left out."""
    name = str(name).replace("\\", "/")
    parts = [p for p in name.split("/") if p not in ("", ".")]
    if not parts or name.startswith("/") or re.match(r"^[A-Za-z]:", name) or ".." in parts or any("\x00" in p for p in parts):
        raise ValueError(f"{name!r} is not a safe path inside an archive")
    return None if _skipped(parts) else "/".join(parts)


def _members(archive):
    """(open archive, [(path, declared size, opener)]) for the plain files of a zip or tar; links and devices refused."""
    if zipfile.is_zipfile(archive):
        handle = zipfile.ZipFile(archive)
        listing = [(i.filename, i.file_size, (i.external_attr >> 16) & 0o170000, lambda i=i: handle.open(i))
                   for i in handle.infolist() if not i.is_dir()]
        plain = lambda mode: not mode or mode == stat.S_IFREG  # noqa: E731 (zips from Windows carry no mode)
    elif tarfile.is_tarfile(archive):
        handle = tarfile.open(archive, "r:*")
        listing = [(m.name, m.size, m, lambda m=m: handle.extractfile(m)) for m in handle.getmembers() if not m.isdir()]
        plain = lambda m: m.isreg()  # noqa: E731
    else:
        raise ValueError("Send the bundle as a .zip or .tar (or .tar.gz) archive")
    bad = [name for name, _, kind, _ in listing if not plain(kind)]
    if bad:
        handle.close()
        raise ValueError(f"Only plain files may be in a bundle (no links or devices): {', '.join(bad[:5])}")
    return handle, [(name, size, opener) for name, size, _, opener in listing]


def _extract(archive, dest):
    """Unpack the plain files into dest, within the size and count limits. Returns how many were left out."""
    handle, members = _members(archive)
    with handle:
        if len(members) > MAX_FILES:
            raise ValueError(f"The archive has {len(members)} files; at most {MAX_FILES}")
        if sum(size for _, size, _ in members) > MAX_TOTAL:
            raise ValueError(f"The archive unpacks to more than {MAX_TOTAL // 1024 ** 3} GB")
        left_out, written = 0, 0
        for name, size, opener in members:
            rel = _safe(name)
            if rel is None:
                left_out += 1
                continue
            target = dest / rel
            if target.exists():
                raise ValueError(f"{rel} is in the archive twice")
            target.parent.mkdir(parents=True, exist_ok=True)
            with opener() as src, open(target, "wb") as dst:
                got = 0
                while chunk := src.read(4 * 1024 * 1024):
                    got += len(chunk)
                    written += len(chunk)
                    if got > size or written > MAX_TOTAL:
                        raise ValueError(f"{rel} unpacks to more than the archive says")
                    dst.write(chunk)
        return left_out


def _top(dest):
    """The bundle's top folder: the one holding bundle.json, or the single folder the archive wrapped it in."""
    if (dest / "bundle.json").is_file():
        return dest
    kids = [p for p in dest.iterdir()]
    if len(kids) == 1 and kids[0].is_dir() and (kids[0] / "bundle.json").is_file():
        return kids[0]
    raise ValueError("The archive has no bundle.json at its top")


def _first_line(p):
    """A caption as sd-scripts reads it (the first line, stripped); None if the file is missing."""
    try:
        data = p.read_bytes()
    except FileNotFoundError:
        return None
    if data.startswith(b"\xef\xbb\xbf"):
        raise ValueError(f"{p.name} starts with a UTF-8 byte-order mark, which would become part of its first tag")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError(f"{p.name} is not UTF-8 text (sd-scripts stops on it)") from None
    return text.splitlines()[0].strip() if text.strip() else ""


def _pictures(d):
    """The pictures sd-scripts will glob in a folder (not its sub-folders; extensions in lower or upper case
    only), and those it would silently skip."""
    seen, odd = [], []
    for p in sorted(d.iterdir()):
        if not p.is_file() or _skipped([p.name]):
            continue
        ext = p.suffix
        if ext.lower() in kohya.SD_IMAGE_EXTS:
            (seen if ext in kohya.SD_IMAGE_EXTS or ext in tuple(e.upper() for e in kohya.SD_IMAGE_EXTS) else odd).append(p)
    return seen, odd


def check(root, spec):
    """Read a bundle folder against its (normalized) spec: picture counts and sizes per folder, problems that
    stop it (missing folders, unreadable pictures, captions sd-scripts would mishandle) and warnings."""
    from PIL import Image

    errors, warnings, counts, sizes = [], [], {}, {}
    every = [*spec["subsets"], *((spec.get("validation") or {}).get("subsets") or [])]
    for s in every:
        d = root / s["image_dir"]
        if not d.is_dir():
            errors.append(f"{s['image_dir']}: the folder is not in the bundle")
            continue
        pics, odd = _pictures(d)
        if odd:
            errors.append(f"{s['image_dir']}: sd-scripts would skip {len(odd)} picture(s) with mixed-case extensions: "
                          f"{', '.join(p.name for p in odd[:5])}")
        if not pics:
            errors.append(f"{s['image_dir']}: no pictures")
            continue
        counts[s["image_dir"]] = len(pics)
        captions, shapes, flat = {}, {}, []
        alpha = kohya.effective(spec, s).get("alpha_mask")
        for p in pics:
            try:
                captions[p.name] = _first_line(p.with_suffix(spec["caption_extension"]))
            except ValueError as exc:
                errors.append(f"{s['image_dir']}: {exc}")
                captions[p.name] = "?"
            try:
                with Image.open(p) as im:
                    shapes[f"{im.width}x{im.height}"] = shapes.get(f"{im.width}x{im.height}", 0) + 1
                    if alpha and not (im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info):
                        flat.append(p.name)
            except Exception:
                errors.append(f"{s['image_dir']}: {p.name} is not a picture Pillow can read")
        sizes[s["image_dir"]] = shapes
        errors += kohya.caption_problems(spec, s, captions)
        if flat:
            warnings.append(f"{s['image_dir']}: alpha_mask is on but {len(flat)} picture(s) have no alpha channel, so all of "
                            f"each counts: {', '.join(flat[:5])}")
    for key in ("sample_prompts", "manifest"):
        if spec.get(key) and not (root / spec[key]).is_file():
            errors.append(f"{key}: {spec[key]} is not in the bundle")
    return {"counts": counts, "sizes": sizes, "errors": errors, "warnings": warnings}


def _files(root):
    out = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if p.is_file() and not _skipped(rel.parts):
            out[rel.as_posix()] = {"sha256": file_sha256(p), "size": p.stat().st_size}
    return out


def _summary(index):
    return {k: v for k, v in index.items() if k != "files"}


def install(name, archive):
    """Unpack, check and store an uploaded archive as bundle `name`. Returns its record (without the file list).
    Refused with every problem at once if anything would make sd-scripts train on something else than meant."""
    _check_name(name)
    ROOT.mkdir(parents=True, exist_ok=True)
    tmp = ROOT / f".incoming-{uuid.uuid4().hex}"
    tmp.mkdir()
    try:
        left_out = _extract(archive, tmp)
        top = _top(tmp)
        try:
            raw = json.loads((top / "bundle.json").read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise ValueError(f"bundle.json is not valid JSON: {exc}") from None
        spec = kohya.normalize_bundle(raw)
        found = check(top, spec)
        if found["errors"]:
            raise ValueError("The bundle was not accepted:\n- " + "\n- ".join(found["errors"]))
        files = _files(top)
        manifest = spec.get("manifest")
        index = {"name": name, "uploaded_at": int(time.time()), "bundle_sha256": bundle_hash(files),
                 "manifest_sha256": files[manifest]["sha256"] if manifest else None, "trigger": spec["trigger"],
                 "spec": spec, "counts": found["counts"], "sizes": found["sizes"], "warnings": found["warnings"],
                 "left_out": left_out, "plan": kohya.plan(spec, found["counts"], 1), "files": files}
        final = path(name)
        if final.exists():
            old = info(name, files=True)
            if old.get("bundle_sha256") == index["bundle_sha256"]:
                return {**_summary(old), "unchanged": True}
            raise FileExistsError(f"bundle {name} holds other content (bundle_sha256 {old.get('bundle_sha256')}): "
                                  "delete it first or upload under a new name")
        (top / INDEX).write_text(json.dumps(index, indent=1), encoding="utf-8")
        os.rename(top, final)
        return _summary(index)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def info(name, files=False):
    try:
        index = json.loads((path(name) / INDEX).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise FileNotFoundError(f"bundle {name}") from None
    return index if files else _summary(index)


def listing():
    if not ROOT.is_dir():
        return []
    out = []
    for d in sorted(ROOT.iterdir()):
        if d.is_dir() and not d.name.startswith(".") and (d / INDEX).is_file():
            i = info(d.name)
            out.append({k: i.get(k) for k in ("name", "uploaded_at", "bundle_sha256", "manifest_sha256", "trigger", "counts", "warnings")}
                       | {"pictures": i["plan"]["pictures"], "validation_pictures": i["plan"]["validation_pictures"],
                          "subsets": [s["name"] for s in i["spec"]["subsets"]]})
    return out


def verify(name):
    """The bundle's record, after checking that its files are exactly the uploaded ones (none changed, added or
    removed), so a run never trains on data that changed after it was approved."""
    index = info(name, files=True)
    now = _files(path(name))
    changed = sorted(p for p in index["files"] if p in now and now[p]["sha256"] != index["files"][p]["sha256"])
    added, gone = sorted(set(now) - set(index["files"])), sorted(set(index["files"]) - set(now))
    if changed or added or gone:
        what = [f"{label}: {', '.join(ps[:5])}{' ...' if len(ps) > 5 else ''}" for label, ps in
                (("changed", changed), ("added", added), ("missing", gone)) if ps]
        raise ValueError(f"bundle {name} is not what was uploaded ({'; '.join(what)}): upload it again under a new name")
    return index


def captions(name, spec):
    """Caption problems of a bundle under a run's options (overrides can switch shuffling or dropout)."""
    root, out = path(name), []
    for s in [*spec["subsets"], *((spec.get("validation") or {}).get("subsets") or [])]:
        pics, _ = _pictures(root / s["image_dir"])
        out += kohya.caption_problems(spec, s, {p.name: _first_line(p.with_suffix(spec["caption_extension"])) for p in pics})
    return out


def delete(name):
    d = path(name)
    if not d.is_dir():
        raise FileNotFoundError(f"bundle {name}")
    shutil.rmtree(d)
    return {"deleted": name}
