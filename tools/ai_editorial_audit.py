# -*- coding: utf-8 -*-
"""AI editorial audit for the Frame & Grain release.

Reads every built HTML page, applies a publishing checklist, and writes
per-page CSV/JSON plus a machine-readable summary. This is deliberately
conservative: it reports evidence and flags, not a claim of human-level taste.
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[3]
RELEASE = ROOT / "workspace" / "release"
OUT = ROOT / "workspace" / "audit-1202n"
OUT.mkdir(parents=True, exist_ok=True)

SITE_HOSTS = {
    "pre19century": "pre19century.chenhua.net",
    "19century": "19century.chenhua.net",
    "20century": "20century.chenhua.net",
    "21century": "21century.chenhua.net",
    "photo": "photo.chenhua.net",
    "painting": "painting.chenhua.net",
    "paint": "paint.chenhua.net",
    "photography": "photography.chenhua.net",
    "ai": "ai.chenhua.net",
    "aiera": "aiera.chenhua.net",
    "main": "chenhua.net",
}
CENTURY = {"pre19century", "19century", "20century", "21century"}
RECORD_KINDS = {"photo", "painting", "object"}
CONTENT_SITES = {"photo", "painting", "paint", "photography"}

PLACEHOLDERS = [
    "lorem ipsum", "待补", "待写", "待完善", "暂无内容",
    "not been published yet", "内容待补", "占位符",
]
PLACEHOLDER_WORDS = re.compile(r"\b(?:TODO|TBD)\b")
AI_DISCLOSURE = re.compile(r"AI|人工智能|生成图像|generated image|AI-generated", re.I)
SOURCE_WORDS = re.compile(r"来源|Source|馆藏|Collection|许可|Licence|License|Wikimedia|Commons", re.I)
CJK = re.compile(r"[\u4e00-\u9fff]")
WORD = re.compile(r"[A-Za-z][A-Za-z'\-]+")


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = []
        self.meta = {}
        self.html_lang = ""
        self.h1 = []
        self.h2 = []
        self.text = []
        self.paras = []
        self.images = []
        self.links = []
        self.canonical = ""
        self.hreflang = []
        self.jsonld = 0
        self.in_title = False
        self.in_h1 = False
        self.in_h2 = False
        self.in_main = False
        self.main_depth = 0
        self.skip_depth = 0
        self.cur_p = []
        self.in_p = False
        self._skip_tags = {"script", "style", "nav", "header", "footer", "noscript", "svg"}
        self._void_tags = {"area", "base", "br", "col", "embed", "hr", "img", "input",
                           "link", "meta", "param", "source", "track", "wbr"}
        self.tag_stack = []
        self.lang_hidden = False

    def _should_hide(self, a):
        """Whether this element belongs to the language layer CSS hides here."""
        page_lang = "en" if self.html_lang.lower().startswith("en") else "zh"
        dl = (a.get("data-l") or "").lower()
        lang_attr = (a.get("lang") or "").lower()
        if dl and dl != page_lang:
            return True
        if lang_attr.startswith("zh") and page_lang == "en":
            return True
        return False

    def _push(self, tag, a):
        if tag == "html":
            self.tag_stack.append((tag, False))
            return
        hidden = self.lang_hidden or self._should_hide(a)
        if tag not in self._void_tags:
            self.tag_stack.append((tag, hidden))
        self.lang_hidden = hidden

    def _pop(self, tag):
        for i in range(len(self.tag_stack) - 1, -1, -1):
            if self.tag_stack[i][0] == tag:
                del self.tag_stack[i:]
                break
        self.lang_hidden = self.tag_stack[-1][1] if self.tag_stack else False

    def handle_startendtag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        tag = tag.lower()
        if tag == "img":
            self.images.append({"src": a.get("src", ""), "alt": a.get("alt", ""),
                                "class": a.get("class", ""), "aria": a.get("aria-hidden", "")})
        elif tag == "link":
            rel = a.get("rel", "").lower()
            if "canonical" in rel:
                self.canonical = a.get("href", "")
            if "alternate" in rel and a.get("hreflang"):
                self.hreflang.append((a.get("hreflang", ""), a.get("href", "")))

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        tag = tag.lower()
        self._push(tag, a)
        if tag == "html":
            self.html_lang = a.get("lang", "")
        elif tag == "title":
            self.in_title = True
        elif tag == "meta":
            name = a.get("name", "").lower()
            if name:
                self.meta[name] = a.get("content", "")
        elif tag == "link":
            rel = a.get("rel", "").lower()
            if "canonical" in rel:
                self.canonical = a.get("href", "")
            if "alternate" in rel and a.get("hreflang"):
                self.hreflang.append((a.get("hreflang", ""), a.get("href", "")))
        elif tag in ("main", "body"):
            self.in_main = True
            self.main_depth += 1
        elif tag == "h1":
            self.in_h1 = True
        elif tag == "h2":
            self.in_h2 = True
        elif tag == "p":
            self.in_p = True
            self.cur_p = []
        elif tag == "img" and not self.lang_hidden:
            self.images.append({"src": a.get("src", ""), "alt": a.get("alt", ""),
                                "class": a.get("class", ""), "aria": a.get("aria-hidden", "")})
        elif tag == "a" and not self.lang_hidden:
            self.links.append({"href": a.get("href", ""), "rel": a.get("rel", "")})
        elif tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self.jsonld += 1
        if tag in self._skip_tags:
            self.skip_depth += 1

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "title":
            self.in_title = False
        elif tag == "h1":
            self.in_h1 = False
        elif tag == "h2":
            self.in_h2 = False
        elif tag == "p":
            if self.in_p and not self.lang_hidden:
                text = " ".join("".join(self.cur_p).split())
                if text:
                    self.paras.append(text)
            self.in_p = False
            self.cur_p = []
        elif tag in ("main", "body"):
            self.main_depth = max(0, self.main_depth - 1)
            self.in_main = self.main_depth > 0
        if tag in self._skip_tags and self.skip_depth:
            self.skip_depth -= 1
        self._pop(tag)

    def handle_data(self, data):
        if not data or self.lang_hidden:
            return
        if self.in_title:
            self.title.append(data)
        if self.in_h1:
            self.h1.append(data)
        if self.in_h2:
            self.h2.append(data)
        if self.in_p:
            self.cur_p.append(data)
        if self.in_main and not self.skip_depth:
            self.text.append(data)


def classify(rel: str):
    parts = rel.split("/")
    site = parts[0]
    lang = "en" if "/en/" in "/" + rel else "zh"
    name = parts[-1]
    if name == "404.html":
        return site, "utility", lang
    # record pages: <site>/[en/]photo|painting|object/<id>.html
    core = parts[1:]
    if site in CENTURY:
        if len(core) >= 3 and core[0] == "en" and core[1] in RECORD_KINDS:
            return site, "record", "en"
        if len(core) >= 2 and core[0] in RECORD_KINDS:
            return site, "record", "zh"
    if name == "index.html":
        return site, "index", lang
    if site in ("ai", "aiera"):
        if "/image/" in "/" + rel or "/recipes/" in "/" + rel:
            return site, "ai_image", lang
        if any("/%s/" % x in "/" + rel for x in ("methods", "essays", "stories", "compare", "provenance", "series")):
            return site, "ai_article", lang
    if site == "photo" and "/today/" in "/" + rel:
        return site, "app", lang
    if site == "photo" and "history" in core and any(x in core for x in ("eras", "regions", "trails", "themes")):
        return site, "topic", lang
    if site in CONTENT_SITES:
        base = name[:-5] if name.endswith(".html") else name
        if "/craft/readings/" in "/" + rel or (site == "paint" and "history" in core and base.startswith("reading-")):
            return site, "reading", lang
        if "/craft/" in "/" + rel:
            return site, "glossary", lang
        if "/stories/" in "/" + rel:
            # Daily "today" cards are short captions, not long-form stories.
            if name.startswith("today-"):
                return site, "app", lang
            return site, "story", lang
        if "/history/" in "/" + rel:
            # Chapters are the long-form essays; every other history page is a
            # reference entry (artist, movement, period, region, trail, theme,
            # exhibition, dialogue, reading) with its own concise-entry standard.
            base = name[:-5] if name.endswith(".html") else name
            if "/history/chapters/" in "/" + rel or base.startswith("chapter-"):
                return site, "article", lang
            if base in ("artists", "photographers", "movements", "periods", "regions",
                        "trails", "themes", "exhibitions", "dialogues", "readings"):
                return site, "index", lang
            return site, "entry", lang
    if site == "main":
        return site, "page", lang
    return site, "page", lang


def local_target(page: Path, href: str):
    if not href or href.startswith("#") or href.startswith("mailto:") or href.startswith("tel:"):
        return None
    if href.startswith("data:") or href.startswith("javascript:"):
        return None
    u = urlparse(href)
    rel = u.path
    if u.scheme and u.netloc:
        host = u.netloc.lower()
        site = None
        for s, h in SITE_HOSTS.items():
            if host == h:
                site = s
                break
        if not site:
            return None
        base = RELEASE / site
    else:
        # page belongs to the first path segment
        site = page.relative_to(RELEASE).parts[0]
        base = RELEASE / site
        if not rel.startswith("/"):
            base = page.parent
    if not rel:
        return None
    rel = rel.lstrip("/")
    if not rel or rel.endswith("/"):
        rel += "index.html"
    return base / rel


def audit_one(page: Path, inventory: set[str]):
    rel = page.relative_to(RELEASE).as_posix()
    site, ptype, lang = classify(rel)
    raw = page.read_text(encoding="utf-8", errors="ignore")
    p = PageParser()
    try:
        p.feed(raw)
    except Exception:
        pass
    title = " ".join("".join(p.title).split())
    desc = " ".join(p.meta.get("description", "").split())
    h1 = " ".join(" ".join(p.h1).split())
    text = " ".join(" ".join(p.text).split())
    cjk = len(CJK.findall(text))
    words = len(WORD.findall(text))
    h2 = [" ".join(x.split()) for x in p.h2 if x.strip()]
    paras = [x for x in p.paras if len(x) >= 30]
    imgs = p.images
    missing_alt = sum(1 for im in imgs if not im["alt"].strip() and im["aria"].strip().lower() != "true"
                      and "brand" not in im["class"] and "logo" not in im["class"])
    external_imgs = sum(1 for im in imgs if im["src"].startswith("http") and ".chenhua.net" not in im["src"])
    broken_imgs = 0
    for im in imgs:
        src = im["src"]
        if src.startswith("data:"):
            continue
        t = local_target(page, src)
        if t is not None and not t.exists():
            broken_imgs += 1
    broken_links = 0
    for link in p.links:
        t = local_target(page, link["href"])
        if t is not None:
            key = t.relative_to(RELEASE).as_posix() if t.is_relative_to(RELEASE) else ""
            if key and key not in inventory and not t.exists():
                broken_links += 1
    flags = []
    def add(sev, code):
        flags.append((sev, code))

    if not title and ptype != "utility":
        add("P0", "no_title")
    if not h1 and ptype != "utility":
        add("P0", "no_h1")
    if not desc and ptype != "utility":
        add("P0", "no_description")
    if ptype not in ("index", "utility", "app"):
        min_chars = 20 if ptype in ("glossary", "topic") else 80
        if len(text) < min_chars:
            add("P0", "empty_main")
    low = text.lower()
    if any(x.lower() in low for x in PLACEHOLDERS) or PLACEHOLDER_WORDS.search(text):
        add("P0", "placeholder_text")
    if lang == "en" and cjk > 80:
        add("P0", "untranslated_english")
    if broken_imgs:
        add("P0", "missing_local_image_%d" % broken_imgs)
    if broken_links:
        add("P1", "broken_internal_link_%d" % broken_links)
    if missing_alt:
        add("P1", "missing_alt_%d" % missing_alt)
    if not p.canonical and ptype != "utility":
        add("P1", "no_canonical")
    if ptype in ("article", "record", "ai_image", "ai_article") and not p.hreflang:
        add("P1", "no_hreflang")
    if len(desc) < 40:
        add("P1", "short_description")
    if len(desc) > 220:
        add("P1", "long_description")
    if (lang == "zh" and len(title) > 60) or (lang == "en" and len(title) > 78):
        add("P1", "long_title")
    if p.meta.get("robots", "").lower().find("noindex") >= 0 and ptype in ("article", "record", "ai_image", "ai_article"):
        add("P1", "noindex_content")
    if ptype == "record":
        if len(imgs) == 0:
            add("P1", "record_no_image")
        if not SOURCE_WORDS.search(text):
            add("P1", "record_no_source")
        if len(text) < 60:
            add("P1", "record_short_note")
    if ptype == "article":
        if (lang == "zh" and cjk < 500) or (lang == "en" and words < 300):
            add("P1", "thin_article")
        if len(h2) < 2:
            add("P1", "few_sections")
        if not imgs:
            add("P1", "article_no_image")
    if ptype == "reading":
        if re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+){1,}", h1 or "") and not CJK.search(h1 or ""):
            add("P0", "placeholder_reading_h1")
        if len(text) < 80:
            add("P0", "placeholder_reading")
        if (lang == "zh" and cjk < 200) or (lang == "en" and words < 100):
            add("P1", "thin_reading")
        if len(h2) < 2:
            add("P1", "few_sections")
        if not imgs:
            add("P1", "reading_no_image")
    if ptype == "story":
        if (lang == "zh" and cjk < 300) or (lang == "en" and words < 150):
            add("P1", "thin_story")
        if not imgs:
            add("P1", "story_no_image")
    if ptype in ("entry", "glossary", "topic"):
        if (lang == "zh" and cjk < 200) or (lang == "en" and words < 120):
            add("P1", "thin_reference")
        if len(h2) < 2:
            add("P1", "few_sections")
    if ptype in ("ai_image",):
        if not AI_DISCLOSURE.search(text):
            add("P1", "ai_no_disclosure")
        if not re.search(r"prompt|提示词", text, re.I) and not re.search(r"<pre", raw, re.I):
            add("P1", "ai_no_prompt")
    if ptype == "ai_article":
        if not AI_DISCLOSURE.search(text):
            add("P1", "ai_no_disclosure")
    if ptype == "index" and "card-noimg" in raw:
        # Text-only index cards are an intentional listing style, not a defect.
        pass
    if lang == "en" and 5 < cjk <= 80:
        add("P2", "english_cjk_residue")
    if external_imgs:
        add("P2", "external_image_%d" % external_imgs)

    p0 = sum(1 for s, _ in flags if s == "P0")
    p1 = sum(1 for s, _ in flags if s == "P1")
    p2 = sum(1 for s, _ in flags if s == "P2")
    score = max(0, 100 - 25 * p0 - 8 * p1 - 2 * p2)
    if ptype in ("article", "ai_article", "story"):
        ready = p0 == 0 and p1 <= 1 and score >= 84
    elif ptype == "reading":
        ready = p0 == 0 and p1 == 0 and score >= 84
    elif ptype in ("entry", "glossary", "topic"):
        ready = p0 == 0 and p1 == 0 and score >= 84
    elif ptype in ("record", "ai_image"):
        ready = p0 == 0 and score >= 84
    else:
        ready = p0 == 0 and score >= 70
    return {
        "path": rel, "site": site, "type": ptype, "lang": lang,
        "score": score, "ready": bool(ready),
        "p0": p0, "p1": p1, "p2": p2,
        "flags": ";".join("%s:%s" % (s, c) for s, c in flags),
        "title": title, "desc_len": len(desc), "chars": cjk, "words": words,
        "h1": h1, "h2": len(h2), "paras": len(paras), "imgs": len(imgs),
        "alt_missing": missing_alt, "links": len(p.links),
        "canonical": p.canonical, "jsonld": p.jsonld,
    }


def main():
    pages = sorted(p for p in RELEASE.rglob("*.html") if ".git" not in p.parts)
    inventory = set()
    for p in RELEASE.rglob("*"):
        if ".git" in p.parts:
            continue
        if p.is_file():
            inventory.add(p.relative_to(RELEASE).as_posix())
    print("pages", len(pages), "assets", len(inventory), flush=True)
    rows = []
    with ThreadPoolExecutor(max_workers=16) as ex:
        for i, row in enumerate(ex.map(lambda p: audit_one(p, inventory), pages), 1):
            rows.append(row)
            if i % 1000 == 0:
                print("audited", i, flush=True)
    rows.sort(key=lambda r: (r["score"], r["path"]))
    fields = list(rows[0].keys())
    with (OUT / "pages.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    (OUT / "pages.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    by_site = defaultdict(lambda: {"pages": 0, "ready": 0, "p0": 0, "p1": 0, "p2": 0})
    by_type = defaultdict(lambda: {"pages": 0, "ready": 0, "p0": 0, "p1": 0, "p2": 0})
    flag_counts = Counter()
    for r in rows:
        for bucket in (by_site[r["site"]], by_type[r["type"]]):
            bucket["pages"] += 1
            bucket["ready"] += int(r["ready"])
            bucket["p0"] += r["p0"]
            bucket["p1"] += r["p1"]
            bucket["p2"] += r["p2"]
        for fl in r["flags"].split(";"):
            if fl:
                flag_counts[fl.split("_")[0] + ":" + fl.split("_", 1)[1] if "_" in fl else fl] += 1
    summary = {
        "build": (ROOT / "workspace" / "BUILD_ID").read_text(encoding="utf-8").strip(),
        "pages": len(rows),
        "ready": sum(1 for r in rows if r["ready"]),
        "not_ready": sum(1 for r in rows if not r["ready"]),
        "p0_pages": sum(1 for r in rows if r["p0"]),
        "p1_pages": sum(1 for r in rows if r["p1"]),
        "p2_pages": sum(1 for r in rows if r["p2"]),
        "by_site": dict(sorted(by_site.items())),
        "by_type": dict(sorted(by_type.items())),
        "flags": dict(flag_counts.most_common()),
        "thresholds": {
            "article": "P0=0, P1<=1, score>=84; long-form chapters >=500 CJK / 300 words, >=2 H2",
            "story": "P0=0, P1<=1, score>=84; narrative >=300 CJK / 150 words",
            "entry": "P0=0, score>=84; reference entry: accurate summary + plates + related links",
            "record": "P0=0, score>=84",
            "other": "P0=0, score>=70",
        },
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
