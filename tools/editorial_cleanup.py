# -*- coding: utf-8 -*-
"""Final post-build editorial cleanup for the Frame & Grain release.

Fixes only machine-checkable metadata defects and adds the required AI-image
disclosure. It does not rewrite article bodies or invent facts.
"""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "repos" / "core" / "tools"))
import ai_editorial_audit as A  # noqa: E402

RELEASE = A.RELEASE
CJK = re.compile(r"[\u4e00-\u9fff]")

SITE_DESC = {
    "main": ("尘画 · 历史影像与视觉文化索引：按主题、年代与媒介整理，附来源与馆藏信息。",
             "Frame & Grain · an index of historical images and visual culture, organised by theme, period and medium."),
    "paint": ("绘画史与作品索引：按时期、流派、艺术家与地域浏览，附作品与来源记录。",
              "Painting history and works: browse by period, movement, artist and region, with works and sources."),
    "painting": ("绘画技法与观看方法：材料、步骤、构图与练习，适合从零开始系统学习。",
                 "Painting craft and looking: materials, steps, composition and exercises for systematic study."),
    "photo": ("摄影史与影像档案：按年代、主题、地域与摄影师浏览，附来源与馆藏信息。",
              "Photography history and archive: browse by era, theme, region and photographer, with sources and collections."),
    "photography": ("摄影工艺与工作流：从拍摄、冲洗到数字输出，附步骤、参数与练习。",
                    "Photography craft and workflow: from capture and development to digital output, with steps and exercises."),
    "ai": ("AI 图像方法与来源记录：提示词、模型对照、生成说明与可复核的来源记录。",
           "AI image methods and provenance: prompts, model comparisons, generation notes and traceable records."),
    "aiera": ("AI 图像档案：系列、配方与生成记录，所有图像均为生成图像而非历史照片。",
              "AI image archive: series, recipes and generation records; all images are generated, not historical photographs."),
    "pre19century": ("19 世纪以前影像档案：按年代、主题与地点整理的历史图像，附来源与馆藏信息。",
                     "Images before the 19th century: historical images by period, theme and place, with sources and collections."),
    "19century": ("19 世纪影像档案：按年代、主题与地点整理的历史照片，附来源与馆藏信息。",
                  "19th-century image archive: historical photographs by period, theme and place, with sources and collections."),
    "20century": ("20 世纪影像档案：按年代、主题与地点整理的历史照片，附来源与馆藏信息。",
                  "20th-century image archive: historical photographs by period, theme and place, with sources and collections."),
    "21century": ("21 世纪影像档案：按年代、主题与地点整理的历史照片，附来源与馆藏信息。",
                  "21st-century image archive: historical photographs by period, theme and place, with sources and collections."),
}
SITE_SHORT = {
    "main": ("尘画历史影像索引", "Frame & Grain image index"),
    "paint": ("绘画史与作品索引", "Painting history and works"),
    "painting": ("绘画技法与观看", "Painting craft and looking"),
    "photo": ("摄影史与影像档案", "Photography history and archive"),
    "photography": ("摄影工艺与工作流", "Photography craft and workflow"),
    "ai": ("AI 图像方法与来源", "AI image methods and provenance"),
    "aiera": ("AI 图像档案", "AI image archive"),
    "pre19century": ("19 世纪以前影像档案", "Images before the 19th century"),
    "19century": ("19 世纪影像档案", "19th-century images"),
    "20century": ("20 世纪影像档案", "20th-century images"),
    "21century": ("21 世纪影像档案", "21st-century images"),
}


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def site_of(path: Path) -> str:
    return path.relative_to(RELEASE).parts[0]


def lang_of(path: Path) -> str:
    return "en" if "/en/" in "/" + path.relative_to(RELEASE).as_posix() else "zh"


def fit_desc(text: str, lang: str) -> str:
    text = clean(text)
    if not text:
        return ""
    limit = 170 if lang == "en" else 150
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if lang == "en":
        pos = max(cut.rfind(". "), cut.rfind("; "), cut.rfind(", "), cut.rfind(" "))
        return (cut[:pos] if pos >= 60 else cut).rstrip(" ,;:") + "…"
    pos = max(cut.rfind("。"), cut.rfind("；"), cut.rfind("，"), cut.rfind(" "))
    return (cut[: pos + 1] if pos >= 50 else cut).rstrip("，；：") + "。"


def make_desc(path: Path, p: A.PageParser, lang: str) -> str:
    if path.name == "404.html":
        if lang == "en":
            return "404 · Frame & Grain: page not found. Return to the homepage or use the site navigation to continue."
        return "尘画 404：这个页面不存在或已经移动。请返回首页，或通过站点导航继续浏览其他内容。"
    h1 = clean(" ".join(p.h1))
    paras = [clean(x) for x in p.paras if len(clean(x)) >= 30]
    site = site_of(path)
    short = SITE_SHORT.get(site, SITE_SHORT["main"])[1 if lang == "en" else 0]
    full = SITE_DESC.get(site, SITE_DESC["main"])[1 if lang == "en" else 0]
    candidates = []
    if paras:
        candidates.append(fit_desc(paras[0], lang))
    if h1:
        joiner = " — " if lang == "en" else "："
        candidates.append(fit_desc(h1 + joiner + short, lang))
        candidates.append(fit_desc(short + joiner + h1, lang))
    candidates.append(fit_desc(full, lang))
    for c in candidates:
        if 40 <= len(c) <= 220:
            return c
    # Last resort: repeat the site description with the page title.
    tail = full if len(full) >= 40 else (full + " " + full)[:80]
    return fit_desc((h1 + " — " + tail) if h1 and lang == "en" else ((h1 + "：" + tail) if h1 else tail), lang)


def replace_meta(raw: str, desc: str) -> tuple[str, bool]:
    esc = html.escape(desc, quote=True)
    changed = False
    for attr in ("name=\"description\"", "property=\"og:description\"", "name=\"twitter:description\""):
        pat = re.compile(r'<meta\s+%s\s+content="[^"]*"\s*/?>' % re.escape(attr), re.I)
        if pat.search(raw):
            raw = pat.sub('<meta %s content="%s">' % (attr, esc), raw, count=1)
            changed = True
    if not changed and "</head>" in raw:
        raw = raw.replace("</head>", '<meta name="description" content="%s">\n</head>' % esc, 1)
        changed = True
    return raw, changed


def replace_title(raw: str, title: str) -> tuple[str, bool]:
    esc = html.escape(title, quote=True)
    new, n = re.subn(r"<title>.*?</title>", "<title>%s</title>" % esc, raw, count=1, flags=re.S)
    return new, bool(n)


def shorten_title(title: str, lang: str) -> str:
    title = clean(title)
    limit = 78 if lang == "en" else 60
    if len(title) <= limit:
        return title
    parts = re.split(r"\s+·\s+|\s+—\s+|\s*｜\s*", title)
    suffix = parts[-1] if len(parts) > 1 and len(parts[-1]) <= 24 else ""
    body = title
    if suffix:
        body = title[: -(len(suffix) + 3)].rstrip()
    room = limit - (len(suffix) + 3 if suffix else 0)
    if room < 32:
        suffix = ""
        body = title
        room = limit
    if lang == "en":
        cut = body[: room - 1]
        pos = cut.rfind(" ")
        cut = cut[:pos] if pos >= 40 else cut
        cut = cut.rstrip(" ,;:-")
        out = cut + "…"
    else:
        cut = body[: room - 1]
        pos = max(cut.rfind("，"), cut.rfind("。"), cut.rfind("、"), cut.rfind(" "))
        cut = cut[: pos + 1] if pos >= 36 else cut
        cut = cut.rstrip("，。、；：")
        out = cut + "…"
    if suffix:
        out += " · " + suffix
    return out


def add_disclosure(raw: str, lang: str) -> tuple[str, bool]:
    if re.search(r"ai-disclosure", raw, re.I):
        return raw, False
    if lang == "en":
        block = ('<section class="s-note ai-disclosure"><p><strong>AI disclosure</strong></p>'
                 '<p>Note: the images on this page are AI-generated, not historical photographs. '
                 'Prompts, model settings and generation records are included for comparison and provenance.</p></section>')
    else:
        block = ('<section class="s-note ai-disclosure"><p><strong>AI 生成说明</strong></p>'
                 '<p>说明：本页图像由 AI 生成，不是历史照片；页面保留提示词、模型与生成记录，供方法比较和来源核查。</p></section>')
    if "</main>" not in raw:
        return raw, False
    return raw.replace("</main>", block + "</main>", 1), True


def main() -> int:
    pages = [p for p in RELEASE.rglob("*.html") if ".git" not in p.parts]
    c_title = c_desc = c_long = c_ai = 0
    for path in pages:
        raw = path.read_text(encoding="utf-8", errors="ignore")
        lang = lang_of(path)
        p = A.PageParser()
        try:
            p.feed(raw)
        except Exception:
            continue
        title = clean(" ".join(p.title))
        desc = clean(p.meta.get("description", ""))
        raw2 = raw
        if title:
            new_title = shorten_title(title, lang)
            if new_title != title:
                raw2, ok = replace_title(raw2, new_title)
                c_title += int(ok)
        need_desc = len(desc) < 40 or len(desc) > 220
        if need_desc:
            new_desc = make_desc(path, p, lang)
            if new_desc and new_desc != desc:
                raw2, ok = replace_meta(raw2, new_desc)
                c_desc += int(ok)
                if len(desc) > 220:
                    c_long += int(ok)
        if site_of(path) in ("ai", "aiera") and not A.AI_DISCLOSURE.search(clean(" ".join(p.text))):
            raw2, ok = add_disclosure(raw2, lang)
            c_ai += int(ok)
        if raw2 != raw:
            path.write_text(raw2, encoding="utf-8", newline="")
    print("pages", len(pages), "titles", c_title, "descriptions", c_desc,
          "long_descriptions", c_long, "ai_disclosures", c_ai)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

