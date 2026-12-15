# -*- coding: utf-8 -*-
"""Daily editorial homepages for the five entry sites.

Each homepage is a magazine-style "today" page: one large image, a short
editorial line, and a strip of related images. The build renders the current
day; a small inline script rotates to the visitor's local date so the page
keeps changing between deploys.
"""
import html as H
import json
import re
from datetime import date
from pathlib import Path

import sitekit as K

ROOT = K.ROOT
PAINT = ROOT / "repos" / "painting-history-and-craft"
PHOTO = ROOT / "repos" / "photography-history-and-craft"
MAIN = ROOT / "repos" / "main"
AI = ROOT / "repos" / "ai-image-generation-guide"
STORY_COUNT = len(list((PHOTO / "stories").glob("*.md")))

HOME_HEAD = '<link rel="stylesheet" href="/assets/home.css?v=%s">' % K.BUILD_ID

WEEK_ZH = "一二三四五六日"
TOPIC_EN = {
    "面孔": "Faces", "文字": "Words", "信仰": "Faith", "风景": "Landscape",
    "山水": "Mountains and water", "馆藏": "Collections", "痕迹": "Traces",
    "日常": "Everyday", "街巷": "Streets", "装饰": "Ornament", "战火": "War",
    "灾变": "Disaster", "远方": "Far away", "权利": "Power", "事件": "Events",
    "劳作": "Labour",
}
THEME_EN = {
    "人间": "Human world", "天地": "Heaven and earth", "万物": "All things",
    "技艺": "Craft", "世事": "Affairs", "信仰": "Faith", "尘世": "Mortal world",
    "历史": "History",
}

EN_RECORDS = K.load_en_records(PAINT, PHOTO)


def _has_cjk(value):
    return bool(re.search(r"[\u4e00-\u9fff]", str(value or "")))


def esc(value):
    return K.esc(value)


def _today():
    return date.today()


def _mmdd(d):
    return "%02d-%02d" % (d.month, d.day)


def date_line(lang, d=None):
    d = d or _today()
    if lang == "en":
        return "%s %d, %d" % (d.strftime("%B"), d.day, d.year)
    return "%d年%d月%d日" % (d.year, d.month, d.day)


def short_date(lang, d=None):
    d = d or _today()
    if lang == "en":
        return d.strftime("%B %d").replace(" 0", " ")
    return "%d月%d日" % (d.month, d.day)


def weekday(lang, d=None):
    d = d or _today()
    if lang == "en":
        return d.strftime("%A")
    return "星期" + WEEK_ZH[d.weekday()]


def _lang_url(url, lang):
    if lang == "en" and ".chenhua.net/" in url and ".chenhua.net/en/" not in url:
        return url.replace(".chenhua.net/", ".chenhua.net/en/", 1)
    return url


def _year_of(meta):
    """Identical to the build-side rule: one implementation lives in sitekit."""
    return K.year_of(meta)


def _century_of(meta):
    return K.century_of(meta)


def _image(images, rid, meta=None):
    hit = images.get(rid or "")
    if hit and hit.get("target"):
        cent = hit.get("century") or ""
        target = hit["target"].replace("\\", "/")
        marker = "/images/%s/" % cent
        if marker in target:
            rel = target.split(marker, 1)[1]
            return ("https://%s.chenhua.net/%s" % (cent, rel),
                    "https://%s.chenhua.net/thumbs/%s" % (cent, rel))
    if meta:
        src = str(meta.get("image") or "").strip()
        if src.startswith("/") or (src.startswith("https://") and "chenhua.net/" in src):
            return src, ""
    return "", ""


def _thumbs(url):
    """Full-size century-site image URL -> /thumbs/ channel (audit P2-3).

    Homepages and home strips render images below the fold or at card size;
    the thumbnails are visually identical at that size and much lighter.
    Non-matching URLs (local paths, other hosts) are returned unchanged.
    """
    m = re.match(r"(https://[a-z0-9]+\.chenhua\.net)/(photos|paintings)/(.+)$", str(url or ""))
    if not m:
        return url
    return "%s/thumbs/%s/%s" % (m.group(1), m.group(2), m.group(3))


def _rec_href(meta, collection, lang):
    kind = "painting" if collection == "paintings" else "photo"
    cent = _century_of(meta)
    prefix = "/en" if lang == "en" else ""
    return "https://%s.chenhua.net%s/%s/%s.html" % (cent, prefix, kind, meta.get("id"))


def _title(meta, lang, fallback=""):
    if lang == "en":
        value = (EN_RECORDS.get(meta.get("id"), {}).get("title")
                 or meta.get("title_en") or meta.get("title") or fallback)
        if _has_cjk(value) and fallback:
            return str(fallback).strip()
    else:
        value = meta.get("title_zh") or meta.get("title") or fallback
    return str(value or "").strip()


def _pick(meta, base, lang, default=""):
    if base == "title":
        return _title(meta, lang, default)
    value = meta.get("%s_%s" % (base, lang))
    if value in (None, ""):
        value = meta.get(base)
    return value if value not in (None, "") else default


def _meta_line(meta, lang, parts=("creator", "date_label", "medium")):
    if lang == "en":
        out = []
        for key in parts:
            value = meta.get(key + "_en")
            if value in (None, "") and key == "date_label":
                value = str(meta.get("year") or "") if meta.get("year") else ""
                if not value:
                    raw = str(meta.get("date_label") or "")
                    value = raw if raw and not _has_cjk(raw) else ""
            if value in (None, "") and key in ("creator", "medium", "place"):
                raw = meta.get(key)
                value = raw if raw and not _has_cjk(raw) else ""
            if value not in (None, ""):
                out.append(str(value))
        return out
    out = []
    for key in parts:
        value = meta.get(key)
        if value:
            out.append(str(value))
    return out


# ---------------------------------------------------------------- data pools

def calendar_days(lang="zh"):
    """366 editorial painting slots, with a self-contained data snapshot."""
    snapshot = ROOT / "repos" / "core" / "data" / "calendar_days.json"
    try:
        data = json.loads(snapshot.read_text(encoding="utf-8"))
        if data.get(lang):
            return data[lang]
    except (OSError, ValueError):
        pass
    path = ROOT / "repos" / "paint" / "history" / "calendar.html"
    if not path.exists():
        path = PAINT / "history" / "calendar.html"
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(
        r'<a class="ph-day" href="([^"]+)" data-date="(\d{2}-\d{2})" title="([^"]*)">'
        r'\s*<img src="([^"]+)"[^>]*>.*?<span data-l="zh">(.*?)</span>'
        r'\s*<span data-l="en">(.*?)</span>', re.S)
    days = []
    for href, mmdd, title, img, zh, en in pattern.findall(text):
        days.append({
            "d": mmdd,
            "t": H.unescape(en if lang == "en" else zh).strip(),
            "u": H.unescape(href).strip(),
            "i": H.unescape(img).strip(),
            "m": [H.unescape(title).strip()] if title else [],
        })
    return days


def _topic_sets(records, images, collection, lang, limit=8, size=6):
    groups = {}
    for rec in records:
        if rec["collection"] != collection:
            continue
        meta = rec["meta"]
        if collection == "paintings" and meta.get("curation_tier") != "canon":
            continue
        topic = str(meta.get("topic") or "").strip()
        if not topic:
            continue
        img, _ = _image(images, meta.get("id"), meta)
        if not img:
            continue
        item = {
            "t": _title(meta, lang, meta.get("id")),
            "u": _rec_href(meta, collection, lang),
            "i": img,
            "s": " · ".join([x for x in (_meta_line(meta, lang, ("creator", "date_label")) if meta.get("creator") else [meta.get("date_label") or ""]) if x]),
        }
        groups.setdefault(topic, []).append(item)
    ranked = sorted(groups.items(), key=lambda kv: len(kv[1]), reverse=True)[:limit]
    sets = []
    for topic, items in ranked:
        if len(items) < 4:
            continue
        step = max(1, len(items) // size)
        picked = items[::step][:size]
        sets.append({
            "k": topic,
            "n": TOPIC_EN.get(topic, topic) if lang == "en" else topic,
            "items": picked,
        })
    return sets


def _paint_pool(records, images, lang):
    items = []
    for rec in records:
        if rec["collection"] != "paintings":
            continue
        meta = rec["meta"]
        if meta.get("curation_tier") != "canon":
            continue
        img, _ = _image(images, meta.get("id"), meta)
        if not img:
            continue
        items.append({
            "t": _title(meta, lang, meta.get("id")),
            "u": _rec_href(meta, "paintings", lang),
            "i": img,
            "m": _meta_line(meta, lang),
            "k": str(meta.get("topic") or ""),
        })
    return items


def _photo_pool(records, images, lang, limit=120):
    buckets = {}
    for rec in records:
        if rec["collection"] != "photos":
            continue
        meta = rec["meta"]
        rid = str(meta.get("id") or "")
        if rid.startswith("today-"):
            continue
        img, _ = _image(images, rid, meta)
        if not img:
            continue
        topic = str(meta.get("topic") or "").strip() or "痕迹"
        creator = str(meta.get("creator") or "").strip()
        item = {
            "t": _title(meta, lang, rid),
            "u": _rec_href(meta, "photos", lang),
            "i": img,
            "m": _meta_line(meta, lang, ("creator", "date_label", "medium")),
            "k": topic,
            "q": 0 if ("不详" in creator or "unknown" in creator.lower()) else 1,
        }
        buckets.setdefault(topic, []).append(item)
    for values in buckets.values():
        values.sort(key=lambda x: x["q"], reverse=True)
    out = []
    rounds = 0
    while len(out) < limit and rounds < 40:
        added = False
        for topic in sorted(buckets):
            src = buckets[topic]
            if len(src) > rounds:
                out.append(src[rounds])
                added = True
                if len(out) >= limit:
                    break
        if not added:
            break
        rounds += 1
    return out


def story_days(records, images, lang):
    en = {}
    path = PHOTO / "i18n" / "stories.en.json"
    if path.exists():
        en = json.loads(path.read_text(encoding="utf-8"))
    by_id = {r["meta"].get("id"): r for r in records}
    out = []
    for rec in records:
        if rec["collection"] != "stories":
            continue
        meta = rec["meta"]
        rid = str(meta.get("id") or "")
        raw = str(meta.get("date") or meta.get("date_label") or "")
        m = re.search(r"(\d{2})-(\d{2})", raw[-5:]) or re.search(r"(\d{2})-(\d{2})", raw)
        if not m:
            continue
        img, _ = _image(images, meta.get("cover"), (by_id.get(meta.get("cover")) or {}).get("meta"))
        if not img:
            for fig in (meta.get("chapters") or []):
                for item in (fig.get("items") or []):
                    img, _ = _image(images, item.get("id"), (by_id.get(item.get("id")) or {}).get("meta"))
                    if img:
                        break
                if img:
                    break
        tr = en.get(rid, {}) if isinstance(en, dict) else {}
        title = tr.get("title") if lang == "en" else meta.get("title")
        title = title or meta.get("title") or rid
        out.append({
            "d": "%s-%s" % (m.group(1), m.group(2)),
            "t": title,
            "u": ("/en/stories/%s.html" % rid) if lang == "en" else ("/stories/%s.html" % rid),
            "i": img,
        })
    out.sort(key=lambda x: x["d"])
    return out


def _chapter_cards(lang, images, limit=18):
    base = PAINT / "history" / "chapters"
    items = []
    if not base.exists():
        return items
    for path in sorted(base.glob("*.md")):
        meta, _ = K.read_md(path)
        if not meta:
            continue
        hero = str(meta.get("hero") or "")
        img, _ = _image(images, hero)
        items.append({
            "t": _pick(meta, "title", lang, meta.get("id")),
            "u": "https://paint.chenhua.net" + ("/en" if lang == "en" else "") + "/history/chapters/%s.html" % meta.get("id"),
            "i": img,
            "m": [_pick(meta, "years", lang, "")],
            "d": _pick(meta, "dek", lang, ""),
        })
    return items[:limit]



def _start_year(p):
    m = re.match(r"(\d+)", p.stem)
    return int(m.group(1)) if m else 9999


def _period_cards(lang, images, records_by_id=None):
    """绘画史时期卡片（timeline 区块）：按年代排序，hero 图 + 摘要。"""
    base = PAINT / "history" / "periods"
    items = []
    if not base.exists():
        return items
    for path in sorted(base.glob("*.md"), key=_start_year):
        meta, body = K.read_md(path)
        if not meta:
            continue
        hero = str(meta.get("hero") or "")
        img, _ = _image(images, hero)
        if not img:
            works = meta.get("works") or []
            if works:
                img, _ = _image(images, str(works[0]))
        # 摘要：正文 **摘要** 段
        part = K.lang_section(body, lang)
        m = re.search(r"\*\*(摘要|Summary)\*\*\n\n(.+?)\n\n", part, re.S)
        dek = _clean(m.group(2) if m else "", 90)
        items.append({
            "t": _pick(meta, "title", lang, meta.get("id")),
            "u": "https://paint.chenhua.net" + ("/en" if lang == "en" else "") + "/history/periods/%s.html" % meta.get("id"),
            "i": img,
            "m": [_pick(meta, "years", lang, "")],
            "d": dek,
        })
    return items


def _era_cards(lang, images, records_by_id=None):
    """摄影史时代卡片（timeline 区块）：按年代排序，摘要。"""
    base = PHOTO / "history" / "eras"
    items = []
    if not base.exists():
        return items
    for path in sorted(base.glob("*.md"), key=_start_year):
        meta, body = K.read_md(path)
        if not meta:
            continue
        # 摘要：正文 **摘要** 段
        part = K.lang_section(body, lang)
        m = re.search(r"\*\*(摘要|Summary)\*\*\n\n(.+?)\n\n", part, re.S)
        dek = _clean(m.group(2) if m else "", 90)
        # 图：从关联 movements 的 hero 取（简化：用 era id 匹配 movement hero）
        img = ""
        items.append({
            "t": _pick(meta, "title", lang, meta.get("id")),
            "u": "https://photo.chenhua.net" + ("/en" if lang == "en" else "") + "/history/eras/%s.html" % meta.get("id"),
            "i": img,
            "m": [_pick(meta, "years", lang, "")],
            "d": dek,
        })
    return items


def _craft_pages(base, section, lang, images, records_by_id=None):
    items = []
    if not base.exists():
        return items
    for path in sorted(base.glob("*.md")):
        meta, body = K.read_md(path)
        if not meta:
            continue
        hero = str(meta.get("hero") or "")
        img, _ = _image(images, hero)
        works = []
        for wid in (meta.get("works") or [])[:4]:
            wid = str(wid)
            wimg, _ = _image(images, wid)
            rec = (records_by_id or {}).get(wid) or {}
            wmeta = rec.get("meta") or {}
            works.append({
                "i": wimg,
                "t": _title(wmeta, lang, wid) if wmeta else "",
                "u": _rec_href(wmeta, "paintings", lang) if wmeta else "",
            })
        works = [w for w in works if w.get("i")]
        summary, steps = _summary_steps(body, lang)
        page_path = ("/en" if lang == "en" else "") + "/%s/%s/%s.html" % (section[0], section[1], meta.get("id"))
        items.append({
            "id": meta.get("id"),
            "t": _pick(meta, "title", lang, meta.get("id")),
            "e": _pick(meta, "years", lang, ""),
            "dek": _pick(meta, "dek", lang, ""),
            "i": img,
            "u": page_path,
            "d": _clean(summary, 190),
            "steps": [_clean(s, 90) for s in steps[:3]],
            "g": ([{"i": img, "t": _pick(meta, "title", lang, ""), "u": page_path}] if img else []) + works,
            "medium": str(meta.get("medium") or ""),
            "selector": meta.get("selector") or {},
            "difficulty": str(meta.get("difficulty") or ""),
        })
    return items


def _summary_steps(body, lang):
    part = K.lang_section(body, lang)
    if lang == "en" and not part:
        part = K.lang_section(body, "zh")
    summary = ""
    steps = []
    for zh, en in (("摘要", "Summary"), ("步骤", "Steps")):
        part = part.replace("**%s**" % zh, "**%s**" % en)
    if "**Summary**" in part:
        summary = part.split("**Summary**", 1)[1].split("**Steps**")[0]
    elif "**步骤**" in part:
        summary = part.split("**步骤**", 1)[0].split("**摘要**")[-1]
    if "**Steps**" in part:
        tail = part.split("**Steps**", 1)[1]
        steps = [line[2:].strip() for line in tail.splitlines() if line.startswith("- ")]
    elif "**步骤**" in part:
        tail = part.split("**步骤**", 1)[1]
        steps = [line[2:].strip() for line in tail.splitlines() if line.startswith("- ")]
    summary = re.sub(r"\s+", " ", summary.replace("---", " ")).strip()
    return summary, steps


def _clean(text, limit):
    text = re.sub(r"<[^>]+>", "", str(text or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _first_paragraph(text, limit=150):
    """First readable paragraph from a markdown section, without headings."""
    for block in re.split(r"\n\s*\n", str(text or "")):
        block = block.strip()
        if not block or block.startswith("#") or re.match(r"^[-*]\s", block):
            continue
        block = re.sub(r"^>\s?", "", block)
        block = re.sub(r"\*\*|__", "", block)
        block = _clean(block, limit)
        if block:
            return block
    return ""


def _ai_learning_items(lang):
    """AI image notes used as the daily 'AI lesson' on the main homepage."""
    base = AI / "images"
    out = []
    if not base.exists():
        return out
    for path in sorted(base.rglob("*.md")):
        meta, body = K.read_md(path)
        if not meta or not meta.get("image"):
            continue
        part = K.lang_section(body, lang) or K.lang_section(body, "zh")
        desc = ""
        headings = (("### 看什么", "### 怎么做") if lang == "zh"
                    else ("### What to look at", "### How it was made"))
        for heading in headings:
            if heading in part:
                desc = _first_paragraph(part.split(heading, 1)[1], 150)
                if desc:
                    break
        image = str(meta.get("image") or "")
        if image.startswith("/"):
            image = "https://aiera.chenhua.net" + image
        out.append({
            "t": _pick(meta, "title", lang, meta.get("id")),
            "d": desc or ("AI 生成图像笔记" if lang == "zh" else "Notes on an AI-generated image"),
            "i": image,
            "u": K.page_url("aiera", "/image/%s.html" % meta.get("id"), lang),
            "go": "读这一节" if lang == "zh" else "Read this note",
        })
    return out


def _learning_section(lang, records, images):
    """One featured lesson each day, rotating painting, photography and AI."""
    records_by_id = {r["meta"].get("id"): r for r in records}
    tech = _craft_pages(PAINT / "craft" / "techniques", ("craft", "techniques"),
                        lang, images, records_by_id)
    proc = _craft_pages(PHOTO / "craft" / "processes", ("craft", "processes"),
                        lang, images)
    ai = _ai_learning_items(lang)
    day = _today().timetuple().tm_yday
    specs = (
        (tech, "painting", "学画画 · 技法" if lang == "zh" else "LEARN TO PAINT"),
        (proc, "photography", "学拍照 · 工艺" if lang == "zh" else "LEARN PHOTOGRAPHY"),
        (ai, "aiera", "AI · 生成笔记" if lang == "zh" else "AI · GENERATIVE NOTE"),
    )
    selected = None
    for offset in range(len(specs)):
        items, site, eyebrow = specs[(day + offset) % len(specs)]
        items = [it for it in items if it.get("i")]
        if not items:
            continue
        item = dict(items[(day // 3) % len(items)])
        url = item.get("u") or ""
        if not url.startswith("http"):
            # Craft page URLs already include /en/ in English; page_url adds
            # the language prefix, so use the neutral form for that case.
            if url.startswith("/en/"):
                url = K.page_url(site, url, "zh")
            else:
                url = K.page_url(site, url, lang)
        item["u"] = url
        item["go"] = "读这一节" if lang == "zh" else "Read this note"
        if not item.get("d"):
            item["d"] = (item.get("dek")
                         or " · ".join(item.get("steps") or [])
                         or item.get("e")
                         or ("点开读完整工艺与步骤。" if lang == "zh"
                             else "Open the full process and steps."))
        selected = (item, eyebrow)
        break
    if not selected:
        return ""
    item, eyebrow = selected
    feature = ('<a class="hd-feature" href="%s"><div class="pic"><img src="%s" alt="%s" loading="eager" decoding="async"></div>'
               '<div class="body"><div class="eyebrow">%s</div><h3>%s</h3>'
               '<p>%s</p><div class="go">%s</div></div></a>'
               % (esc(item.get("u") or "#"), esc(_thumbs(item.get("i") or "")), esc(item.get("t") or ""),
                  esc(eyebrow), esc(item.get("t") or ""), esc(_clean(item.get("d") or "", 180)),
                  esc(item.get("go") or "")))
    return ('<section class="hd-sec hd-learning"><div class="hd-sec-head"><h2>%s</h2>'
            '<span class="more">%s</span></div><p class="hd-note">%s</p>%s</section>'
            % (esc("今日学习" if lang == "zh" else "Learn today"),
               esc("每天轮换 · 学画画 / 学拍照 / AI" if lang == "zh"
                   else "Daily rotation · painting / photography / AI"),
               esc("今天这一节有图、有正文，点进去可以继续读。" if lang == "zh"
                   else "Today's lesson has an image and a full page to continue reading."),
               feature))


def _today_description_map():
    path = ROOT / "repos" / "core" / "data" / "today_descriptions.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


TODAY_DESCRIPTIONS = _today_description_map()


def _today_article_map():
    path = ROOT / "repos" / "core" / "data" / "today_articles.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


TODAY_ARTICLES = _today_article_map()


def _apply_today_article(item, lang):
    article = (TODAY_ARTICLES.get(item.get("d")) or {}).get(lang) or {}
    intro = (article.get("intro") or "").strip()
    if intro:
        item["desc"] = intro
    return item


def today_days(lang="zh"):
    """366 daily entries, with a self-contained data snapshot for clean builds."""
    snapshot = ROOT / "repos" / "core" / "data" / "today_days.json"
    try:
        data = json.loads(snapshot.read_text(encoding="utf-8"))
        if data.get(lang):
            return [_apply_today_article(dict(x), lang) for x in data[lang]]
    except (OSError, ValueError):
        pass
    base = MAIN / "today"
    days = []
    if not base.exists():
        return days
    for path in sorted(base.glob("*.html")):
        if not re.match(r"^\d{2}-\d{2}\.html$", path.name):
            continue
        text = path.read_text(encoding="utf-8")
        cover = ""
        m = re.search(r'<div class="day-hero-cover"[^>]*>\s*<img src="([^"]+)"', text)
        if m:
            cover = H.unescape(m.group(1))
        if cover and "chenhua.net/" not in cover:
            cover = ""
        if not cover:
            local = re.search(r'<img src="(https://[a-z0-9]+\.chenhua\.net/[^"]+)"', text)
            if local:
                cover = H.unescape(local.group(1))
        title = href = ""
        card = re.search(
            r'<article class="today-card">\s*<a class="today-cover" href="([^"]+)"[^>]*>'
            r'(?:\s*<img src="([^"]+)"[^>]*>)?.*?<h2><a href="[^"]+">(.*?)</a></h2>', text, re.S)
        if card:
            href = H.unescape(card.group(1))
            if not cover and card.group(2):
                cover = H.unescape(card.group(2))
            title = _span_text(card.group(3), lang) or _span_text(card.group(3), "zh")
        desc = (TODAY_DESCRIPTIONS.get(path.stem) or {}).get(lang, "")
        if not desc:
            m = re.search(r'<meta name="description" content="([^"]*)"', text)
            if m:
                desc = H.unescape(m.group(1)).strip()
        days.append({
            "d": path.stem,
            "t": title or ("历史上的今天" if lang == "zh" else "On this day"),
            # The old story URLs are deliberately retired. Every daily entry
            # now points at its own new image-led /today/ page.
            "u": "https://chenhua.net%s/today/%s.html"
                 % ("/en" if lang == "en" else "", path.stem),
            "i": cover,
            "desc": desc,
        })
    return [_apply_today_article(dict(x), lang) for x in days]


def _span_text(fragment, lang):
    m = re.search(r'<span data-l="%s">(.*?)</span>' % lang, fragment or "", re.S)
    if not m:
        return ""
    return H.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()


# ---------------------------------------------------------------- rendering

def _hero_html(item, lang, kicker, primary_label, secondary, date_text, note=""):
    img = item.get("i") or ""
    title = item.get("t") or ""
    meta = [x for x in (item.get("m") or []) if x]
    meta_html = "".join('<span>%s</span>' % esc(x) for x in meta[:3])
    media = ('<div class="hd-hero-media"><img data-hd-img src="%s" alt="%s" fetchpriority="high" decoding="async"></div>'
             % (esc(img), esc(title))) if img else ""
    swap = ('<button class="hd-btn ghost" type="button" data-hd-swap>%s</button>' % esc(secondary)) if secondary else ""
    return ('<section class="hd-hero" data-hd-hero>%s'
            '<div class="hd-hero-in">'
            '<div class="hd-date"><span class="dot"></span><span data-hd-date>%s</span><span class="sep"></span><span>%s</span></div>'
            '<div class="hd-kicker">%s</div>'
            '<h1 data-hd-title>%s</h1>'
            '<p class="hd-dek" data-hd-dek>%s</p>'
            '<div class="hd-meta" data-hd-meta>%s</div>'
            '<div class="hd-actions"><a class="hd-btn gold" data-hd-link href="%s">%s <span class="ar">→</span></a>%s</div>'
            '%s</div></section>'
            % (media, esc(date_text), esc(weekday(lang)), esc(kicker), esc(title), esc(item.get("d") or ""),
               meta_html, esc(item.get("u") or "#"), esc(primary_label), swap,
               ('<p class="hd-hint">%s</p>' % esc(note)) if note else ""))


def _tile_html(item):
    sub = item.get("s") or item.get("m", [""])[0] if item.get("m") else item.get("s", "")
    # Strip tiles sit below the fold; lazy-load them at thumbnail size (P2-3).
    return ('<a class="hd-tile" href="%s"><img src="%s" alt="%s" loading="lazy" decoding="async">'
            '<span class="cap"><b>%s</b><span>%s</span></span></a>'
            % (esc(item.get("u") or "#"), esc(_thumbs(item.get("i") or "")), esc(item.get("t") or ""),
               esc(item.get("t") or ""), esc(sub)))


def _strip_html(items):
    items = [x for x in items if x.get("u") and x.get("i") and x.get("t")]
    return '<div class="hd-strip" data-hd-strip>%s</div>' % "".join(_tile_html(x) for x in items)


def _card_html(item, eyebrow):
    pic = ('<div class="pic"><img src="%s" alt="%s" loading="lazy" decoding="async"></div>'
           % (esc(_thumbs(item.get("i") or "")), esc(item.get("t") or ""))) if item.get("i") else ""
    return ('<a class="hd-card" href="%s">%s<div class="body"><div class="eyebrow">%s</div>'
            '<h3>%s</h3><p>%s</p><div class="go">%s</div></div></a>'
            % (esc(item.get("u") or "#"), pic, esc(eyebrow), esc(item.get("t") or ""),
               esc(_clean(item.get("d") or item.get("x") or "", 96)), esc(item.get("go") or "")))


def _text_card(item, eyebrow, cta):
    return ('<a class="hd-row" href="%s"><div class="b"><div class="eyebrow">%s</div>'
            '<h3>%s</h3><p>%s</p></div></a>'
            % (esc(item.get("u") or "#"), esc(eyebrow), esc(item.get("t") or ""),
               esc(_clean(item.get("d") or "", 110))))


def _doors(lang, keys):
    """Cross-site door cards are intentionally retired.

    Navigation already carries the five sites; a second block of five large
    cards at the bottom of every daily page only repeated the header and pushed
    the actual editorial content off the first screen.
    """
    return ""


def _data_script(data):
    # Trim unused fields before serialising: the homepage JS only reads
    # d/t/u/i/k/m/s/g/x, never desc (audit P1-3: 51.3KB of dead JSON on
    # main). Empty k/m/s/g/x are dropped too.
    def _trim(obj):
        if isinstance(obj, dict):
            return {k: _trim(v) for k, v in obj.items()
                    if k != "desc" and not (k in ("k", "m", "s", "g", "x") and not v)}
        if isinstance(obj, list):
            return [_trim(v) for v in obj]
        return obj
    data = _trim(data)
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return ('<script type="application/json" id="hd-data">%s</script>\n'
            '<script>%s</script>' % (raw, _JS))


_JS = r"""
(function(){
  var el=document.getElementById('hd-data');if(!el)return;
  var D;try{D=JSON.parse(el.textContent||'{}')}catch(e){return}
  var root=document.querySelector('[data-hd-hero]');if(!root)return;
  var imgEl=root.querySelector('[data-hd-img]'),tEl=root.querySelector('[data-hd-title]'),
      dEl=root.querySelector('[data-hd-dek]'),mEl=root.querySelector('[data-hd-meta]'),
      lEl=root.querySelector('[data-hd-link]'),dateEl=root.querySelector('[data-hd-date]'),
      strip=document.querySelector('[data-hd-strip]');
  var en=document.documentElement.getAttribute('data-lang')==='en';
  function pad(n){return n<10?'0'+n:''+n}
  function key(d){return pad(d.getMonth()+1)+'-'+pad(d.getDate())}
  function dayIndex(d){return Math.floor((d-new Date(d.getFullYear(),0,0))/864e5)}
  function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
  function setHero(x){
    if(!x)return;
    if(imgEl&&x.i){imgEl.src=x.i;imgEl.alt=x.t||'';imgEl.style.display=''}
    if(tEl)tEl.textContent=x.t||'';
    if(dEl&&(x.d||x.x))dEl.textContent=x.d||x.x;
    if(mEl){var m=x.m||[];mEl.innerHTML=m.slice(0,3).map(function(v){return '<span>'+esc(v)+'</span>'}).join('')}
    if(lEl)lEl.href=x.u||'#';
    var now=new Date();
    if(dateEl&&D.live!==false){dateEl.textContent=en?(now.toLocaleDateString('en-US',{month:'long',day:'numeric',year:'numeric'})):(now.getFullYear()+'年'+(now.getMonth()+1)+'月'+now.getDate()+'日')}
    if(strip&&x.k&&D.sets&&D.sets[x.k])renderStrip(D.sets[x.k]);
    else if(strip&&x.g)renderStrip(x.g);
  }
  function renderStrip(list){
    if(!list||!list.length)return;
    strip.innerHTML=list.map(function(x){
      var sub=x.s||(x.m&&x.m[0])||'';
      return '<a class="hd-tile" href="'+esc(x.u||'#')+'"><img src="'+esc(x.i)+'" alt="'+esc(x.t)+'" loading="lazy" decoding="async"><span class="cap"><b>'+esc(x.t)+'</b><span>'+esc(sub)+'</span></span></a>';
    }).join('');
  }
  function pick(off){
    var now=new Date(),k=key(now),di=dayIndex(now);
    if(D.days&&D.days.length){
      var hit=null;
      for(var i=0;i<D.days.length;i++){if(D.days[i].d===k){hit=D.days[i];break}}
      if(hit)return hit;
      return D.days[(di+off)%D.days.length];
    }
    if(D.items&&D.items.length)return D.items[(di+off)%D.items.length];
    return null;
  }
  var off=0;
  if(D.live!==false)setHero(pick(0));
  var btn=root.querySelector('[data-hd-swap]');
  if(btn)btn.addEventListener('click',function(){off++;setHero(pick(off))});
})();
"""


def _shell(lang, hero, sections, data, doors="", bar=""):
    return ('<main class="hd" id="main">%s%s%s%s%s%s</main>'
            % (hero, bar, sections, doors, _data_script(data), ""))


# ---------------------------------------------------------------- sites

def home_paint(lang, records, images):
    days = calendar_days(lang)
    sets = _topic_sets(records, images, "paintings", lang)
    chapters = _chapter_cards(lang, images)
    if not days:
        return None
    now = _today()
    today = None
    for item in days:
        if item["d"] == _mmdd(now):
            today = dict(item)
            break
    if today is None:
        today = dict(days[now.timetuple().tm_yday % len(days)])
    # enrich the day's painting with record metadata
    rid = ""
    m = re.search(r"/painting/([^/]+)\.html", today.get("u", ""))
    if m:
        rid = m.group(1)
    meta = {}
    for rec in records:
        if rec["meta"].get("id") == rid:
            meta = rec["meta"]
            break
    if meta:
        today["m"] = _meta_line(meta, lang, ("creator", "date_label", "medium"))
        today["k"] = str(meta.get("topic") or "")
    if not today.get("k") and sets:
        today["k"] = sets[now.timetuple().tm_yday % len(sets)]["k"]
    today["u"] = _lang_url(today.get("u", ""), lang)
    today["d"] = ("编辑排期，不是创作日期。今天看这一张。" if lang == "zh"
                  else "An editorial schedule, not a creation date. One painting for today.")
    if sets:
        chosen = [s for s in sets if s["k"] == today.get("k")]
        gallery = chosen[0]["items"] if chosen else sets[0]["items"]
        topic_name = chosen[0]["n"] if chosen else sets[0]["n"]
    else:
        gallery, topic_name = [], ""
    secs = []
    if gallery:
        secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2>'
                    '<a class="more" href="/history/">%s →</a></div>'
                    '<p class="hd-note">%s</p>%s</section>'
                    % (esc(("今日主题 · " + topic_name) if lang == "zh" else ("Today's theme · " + topic_name)),
                       esc("绘画史" if lang == "zh" else "Painting history"),
                       esc("同一主题下的几张画，按观看顺序排列。" if lang == "zh"
                           else "A few works under the same theme, in viewing order."),
                       _strip_html(gallery)))
    picks = [chapters[(now.timetuple().tm_yday + i * 6) % len(chapters)] for i in range(3)] if chapters else []
    if picks:
        secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2>'
                    '<a class="more" href="/history/">%s →</a></div><div class="hd-three">%s</div></section>'
                    % (esc("今日三章" if lang == "zh" else "Three chapters for today"),
                       esc("全部章节" if lang == "zh" else "All chapters"),
                       "".join(_card_html(x, "CHAPTER" if lang == "en" else "章节") for x in picks)))
    # 时间轴区块：绘画史时期纵向排列（11 时期）
    periods = _period_cards(lang, images)
    if periods:
        secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2>'
                    '<a class="more" href="/history/">%s →</a></div><div class="hd-list">%s</div></section>'
                    % (esc("绘画史时间轴 · %d 个时期" % len(periods) if lang == "zh"
                           else "Painting history timeline · %d periods" % len(periods)),
                       esc("全部时期" if lang == "zh" else "All periods"),
                       "".join(_text_card(x, x.get("m", [""])[0] if x.get("m") else "", "") for x in periods)))
    doors = _doors(lang, [
        ("paint", "绘画史", "Painting History", "章节、流派、艺术家与作品目录", "Chapters, movements, artists"),
        ("painting", "学画画", "Learn to Paint", "材料、技法与观看方法", "Materials, technique, looking"),
        ("photo", "摄影史", "Photography History", "时代、摄影家与展览", "Eras, photographers, exhibitions"),
        ("photography", "学拍照", "Learn Photography", "工艺、曝光与冲洗", "Process, exposure, printing"),
        ("main", "主站", "Main", "每日一图与历史上的今天", "Daily image and on this day"),
    ])
    hero = _hero_html(today, lang, "今日一画 · 编辑排期" if lang == "zh" else "PAINTING OF THE DAY",
                      "看这张画" if lang == "zh" else "View the painting",
                      "换一张" if lang == "zh" else "Another", date_line(lang),
                      "每天一件作品；跨天自动更新。" if lang == "zh" else "One work a day; updates with the date.")
    bar = ('<div class="hd-bar"><span class="l"><span class="dot"></span>%s</span>'
           '<a href="/history/">%s →</a></div>'
           % (esc("366 天排期 · 488 件绘画" if lang == "zh" else "366 slots · 488 paintings"),
              esc("浏览绘画史" if lang == "zh" else "Browse painting history")))
    data = {"days": days, "sets": {s["k"]: s["items"] for s in sets}}
    body = _shell(lang, hero, "".join(secs), data, doors, bar)
    og = today.get("i") or ""
    return body, og


def home_painting(lang, records, images, records_by_id):
    items = _craft_pages(PAINT / "craft" / "techniques", ("craft", "techniques"), lang, images,
                         records_by_id or {})
    if not items:
        return None
    now = _today()
    idx = now.timetuple().tm_yday % len(items)
    item = items[idx]
    gallery = item.get("g") or []
    item = dict(item)
    item["d"] = item.get("d") or ""
    hero_meta = ["%d 种技法" % len(items) if lang == "zh" else "%d techniques" % len(items)]
    if item.get("e"):
        hero_meta.insert(0, item["e"])
    item["m"] = hero_meta
    steps = item.get("steps") or []
    step_cards = []
    for i, step in enumerate(steps):
        step_cards.append('<div class="hd-row"><div class="b"><div class="eyebrow">%s</div>'
                          '<h3>%s</h3><p>%s</p></div></div>'
                          % (esc(("步骤 %d" if lang == "zh" else "Step %d") % (i + 1)),
                             esc(_clean(step, 46)),
                             esc("先做这一步，再往下看。" if lang == "zh" else "Start here, then continue.")))
    secs = []
    if gallery:
        secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2>'
                    '<a class="more" href="/craft/">%s →</a></div>%s</section>'
                    % (esc("今日图版" if lang == "zh" else "Plates for today"),
                       esc("全部技法" if lang == "zh" else "All techniques"),
                       _strip_html(gallery)))
    if step_cards:
        secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2></div>'
                    '<div class="hd-list">%s</div></section>'
                    % (esc("今日三步" if lang == "zh" else "Three steps today"), "".join(step_cards[:3])))
    # 课程路径区块：按 difficulty 分阶（入门→进阶→精通），每阶取前 3 条
    tiers = [("入门", "Beginner"), ("进阶", "Intermediate"), ("精通", "Advanced")]
    for zh_lab, en_lab in tiers:
        tier_items = [x for x in items if x.get("difficulty") == zh_lab]
        if not tier_items:
            continue
        picks_t = tier_items[:3]
        secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2>'
                    '<a class="more" href="/craft/">%s →</a></div><div class="hd-three">%s</div></section>'
                    % (esc("%s · %d" % (zh_lab, len(tier_items)) if lang == "zh"
                           else "%s · %d" % (en_lab, len(tier_items))),
                       esc("查看全部" if lang == "zh" else "View all"),
                       "".join(_card_html(x, zh_lab if lang == "zh" else en_lab) for x in picks_t)))
    picks = [items[(idx + i * 5) % len(items)] for i in range(3)]
    secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2>'
                '<a class="more" href="/craft/">%s →</a></div><div class="hd-three">%s</div></section>'
                % (esc("技法目录" if lang == "zh" else "Technique index"),
                   esc("全部" if lang == "zh" else "All"),
                   "".join(_card_html(x, "TECHNIQUE" if lang == "en" else "技法") for x in picks)))
    doors = _doors(lang, [
        ("painting", "学画画", "Learn to Paint", "技法、阅读与对话", "Technique, readings, dialogues"),
        ("paint", "绘画史", "Painting History", "章节、流派与艺术家", "Chapters, movements, artists"),
        ("photo", "摄影史", "Photography History", "时代、摄影家与展览", "Eras, photographers, exhibitions"),
        ("photography", "学拍照", "Learn Photography", "工艺、曝光与冲洗", "Process, exposure, printing"),
        ("main", "主站", "Main", "每日一图与历史上的今天", "Daily image and on this day"),
    ])
    hero = _hero_html(item, lang, "今日技法 · 一天一则" if lang == "zh" else "TECHNIQUE OF THE DAY",
                      "读这篇技法" if lang == "zh" else "Read the technique",
                      "换一则" if lang == "zh" else "Another", date_line(lang),
                      "18 种技法按日轮换。" if lang == "zh" else "Eighteen techniques rotate daily.")
    bar = ('<div class="hd-bar"><span class="l"><span class="dot"></span>%s</span>'
           '<a href="/craft/">%s →</a></div>'
           % (esc("从起稿到罩染，一天学一种" if lang == "zh" else "From underpainting to glazing, one a day"),
              esc("技法索引" if lang == "zh" else "Technique index")))
    data = {"items": items}
    return _shell(lang, hero, "".join(secs), data, doors, bar), item.get("i") or ""


def home_photo(lang, records, images):
    days = story_days(records, images, lang)
    pool = _photo_pool(records, images, lang)
    sets = _topic_sets(records, images, "photos", lang)
    now = _today()
    key = _mmdd(now)
    today = None
    for item in days:
        if item["d"] == key:
            today = dict(item)
            break
    if not today:
        base = pool[now.timetuple().tm_yday % len(pool)] if pool else None
        if not base:
            return None
        today = dict(base)
        today["d"] = ("今天没有排到确切的日期事件，先看一张照片。" if lang == "zh"
                      else "No dated story for today; here is a photograph instead.")
    else:
        today["m"] = [short_date(lang)]
        if not today.get("i"):
            base = pool[now.timetuple().tm_yday % len(pool)] if pool else None
            if base:
                today = dict(base)
                today["d"] = ("今天这条档案没有可用的本地影像，先看一张照片。"
                              if lang == "zh" else
                              "The dossier for today has no local image; here is a photograph instead.")
            else:
                today["d"] = ("历史上的今天：这一段影像档案按日期排到今天。" if lang == "zh"
                              else "On this day: a dated dossier from the archive.")
        else:
            today["d"] = ("历史上的今天：这一段影像档案按日期排到今天。" if lang == "zh"
                          else "On this day: a dated dossier from the archive.")
    today["k"] = today.get("k") or (sets[0]["k"] if sets else "")
    gallery = []
    if today.get("k"):
        for group in sets:
            if group["k"] == today["k"]:
                gallery = group["items"]
                break
    if not gallery and sets:
        gallery = sets[now.timetuple().tm_yday % len(sets)]["items"]
    same_day = [d for d in days if d["d"] == key][:3]
    secs = []
    if same_day:
        secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2>'
                    '<a class="more" href="/stories/">%s →</a></div><div class="hd-list">%s</div></section>'
                    % (esc("历史上的今天" if lang == "zh" else "On this day"),
                       esc("影像档案" if lang == "zh" else "Visual dossiers"),
                       "".join(_text_card(x, "%s-%s" % (x["d"][:2], x["d"][3:]), "") for x in same_day)))
    if gallery:
        secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2>'
                    '<a class="more" href="/history/">%s →</a></div><p class="hd-note">%s</p>%s</section>'
                    % (esc("今日主题影像" if lang == "zh" else "Today's theme"),
                       esc("摄影史" if lang == "zh" else "Photography history"),
                       esc("同一主题下的照片，按年代排列。" if lang == "zh"
                           else "Photographs under one theme, ordered by date."),
                       _strip_html(gallery)))
    picks = [pool[(now.timetuple().tm_yday + i * 11) % len(pool)] for i in range(3)] if pool else []
    if picks:
        secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2>'
                    '<a class="more" href="/history/">%s →</a></div><div class="hd-three">%s</div></section>'
                    % (esc("今日三影" if lang == "zh" else "Three photographs for today"),
                       esc("摄影史" if lang == "zh" else "Photography history"),
                       "".join(_card_html(x, "PHOTOGRAPH" if lang == "en" else "照片") for x in picks)))
    # 时间轴区块：摄影史时代纵向排列（9 时代）
    eras = _era_cards(lang, images)
    if eras:
        secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2>'
                    '<a class="more" href="/history/">%s →</a></div><div class="hd-list">%s</div></section>'
                    % (esc("摄影史时间轴 · %d 个时代" % len(eras) if lang == "zh"
                           else "Photography history timeline · %d eras" % len(eras)),
                       esc("全部时代" if lang == "zh" else "All eras"),
                       "".join(_text_card(x, x.get("m", [""])[0] if x.get("m") else "", "") for x in eras)))
    doors = _doors(lang, [
        ("photo", "摄影史", "Photography History", "时代、摄影家与展览", "Eras, photographers, exhibitions"),
        ("photography", "学拍照", "Learn Photography", "工艺、曝光与冲洗", "Process, exposure, printing"),
        ("main", "主站", "Main", "每日一图与历史上的今天", "Daily image and on this day"),
        ("paint", "绘画史", "Painting History", "章节、流派与艺术家", "Chapters, movements, artists"),
        ("painting", "学画画", "Learn to Paint", "技法、阅读与对话", "Technique, readings, dialogues"),
    ])
    kicker = ("历史上的今天" if same_day else "今日一影") if lang == "zh" else (
        "ON THIS DAY" if same_day else "PHOTOGRAPH OF THE DAY")
    hero = _hero_html(today, lang, kicker,
                      "读这张照片" if lang == "zh" else "Read the photograph",
                      "换一张" if lang == "zh" else "Another", date_line(lang),
                      "每天都有一张照片。" if lang == "zh" else "A photograph every day.")
    bar = ('<div class="hd-bar"><span class="l"><span class="dot"></span>%s</span>'
           '<a href="https://chenhua.net%s/today/">%s →</a></div>'
           % (esc("%d 篇影像档案 · 按日期排列" % STORY_COUNT if lang == "zh" else "%d dossiers, ordered by date" % STORY_COUNT),
              "/en" if lang == "en" else "",
              esc("主站日历" if lang == "zh" else "Calendar on the main site")))
    data = {"days": days, "items": pool, "sets": {s["k"]: s["items"] for s in sets}}
    return _shell(lang, hero, "".join(secs), data, doors, bar), today.get("i") or ""


def home_photography(lang, records, images):
    items = _craft_pages(PHOTO / "craft" / "processes", ("craft", "processes"), lang, images)
    if not items:
        return None
    pool = _photo_pool(records, images, lang, limit=150)
    now = _today()
    idx = now.timetuple().tm_yday % len(items)
    item = dict(items[idx])
    medium = str(item.get("medium") or (item.get("selector") or {}).get("medium") or "").strip()
    matches = [p for p in pool if medium and medium in " ".join(p.get("m") or [])]
    if not matches:
        matches = [p for p in pool if "蛋白" in " ".join(p.get("m") or [])]
    if not matches:
        matches = pool[idx % len(pool):] + pool[: idx % len(pool)] if pool else []
    gallery = matches[:5]
    item["g"] = gallery
    if not item.get("i") and gallery:
        item["i"] = gallery[0]["i"]
    items[idx] = item
    steps = item.get("steps") or []
    item["m"] = [x for x in [item.get("e"), medium] if x]
    step_cards = [('<div class="hd-row"><div class="b"><div class="eyebrow">%s</div><h3>%s</h3>'
                   '<p>%s</p></div></div>'
                   % (esc(("步骤 %d" if lang == "zh" else "Step %d") % (i + 1)),
                      esc(_clean(step, 46)),
                      esc("这一步决定后面的成像。" if lang == "zh" else "This step sets up the image.")))
                  for i, step in enumerate(steps[:3])]
    secs = []
    if gallery:
        secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2>'
                    '<a class="more" href="/craft/">%s →</a></div><p class="hd-note">%s</p>%s</section>'
                    % (esc("该工艺的影像" if lang == "zh" else "Images made with this process"),
                       esc("全部工艺" if lang == "zh" else "All processes"),
                       esc("示例影像，用于说明这一工艺的成像特征。" if lang == "zh"
                           else "Sample images showing how the process renders."),
                       _strip_html(gallery)))
    if step_cards:
        secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2></div>'
                    '<div class="hd-list">%s</div></section>'
                    % (esc("今日步骤" if lang == "zh" else "Steps today"), "".join(step_cards)))
    # 课程路径区块：按 difficulty 分阶（入门→进阶→精通），每阶取前 3 条
    tiers = [("入门", "Beginner"), ("进阶", "Intermediate"), ("精通", "Advanced")]
    for zh_lab, en_lab in tiers:
        tier_items = [x for x in items if x.get("difficulty") == zh_lab]
        if not tier_items:
            continue
        picks_t = tier_items[:3]
        secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2>'
                    '<a class="more" href="/craft/">%s →</a></div><div class="hd-three">%s</div></section>'
                    % (esc("%s · %d" % (zh_lab, len(tier_items)) if lang == "zh"
                           else "%s · %d" % (en_lab, len(tier_items))),
                       esc("查看全部" if lang == "zh" else "View all"),
                       "".join(_card_html(x, zh_lab if lang == "zh" else en_lab) for x in picks_t)))
    picks = [items[(idx + i * 4) % len(items)] for i in range(3)]
    secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2>'
                '<a class="more" href="/craft/">%s →</a></div><div class="hd-three">%s</div></section>'
                % (esc("工艺目录" if lang == "zh" else "Process index"),
                   esc("全部" if lang == "zh" else "All"),
                   "".join(_card_html(x, "PROCESS" if lang == "en" else "工艺") for x in picks)))
    doors = _doors(lang, [
        ("photography", "学拍照", "Learn Photography", "工艺、曝光与冲洗", "Process, exposure, printing"),
        ("photo", "摄影史", "Photography History", "时代、摄影家与展览", "Eras, photographers, exhibitions"),
        ("main", "主站", "Main", "每日一图与历史上的今天", "Daily image and on this day"),
        ("paint", "绘画史", "Painting History", "章节、流派与艺术家", "Chapters, movements, artists"),
        ("painting", "学画画", "Learn to Paint", "技法、阅读与对话", "Technique, readings, dialogues"),
    ])
    hero = _hero_html(item, lang, "今日工艺 · 一天一种" if lang == "zh" else "PROCESS OF THE DAY",
                      "读这道工艺" if lang == "zh" else "Read the process",
                      "换一种" if lang == "zh" else "Another", date_line(lang),
                      "15 种工艺按日轮换。" if lang == "zh" else "Fifteen processes rotate daily.")
    bar = ('<div class="hd-bar"><span class="l"><span class="dot"></span>%s</span>'
           '<a href="/craft/">%s →</a></div>'
           % (esc("从银版到数字传感器" if lang == "zh" else "From daguerreotype to digital sensor"),
              esc("工艺索引" if lang == "zh" else "Process index")))
    return _shell(lang, hero, "".join(secs), {"items": items}, doors, bar), item.get("i") or ""


def home_main(lang, records, images):
    days = today_days(lang)
    calendar = calendar_days(lang)
    chapters = _chapter_cards(lang, images)
    pool = _photo_pool(records, images, lang, limit=90)
    sets = _topic_sets(records, images, "photos", lang, limit=6, size=5)
    now = _today()
    key = _mmdd(now)
    day = None
    for item in days:
        if item["d"] == key:
            day = dict(item)
            break
    if day is None and days:
        day = dict(days[now.timetuple().tm_yday % len(days)])
    if not day:
        return None
    day["d"] = ("历史上的今天：一天里的几个瞬间。" if lang == "zh"
                else "On this day: a few moments from one date.")
    day["m"] = [short_date(lang), "每日更新" if lang == "zh" else "Updated daily"]
    day["u"] = _lang_url(day.get("u") or "", lang)
    cal = None
    for item in calendar:
        if item["d"] == key:
            cal = dict(item)
            break
    if cal is None and calendar:
        cal = dict(calendar[now.timetuple().tm_yday % len(calendar)])
    if cal:
        cal["u"] = _lang_url(cal.get("u") or "", lang)
        cal["d"] = ("今日一画，来自绘画史的 366 天排期。" if lang == "zh"
                    else "Today's painting from the 366-day schedule.")
    chapter = chapters[now.timetuple().tm_yday % len(chapters)] if chapters else None
    photo = pool[now.timetuple().tm_yday % len(pool)] if pool else None
    cards = []
    if cal:
        cards.append(_card_html(cal, "PAINTING" if lang == "en" else "今日一画"))
    if chapter:
        chapter = dict(chapter)
        chapter["d"] = chapter.get("d") or ""
        cards.append(_card_html(chapter, "CHAPTER" if lang == "en" else "今日一章"))
    if photo:
        photo = dict(photo)
        photo["d"] = ("今天的一张照片，来自摄影史记录。" if lang == "zh"
                      else "A photograph from the photography records.")
        cards.append(_card_html(photo, "PHOTOGRAPH" if lang == "en" else "今日一影"))
    secs = []
    if cards:
        secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2>'
                    '<span class="more">%s</span></div><div class="hd-three">%s</div></section>'
                    % (esc("今日三件" if lang == "zh" else "Three things today"),
                       esc("每天换一组" if lang == "zh" else "Changes daily"),
                       "".join(cards[:3])))
    other = [d for d in days if d["d"] == key][1:3]
    if other:
        secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2>'
                    '<a class="more" href="https://chenhua.net%s/today/%s.html">%s →</a></div>'
                    '<div class="hd-list">%s</div></section>'
                    % (esc("同一天的其他影像" if lang == "zh" else "More from this day"),
                       "/en" if lang == "en" else "", esc(key),
                       esc("当天全部" if lang == "zh" else "The full day"),
                       "".join(_card_html(x, x["d"]) for x in other)))
    if sets:
        group = sets[now.timetuple().tm_yday % len(sets)]
        secs.append('<section class="hd-sec"><div class="hd-sec-head"><h2>%s</h2>'
                    '<a class="more" href="https://chenhua.net%s/images/">%s →</a></div>'
                    '<p class="hd-note">%s</p>%s</section>'
                    % (esc("今日主题 · " + group["n"]),
                       "/en" if lang == "en" else "",
                       esc("图片库" if lang == "zh" else "Image library"),
                       esc("同一主题下的五张影像。" if lang == "zh" else "Five images under one theme."),
                       _strip_html(group["items"])))
    learning = _learning_section(lang, records, images)
    if learning:
        secs.append(learning)
    doors = _doors(lang, [
        ("paint", "绘画史", "Painting History", "章节、流派、艺术家与作品目录", "Chapters, movements, artists"),
        ("painting", "学画画", "Learn to Paint", "材料、技法与观看方法", "Materials, technique, looking"),
        ("photo", "摄影史", "Photography History", "时代、摄影家与展览", "Eras, photographers, exhibitions"),
        ("photography", "学拍照", "Learn Photography", "工艺、曝光与冲洗", "Process, exposure, printing"),
        ("main", "主站", "Main", "历史上的今天与每日一图", "On this day and the daily image"),
    ])
    hero = _hero_html(day, lang, "历史上的今天 · ON THIS DAY" if lang == "zh" else "ON THIS DAY",
                      "读今天的全部影像" if lang == "zh" else "Read today's images",
                      "换一天" if lang == "zh" else "Another day", date_line(lang),
                      "每天一页，跨天自动更新。" if lang == "zh" else "A new page every day, updated with the date.")
    bar = ('<div class="hd-bar"><span class="l"><span class="dot"></span>%s</span>'
           '<a href="https://chenhua.net%s/today/">%s →</a></div>'
           % (esc("尘画 · 每天一件作品、一张照片、一条线索" if lang == "zh"
                  else "Frame & Grain · one painting, one photograph, one thread a day"),
              "/en" if lang == "en" else "",
              esc("主站日历" if lang == "zh" else "Calendar on the main site")))
    data = {"days": days, "sets": {s["k"]: s["items"] for s in sets}}
    return _shell(lang, hero, "".join(secs), data, doors, bar), day.get("i") or ""

