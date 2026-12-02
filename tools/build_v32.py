# -*- coding: utf-8 -*-
"""v3.2 static site builder.

Reads the three content repos, assigns records to century sites, renders
11 sites in Chinese and English, and writes workspace/release/<site>/.
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sitekit as K  # noqa: E402
import home_daily as HD  # noqa: E402

ROOT = K.ROOT
RELEASE = ROOT / "workspace" / "release"
DATA = ROOT / "workspace" / "data"
PAINT = ROOT / "repos" / "painting-history-and-craft"
PHOTO = ROOT / "repos" / "photography-history-and-craft"
AI = ROOT / "repos" / "ai-image-generation-guide"
CORE = ROOT / "repos" / "core"
LEGACY_MOVEMENT = ROOT / "repos" / "photo" / "history" / "movement"

RECORD_SITES = ("pre19century", "19century", "20century", "21century", "aiera")
CONTENT_SITES = ("main", "paint", "painting", "photo", "photography", "ai")
SITE_TITLES = {
    "paint": ("绘画史", "Painting History"),
    "painting": ("学习绘画", "Learn Painting"),
    "photo": ("摄影史", "Photography History"),
    "photography": ("学习摄影", "Learn Photography"),
    "ai": ("AI 画图", "AI Images"),
}
TYPE_LABELS = {
    "chapters": ("章节", "Chapters"),
    "movements": ("流派", "Movements"),
    "artists": ("艺术家", "Artists"),
    "periods": ("时期", "Periods"),
    "regions": ("地域", "Regions"),
    "trails": ("路线", "Trails"),
    "techniques": ("技法", "Techniques"),
    "readings": ("阅读", "Readings"),
    "dialogues": ("对话", "Dialogues"),
    "eras": ("时代", "Eras"),
    "photographers": ("摄影家", "Photographers"),
    "exhibitions": ("展览", "Exhibitions"),
    "themes": ("主题", "Themes"),
    "processes": ("工艺", "Processes"),
    "glossary": ("术语", "Glossary"),
    "exercises": ("练习", "Exercises"),
    "materials": ("材料", "Materials"),
    "conservation": ("修复", "Conservation"),
    "looking": ("观看", "Looking"),
    "gear": ("器材", "Gear"),
    "exposure": ("曝光", "Exposure"),
    "printing": ("印放", "Printing"),
    "color": ("色彩", "Colour"),
    "digital": ("数字", "Digital"),
    "workflow": ("流程", "Workflow"),
}


def load_images():
    for rel in ("workspace/data/preview-images.json", "workspace/preview-images.json"):
        path = ROOT / rel
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    return {}


IMAGES = load_images()


def load_records():
    records = []
    for repo, sub, coll in (
        (PAINT, "paintings", "paintings"),
        (PHOTO, "photos", "photos"),
        (PHOTO, "objects", "objects"),
        (PHOTO, "links", "links"),
        (PHOTO, "stories", "stories"),
    ):
        base = repo / sub
        if not base.exists():
            continue
        for p in base.rglob("*.md"):
            if p.name in ("README.md",):
                continue
            meta, body = K.read_md(p)
            if not meta.get("id"):
                continue
            records.append({"meta": meta, "body": body.strip(), "collection": coll, "path": p})
    return records


def year_of(meta):
    y = meta.get("year")
    if isinstance(y, int):
        return y
    if isinstance(y, str) and y.strip().isdigit():
        return int(y.strip())
    m = re.search(r"\b(1[0-9]{3}|20[0-2][0-9])\b", str(meta.get("date_label") or ""))
    return int(m.group(1)) if m else None


def century_of(meta):
    y = year_of(meta)
    if y is None:
        return "20century"
    if y < 1800:
        return "pre19century"
    if y < 1900:
        return "19century"
    if y < 2000:
        return "20century"
    return "21century"


def record_kind(collection):
    return {"paintings": "painting", "photos": "photo", "objects": "object", "links": "links", "stories": "story"}[collection]


def record_path(rec):
    kind = record_kind(rec["collection"])
    if kind == "links":
        return "/links/%s.html" % rec["meta"]["id"]
    return "/%s/%s.html" % (kind, rec["meta"]["id"])


def image_url(rec, century=None):
    rid = rec["meta"]["id"]
    hit = IMAGES.get(rid)
    if hit:
        cent = hit.get("century") or century
        target = hit["target"].replace("\\", "/")
        marker = "/images/%s/" % cent
        if marker in target:
            rel = target.split(marker, 1)[1]
            return "https://%s.chenhua.net/%s" % (cent, rel), "https://%s.chenhua.net/thumbs/%s" % (cent, rel)
    src = str(rec["meta"].get("image") or "").strip()
    if src.startswith("/") or (src.startswith("https://") and "chenhua.net/" in src):
        return src, ""
    return "", ""
    return "", ""


def clean_title(text, limit=120):
    text = str(text or "").strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def card_html(rec, lang, site_key):
    meta = rec["meta"]
    title = clean_title(K.pick(meta, "title", lang, meta.get("id")))
    year = meta.get("date_label") or year_of(meta) or ""
    image, thumb = image_url(rec, century_of(meta))
    href = K.origin("photo" if rec["collection"] == "links" else century_of(meta)) + K.lang_path(record_path(rec), lang)
    if image:
        img = '<img src="%s" alt="%s" loading="lazy" decoding="async">' % (K.esc(thumb or image), K.esc(title))
    else:
        img = '<span class="card-noimg">%s</span>' % K.esc(title[:1])
    return ('<a class="s-card" href="%s">%s<div class="c"><b>%s</b><span>%s</span></div></a>'
            % (K.esc(href), img, K.esc(title), K.esc(year)))


def page_intro(lang, zh, en):
    return zh if lang == "zh" else en


def write_site(site_key, files):
    base = RELEASE / site_key
    if base.exists():
        import time
        for attempt in range(5):
            try:
                shutil.rmtree(base)
                break
            except PermissionError:
                time.sleep(1 + attempt)
        else:
            raise SystemExit("cannot clean release dir: %s" % base)
    for rel, text in files.items():
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return len(files)


def build_assets(site_key):
    base = RELEASE / site_key / "assets"
    base.mkdir(parents=True, exist_ok=True)
    shutil.copy2(CORE / "assets" / "app.css", base / "app.css")
    shutil.copy2(CORE / "assets" / "site.js", base / "site.js")
    shutil.copy2(CORE / "static" / "static.css", base / "static.css")
    shutil.copy2(CORE / "static" / "history.css", base / "history.css")
    shutil.copy2(CORE / "static" / "home.css", base / "home.css")
    leaf_src = CORE / "leaf"
    leaf_dst = base / "leaf"
    leaf_dst.mkdir(parents=True, exist_ok=True)
    for p in leaf_src.glob("*.svg"):
        shutil.copy2(p, leaf_dst / p.name)
    diag_src = CORE / "static" / "diagrams"
    if diag_src.exists():
        diag_dst = base / "diagrams"
        diag_dst.mkdir(parents=True, exist_ok=True)
        for p in diag_src.glob("*.svg"):
            shutil.copy2(p, diag_dst / p.name)
    if (CORE / "assets" / "hero-venus.jpg").exists():
        shutil.copy2(CORE / "assets" / "hero-venus.jpg", base / "hero-venus.jpg")
    if site_key in ("ai", "aiera"):
        img_src = ROOT / "repos" / site_key / "assets" / "img"
        if img_src.exists():
            shutil.copytree(img_src, base / "img", dirs_exist_ok=True)


def legal_body(lang):
    if lang == "en":
        return ("<h1 class='s-title'>Disclaimer</h1><section class='s-note'>"
                "<p>Frame &amp; Grain is a non-commercial index of historical images. "
                "Rights belong to the source institutions and rights holders. "
                "We do not sell images. Takedown requests are handled through the contact on chenhua.net.</p></section>")
    return ("<h1 class='s-title'>免责条款</h1><section class='s-note'>"
            "<p>尘画是非商业性的历史影像索引项目。影像权利归来源机构与权利人所有；"
            "本站不出售图片。下架与更正请求请通过 chenhua.net 公布的联系方式提出。</p></section>")


def build_legal(site_key, files):
    for lang in ("zh", "en"):
        path = "/legal/"
        title = "免责条款" if lang == "zh" else "Disclaimer"
        desc = "尘画免责条款与权利说明" if lang == "zh" else "Disclaimer and rights"
        body = "<main class='s-main'>" + legal_body(lang) + "</main>"
        files[K.lang_path(path, lang).lstrip("/") + "index.html"] = K.page(site_key, lang, path, title, desc, body)


def build_404(site_key, files):
    html = """<!doctype html><html lang="zh-CN" data-theme="dark"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>404 · 尘画</title>
<link rel="stylesheet" href="/assets/app.css?v=%s"><link rel="stylesheet" href="/assets/static.css?v=%s">
</head><body class="static-body"><main class="s-main" style="padding:12vh 24px;text-align:center">
<p style="letter-spacing:.2em;color:var(--dim)">404</p>
<h1 class="s-title" id="t">页面不存在</h1><p id="p">站点已重建，请从图片库或搜索进入。</p>
<p><a class="s-btn" href="https://chenhua.net/images/">图片库</a> <a class="s-btn" href="https://chenhua.net/">主站</a></p>
<script>if(location.pathname.indexOf("/en/")===0){document.documentElement.lang="en";document.getElementById("t").textContent="Page not found";document.getElementById("p").textContent="This site has been rebuilt. Please enter through the image library or search."}</script>
</main></body></html>""" % (K.BUILD_ID, K.BUILD_ID)
    files["404.html"] = html


def sitemap(site_key, paths):
    entries = []
    for path in paths:
        for lang in ("zh", "en"):
            loc = K.page_url(site_key, path, lang)
            alt_zh = K.page_url(site_key, path, "zh")
            alt_en = K.page_url(site_key, path, "en")
            entries.append(
                "<url><loc>%s</loc><xhtml:link rel='alternate' hreflang='zh-CN' href='%s'/>"
                "<xhtml:link rel='alternate' hreflang='en' href='%s'/>"
                "<xhtml:link rel='alternate' hreflang='x-default' href='%s'/></url>"
                % (K.esc(loc), K.esc(alt_zh), K.esc(alt_en), K.esc(alt_zh))
            )
    return ('<?xml version="1.0" encoding="UTF-8"?>'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml">%s</urlset>' % "".join(entries))


def finish_site(site_key, files, paths):
    if "/legal/" not in paths:
        paths = list(paths) + ["/legal/"]
    files["robots.txt"] = "User-agent: *\nAllow: /\nSitemap: https://%s/sitemap.xml\n" % K.site_meta(site_key)["domain"]
    files["sitemap.xml"] = sitemap(site_key, paths)
    files[".nojekyll"] = ""
    files["CNAME"] = K.site_meta(site_key)["domain"] + "\n"
    build_legal(site_key, files)
    build_404(site_key, files)
    count = write_site(site_key, files)
    build_assets(site_key)
    return count


# ---------------------------------------------------------------------------
# AI guide and AI image archive
# ---------------------------------------------------------------------------

AI_KICKER = ("方法层", "Method layer")
AI_ARCHIVE_KICKER = ("记录层", "Record layer")
AI_ORDER = {
    "methods": ["prompt-structure", "reading-ai-images", "disclosure", "model-drift"],
    "essays": ["why-aiera", "style-and-consent"],
    "compare": ["prompt-vs-camera"],
    "images": ["light-dust", "dust-glass", "paper-iron", "plaster-brass", "leaf-mirror", "cloth-stone"],
}


def ai_sorted(items, section):
    order = AI_ORDER.get(section, [])
    return sorted(items, key=lambda it: order.index(it["meta"]["id"]) if it["meta"]["id"] in order else 99)


def ai_load(section):
    root = AI / section
    out = []
    if not root.exists():
        return out
    for p in sorted(root.rglob("*.md")):
        meta, body = K.read_md(p)
        if not meta:
            continue
        meta.setdefault("id", p.stem)
        out.append({"meta": meta, "body": body, "path": p})
    return out


def ai_title(meta, lang, fallback=""):
    return K.pick(meta, "title", lang, fallback or meta.get("id", ""))


def ai_dek(meta, lang):
    return K.pick(meta, "dek", lang, "")


def ai_lede(item, lang):
    return ai_dek(item["meta"], lang) or first_para(item["body"], lang) or ai_title(item["meta"], lang)


def ai_card(href, title, desc="", image="", lang="zh"):
    img = ""
    if image:
        img = ('<img src="%s" alt="" loading="lazy" decoding="async" '
               'style="width:100%%;aspect-ratio:4/5;object-fit:cover;border-radius:8px;display:block">' % K.esc(image))
    sub = "<span>%s</span>" % K.esc(desc) if desc else ""
    return ('<a class="s-card" href="%s">%s<div class="c"><b>%s</b>%s</div></a>'
            % (K.esc(href), img, K.esc(title), sub))


def ai_article_cards(section, items, lang):
    cards = []
    for it in items:
        meta = it["meta"]
        path = "/%s/%s.html" % (section, meta["id"])
        cards.append(ai_card(K.lang_path(path, lang), ai_title(meta, lang),
                             ai_dek(meta, lang)))
    return "".join(cards)


def ai_image_href(meta, lang):
    return K.page_url("aiera", "/image/%s.html" % meta["id"], lang)


def ai_recipe_image(meta):
    return "/assets/img/%s.jpg" % (meta.get("image_id") or meta["id"])


def ai_series_href(meta, lang):
    return K.page_url("aiera", "/series/%s.html" % meta["id"], lang)


def ai_meta_rows(meta, lang, series_names=None):
    rows = []
    def add(zh, en, key):
        v = meta.get(key)
        if v in (None, "", []):
            return
        rows.append((zh, en, v))
    add("系列", "Series", "series")
    add("年份", "Year", "year")
    add("模型", "Model", "model")
    add("模型版本", "Model version", "model_version")
    add("尺寸", "Dimensions", "dimensions")
    add("输出尺寸", "Output size", "size")
    add("生成日期", "Generated", "created")
    add("许可", "Licence", "license")
    add("可复现性", "Reproducibility", "reproducibility")
    add("权利状态", "Rights", "rights_status")
    out = []
    for zh, en, v in rows:
        if zh == "系列" and series_names and v in series_names:
            v = series_names[v]
        out.append("<div><b>%s：</b>%s</div>" % (K.esc(zh if lang == "zh" else en), K.esc(str(v))))
    return "".join(out)


def ai_prompt_block(meta, lang):
    p = K.pick(meta, "prompt", lang, "")
    n = K.pick(meta, "negative", lang, "")
    if not p:
        return ""
    neg = ('<p><b>%s</b></p><pre style="white-space:pre-wrap;overflow-wrap:anywhere">%s</pre>'
           % ("负向提示词" if lang == "zh" else "Negative prompt", K.esc(n))) if n else ""
    return ('<div class="s-prompt"><h2>%s</h2>'
            '<pre style="white-space:pre-wrap;overflow-wrap:anywhere">%s</pre>%s</div>'
            % ("提示词" if lang == "zh" else "Prompt", K.esc(p), neg))


def ai_image_jsonld(meta, lang, path):
    data = {
        "@context": "https://schema.org",
        "@type": "ImageObject",
        "name": ai_title(meta, lang),
        "description": K.pick(meta, "alt", lang, "") or ai_title(meta, lang),
        "contentUrl": "https://aiera.chenhua.net" + str(meta.get("image", "")),
        "mainEntityOfPage": K.page_url("aiera", path, lang),
        "datePublished": str(meta.get("created", "")),
        "encodingFormat": "image/jpeg",
        "width": 1024,
        "height": 1280,
        "creator": {"@type": "Organization", "name": "尘画 / Frame & Grain"},
        "creditText": "AI-generated image · Seedream · 尘画",
        "license": "https://creativecommons.org/licenses/by-nc/4.0/",
        "additionalProperty": [
            {"@type": "PropertyValue", "name": "model", "value": str(meta.get("model", ""))},
            {"@type": "PropertyValue", "name": "modelVersion", "value": str(meta.get("model_version", ""))},
            {"@type": "PropertyValue", "name": "disclosure", "value": K.pick(meta, "disclosure", lang, "")},
        ],
    }
    return '<script type="application/ld+json">%s</script>' % json.dumps(data, ensure_ascii=False)


def build_ai_site():
    methods = ai_sorted(ai_load("methods"), "methods")
    essays = ai_sorted(ai_load("essays"), "essays")
    compares = ai_sorted(ai_load("compare"), "compare")
    recipes = ai_sorted(ai_load("recipes"), "images")
    images = ai_sorted(ai_load("images"), "images")
    series = ai_load("series")

    files = {}
    paths = ["/", "/methods/", "/essays/", "/compare/", "/recipes/"]

    for lang in ("zh", "en"):
        title = "AI 画图" if lang == "zh" else "AI Images"
        desc = ("AI 生成图像的方法、配方与声明；生成图与历史记录严格分开。"
                if lang == "zh" else
                "Methods, recipes and disclosure for AI-generated images; generated images are kept apart from historical records.")
        feature = next((x for x in images if x["meta"].get("id") == "light-dust"), images[0] if images else None)
        feature_html = ""
        if feature:
            feature_html = (
                '<figure class="s-hero" style="margin:0 0 28px">'
                '<img src="%s" alt="%s" loading="lazy" decoding="async" style="width:100%%;max-height:420px;object-fit:cover;border-radius:10px">'
                '<figcaption class="s-note">%s · <a href="%s">%s</a></figcaption></figure>'
                % (K.esc(feature["meta"].get("image", "")),
                   K.esc(K.pick(feature["meta"], "alt", lang, "")),
                   K.esc(ai_title(feature["meta"], lang)),
                   K.esc(ai_image_href(feature["meta"], lang)),
                   "查看记录" if lang == "zh" else "View record"))
        stats = ("%d 条影像记录 · %d 份配方 · %d 篇文章" % (len(images), len(recipes), len(methods) + len(essays) + len(compares))
                 if lang == "zh" else
                 "%d image records · %d recipes · %d essays" % (len(images), len(recipes), len(methods) + len(essays) + len(compares)))
        body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                '<p class="s-lede">%s</p>%s'
                '<p class="s-note">%s</p>'
                '<h2>%s</h2><div class="s-grid">%s</div>'
                '<h2>%s</h2><div class="s-grid">%s</div>'
                '<h2>%s</h2><div class="s-grid">%s</div>'
                '<p class="s-note"><a href="https://aiera.chenhua.net/%s">%s</a></p></main>'
                % (AI_KICKER[0 if lang == "zh" else 1], K.esc(title), K.esc(stats), feature_html,
                   K.esc("本页只讲方法与声明；具体影像、提示词与配方在 AI 影像库。" if lang == "zh"
                         else "This site covers methods and disclosure only; images, prompts and recipes live in the AI archive."),
                   "方法" if lang == "zh" else "Methods", ai_article_cards("methods", methods, lang),
                   "配方" if lang == "zh" else "Recipes",
                   "".join(ai_card(K.lang_path("/recipes/%s.html" % it["meta"]["id"], lang),
                                   ai_title(it["meta"], lang).replace(" · 配方", "").replace(" · Recipe", ""),
                                   ai_dek(it["meta"], lang), ai_recipe_image(it["meta"]))
                           for it in recipes),
                   "随笔与比较" if lang == "zh" else "Essays and comparisons",
                   ai_article_cards("essays", essays, lang) + ai_article_cards("compare", compares, lang),
                   "en/" if lang == "en" else "",
                   "进入 AI 影像库" if lang == "zh" else "Enter the AI image archive"))
        files[K.lang_path("/", lang).lstrip("/") + "index.html"] = K.page("ai", lang, "/", title, desc, body)

        for section, items, zh, en in (
                ("methods", methods, "方法", "Methods"),
                ("essays", essays, "随笔", "Essays"),
                ("compare", compares, "比较", "Comparisons"),
                ("recipes", recipes, "配方", "Recipes")):
            cards = []
            for it in items:
                meta = it["meta"]
                path = "/%s/%s.html" % (section, meta["id"])
                cards.append(ai_card(K.lang_path(path, lang), ai_title(meta, lang),
                                     ai_dek(meta, lang), ai_recipe_image(meta) if section == "recipes" else meta.get("image", "")))
            body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                    '<p class="s-lede">%s</p><div class="s-grid">%s</div></main>'
                    % (K.esc(zh if lang == "zh" else en), K.esc(zh if lang == "zh" else en),
                       K.esc("%d 篇" % len(items) if lang == "zh" else "%d items" % len(items)),
                       "".join(cards)))
            files[K.lang_path("/%s/" % section, lang).lstrip("/") + "index.html"] = K.page(
                "ai", lang, "/%s/" % section, "%s · %s" % (title, zh if lang == "zh" else en),
                "%s · %s" % (title, zh if lang == "zh" else en), body)

    for section, items in (("methods", methods), ("essays", essays), ("compare", compares)):
        for it in items:
            meta = it["meta"]
            path = "/%s/%s.html" % (section, meta["id"])
            paths.append(path)
            for lang in ("zh", "en"):
                body = ('<main class="s-main"><div class="s-kicker">%s · %s</div><h1 class="s-title">%s</h1>'
                        '<p class="s-lede">%s</p><section class="s-note">%s</section>'
                        '<p class="s-note"><a href="%s">%s</a></p></main>'
                        % (AI_KICKER[0 if lang == "zh" else 1],
                           K.esc({"methods": "方法", "essays": "随笔", "compare": "比较"}[section] if lang == "zh"
                                 else {"methods": "Method", "essays": "Essay", "compare": "Comparison"}[section]),
                           K.esc(ai_title(meta, lang)), K.esc(ai_dek(meta, lang)),
                           K.md_to_html(K.lang_section(it["body"], lang)),
                           K.esc(K.lang_path("/%s/" % section, lang)),
                           "返回%s" % ("方法" if section == "methods" else "随笔" if section == "essays" else "比较") if lang == "zh"
                           else "Back to %s" % section))
                files[K.lang_path(path, lang).lstrip("/")] = K.page(
                    "ai", lang, path, ai_title(meta, lang), ai_dek(meta, lang), body)

    for it in recipes:
        meta = it["meta"]
        path = "/recipes/%s.html" % meta["id"]
        paths.append(path)
        iid = meta.get("image_id") or meta["id"]
        image = "/assets/img/%s.jpg" % iid
        for lang in ("zh", "en"):
            rows = ai_meta_rows(meta, lang)
            body = ('<main class="s-main"><div class="s-kicker">%s · %s</div><h1 class="s-title">%s</h1>'
                    '<p class="s-lede">%s</p>'
                    '<figure style="margin:0 0 24px"><img src="%s" alt="%s" loading="lazy" decoding="async" '
                    'style="width:100%%;max-height:520px;object-fit:cover;border-radius:10px">'
                    '<figcaption class="s-note">%s</figcaption></figure>'
                    '<section class="s-note">%s</section>'
                    '<section class="s-note">%s</section>'
                    '<section class="s-note">%s</section>'
                    '<p class="s-note"><a href="%s">%s</a> · <a href="%s">%s</a></p></main>'
                    % (AI_KICKER[0 if lang == "zh" else 1], "配方" if lang == "zh" else "Recipe",
                       K.esc(ai_title(meta, lang)), K.esc(ai_lede(it, lang)),
                       K.esc(image), K.esc(ai_title(meta, lang)),
                       K.esc("生成图；不是历史照片。" if lang == "zh" else "Generated image; not a historical photograph."),
                       rows, ai_prompt_block(meta, lang), K.md_to_html(K.lang_section(it["body"], lang)),
                       K.esc(ai_image_href({"id": iid}, lang)),
                       "查看影像记录" if lang == "zh" else "View image record",
                       K.esc(K.lang_path("/recipes/", lang)), "全部配方" if lang == "zh" else "All recipes"))
            files[K.lang_path(path, lang).lstrip("/")] = K.page(
                "ai", lang, path, ai_title(meta, lang), ai_lede(it, lang), body)

    return finish_site("ai", files, paths)


def build_aiera_site():
    images = ai_sorted(ai_load("images"), "images")
    series = ai_load("series")
    files = {}
    paths = ["/", "/records/", "/series/"]

    def image_cards(lang):
        return "".join(
            ai_card(ai_image_href(it["meta"], lang), ai_title(it["meta"], lang),
                    "%s · %s" % (it["meta"].get("year", ""), it["meta"].get("model", "")),
                    it["meta"].get("image", ""))
            for it in images)

    for lang in ("zh", "en"):
        title = "AI 影像库" if lang == "zh" else "AI Image Archive"
        desc = ("AI 生成图像的记录、提示词与配方；与历史照片严格分开。"
                if lang == "zh" else
                "Records, prompts and recipes for AI-generated images, kept strictly apart from historical photographs.")
        count = "%d 条记录 · %d 个系列" % (len(images), len(series)) if lang == "zh" else "%d records · %d series" % (len(images), len(series))
        series_cards = "".join(ai_card(ai_series_href(it["meta"], lang), ai_title(it["meta"], lang),
                                       ai_dek(it["meta"], lang),
                                       "/assets/img/%s.jpg" % it["meta"]["cover"] if it["meta"].get("cover") else "")
                               for it in series)
        body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                '<p class="s-lede">%s</p><p class="s-note">%s</p>'
                '<h2>%s</h2><div class="s-grid">%s</div>'
                '<h2>%s</h2><div class="s-grid">%s</div>'
                '<p class="s-note"><a href="https://ai.chenhua.net/%s">%s</a></p></main>'
                % (AI_ARCHIVE_KICKER[0 if lang == "zh" else 1], K.esc(title), K.esc(count),
                   K.esc("本库只收 AI 生成图像。每张图都有模型、日期、提示词、负向提示词与许可；不进入摄影史或绘画史序列。" if lang == "zh"
                         else "This archive holds AI-generated images only. Each image names its model, date, prompt, negative prompt and licence; none enters the photography or painting history sequences."),
                   "系列" if lang == "zh" else "Series", series_cards,
                   "全部记录" if lang == "zh" else "All records", image_cards(lang),
                   "en/" if lang == "en" else "",
                   "阅读方法与声明" if lang == "zh" else "Read methods and disclosure"))
        files[K.lang_path("/", lang).lstrip("/") + "index.html"] = K.page("aiera", lang, "/", title, desc, body)

        records_body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                        '<p class="s-lede">%s</p><div class="s-grid">%s</div></main>'
                        % ("完整目录" if lang == "zh" else "Full catalogue",
                           K.esc(("AI 影像库目录" if lang == "zh" else "AI image archive catalogue")),
                           K.esc(count), image_cards(lang)))
        files[K.lang_path("/records/", lang).lstrip("/") + "index.html"] = K.page(
            "aiera", lang, "/records/", "%s · %s" % (title, "目录" if lang == "zh" else "catalogue"),
            "%s · %s" % (title, "目录" if lang == "zh" else "catalogue"), records_body)

        series_body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                       '<p class="s-lede">%s</p><div class="s-grid">%s</div></main>'
                       % ("系列" if lang == "zh" else "Series", K.esc("系列" if lang == "zh" else "Series"),
                          K.esc("%d 个系列" % len(series) if lang == "zh" else "%d series" % len(series)),
                          series_cards))
        files[K.lang_path("/series/", lang).lstrip("/") + "index.html"] = K.page(
            "aiera", lang, "/series/", "%s · %s" % (title, "系列" if lang == "zh" else "series"),
            "%s · %s" % (title, "系列" if lang == "zh" else "series"), series_body)

    for it in series:
        meta = it["meta"]
        path = "/series/%s.html" % meta["id"]
        paths.append(path)
        members = [x for x in images if x["meta"].get("series") == meta["id"]]
        for lang in ("zh", "en"):
            cover = ""
            if members:
                cover = ('<figure style="margin:0 0 24px"><img src="%s" alt="%s" loading="lazy" decoding="async" '
                         'style="width:100%%;max-height:480px;object-fit:cover;border-radius:10px"></figure>'
                         % (K.esc(members[0]["meta"].get("image", "")),
                            K.esc(K.pick(members[0]["meta"], "alt", lang, ""))))
            cards = "".join(ai_card(ai_image_href(x["meta"], lang), ai_title(x["meta"], lang),
                                    "%s · %s" % (x["meta"].get("year", ""), x["meta"].get("model", "")),
                                    x["meta"].get("image", "")) for x in members)
            body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                    '<p class="s-lede">%s</p>%s<section class="s-note">%s</section>'
                    '<h2>%s</h2><div class="s-grid">%s</div>'
                    '<p class="s-note"><a href="%s">%s</a></p></main>'
                    % (AI_ARCHIVE_KICKER[0 if lang == "zh" else 1], K.esc(ai_title(meta, lang)),
                       K.esc(ai_dek(meta, lang)), cover,
                       K.md_to_html(K.lang_section(it["body"], lang)),
                       "系列中的记录" if lang == "zh" else "Records in this series", cards,
                       K.esc(K.lang_path("/series/", lang)), "全部系列" if lang == "zh" else "All series"))
            files[K.lang_path(path, lang).lstrip("/")] = K.page(
                "aiera", lang, path, ai_title(meta, lang), ai_dek(meta, lang), body)

    for it in images:
        meta = it["meta"]
        path = "/image/%s.html" % meta["id"]
        paths.append(path)
        series_id = meta.get("series", "")
        for lang in ("zh", "en"):
            series_names = {s["meta"]["id"]: ai_title(s["meta"], lang) for s in series}
            body = ('<main class="s-main"><div class="s-kicker">%s · %s</div><h1 class="s-title">%s</h1>'
                    '<p class="s-lede">%s</p>'
                    '<figure style="margin:0 0 24px"><img src="%s" alt="%s" loading="lazy" decoding="async" '
                    'width="1024" height="1280" style="width:100%%;max-width:820px;border-radius:10px">'
                    '<figcaption class="s-note">%s</figcaption></figure>'
                    '<section class="s-note">%s</section>'
                    '<section class="s-note">%s</section>'
                    '<section class="s-note">%s</section>'
                    '<p class="s-note"><a href="%s">%s</a> · <a href="%s">%s</a> · <a href="%s">%s</a></p></main>'
                    % (AI_ARCHIVE_KICKER[0 if lang == "zh" else 1], "记录" if lang == "zh" else "Record",
                       K.esc(ai_title(meta, lang)), K.esc(ai_lede(it, lang)),
                       K.esc(meta.get("image", "")), K.esc(K.pick(meta, "alt", lang, "")),
                       K.esc(K.pick(meta, "disclosure", lang, "")),
                       ai_meta_rows(meta, lang, series_names),
                       K.md_to_html(K.lang_section(it["body"], lang)),
                       ai_prompt_block(meta, lang),
                       K.esc(ai_series_href({"id": series_id}, lang)) if series_id else K.esc(K.lang_path("/series/", lang)),
                       "所属系列" if lang == "zh" else "Series",
                       K.esc(K.page_url("ai", "/recipes/%s.html" % (meta.get("recipe") or meta["id"]), lang)),
                       "完整配方" if lang == "zh" else "Full recipe",
                       K.esc(K.lang_path("/records/", lang)), "全部记录" if lang == "zh" else "All records"))
            files[K.lang_path(path, lang).lstrip("/")] = K.page(
                "aiera", lang, path, ai_title(meta, lang), ai_lede(it, lang), body,
                extra_head=ai_image_jsonld(meta, lang, path))

    return finish_site("aiera", files, paths)



def record_meta_rows(rec, lang):
    m = rec["meta"]
    rows = []
    def add(label_zh, label_en, value):
        if value in (None, "", []):
            return
        rows.append((label_zh, label_en, value))
    add("作者", "Creator", K.pick(m, "creator", lang))
    add("流派", "Movement", K.pick(m, "movement", lang))
    add("馆藏", "Collection", K.pick(m, "holding", lang))
    add("尺寸", "Dimensions", K.pick(m, "dimensions", lang))
    add("材质", "Medium", K.pick(m, "medium", lang))
    add("来源", "Source", K.pick(m, "source_short", lang) or m.get("source"))
    add("年代", "Date", K.pick(m, "date_label", lang) or year_of(m))
    add("地域", "Region", K.pick(m, "region", lang))
    add("许可", "Licence", m.get("license"))
    add("权利状态", "Rights", m.get("rights_status"))
    return rows


def record_page(rec, lang, all_records):
    meta = rec["meta"]
    century = century_of(meta)
    site_key = "photo" if rec["collection"] == "links" else century
    path = record_path(rec)
    title = clean_title(K.pick(meta, "title", lang, meta["id"]))
    title_en = clean_title(meta.get("title_en") or title)
    desc = K.pick(meta, "date_label", lang) + " · " + K.pick(meta, "creator", lang)
    image, thumb = image_url(rec, century)
    body_text = re.sub(r"!\[[^\]]*\]\([^)]+\)\s*", "", rec["body"]).strip()
    note = body_text if lang == "zh" else ""
    if lang == "en":
        tr = EN_RECORDS.get(meta["id"], {})
        note = tr.get("note") or ""
        if tr.get("title"):
            title = clean_title(tr["title"])
    if note:
        note_html = K.md_to_html(note)
    elif lang == "en":
        note_html = "<p>%s</p>" % K.esc("An English note for this record has not been published yet. The object metadata below is authoritative.")
    else:
        note_html = ""
    fig = ""
    if image:
        fig = ('<figure class="s-figure"><a href="%s" target="_blank" rel="noopener">'
               '<img src="%s" alt="%s" fetchpriority="high" decoding="async"></a>'
               '<figcaption>%s</figcaption></figure>'
               % (K.esc(image), K.esc(thumb or image), K.esc(title),
                  K.esc(" · ".join(str(x) for x in [K.pick(meta, "creator", lang), K.pick(meta, "source_short", lang), meta.get("license")] if x))))
    rows = "".join("<div><b>%s</b>%s</div>" % (K.esc(z if lang == "zh" else e), K.esc(v)) for z, e, v in record_meta_rows(rec, lang))
    actions = []
    if meta.get("page_url"):
        actions.append('<a class="s-btn" href="%s" target="_blank" rel="noopener">%s</a>' % (
            K.esc(meta["page_url"]), "Object page ↗" if lang == "en" else "对象页 ↗"))
    if meta.get("license_url"):
        actions.append('<a class="s-btn" href="%s" target="_blank" rel="noopener">%s</a>' % (
            K.esc(meta["license_url"]), "Licence deed ↗" if lang == "en" else "许可原文 ↗"))
    if meta.get("source_url"):
        actions.append('<a class="s-btn" href="%s" target="_blank" rel="noopener">%s</a>' % (
            K.esc(meta["source_url"]), "Source ↗" if lang == "en" else "来源 ↗"))
    actions.append('<a class="s-btn gold" href="%s">%s</a>' % (
        K.esc(K.origin(site_key) + K.lang_path("/records/" if rec["collection"] != "links" else "/", lang)),
        "Back to the century" if lang == "en" else "返回本世纪"))
    related = [r for r in all_records if r is not rec and r["collection"] == rec["collection"] and century_of(r["meta"]) == century][:4]
    related_html = ""
    if related:
        related_html = ('<section class="s-related"><h2>%s</h2><div class="s-grid">%s</div></section>'
                        % ("同世纪记录" if lang == "zh" else "More from this century",
                           "".join(card_html(r, lang, site_key) for r in related)))
    ld = {
        "@context": "https://schema.org",
        "@type": "VisualArtwork" if rec["collection"] == "paintings" else ("Photograph" if rec["collection"] == "photos" else "CreativeWork"),
        "name": title_en if lang == "en" else title,
        "alternateName": title if lang == "en" else title_en,
        "datePublished": str(meta.get("date_label") or year_of(meta) or ""),
        "creator": K.pick(meta, "creator", "en"),
        "creditText": " · ".join(str(x) for x in [K.pick(meta, "creator", "en"), K.pick(meta, "source_short", "en"), meta.get("license")] if x),
        "license": meta.get("license_url") or meta.get("license"),
        "isPartOf": K.origin(site_key) + "/",
        "inLanguage": ["zh-CN", "en"],
    }
    if image:
        ld["contentUrl"] = image
        ld["thumbnailUrl"] = thumb or image
    extra = '<script type="application/ld+json">%s</script>\n' % json.dumps(ld, ensure_ascii=False)
    kicker = {"paintings": ("绘画记录", "Painting record"), "photos": ("照片记录", "Photograph record"),
              "objects": ("器物记录", "Object record"), "links": ("外链卡", "External link card")}[rec["collection"]]
    body = ('<main class="s-main"><div class="s-kicker">%s · %s</div>'
            '<h1 class="s-title">%s</h1>'
            '<div class="s-sub"><span>%s</span></div>%s'
            '<div class="s-note">%s</div>'
            '<div class="s-meta">%s</div>'
            '<div class="s-actions">%s</div>%s</main>'
            % (kicker[0] if lang == "zh" else kicker[1], K.esc(meta.get("date_label") or year_of(meta) or ""),
               K.esc(title),
               K.esc(" · ".join(str(x) for x in [K.pick(meta, "place", lang), K.pick(meta, "medium", lang)] if x)),
               fig, note_html, rows, "".join(actions), related_html))
    return K.page(site_key, lang, path, title, desc, body, extra, "article", image)


def build_records(records):
    global EN_RECORDS
    EN_RECORDS = {}
    for p in (PAINT / "i18n" / "records.en.json", PHOTO / "i18n" / "records.en.json"):
        if p.exists():
            EN_RECORDS.update(json.loads(p.read_text(encoding="utf-8")))
    counts = {}
    by_site = {s: [] for s in RECORD_SITES}
    for rec in records:
        if rec["collection"] in ("links", "stories"):
            continue
        rec["_century"] = century_of(rec["meta"])
        if rec["_century"] in by_site:
            by_site[rec["_century"]].append(rec)
    for site_key, items in by_site.items():
        files = {}
        paths = ["/", "/records/"]
        items.sort(key=lambda r: (year_of(r["meta"]) or 0, r["meta"]["id"]))
        for lang in ("zh", "en"):
            title = SITE_TITLES.get(site_key, (K.site_meta(site_key)["zh"], K.site_meta(site_key)["en"]))[0 if lang == "zh" else 1]
            desc = ("%s 世纪的绘画、照片与器物记录" if lang == "zh" else "Painting, photograph and object records of the %s century") % site_key.replace("century", "")
            cards = "".join(card_html(r, lang, site_key) for r in items)
            body = ('<main class="s-main"><div class="s-kicker">%s</div>'
                    '<h1 class="s-title">%s</h1><p class="s-lede">%s</p>'
                    '<div class="s-grid">%s</div></main>'
                    % ("记录层" if lang == "zh" else "Record layer", K.esc(title),
                       K.esc("%d 条记录" % len(items) if lang == "zh" else "%d records" % len(items)), cards))
            files[K.lang_path("/", lang).lstrip("/") + "index.html"] = K.page(site_key, lang, "/", title, desc, body)
            # catalog
            groups = {}
            for r in items:
                groups.setdefault(record_kind(r["collection"]), []).append(r)
            parts = []
            for kind in ("painting", "photo", "object"):
                group = groups.get(kind)
                if not group:
                    continue
                parts.append("<h2>%s</h2><div class='s-grid'>%s</div>" % (
                    {"painting": "绘画" if lang == "zh" else "Painting",
                     "photo": "照片" if lang == "zh" else "Photograph",
                     "object": "器物" if lang == "zh" else "Object"}[kind],
                    "".join(card_html(r, lang, site_key) for r in group)))
            body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>%s</main>'
                    % ("完整目录" if lang == "zh" else "Full catalogue",
                       K.esc(title + ("目录" if lang == "zh" else " catalogue")), "".join(parts)))
            files[K.lang_path("/records/", lang).lstrip("/") + "index.html"] = K.page(site_key, lang, "/records/", title, desc, body)
        for r in items:
            for lang in ("zh", "en"):
                path = record_path(r)
                files[K.lang_path(path, lang).lstrip("/")] = record_page(r, lang, items)
                if path not in paths:
                    paths.append(path)
        counts[site_key] = finish_site(site_key, files, paths)
    return counts, by_site


def collection_pages(repo, site_key, section, types, lang_title):
    """Build index + article pages for history/ or craft/ collections."""
    out = []
    for type_key in types:
        d = repo / section / type_key
        if not d.exists():
            continue
        for p in sorted(d.glob("*.md")):
            meta, body = K.read_md(p)
            meta.setdefault("id", p.stem)
            out.append({"type": type_key, "meta": meta, "body": body, "path": p})
    return out


def first_para(body, lang):
    text = K.lang_section(body, lang)
    for line in text.splitlines():
        s = line.strip()
        if s and not s.startswith("#") and not s.startswith("**") and s != "---":
            return s
    return ""


def item_title(meta, lang):
    for key in ("title_" + lang, "name_" + lang, "zh" if lang == "zh" else "en", "title", "name"):
        if meta.get(key):
            return str(meta[key])
    return meta.get("id", "")


def item_years(meta, lang):
    return meta.get("years_" + lang) or meta.get("years") or meta.get("date_label") or meta.get("date") or ""


EN_LABELS = {
    "问题": "Question", "论点": "Thesis", "观看": "Look", "说明": "Note",
    "摘要": "Summary", "特征": "Traits", "小传": "Biography", "导言": "Introduction",
    "结语": "Closing", "背景": "Context", "为什么": "Why", "解读": "Reading",
    "关键词": "Keywords", "主题": "Themes", "步骤": "Steps", "副题": "Subtitle",
    "路线": "Route", "名称": "Name",
}


RECORD_INDEX = {}


def figure_html(fig, lang):
    fig_id = str(fig.get("id") or "")
    kind = fig.get("kind") or "record"
    if kind == "diagram":
        src = fig.get("src") or ""
        caption = fig.get("caption_" + lang) or fig.get("caption_zh") or ""
        tag = "示意图" if lang == "zh" else "Diagram"
        for sep in ("：", ": "):
            if caption.startswith(tag + sep):
                caption = caption[len(tag) + len(sep):].lstrip()
                break
        return ('<figure class="k-figure k-diagram" id="fig-%s"><img src="%s" alt="%s" loading="lazy" decoding="async">'
                '<figcaption><span class="k-diagram-tag">%s</span> %s</figcaption></figure>'
                % (K.esc(fig_id), K.esc(src), K.esc(caption), tag, K.esc(caption)))
    rec = RECORD_INDEX.get(str(fig.get("record") or ""))
    if not rec:
        return ""
    image, thumb = image_url(rec, century_of(rec["meta"]))
    if not image:
        return ""
    caption = fig.get("caption_" + lang) or fig.get("caption_zh") or ""
    credit = fig.get("credit_" + lang) or fig.get("credit") or ""
    record_url = K.origin(century_of(rec["meta"])) + K.lang_path(record_path(rec), lang)
    return ('<figure class="k-figure" id="fig-%s"><a href="%s"><img src="%s" alt="%s" loading="lazy" decoding="async"></a>'
            '<figcaption>%s%s<a class="k-record-link" href="%s">%s</a></figcaption></figure>'
            % (K.esc(fig_id), K.esc(image), K.esc(thumb or image), K.esc(caption), K.esc(caption),
               (" · " + K.esc(credit)) if credit else "", K.esc(record_url),
               "查看记录 ↗" if lang == "zh" else "Record ↗"))


def slugify(text):
    text = re.sub(r"<[^>]+>", "", str(text)).strip().lower()
    text = re.sub(r"[^\w\u4e00-\u9fff]+", "-", text)
    return text.strip("-")[:60] or "section"


def article_page_v33(site_key, lang, section, type_key, item, all_items):
    meta = item["meta"]
    title = item_title(meta, lang)
    body_text = K.lang_section(item["body"], lang)
    figures = {str(f.get("id")): f for f in (meta.get("figures") or [])}

    def token_repl(match):
        return "@@FIG_%s@@" % match.group(1)

    body_text = re.sub(r"\{\{figure:([^}]+)\}\}", token_repl, body_text)
    html_body = K.md_to_html(body_text)
    for fid, fig in figures.items():
        html_body = html_body.replace("@@FIG_%s@@" % fid, figure_html(fig, lang))

    toc = []
    def h2_repl(match):
        tag = match.group(1)
        text = re.sub(r"<[^>]+>", "", match.group(2)).strip()
        anchor = slugify(text)
        toc.append((anchor, text))
        return '<h%s id="%s">%s</h%s>' % (tag, anchor, match.group(2), tag)
    html_body = re.sub(r"<h([23])>(.*?)</h\1>", h2_repl, html_body, flags=re.S)

    facts = meta.get("key_facts") or []
    facts_html = ""
    if facts:
        items = "".join("<li>%s</li>" % K.esc((f.get(lang) or f.get("zh") or "")) for f in facts if isinstance(f, dict))
        facts_html = '<section class="k-facts"><h2>%s</h2><ul>%s</ul></section>' % (
            "关键事实" if lang == "zh" else "Key facts", items)

    toc_html = ""
    if toc:
        toc_html = '<nav class="k-toc" aria-label="%s"><b>%s</b><ol>%s</ol></nav>' % (
            "目录" if lang == "zh" else "Contents", "目录" if lang == "zh" else "Contents",
            "".join('<li><a href="#%s">%s</a></li>' % (K.esc(a), K.esc(t)) for a, t in toc))

    sources = meta.get("sources") or []
    sources_html = ""
    if sources:
        rows = []
        for s in sources:
            label = s.get("title") or s.get("url") or ""
            url = s.get("url") or ""
            rows.append('<li><a href="%s" rel="noopener" target="_blank">%s</a></li>' % (K.esc(url), K.esc(label)))
        sources_html = '<section class="k-sources"><h2>%s</h2><ol>%s</ol></section>' % (
            "来源" if lang == "zh" else "Sources", "".join(rows))

    related = meta.get("related") or []
    related_html = ""
    if related:
        links = []
        for r in related:
            rid = r.get("id")
            rtype = r.get("type")
            if rtype == "record":
                rec = RECORD_INDEX.get(rid)
                if not rec:
                    continue
                href = K.origin(century_of(rec["meta"])) + K.lang_path(record_path(rec), lang)
                label = K.pick(rec["meta"], "title", lang, rid)
            else:
                href = K.lang_path("/%s/%s/%s.html" % (section, rtype, rid), lang)
                label = r.get("title") or rid
            links.append('<a class="s-card" href="%s"><div class="c"><b>%s</b></div></a>' % (K.esc(href), K.esc(label)))
        if links:
            related_html = '<section class="k-related"><h2>%s</h2><div class="s-grid">%s</div></section>' % (
                "相关阅读" if lang == "zh" else "Related", "".join(links))

    path = "/%s/%s/%s.html" % (section, type_key, meta.get("id"))
    type_label = TYPE_LABELS.get(type_key, (type_key, type_key))[0 if lang == "zh" else 1]
    section_label = ("历史" if lang == "zh" else "History") if section == "history" else ("技艺" if lang == "zh" else "Craft")
    dek = meta.get("dek_" + lang) or meta.get("dek_zh") or ""
    hero = ""
    hero_id = meta.get("hero")
    if hero_id and hero_id in RECORD_INDEX:
        hero = figure_html({"id": "hero", "record": hero_id,
                            "caption_zh": meta.get("hero_caption_zh", ""),
                            "caption_en": meta.get("hero_caption_en", ""),
                            "credit": meta.get("hero_credit_" + lang) or meta.get("hero_credit", "")}, lang)
    body = ('<main class="s-main k-article">'
            '<div class="s-kicker">%s · %s</div><h1 class="s-title">%s</h1>'
            '<p class="k-dek">%s</p>%s'
            '<div class="k-layout">%s<div class="k-body">%s%s%s%s</div></div></main>'
            % (section_label, K.esc(type_label), K.esc(title), K.esc(dek), hero,
               toc_html, facts_html, html_body, sources_html, related_html))
    desc = meta.get("dek_" + lang) or meta.get("dek_zh") or first_para(item["body"], lang) or title
    return K.page(site_key, lang, path, title, desc, body)


def article_page(site_key, lang, section, type_key, item, all_items):
    meta = item["meta"]
    if meta.get("tier") and meta.get("figures"):
        return article_page_v33(site_key, lang, section, type_key, item, all_items)
    title = item_title(meta, lang)
    body_text = K.lang_section(item["body"], lang)
    if lang == "en":
        for zh, en in EN_LABELS.items():
            body_text = body_text.replace("**" + zh + "**", "**" + en + "**")
    html_body = K.md_to_html(body_text)
    if not html_body and lang == "en":
        html_body = "<p>This page is being translated. The Chinese original is available at the Chinese URL.</p>"
    path = "/%s/%s/%s.html" % (section, type_key, meta.get("id"))
    years = item_years(meta, lang)
    type_label = TYPE_LABELS.get(type_key, (type_key, type_key))[0 if lang == "zh" else 1]
    section_label = ("历史" if lang == "zh" else "History") if section == "history" else ("技艺" if lang == "zh" else "Craft")
    body = ('<main class="s-main"><div class="s-kicker">%s · %s</div><h1 class="s-title">%s</h1>'
            '<div class="s-sub">%s</div><div class="s-note">%s</div></main>'
            % (section_label, K.esc(type_label), K.esc(title), K.esc(years), html_body))
    return K.page(site_key, lang, path, title, first_para(item["body"], lang) or title, body)


def century_cards(lang):
    out = []
    for key in ("pre19century", "19century", "20century", "21century", "aiera"):
        meta = K.site_meta(key)
        out.append('<a class="s-card" href="%s"><div class="c"><b>%s</b><span>%s</span></div></a>'
                   % (K.esc(K.page_url(key, "/", lang)), K.esc(meta["zh"] if lang == "zh" else meta["en"]),
                      K.esc(meta["tagline_zh"] if lang == "zh" else meta["tagline_en"])))
    return ('<h2>%s</h2><div class="s-grid">%s</div>'
            % ("作品记录" if lang == "zh" else "Image records", "".join(out)))


HOME_DESCS = {
    "paint": ("每天一张画，按编辑排期轮换；章节、流派、艺术家与作品目录。",
              "A painting a day on an editorial schedule, plus chapters, movements and artists."),
    "painting": ("每天一种技法，配作品图版与三步要点；从起稿到罩染。",
                 "A technique a day with plates and three steps, from underpainting to glazing."),
    "photo": ("每天一张照片与一段影像档案；时代、摄影家、展览与主题。",
              "A photograph and a dossier a day, plus eras, photographers, exhibitions and themes."),
    "photography": ("每天一道工艺，配示例影像与步骤；从银版到数字传感器。",
                    "A process a day with sample images and steps, from daguerreotype to digital."),
}


def build_home_body(site_key, lang, records):
    if site_key == "paint":
        return HD.home_paint(lang, records, IMAGES)
    if site_key == "painting":
        return HD.home_painting(lang, records, IMAGES, RECORD_INDEX)
    if site_key == "photo":
        return HD.home_photo(lang, records, IMAGES)
    if site_key == "photography":
        return HD.home_photography(lang, records, IMAGES)
    return None


def build_content_site(site_key, repo, section, types, label_zh, label_en, records=None):
    items = collection_pages(repo, site_key, section, types, None)
    files = {}
    paths = ["/", "/%s/" % section]
    label = label_zh if True else label_en
    by_type = {}
    for it in items:
        by_type.setdefault(it["type"], []).append(it)
    for lang in ("zh", "en"):
        title = SITE_TITLES[site_key][0 if lang == "zh" else 1]
        home = build_home_body(site_key, lang, records or []) if records else None
        if home:
            body, og = home
            desc = HOME_DESCS[site_key][0 if lang == "zh" else 1]
            files[K.lang_path("/", lang).lstrip("/") + "index.html"] = K.page(
                site_key, lang, "/", title, desc, body, extra_head=HD.HOME_HEAD, image=og)
            files[K.lang_path("/%s/" % section, lang).lstrip("/") + "index.html"] = K.page(
                site_key, lang, "/%s/" % section, title, title, body, extra_head=HD.HOME_HEAD, image=og)
        else:
            cards = []
            for type_key, group in by_type.items():
                links = []
                for it in group:
                    years = K.esc(item_years(it["meta"], lang))
                    year_html = "<span>%s</span>" % years if years else ""
                    links.append(
                        '<a class="s-card" href="%s"><div class="c"><b>%s</b>%s</div></a>'
                        % (K.esc(K.lang_path("/%s/%s/%s.html" % (section, type_key, it["meta"].get("id")), lang)),
                           K.esc(item_title(it["meta"], lang)), year_html))
                cards.append("<h2>%s</h2><div class='s-grid'>%s</div>" % (
                    K.esc(TYPE_LABELS.get(type_key, (type_key, type_key))[0 if lang == "zh" else 1]), "".join(links)))
            body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                    '<p class="s-lede">%s</p>%s%s</main>'
                    % (K.esc(label_zh if lang == "zh" else label_en), K.esc(title),
                       K.esc("%d 篇" % len(items) if lang == "zh" else "%d articles" % len(items)),
                       "".join(cards), century_cards(lang)))
            files[K.lang_path("/", lang).lstrip("/") + "index.html"] = K.page(site_key, lang, "/", title, first_para("", lang) or title, body)
            files[K.lang_path("/%s/" % section, lang).lstrip("/") + "index.html"] = K.page(site_key, lang, "/%s/" % section, title, title, body)
    for it in items:
        path = "/%s/%s/%s.html" % (section, it["type"], it["meta"].get("id"))
        paths.append(path)
        for lang in ("zh", "en"):
            files[K.lang_path(path, lang).lstrip("/")] = article_page(site_key, lang, section, it["type"], it, items)
    return finish_site(site_key, files, paths)


def build_photo_links(records):
    files = {}
    paths = ["/", "/links/"]
    links = [r for r in records if r["collection"] == "links"]
    for lang in ("zh", "en"):
        title = SITE_TITLES["photo"][0 if lang == "zh" else 1]
        cards = "".join(card_html(r, lang, "photo") for r in links)
        body = ('<main class="s-main"><h1 class="s-title">%s</h1><div class="s-grid">%s</div></main>'
                % (K.esc("外链卡" if lang == "zh" else "External link cards"), cards))
        files[K.lang_path("/links/", lang).lstrip("/") + "index.html"] = K.page("photo", lang, "/links/", title, title, body)
    for r in links:
        path = record_path(r)
        paths.append(path)
        for lang in ("zh", "en"):
            files[K.lang_path(path, lang).lstrip("/")] = record_page(r, lang, links)
    return files, paths


def load_story_en():
    p = PHOTO / "i18n" / "stories.en.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


STORY_EN = {}


def story_image(item_id, records_by_id):
    rec = records_by_id.get(item_id)
    if rec:
        return image_url(rec)
    hit = IMAGES.get(item_id)
    if hit:
        cent = hit["century"]
        rel = hit["target"].replace("\\", "/").split("/images/%s/" % cent, 1)[-1]
        return "https://%s.chenhua.net/%s" % (cent, rel), "https://%s.chenhua.net/thumbs/%s" % (cent, rel)
    return "", ""


def story_page(story, lang, records_by_id):
    meta = story["meta"]
    sid = meta["id"]
    tr = STORY_EN.get(sid, {})
    title = clean_title(tr.get("title") or meta.get("title") or sid)
    subtitle = tr.get("subtitle") or meta.get("subtitle") or ""
    date_label = meta.get("date_label") or meta.get("date") or ""
    place = meta.get("place") or ""
    chapters = meta.get("chapters") or []
    if lang == "en" and tr.get("chapters"):
        en_ch = tr["chapters"]
        if isinstance(en_ch, dict):
            chapters = [
                {"title": en_ch.get(str(i), {}).get("title", ch.get("title", "")),
                 "text": en_ch.get(str(i), {}).get("text", ""),
                 "items": ch.get("items") or []}
                for i, ch in enumerate(chapters)
            ]
    image, thumb = story_image(meta.get("cover"), records_by_id)
    fig = ""
    if image:
        fig = ('<figure class="s-figure"><img src="%s" alt="%s" fetchpriority="high" decoding="async">'
               '<figcaption>%s</figcaption></figure>' % (K.esc(thumb or image), K.esc(title), K.esc(date_label)))
    parts = []
    for ch in chapters:
        items = []
        for item in ch.get("items") or []:
            iid = item.get("id")
            img, th = story_image(iid, records_by_id)
            cap = item.get("caption") or iid
            rec = records_by_id.get(iid)
            href = ""
            if rec and rec["collection"] in ("photos", "paintings", "objects"):
                href = K.origin(century_of(rec["meta"])) + K.lang_path(record_path(rec), lang)
            inner = ('<img src="%s" alt="%s" loading="lazy" decoding="async"><div class="c"><b>%s</b></div>'
                     % (K.esc(th or img), K.esc(cap), K.esc(cap))) if img else ('<div class="c"><b>%s</b></div>' % K.esc(cap))
            items.append('<a class="s-card" href="%s">%s</a>' % (K.esc(href), inner) if href else '<div class="s-card">%s</div>' % inner)
        parts.append('<section class="s-note"><h2>%s</h2><p>%s</p><div class="s-grid">%s</div></section>'
                     % (K.esc(ch.get("title", "")), K.esc(ch.get("text", "")), "".join(items)))
    path = "/stories/%s.html" % sid
    body = ('<main class="s-main"><div class="s-kicker">%s · %s</div><h1 class="s-title">%s</h1>'
            '<div class="s-sub">%s%s</div>%s%s</main>'
            % ("影像档案" if lang == "zh" else "Visual dossier", K.esc(date_label), K.esc(title),
               K.esc(subtitle), (" · " + K.esc(place)) if place else "", fig, "".join(parts)))
    desc = subtitle if len(subtitle) >= 20 else title
    return K.page("photo", lang, path, title, desc, body, og_type="article", image=image)


def build_legacy_movement_pages():
    """Keep the 21 pre-existing /history/movement/<id>/ URLs as full-shell redirects.

    The release audit requires the normal app shell, one H1, canonical and
    hreflang on every page, so a thin redirect is not allowed. These pages are
    noindex, canonical to the legacy URL, and immediately refresh to the current
    movement page.
    """
    if not LEGACY_MOVEMENT.exists():
        return 0
    ids = sorted(p.name for p in LEGACY_MOVEMENT.iterdir() if p.is_dir())
    count = 0
    for mid in ids:
        md = PHOTO / "history" / "movements" / (mid + ".md")
        if not md.exists():
            continue
        meta, _ = K.read_md(md)
        tz = K.pick(meta, "title", "zh", mid)
        te = K.pick(meta, "title", "en", mid)
        for lang in ("zh", "en"):
            legacy = "/history/movement/%s/" % mid
            new = "/history/movements/%s.html" % mid
            target = K.page_url("photo", new, lang)
            title = ("已迁移：%s" if lang == "zh" else "Moved: %s") % (tz if lang == "zh" else te)
            desc = ("本页是旧地址，已迁移到新的摄影史流派页。" if lang == "zh"
                    else "This is the old address; the page has moved to the current photography movement page.")
            lead = ("《%s》现在位于新的流派页。" % tz) if lang == "zh" else ("“%s” now lives at the current movement page." % te)
            more = ("如果没有自动跳转，请点击上面的链接。" if lang == "zh"
                    else "If you are not redirected automatically, use the link above.")
            body = (
                '<main class="s-main"><div class="s-kicker">%s</div>'
                '<h1 class="s-title">%s</h1><p class="s-lede">%s</p>'
                '<p class="s-note"><a href="%s">%s</a></p>'
                '<p class="s-note">%s</p></main>'
                % ("旧地址" if lang == "zh" else "Old address",
                   "已迁移" if lang == "zh" else "This page has moved",
                   lead, target,
                   "前往新页面" if lang == "zh" else "Go to the current page",
                   more)
            )
            extra = ('<meta http-equiv="refresh" content="0;url=%s">'
                     '<meta name="robots" content="noindex,follow">' % K.esc(target))
            html = K.page("photo", lang, legacy, title, desc, body, extra_head=extra)
            rel = legacy.lstrip("/")
            if lang == "en":
                rel = "en/" + rel
            out = RELEASE / "photo" / rel / "index.html"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(html, encoding="utf-8")
            count += 1
    return count


def build_stories(records):
    global STORY_EN
    STORY_EN = load_story_en()
    stories = [r for r in records if r["collection"] == "stories"]
    by_id = {r["meta"]["id"]: r for r in records}
    files = {}
    paths = ["/stories/"]
    for lang in ("zh", "en"):
        cards = []
        for s in sorted(stories, key=lambda r: str(r["meta"].get("date") or ""), reverse=True):
            meta = s["meta"]
            tr = STORY_EN.get(meta["id"], {})
            title = clean_title(tr.get("title") or meta.get("title") or meta["id"])
            img, th = story_image(meta.get("cover"), by_id)
            pic = ('<img src="%s" alt="%s" loading="lazy" decoding="async">' % (K.esc(th or img), K.esc(title))) if img else ""
            cards.append('<a class="s-card" href="%s">%s<div class="c"><b>%s</b><span>%s</span></div></a>'
                         % (K.esc(K.lang_path("/stories/%s.html" % meta["id"], lang)), pic,
                            K.esc(title), K.esc(meta.get("date_label") or meta.get("date") or "")))
        body = ('<main class="s-main"><h1 class="s-title">%s</h1><div class="s-grid">%s</div></main>'
                % ("影像档案" if lang == "zh" else "Visual dossiers", "".join(cards)))
        files[K.lang_path("/stories/", lang).lstrip("/") + "index.html"] = K.page(
            "photo", lang, "/stories/", "影像档案" if lang == "zh" else "Visual dossiers",
            "摄影故事" if lang == "zh" else "Photography stories", body)
    for s in stories:
        path = "/stories/%s.html" % s["meta"]["id"]
        paths.append(path)
        for lang in ("zh", "en"):
            files[K.lang_path(path, lang).lstrip("/")] = story_page(s, lang, by_id)
    return files, paths


def main():
    records = load_records()
    RECORD_INDEX.clear()
    RECORD_INDEX.update({r["meta"]["id"]: r for r in records if r.get("meta", {}).get("id")})
    counts, by_site = build_records(records)
    print("record sites", counts)

    paint_files = build_content_site("paint", PAINT, "history",
                                     ("chapters", "movements", "artists", "periods", "regions", "trails"),
                                     "绘画史", "Painting history", records=records)
    painting_files = build_content_site("painting", PAINT, "craft",
                                        ("techniques", "readings", "dialogues", "exercises", "glossary", "materials", "conservation", "looking"),
                                        "学习绘画", "Learn painting", records=records)
    photo_files = build_content_site("photo", PHOTO, "history",
                                     ("eras", "chapters", "movements", "photographers", "exhibitions", "regions", "trails", "themes"),
                                     "摄影史", "Photography history", records=records)
    photography_files = build_content_site("photography", PHOTO, "craft",
                                           ("processes", "readings", "exercises", "glossary", "gear", "exposure", "printing", "color", "digital", "workflow"),
                                           "学习摄影", "Learn photography", records=records)
    print("content sites", paint_files, painting_files, photo_files, photography_files)

    # photo links and stories are merged into the photo site output
    link_files, link_paths = build_photo_links(records)
    story_files, story_paths = build_stories(records)
    base = RELEASE / "photo"
    for rel, text in list(link_files.items()) + list(story_files.items()):
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    legacy_files = build_legacy_movement_pages()
    print("legacy movement pages", legacy_files)

    # AI guide + AI image archive
    ai_files = build_ai_site()
    aiera_files = build_aiera_site()
    counts["aiera"] = aiera_files
    print("ai sites", ai_files, aiera_files)

    # main portal
    files = {}
    cards = [
        ("paint", "绘画史", "Painting History", "章节、流派、艺术家与作品目录"),
        ("painting", "学习绘画", "Learn Painting", "材料、技法、修复与观看"),
        ("photo", "摄影史", "Photography History", "时代、摄影家、展览与作品目录"),
        ("photography", "学习摄影", "Learn Photography", "工艺、曝光、冲洗与数字工作流"),
        ("ai", "AI 画图", "AI Images", "生成方法、配方与声明"),
    ]
    for lang in ("zh", "en"):
        home = HD.home_main(lang, records, IMAGES)
        if home:
            home_body, home_og = home
            home_desc = ("每天一张画、一张照片与历史上的今天；五个站点从这里进入。"
                         if lang == "zh" else
                         "A painting, a photograph and an on-this-day page every day; five sites from here.")
            files[K.lang_path("/", lang).lstrip("/") + "index.html"] = K.page(
                "main", lang, "/", "尘画" if lang == "zh" else "Frame & Grain",
                home_desc, home_body, extra_head=HD.HOME_HEAD, image=home_og)
        else:
            grid = "".join(
                '<a class="s-card" href="%s"><div class="c"><b>%s</b><span>%s</span></div></a>'
                % (K.esc(K.page_url(key, "/", lang)), K.esc(z if lang == "zh" else e), K.esc(d))
                for key, z, e, d in cards)
            body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                    '<p class="s-lede">%s</p><div class="s-grid">%s</div></main>'
                    % ("尘画" if lang == "zh" else "Frame & Grain",
                       K.esc("尘归尘，画归画" if lang == "zh" else "Image as history"),
                       K.esc("历史影像的索引、叙事与学习方法。" if lang == "zh" else "An index, narrative and learning resource for historical images."),
                       grid))
            files[K.lang_path("/", lang).lstrip("/") + "index.html"] = K.page("main", lang, "/", "尘画" if lang == "zh" else "Frame & Grain",
                                                                              "历史影像索引" if lang == "zh" else "Historical image index", body)
        # images portal
        lib = "".join(
            '<a class="s-card" href="%s"><div class="c"><b>%s</b><span>%s</span></div></a>'
            % (K.esc(K.page_url(k, "/", lang)), K.esc(K.site_meta(k)["zh"] if lang == "zh" else K.site_meta(k)["en"]),
               K.esc("%d 条" % len(by_site[k]) if lang == "zh" else "%d records" % len(by_site[k])))
            for k in RECORD_SITES)
        body = ('<main class="s-main"><h1 class="s-title">%s</h1><div class="s-grid">%s</div></main>'
                % ("图片库" if lang == "zh" else "Image Library", lib))
        files[K.lang_path("/images/", lang).lstrip("/") + "index.html"] = K.page("main", lang, "/images/", "图片库" if lang == "zh" else "Image Library",
                                                                                "按世纪进入记录站" if lang == "zh" else "Enter the record sites by century", body)
    finish_site("main", files, ["/", "/images/"])

    # merge photo links paths into photo sitemap by regenerating
    photo_paths = ["/"] + ["/history/"]
    for it in collection_pages(PHOTO, "photo", "history", ("eras", "chapters", "movements", "photographers", "exhibitions", "regions", "trails", "themes"), None):
        photo_paths.append("/history/%s/%s.html" % (it["type"], it["meta"].get("id")))
    photo_paths += ["/links/"] + [record_path(r) for r in records if r["collection"] == "links"]
    photo_paths += story_paths
    photo_paths.append("/legal/")
    (RELEASE / "photo" / "sitemap.xml").write_text(sitemap("photo", photo_paths), encoding="utf-8")

    report = {"record_sites": counts, "records": len(records)}
    (DATA / "v32-build.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
