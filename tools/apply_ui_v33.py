# -*- coding: utf-8 -*-
"""Apply the shared UI 3.3 shell to every already-built page.

The content builders are intentionally not re-run here: this script only
replaces the shared header/tabbar/footer-nav chrome and adds the UI stylesheet.
That keeps the 15,835 audited page bodies untouched.
"""
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sitekit as K  # noqa: E402

ROOT = K.ROOT
RELEASE = ROOT / "workspace" / "release"
SITES = list(K.SITE_META.keys())

HEADER_RE = re.compile(r'<header\b[^>]*class="[^"]*\bappbar\b[^"]*"[^>]*>.*?</header>', re.S)
TABBAR_RE = re.compile(r'<nav\b[^>]*class="[^"]*\btabbar\b[^"]*"[^>]*>.*?</nav>', re.S)
FOOTNAV_RE = re.compile(r'<nav\b[^>]*class="[^"]*\bsf-nav\b[^"]*"[^>]*>.*?</nav>', re.S)
SITE_RE = re.compile(r'\bdata-site="([^"]+)"')
LANG_RE = re.compile(r'<html\b[^>]*\bdata-lang="(en|zh)"', re.I)
TITLE_RE = re.compile(r'<title>(.*?)</title>', re.S | re.I)
DESC_RE = re.compile(r'<meta\s+name="description"\s+content="([^"]*)"', re.I | re.S)
MAIN_RE = re.compile(r'<main\b.*?</main>', re.S | re.I)


def page_path(rel, lang):
    rel = rel.replace("\\", "/").lstrip("/")
    if lang == "en" and rel.startswith("en/"):
        rel = rel[3:]
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[:-10]
    return "/" + rel


def add_ui_css(text):
    if "/assets/ui.css" in text:
        return text
    link = '<link rel="stylesheet" href="/assets/ui.css?v=%s">' % K.BUILD_ID
    # Prefer the static.css line so the cascade stays app -> static -> ui.
    pat = re.compile(r'(<link\b[^>]*href="[^"]*assets/static\.css\?v=[^"]*"[^>]*>)', re.I)
    if pat.search(text):
        return pat.sub(lambda m: m.group(1) + "\n" + link, text, count=1)
    pat2 = re.compile(r'(<link\b[^>]*href="[^"]*assets/app\.css\?v=[^"]*"[^>]*>)', re.I)
    if pat2.search(text):
        return pat2.sub(lambda m: m.group(1) + "\n" + link, text, count=1)
    return text.replace("</head>", link + "\n</head>", 1)


def render_404(site, text):
    """Keep the existing 404 copy but give it the shared shell."""
    title = TITLE_RE.search(text)
    desc = DESC_RE.search(text)
    body = MAIN_RE.search(text)
    if not body:
        return text
    title_text = re.split(r"\s*·\s*", title.group(1))[0] if title else "404"
    desc_text = desc.group(1) if desc else "页面不存在"
    return K.page(site, "zh", "/404.html", title_text, desc_text, body.group(0))


def patch_page(site, rel, text):
    if rel == "404.html":
        return render_404(site, text), "404"
    lang_m = LANG_RE.search(text)
    site_m = SITE_RE.search(text)
    if not lang_m or not site_m:
        return text, "skip"
    lang = lang_m.group(1).lower()
    path = page_path(rel, lang)
    header = K.header_block(site, lang, path)
    text2, n_header = HEADER_RE.subn(lambda _m: header, text, count=1)
    tab = '<nav class="tabbar site-tabbar" aria-label="%s">%s</nav>' % (
        "Mobile navigation" if lang == "en" else "移动导航",
        K.tabbar_html(site, lang),
    )
    text2, n_tab = TABBAR_RE.subn(lambda _m: tab, text2, count=1)
    fnav = '<nav class="sf-nav" aria-label="%s">%s</nav>' % (
        "Site navigation" if lang == "en" else "站内导航",
        K.footer_nav_html(site, lang),
    )
    text2, n_fnav = FOOTNAV_RE.subn(lambda _m: fnav, text2, count=1)
    text2 = add_ui_css(text2)
    return text2, "ok" if n_header else "no-header"


def main():
    totals = {"ok": 0, "no-header": 0, "skip": 0, "404": 0, "changed": 0}
    for site in SITES:
        base = RELEASE / site
        src_ui = K.CORE / "assets" / "ui.css"
        dst_ui = base / "assets" / "ui.css"
        dst_ui.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_ui, dst_ui)
        for p in sorted(base.rglob("*.html")):
            rel = p.relative_to(base).as_posix()
            text = p.read_text(encoding="utf-8")
            out, status = patch_page(site, rel, text)
            totals[status] = totals.get(status, 0) + 1
            if out != text:
                p.write_text(out, encoding="utf-8")
                totals["changed"] += 1
        print(site, "ui.css", dst_ui.stat().st_size)
    print(totals)


if __name__ == "__main__":
    main()
