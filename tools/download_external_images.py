# -*- coding: utf-8 -*-
"""Download externally hosted record images into the century image sites.

Every displayed image must come from a chenhua.net image site. This tool
fetches record images that still point at an external host (Wikimedia,
museum CDNs), stores a normalised JPEG plus a 480px thumb, registers it in
workspace/data/preview-images.json, and mirrors it into the century repo.

Only commercially usable licences are accepted (PD / CC0 / CC BY / CC BY-SA).
Records with NC/ND terms or commercial_ok: false are skipped.
"""
import argparse
import hashlib
import io
import json
import re
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import yaml
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[3]
PAINT = ROOT / "repos" / "painting-history-and-craft"
PHOTO = ROOT / "repos" / "photography-history-and-craft"
IMAGES = ROOT / "workspace" / "images"
REPOS = ROOT / "repos"
REGISTRY = ROOT / "workspace" / "data" / "preview-images.json"
FAILURES = ROOT / "workspace" / "data" / "external-image-failures.json"

UA = "ChenhuaImageBot/1.0 (https://chenhua.net; contact@chenhua.net)"
MAX_EDGE = 1600
THUMB_EDGE = 480
THUMB_QUALITY = 70
SLEEP = 0.5


def read_meta(path):
    text = path.read_text(encoding="utf-8", errors="ignore")
    m = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.S)
    if not m:
        return {}
    try:
        return yaml.safe_load(m.group(1)) or {}
    except Exception:
        return {}


def year_of(meta):
    y = meta.get("year")
    if isinstance(y, int):
        return y
    if isinstance(y, str) and y.strip().isdigit():
        return int(y.strip())
    m = re.search(r"\b(1[0-9]{3}|20[0-2][0-9])\b", str(meta.get("date_label") or meta.get("date") or ""))
    return int(m.group(1)) if m else None


def century_of(year):
    if year is None:
        return None
    if year < 1800:
        return "pre19century"
    if year < 1900:
        return "19century"
    if year < 2000:
        return "20century"
    return "21century"


def decade_of(year):
    if year is None:
        return None
    return "%ds" % ((year // 10) * 10)


def commercial_ok(meta):
    flag = meta.get("commercial_ok")
    if flag is False or str(flag).lower() == "false":
        return False
    lic = str(meta.get("license") or "").upper()
    if not lic:
        return False
    if "NO KNOWN COPYRIGHT" in lic:
        return False
    if re.search(r"(^|[-_ ])NC([-_ ]|$)|(^|[-_ ])ND([-_ ]|$)|NONCOMMERCIAL|NODERIV", lic):
        return False
    allow = ("PUBLIC DOMAIN", "PD", "CC0", "CC BY", "OGL", "GODL", "ATTRIBUTION",
             "GFDL", "FAL", "NO RESTRICTIONS", "FREE ART")
    return any(key in lic for key in allow)


def is_external(url):
    url = str(url or "").strip()
    return url.startswith(("http://", "https://")) and "chenhua.net" not in url


def fetch(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "image/jpeg,image/png,image/webp,image/*;q=0.8",
    })
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                ctype = resp.headers.get("Content-Type", "")
                data = resp.read()
                if not ctype.startswith("image/"):
                    raise ValueError("not an image: %s" % ctype)
                if len(data) < 2048:
                    raise ValueError("too small: %d bytes" % len(data))
                if len(data) > 30 * 1024 * 1024:
                    raise ValueError("too large: %d bytes" % len(data))
                return data
        except Exception as exc:  # noqa: BLE001
            last = exc
            if "429" in str(exc):
                time.sleep(12 * (attempt + 1))
            else:
                time.sleep(2 * (attempt + 1))
    raise last


def normalise(data):
    with Image.open(io.BytesIO(data)) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        if max(im.size) > MAX_EDGE:
            im.thumbnail((MAX_EDGE, MAX_EDGE), Image.LANCZOS)
        if im.mode == "L":
            im = im.convert("RGB")
        out = io.BytesIO()
        im.save(out, "JPEG", quality=85, optimize=True, progressive=True)
        return out.getvalue(), im.size


def make_thumb(master, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(io.BytesIO(master)) as im:
        im = im.convert("RGB")
        im.thumbnail((THUMB_EDGE, THUMB_EDGE), Image.LANCZOS)
        im.save(dest, "JPEG", quality=THUMB_QUALITY, optimize=True, progressive=True)


def write_both(master, rel_parts, site, is_thumb=False):
    """Write into workspace/images and repos/<century>, return relative path."""
    rel = Path(*rel_parts)
    ws = IMAGES / site / rel
    ws.parent.mkdir(parents=True, exist_ok=True)
    if not ws.exists():
        ws.write_bytes(master)
    repo = REPOS / site / rel
    repo.parent.mkdir(parents=True, exist_ok=True)
    if not repo.exists():
        repo.write_bytes(master)
    return rel.as_posix()


def collect(collection, registry):
    if collection == "paint":
        base, kind = PAINT / "paintings", "paintings"
    else:
        base, kind = PHOTO / "photos", "photos"
    todo = []
    for path in sorted(base.rglob("*.md")):
        if path.name == "README.md":
            continue
        meta = read_meta(path)
        rid = str(meta.get("id") or "").strip()
        if not rid or rid in registry:
            continue
        url = str(meta.get("image") or "").strip()
        if not is_external(url):
            continue
        if not commercial_ok(meta):
            continue
        year = year_of(meta)
        if year is None:
            continue
        todo.append((rid, kind, url, meta, year, path))
    return todo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--collection", choices=("paint", "photo", "all"), default="all")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    jobs = []
    if args.collection in ("paint", "all"):
        jobs += collect("paint", registry)
    if args.collection in ("photo", "all"):
        jobs += collect("photo", registry)
    if args.limit:
        jobs = jobs[: args.limit]
    print("job" , len(jobs))
    if args.dry_run:
        for rid, kind, url, meta, year, _ in jobs[:10]:
            print(" ", rid, year, meta.get("license"), url[:90])
        return 0

    failures = []
    done = 0
    lock = threading.Lock()

    def work(job):
        nonlocal done
        rid, kind, url, meta, year, path = job
        century = century_of(year)
        decade = decade_of(year)
        data = fetch(url)
        time.sleep(SLEEP)
        master, (w, h) = normalise(data)
        sha = hashlib.sha256(master).hexdigest()
        name = "%s-%s.jpg" % (rid, sha[:8])
        main_rel = write_both(master, (kind, decade, name), century)
        thumb_rel = write_both(master, ("thumbs", kind, decade, name), century)
        thumb_dest = IMAGES / century / "thumbs" / kind / decade / name
        make_thumb(master, thumb_dest)
        repo_thumb = REPOS / century / "thumbs" / kind / decade / name
        if not repo_thumb.exists():
            repo_thumb.parent.mkdir(parents=True, exist_ok=True)
            repo_thumb.write_bytes(thumb_dest.read_bytes())
        with lock:
            registry[rid] = {
                "collection": kind,
                "century": century,
                "decade": decade,
                "source": url,
                "target": "workspace/images/%s/%s" % (century, main_rel),
                "sha256": sha,
                "bytes": len(master),
                "width": w,
                "height": h,
                "original_sha256": hashlib.sha256(data).hexdigest(),
            }
            done += 1
            if done % 100 == 0:
                REGISTRY.write_text(json.dumps(registry, ensure_ascii=False, indent=1), encoding="utf-8")
                print("progress", done, "/", len(jobs), "fail", len(failures), flush=True)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(work, job): job for job in jobs}
        for fut in as_completed(futures):
            job = futures[fut]
            try:
                fut.result()
            except Exception as exc:  # noqa: BLE001
                with lock:
                    failures.append({"id": job[0], "url": job[2], "error": str(exc)[:200]})
                print("FAIL", job[0], str(exc)[:110], flush=True)

    REGISTRY.write_text(json.dumps(registry, ensure_ascii=False, indent=1), encoding="utf-8")
    FAILURES.write_text(json.dumps({"failures": failures}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"jobs": len(jobs), "downloaded": done, "failed": len(failures)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
