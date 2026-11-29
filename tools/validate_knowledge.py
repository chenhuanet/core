# -*- coding: utf-8 -*-
"""v3.3 knowledge page validation.

Checks the new frontmatter v2 + {{figure:...}} article format:
figure counts by tier, captions, diagram tagging, sources, related links,
bilingual coverage, image-pack consistency and AI-tone phrases.

Usage:
  python repos/core/tools/validate_knowledge.py            # all v2 articles
  python repos/core/tools/validate_knowledge.py <path> ... # selected files
"""
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
REPOS = [ROOT / "repos" / "painting-history-and-craft", ROOT / "repos" / "photography-history-and-craft"]
ARTICLE_DIRS = [
    ROOT / "repos" / "painting-history-and-craft" / "history" / "chapters",
    ROOT / "repos" / "painting-history-and-craft" / "craft" / "techniques",
    ROOT / "repos" / "painting-history-and-craft" / "craft" / "readings",
    ROOT / "repos" / "photography-history-and-craft" / "history" / "chapters",
    ROOT / "repos" / "photography-history-and-craft" / "craft" / "processes",
    ROOT / "repos" / "photography-history-and-craft" / "craft" / "readings",
]
TIER_FIGURES = {"S": (12, 20), "A": (8, 12), "B": (5, 8), "C": (1, 3)}
TIER_SOURCES = {"S": 6, "A": 4, "B": 3, "C": 2}
AI_PHRASES = [
    "本文将从", "综上所述", "值得注意的是", "不难发现", "总的来说", "首先，", "其次，", "最后，",
    "在艺术史的长河中", "从某种意义上说", "与此同时，", "不仅如此，", "总而言之", "综上所述，",
    "in conclusion", "it is worth noting", "from a certain perspective", "firstly,", "secondly,",
]


def read_article(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not m:
        return None, text
    return yaml.safe_load(m.group(1)) or {}, text[m.end():]


def load_record_ids():
    ids = set()
    for repo in REPOS:
        for p in repo.rglob("*.md"):
            if p.name == "README.md":
                continue
            head = p.read_text(encoding="utf-8", errors="ignore")[:400]
            hit = re.search(r"^id:\s*(\S+)\s*$", head, re.M)
            if hit:
                ids.add(hit.group(1).strip("'\""))
    return ids


def validate(path, record_ids):
    errors, warnings = [], []
    meta, body = read_article(path)
    if meta is None:
        return ["missing frontmatter"], []
    if not meta.get("tier") or not meta.get("figures"):
        return ["not a v2 article (tier/figures missing)"], []

    tier = str(meta.get("tier"))
    figures = meta.get("figures") or []
    hero = meta.get("hero")
    lo, hi = TIER_FIGURES.get(tier, (0, 999))
    ids = [str(f.get("id")) for f in figures]
    count = len(ids) + (1 if hero and hero not in ids else 0)
    if count < lo:
        errors.append("figures %d < %d for tier %s" % (count, lo, tier))
    if count > hi:
        warnings.append("figures %d > %d for tier %s" % (count, hi, tier))

    for fid in ids:
        if ids.count(fid) > 1:
            errors.append("duplicate figure id %s" % fid)

    for f in figures:
        fid = f.get("id")
        if not f.get("caption_zh") or not f.get("caption_en"):
            errors.append("figure %s missing zh/en caption" % fid)
        if not f.get("credit"):
            errors.append("figure %s missing credit" % fid)
        if f.get("kind") == "diagram":
            src = str(f.get("src") or "")
            if not src.startswith("/assets/diagrams/"):
                errors.append("diagram %s src must live under /assets/diagrams/" % fid)
            if "示意图" not in str(f.get("caption_zh")):
                errors.append("diagram %s caption_zh must say 示意图" % fid)
        else:
            rid = str(f.get("record") or "")
            if not rid:
                errors.append("figure %s missing record id" % fid)
            elif rid not in record_ids:
                errors.append("figure %s record %s not found" % (fid, rid))

    tokens = re.findall(r"\{\{figure:([^}]+)\}\}", body)
    for tok in tokens:
        if tok not in ids:
            errors.append("body token {{figure:%s}} not in figures" % tok)
    for fid in ids:
        if fid == hero:
            continue
        if fid not in tokens:
            warnings.append("figure %s declared but not placed in body" % fid)

    sources = meta.get("sources") or []
    need = TIER_SOURCES.get(tier, 0)
    if len(sources) < need:
        errors.append("sources %d < %d for tier %s" % (len(sources), need, tier))
    for s in sources:
        if not s.get("title") or not s.get("url"):
            errors.append("source missing title/url")

    related = meta.get("related") or []
    if len(related) < 6:
        errors.append("related %d < 6" % len(related))

    for key in ("title_zh", "title_en", "dek_zh", "dek_en"):
        if not meta.get(key):
            errors.append("missing %s" % key)

    zh = re.search(r"^## 中文\s*$", body, re.M)
    en = re.search(r"^## English\s*$", body, re.M)
    if not zh or not en:
        errors.append("missing ## 中文 / ## English section")
    else:
        zh_body = body[zh.end():en.start() if en else len(body)]
        en_body = body[en.end():]
        if len(zh_body.strip()) < 600:
            errors.append("zh body shorter than 600 chars")
        if len(en_body.strip()) < 1200:
            errors.append("en body shorter than 1200 chars")

    pack_rel = meta.get("image_pack")
    if pack_rel:
        pack_path = ROOT / "repos" / "core" / pack_rel
        if not pack_path.exists():
            errors.append("image pack missing: %s" % pack_rel)
        else:
            pack = json.loads(pack_path.read_text(encoding="utf-8"))
            pack_ids = [str(f.get("id")) for f in pack.get("figures") or []]
            if set(pack_ids) != set(ids):
                warnings.append("image pack figure list differs from frontmatter")

    for phrase in AI_PHRASES:
        if phrase in body:
            warnings.append("AI-tone phrase: %s" % phrase)

    return errors, warnings


def main(argv):
    record_ids = load_record_ids()
    if argv:
        paths = [Path(a).resolve() for a in argv]
    else:
        paths = []
        for d in ARTICLE_DIRS:
            paths.extend(sorted(d.glob("*.md")))
    checked = 0
    failed = 0
    for p in paths:
        if not p.exists():
            print("MISSING %s" % p)
            failed += 1
            continue
        errors, warnings = validate(p, record_ids)
        if not errors and not warnings:
            continue
        checked += 1
        print("\n%s" % p.relative_to(ROOT))
        for e in errors:
            print("  ERROR %s" % e)
        for w in warnings:
            print("  WARN  %s" % w)
        if errors:
            failed += 1
    print("\nchecked %d article(s) with findings; %d with errors" % (checked, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
