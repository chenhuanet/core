# -*- coding: utf-8 -*-
"""Shared shell, navigation and Markdown helpers for the v3.2 static build.

All pages are generated as single-language HTML. Chinese lives at the site root,
English under /en/. Navigation, footer and tabbar come from ui-manifest.json,
so every site renders exactly the same contract.
"""
import html
import json
import re
from pathlib import Path

try:
    from opencc import OpenCC
    _T2S = OpenCC("t2s")
except Exception:  # keep builds usable on a machine without the optional package
    _T2S = None
    import sys as _sys
    print("WARNING: opencc is not installed; traditional-to-simplified conversion "
          "is disabled (only name fixes apply). Install opencc for full zh normalisation.",
          file=_sys.stderr)

# Mainland-style names for a handful of Hong Kong/Taiwan transliterations that
# character-only conversion leaves untouched.
_NAME_FIX = {
    "艾维斯·皮礼士利": "埃尔维斯·普雷斯利",
    "约翰·甘迺迪": "约翰·肯尼迪",
    "蒙特娄-杜鲁道": "蒙特利尔-特鲁多",
    "波士尼亚": "波斯尼亚",
    "发现号太空梭": "发现号航天飞机",
    "圣多默大学": "圣托马斯大学",
    "法尔肯·史考特": "法尔肯·斯科特",
    "伊利沙伯皇后号": "伊丽莎白皇后号",
    "安托诺夫": "安东诺夫",
    "北岛 (纽西兰)": "北岛（新西兰）",
}


def to_simplified(text):
    """Normalize generated Chinese copy to simplified characters and names."""
    if _T2S is not None:
        text = _T2S.convert(text)
    for old, new in _NAME_FIX.items():
        text = text.replace(old, new)
    return text

ROOT = Path(__file__).resolve().parents[3]
CORE = ROOT / "repos" / "core"
MANIFEST = json.loads((CORE / "ui-manifest.json").read_text(encoding="utf-8"))
SITES = json.loads((ROOT / "workspace" / "sites.json").read_text(encoding="utf-8"))
BUILD_ID = (ROOT / "workspace" / "BUILD_ID").read_text(encoding="utf-8").strip()

NAV = MANIFEST["nav"]
FOOTER = MANIFEST["footer"]
TABBAR = MANIFEST["tabbar"]
SITE_META = MANIFEST["sites"]

SUN = ('<svg class="icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" '
       'stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4'
       'M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>')
MOON = ('<svg class="icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" '
        'stroke-linejoin="round"><path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"/></svg>')
LEAF = ('<img class="leaf-mark brand-mark" src="/assets/leaf/curious.svg" width="30" height="30" '
        'alt="" aria-hidden="true" decoding="async">')
LEAF_BY_SITE = {
    "main": "curious",
    "paint": "proud",
    "painting": "joy",
    "photo": "curious",
    "photography": "surprised",
    "ai": "joy",
    "aiera": "proud",
    "pre19century": "think",
    "19century": "calm",
    "20century": "shy",
    "21century": "sleepy",
}
ICONS = {
    "home": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/><path d="M9 21v-6h6v6"/></svg>',
    "frame": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8" cy="9" r="1.4"/><path d="m21 15-4.5-4.5L7 20"/></svg>',
    "brush": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="m14 4 6 6-8.8 8.8a3 3 0 0 1-4.2 0l-1.8-1.8a3 3 0 0 1 0-4.2L14 4Z"/><path d="m5 19 3-3"/></svg>',
    "camera": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h3l1.5-2h7L17 7h3v12H4z"/><circle cx="12" cy="13" r="3.4"/></svg>',
    "aperture": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="m8.4 3.7 3.5 6.1M3.7 8.4l6.1 3.5M3.7 15.6l6.1-3.5M8.4 20.3l3.5-6.1M15.6 20.3l-3.5-6.1M20.3 15.6l-6.1-3.5M20.3 8.4l-6.1 3.5M15.6 3.7l-3.5 6.1"/></svg>',
    "sparkles": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 1.6 4.4L18 9l-4.4 1.6L12 15l-1.6-4.4L6 9l4.4-1.6L12 3Z"/><path d="m19 15 .8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15Z"/></svg>',
    "images": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.4"/><path d="m21 15-5-5L5 21"/></svg>',
    "compass": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5 5-2Z"/></svg>',
}


def leaf_mark(site_key):
    name = LEAF_BY_SITE.get(site_key, "curious")
    return ('<img class="leaf-mark brand-mark" src="/assets/leaf/%s.svg" width="30" height="30" '
            'alt="" aria-hidden="true" decoding="async">') % name



def esc(value):
    return html.escape(str(value or ""), quote=True)


def site_meta(key):
    return SITE_META.get(key, SITE_META["main"])


def origin(key):
    return "https://" + site_meta(key)["domain"]


def page_url(site_key, path, lang="zh"):
    path = "/" + str(path).lstrip("/")
    if lang == "en":
        path = "/en" + ("/" if path == "/" else path)
    return origin(site_key) + path


def lang_path(path, lang):
    path = "/" + str(path).lstrip("/")
    if lang == "en":
        return "/en" + ("/" if path == "/" else path)
    return path


def counterpart(path, lang):
    """Return the other-language path for a path in the given language."""
    path = "/" + str(path).lstrip("/")
    if lang == "en":
        if path == "/en/" or path == "/en":
            return "/"
        if path.startswith("/en/"):
            return "/" + path[4:]
        return path
    return "/en" + ("/" if path == "/" else path)


def nav_href(item, lang):
    url = item["url"]
    if item["key"] == "directory":
        return url
    from urllib.parse import urlsplit, urlunsplit
    parts = urlsplit(url)
    path = parts.path or "/"
    if lang == "en":
        path = "/en" + ("/" if path == "/" else path)
    return urlunsplit((parts.scheme, parts.netloc, path, "", ""))


def _active_key(site_key, path=""):
    p = path or "/"
    if site_key == "main" and (p.startswith("/images/") or p.startswith("/en/images/") or p in ("/images", "/en/images")):
        return "images"
    return "images" if site_key in ("pre19century", "19century", "20century", "21century", "aiera") else site_key


def nav_html(site_key, lang, path=""):
    active = _active_key(site_key, path)
    out = []
    for item in NAV:
        label = item["en"] if lang == "en" else item["zh"]
        on = item["key"] == active
        cls = ' class="on"' if on else ""
        aria = ' aria-current="page"' if on else ""
        out.append('<a href="%s"%s%s>%s</a>' % (esc(nav_href(item, lang)), cls, aria, esc(label)))
    return "".join(out)


def footer_nav_html(site_key, lang, path=""):
    active = _active_key(site_key, path)
    out = []
    for item in FOOTER:
        label = item["en"] if lang == "en" else item["zh"]
        on = item["key"] == active
        cls = ' class="on"' if on else ""
        aria = ' aria-current="page"' if on else ""
        out.append('<a href="%s"%s%s>%s</a>' % (esc(nav_href(item, lang)), cls, aria, esc(label)))
    return "".join(out)


def _tab_icon(name):
    return '<span class="tab-ico" aria-hidden="true">%s</span>' % ICONS.get(name, ICONS["compass"])


def tabbar_html(site_key, lang, path=""):
    active = _active_key(site_key, path)
    out = []
    for item in TABBAR:
        label = item["en"] if lang == "en" else item["zh"]
        on = item["key"] == active
        cls = ' class="tab on"' if on else ' class="tab"'
        aria = ' aria-current="page"' if on else ""
        out.append('<a href="%s"%s%s>%s<span class="tab-label">%s</span></a>'
                   % (esc(nav_href(item, lang)), cls, aria, _tab_icon(item.get("icon", "compass")), esc(label)))
    return "".join(out)


def head_html(site_key, lang, path, title, description, extra_head="", og_type="website", image=""):
    meta = site_meta(site_key)
    site_name = meta["en"] if lang == "en" else meta["zh"]
    description = (description or "").strip()
    if len(description) < 20:
        tail = ("尘画历史影像与视觉资料索引" if lang == "zh"
                else "An index of historical images and visual culture")
        description = (description + " · " if description else "") + tail
    canonical = page_url(site_key, path, lang)
    zh_url = page_url(site_key, path, "zh")
    en_url = page_url(site_key, path, "en")
    html_lang = "en" if lang == "en" else "zh-CN"
    full_title = title if title.endswith(site_name) else "%s · %s" % (title, site_name)
    og_image = ""
    if image:
        og_image = ('<meta property="og:image" content="%s">\n'
                    '<meta name="twitter:image" content="%s">\n') % (esc(image), esc(image))
    # preconnect to the four most frequent image domains (audit P2-6):
    # the century sites whose record photos appear on every homepage.
    preconnect = "".join('<link rel="preconnect" href="https://%s.chenhua.net">\n' % d
                         for d in ("19century", "20century", "21century", "pre19century"))
    twitter_card = '<meta name="twitter:card" content="summary_large_image">\n' if image else ""
    return """<!doctype html>
<html lang="%s" data-theme="dark" data-lang="%s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#0d0c0b">
<title>%s</title>
<meta name="description" content="%s">
<link rel="canonical" href="%s">
<link rel="alternate" hreflang="zh-CN" href="%s">
<link rel="alternate" hreflang="en" href="%s">
<link rel="alternate" hreflang="x-default" href="%s">
<link rel="icon" type="image/svg+xml" href="/assets/leaf/favicon.svg">
<meta property="og:type" content="%s">
<meta property="og:title" content="%s">
<meta property="og:description" content="%s">
<meta property="og:url" content="%s">
<meta property="og:locale" content="%s">
<meta property="og:locale:alternate" content="%s">
%s%s%s<script>(function(){try{var t=localStorage.getItem("chenhua-theme")||"";if(t!=="light"&&t!=="dark"){var m=document.cookie.match(/(?:^|; )chenhua-theme=([^;]*)/);t=m?decodeURIComponent(m[1]):""}if(t!=="light"&&t!=="dark")t=window.matchMedia&&window.matchMedia("(prefers-color-scheme: light)").matches?"light":"dark";document.documentElement.setAttribute("data-theme",t)}catch(e){}})();</script>
%s<link rel="stylesheet" href="/assets/app.css?v=%s">
<link rel="stylesheet" href="/assets/static.css?v=%s">
<link rel="stylesheet" href="/assets/ui.css?v=%s">
</head>
<body class="static-body" data-site="%s" data-lang="%s">
<a class="skip" href="#main">%s</a>
""" % (
        html_lang, "en" if lang == "en" else "zh",
        esc(full_title), esc(description), esc(canonical), esc(zh_url), esc(en_url), esc(zh_url),
        og_type, esc(full_title), esc(description), esc(canonical),
        "en_US" if lang == "en" else "zh_CN", "zh_CN" if lang == "en" else "en_US",
        og_image, preconnect, twitter_card, extra_head,
        BUILD_ID, BUILD_ID, BUILD_ID, esc(site_key), "en" if lang == "en" else "zh",
        "Skip to content" if lang == "en" else "跳到主内容",
    )


def header_block(site_key, lang, path):
    meta = site_meta(site_key)
    tagline = meta["tagline_en"] if lang == "en" else meta["tagline_zh"]
    other = counterpart(path, lang)
    lang_label = "中文" if lang == "en" else "EN"
    lang_aria = "Switch to Chinese" if lang == "en" else "切换到英文"
    home = origin(site_key) + ("/en/" if lang == "en" else "/")
    return """<header class="appbar s-appbar">
<a class="brand" href="%s" aria-label="%s">%s<span class="wm"><span class="wm-lite">出</span><span class="wm-strong">尘</span><span class="wm-lite">入</span><span class="wm-strong">画</span></span><span class="wm-en">Frame &amp; Grain</span><span class="sub">%s</span></a>
<nav class="desknav" aria-label="%s">%s</nav>
<div class="right">
<a class="langbtn" href="%s" data-lang-link aria-label="%s" title="%s"><span class="langbtn-txt">%s</span></a>
<button class="iconbtn themebtn" type="button" data-themebtn aria-label="%s" title="%s">%s%s</button>
</div>
</header>""" % (
        esc(home), esc(meta["en"] if lang == "en" else meta["zh"]), leaf_mark(site_key), esc(tagline),
        "Site navigation" if lang == "en" else "站内导航",
        nav_html(site_key, lang, path),
        esc(other), esc(lang_aria), esc(lang_aria), esc(lang_label),
        "Switch theme" if lang == "en" else "切换明暗",
        "Switch theme" if lang == "en" else "切换明暗", SUN, MOON,
    )


def header_html(site_key, lang, path):
    return '<div class="s-shell">\n%s\n' % header_block(site_key, lang, path)


def footer_html(site_key, lang, path=""):
    year = "2026"
    brand = "Frame &amp; Grain" if lang == "en" else "尘画"
    legal = "/en/legal/" if lang == "en" else "/legal/"
    return """<footer class="site-foot">
<div class="sf-left">© %s %s · <a href="https://chenhua.net">chenhua.net</a></div>
<nav class="sf-nav" aria-label="%s">%s</nav>
<div class="sf-right"><a href="%s">%s</a></div>
</footer>
<nav class="tabbar site-tabbar" aria-label="%s">%s</nav>
</div>
<script src="/assets/site.js?v=%s"></script>
</body></html>
""" % (
        year, brand,
        "Site navigation" if lang == "en" else "站内导航",
        footer_nav_html(site_key, lang, path),
        legal, "Disclaimer" if lang == "en" else "免责条款",
        "Mobile navigation" if lang == "en" else "移动导航",
        tabbar_html(site_key, lang, path), BUILD_ID,
    )


def page(site_key, lang, path, title, description, body, extra_head="", og_type="website", image=""):
    return to_simplified(head_html(site_key, lang, path, title, description, extra_head, og_type, image)
                         + header_html(site_key, lang, path)
                         + body
                         + footer_html(site_key, lang, path))


INLINE_BOLD = re.compile(r"\*\*(.+?)\*\*")


def inline_md(text):
    text = esc(text)
    text = INLINE_BOLD.sub(r"<strong>\1</strong>", text)
    # [text](url) links
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)",
                  r'<a href="\2" rel="noopener">\1</a>', text)
    return text


def _table_row(line):
    s = line.strip()
    if not s.startswith("|"):
        return None
    return [c.strip() for c in s.strip("|").split("|")]


def _is_sep_row(line):
    return bool(line.strip().startswith("|")) and bool(re.fullmatch(r"\|(\s*:?-{2,}:?\s*\|)+", line.strip()))


def md_to_html(text):
    """Small Markdown subset: headings, paragraphs, bullets, tables, bold, links, rules."""
    lines = str(text or "").replace("\r\n", "\n").split("\n")
    out = []
    bullet = False
    para = []

    def flush_para():
        nonlocal para
        if para:
            out.append("<p>%s</p>" % inline_md(" ".join(para).strip()))
            para = []

    def close_bullet():
        nonlocal bullet
        if bullet:
            out.append("</ul>")
            bullet = False

    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        s = line.strip()
        if not s:
            flush_para()
            close_bullet()
            i += 1
            continue
        if s.startswith("### "):
            flush_para(); close_bullet()
            out.append("<h3>%s</h3>" % inline_md(s[4:]))
            i += 1
            continue
        if s.startswith("## "):
            flush_para(); close_bullet()
            out.append("<h2>%s</h2>" % inline_md(s[3:]))
            i += 1
            continue
        if s.startswith("# "):
            flush_para(); close_bullet()
            out.append("<h1>%s</h1>" % inline_md(s[2:]))
            i += 1
            continue
        if s.startswith("- "):
            flush_para()
            if not bullet:
                out.append("<ul>")
                bullet = True
            out.append("<li>%s</li>" % inline_md(s[2:]))
            i += 1
            continue
        if s.startswith("|") and i + 1 < len(lines) and _is_sep_row(lines[i + 1]):
            flush_para(); close_bullet()
            header = _table_row(line)
            sep = _table_row(lines[i + 1])
            aligns = []
            for c in sep:
                left, right = c.startswith(":"), c.endswith(":")
                aligns.append("center" if left and right else "right" if right else "left" if left else "")
            i += 2
            body_rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row = _table_row(lines[i])
                if row:
                    body_rows.append(row)
                i += 1
            thead = "".join("<th%s>%s</th>" % (
                ' style="text-align:%s"' % aligns[j] if j < len(aligns) and aligns[j] else "",
                inline_md(c)) for j, c in enumerate(header))
            tbody = ""
            for row in body_rows:
                cells = "".join("<td%s>%s</td>" % (
                    ' style="text-align:%s"' % aligns[j] if j < len(aligns) and aligns[j] else "",
                    inline_md(c)) for j, c in enumerate(row))
                tbody += "<tr>%s</tr>" % cells
            out.append('<table class="s-table"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>' % (thead, tbody))
            continue
        if s.strip() == "---":
            flush_para(); close_bullet()
            i += 1
            continue
        para.append(s)
        i += 1
    flush_para()
    close_bullet()
    return "".join(out)


def lang_section(body, lang):
    """Split a migrated Markdown body into its zh or en half."""
    if "## English" in body:
        zh, en = body.split("## English", 1)
        zh = zh.replace("## 中文", "", 1)
        return en if lang == "en" else zh
    return body if lang == "zh" else ""


def read_md(path):
    import yaml
    text = Path(path).read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
    if text.startswith("---\n") and "\n---" in text[4:]:
        fm, body = text[4:].split("\n---", 1)
        return yaml.safe_load(fm) or {}, body.lstrip("\n")
    return {}, text


def pick(meta, base, lang, default=""):
    value = meta.get(base + "_" + lang)
    if value in (None, ""):
        value = meta.get(base)
    if value in (None, ""):
        value = default
    return value


# ---------------------------------------------------------------------------
# Shared record helpers (single implementation, used by both the homepage
# card links in home_daily and the record pages in build_v32). Duplicating
# these would let the two call sites drift apart and link a record to the
# wrong century site.
# ---------------------------------------------------------------------------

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


def load_en_records(paint, photo):
    """Load i18n record translations from both content repos (PAINT->PHOTO).

    Homepage cards and record pages must share one snapshot, otherwise a
    loader change on either side diverges zh/en metadata.
    """
    out = {}
    for p in (paint / "i18n" / "records.en.json", photo / "i18n" / "records.en.json"):
        try:
            out.update(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return out
