# -*- coding: utf-8 -*-
"""Rewrite external image URLs in the release tree to local image-site URLs.

Builds a filename index from workspace/data/preview-images.json (each record
keeps its original source URL), then walks release/**/*.html. An <img> that
points at an external host is either:

  * rewritten to https://<century>.chenhua.net/<collection>/<decade>/<file>
    when the source file is indexed, or
  * replaced with a neutral inline placeholder when it is not, so the page
    never loads an unlicensed remote image.

Run after build_v32/reshell and before the audits.
"""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[3]
RELEASE = ROOT / "workspace" / "release"
IMAGES = ROOT / "workspace" / "images"
REGISTRY = ROOT / "workspace" / "data" / "preview-images.json"
REPORT = ROOT / "workspace" / "data" / "image-localization.json"

IMG_RE = re.compile(r'<img\b[^>]*\bsrc="([^"]+)"[^>]*>', re.I)
SRC_RE = re.compile(r'\bsrc="([^"]+)"', re.I)
PLACEHOLDER = ("data:image/svg+xml;charset=utf-8,"
               "%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='10'%3E"
               "%3Crect width='16' height='10' fill='%23151311'/%3E%3C/svg%3E")


def file_keys(url):
    clean = str(url or "").split("?")[0].split("#")[0]
    name = clean.rsplit("/", 1)[-1]
    keys = {clean, name}
    m = re.match(r"^\d+px-(.+)$", name)
    if m:
        keys.add(m.group(1))
    return keys


def build_index(registry):
    index = {}
    for rid, info in registry.items():
        target = str(info.get("target") or "").replace("\\", "/")
        parts = target.split("/")
        if len(parts) < 6:
            continue
        century, kind, decade, name = parts[-4], parts[-3], parts[-2], parts[-1]
        local = "https://%s.chenhua.net/%s/%s/%s" % (century, kind, decade, name)
        for key in file_keys(info.get("source")):
            index.setdefault(key, local)
    return index


def is_external(src):
    return src.startswith(("http://", "https://")) and "chenhua.net" not in src


def local_missing(src, existing):
    """True when src points at one of our image hosts but the file is gone."""
    parts = urlsplit(src)
    century = parts.netloc.split(".")[0]
    if century not in ("pre19century", "19century", "20century", "21century"):
        return False
    rel = unquote(parts.path).lstrip("/")
    if not rel:
        return False
    return ("%s/%s" % (century, rel)) not in existing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    index = build_index(registry)
    existing = {p.relative_to(IMAGES).as_posix() for p in IMAGES.rglob("*") if p.is_file()}
    print("indexed", len(index), "local files", len(existing), flush=True)
    stats = {"pages": 0, "imgs": 0, "mapped": 0, "placeholder": 0, "local_missing": 0, "unmapped": []}
    changed = 0

    for site_dir in sorted(p for p in RELEASE.iterdir() if p.is_dir()):
        for page in site_dir.rglob("*.html"):
            stats["pages"] += 1
            text = page.read_text(encoding="utf-8")
            if "<img" not in text:
                continue
            touched = False

            def repl(match):
                nonlocal touched
                tag = match.group(0)
                src = match.group(1)
                if not is_external(src):
                    if src.startswith(("http://", "https://")) and local_missing(src, existing):
                        stats["local_missing"] += 1
                        if len(stats["unmapped"]) < 40:
                            stats["unmapped"].append({"page": str(page.relative_to(RELEASE)), "src": src[:160], "reason": "file missing"})
                        touched = True
                        return tag.replace('src="%s"' % src, 'src="%s"' % PLACEHOLDER, 1)
                    return tag
                stats["imgs"] += 1
                local = None
                for key in file_keys(src):
                    if key in index:
                        local = index[key]
                        break
                if local:
                    stats["mapped"] += 1
                    touched = True
                    return tag.replace('src="%s"' % src, 'src="%s"' % local, 1)
                stats["placeholder"] += 1
                if len(stats["unmapped"]) < 40:
                    stats["unmapped"].append({"page": str(page.relative_to(RELEASE)), "src": src[:160]})
                touched = True
                return tag.replace('src="%s"' % src, 'src="%s"' % PLACEHOLDER, 1)

            new_text = IMG_RE.sub(repl, text)
            if touched and not args.dry_run:
                page.write_text(new_text, encoding="utf-8")
                changed += 1
            elif touched:
                changed += 1

    report = {
        "pages_scanned": stats["pages"],
        "pages_changed": changed,
        "external_imgs": stats["imgs"],
        "mapped": stats["mapped"],
        "placeholder": stats["placeholder"],
        "local_missing": stats["local_missing"],
        "unmapped_sample": stats["unmapped"],
        "ok": stats["placeholder"] == 0 and stats["local_missing"] == 0,
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "unmapped_sample"}, ensure_ascii=False))
    for row in stats["unmapped"][:10]:
        print("UNMAPPED", row["page"], row["src"][:90])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
