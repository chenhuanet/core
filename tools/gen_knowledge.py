# -*- coding: utf-8 -*-
"""v3.3 knowledge page factory.

Takes compact per-page definitions (from wave data modules) and renders
frontmatter v2 + bilingual body + image pack, ready for build_v32.py.

Usage:
  python repos/core/tools/gen_knowledge.py --data workspace/waves/wave_a.py
  python repos/core/tools/gen_knowledge.py --data ... --check
"""
import argparse
import json
import re
import sys
from pathlib import Path

READING_NOTES = [
    "看这类作者页，可以按三步：先扫图注里的年代与馆藏，判断照片当时的用途；再读正文，看设备与曝光条件怎样限制画面；最后对照同栏目其他作者，比较同一时期不同的取景习惯。走完三步，单张照片才会落回具体的工作现场，而不只是“一张老照片”。",
    "这些图版不是作品的“精选”，而是站内记录目前能支持的全部。看的时候不妨留意重复：一个人反复拍同一类对象，往往说明那是他的生计所在，而不是偶然的兴趣；相反，题材忽然散开，常常是委托变了。",
    "照片的年代多由馆藏著录推定，同一作者前后期可能相差几十年；遇到风格突然变化的页面，先查图注年代，再判断这是不是同一个人、同一种用途。著录本身也会出错，图注只能当线索，不能当结论。",
    "如果只打算细看一张，挑画面里有人物、且人物没有看镜头的那张。早期摄影的许多信息不在构图上，而在被拍者站着、等着、准备离开的那几秒里；姿势的僵硬，往往正是曝光时间留下的痕迹。",
]

MOVEMENT_NOTES = [
    "读一个流派，先别急着记年份：看它解决了什么技术问题，又得罪了谁。风格往往只是这些争论留在画面上的痕迹。",
    "流派不是统一风格，而是一群人在某个时刻共享的敌人。看页面时不妨问：他们反对的是什么？谁被排除在这个名字之外？",
    "把图版当作证据之前，先看它们的用途：委托、展览、杂志还是 family album。用途不同，同一时代也会长出完全不同的照片。",
]

import yaml

ROOT = Path(__file__).resolve().parents[3]
PAINT = ROOT / "repos" / "painting-history-and-craft"
PHOTO = ROOT / "repos" / "photography-history-and-craft"
CORE = ROOT / "repos" / "core"
IMAGES = json.loads((ROOT / "workspace/data/preview-images.json").read_text(encoding="utf-8"))


def read_md(p):
    text = Path(p).read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
    if not m:
        return {}, text
    return yaml.safe_load(m.group(1)) or {}, m.group(2)


RECORDS = {}
for repo in (PAINT, PHOTO):
    for sub in ("paintings", "photos", "objects"):
        base = repo / sub
        if not base.exists():
            continue
        for p in base.rglob("*.md"):
            meta, _ = read_md(p)
            rid = meta.get("id")
            if rid:
                RECORDS[rid] = meta

# knowledge page index: id -> (section, column, title_zh, title_en)
INDEX = {}
for repo in (PAINT, PHOTO):
    for section in ("history", "craft"):
        d = repo / section
        if not d.exists():
            continue
        for col in d.iterdir():
            if not col.is_dir():
                continue
            for p in col.glob("*.md"):
                meta, _ = read_md(p)
                if not meta.get("id"):
                    continue
                tz = meta.get("title_zh") or meta.get("name_zh") or meta.get("title") or ""
                te = meta.get("title_en") or meta.get("name_en") or meta.get("title") or ""
                ys = str(meta.get("years") or meta.get("years_zh") or meta.get("date_label") or "")
                INDEX[(section, col.name, meta["id"])] = (tz, te, ys, "paint" if repo == PAINT else "photo")


def has_image(rid):
    return rid in IMAGES


def year_of(meta):
    y = meta.get("year")
    if isinstance(y, int):
        return y
    s = str(meta.get("date_label") or "")
    m = re.search(r"\b(1[0-9]{3}|20[0-2][0-9])\b", s)
    return int(m.group(1)) if m else 0


def pick(meta, base, lang):
    v = meta.get(base + "_" + lang)
    if v in (None, ""):
        v = meta.get(base)
    return v or ""


def clean_title(t):
    t = str(t or "").strip()
    return t if len(t) <= 90 else t[:89] + "…"


def clean_person(name):
    s = str(name or "").strip()
    s = re.sub(r"\s*\([^)]*\)\s*$", "", s)
    s = re.sub(r"\s*（[^）]*）\s*$", "", s)
    return s.strip()


def zh_title(title):
    t = str(title or "").strip().strip("《》")
    if not t:
        return ""
    if re.search(r"[\u4e00-\u9fff]", t):
        return "《%s》" % t
    return "“%s”" % t


def caption_zh(meta):
    creator = clean_person(meta.get("creator"))
    title = zh_title(meta.get("title"))
    date = str(meta.get("date_label") or year_of(meta) or "").strip()
    holding = str(meta.get("holding") or meta.get("source_short") or "").strip()
    bits = [creator, title, date, holding]
    return "，".join(b for b in bits if b) + "。"


def caption_en(meta):
    creator = clean_person(meta.get("creator_en") or meta.get("creator"))
    title = str(meta.get("title_en") or "").strip()
    if not title:
        raw = str(meta.get("title") or "").strip()
        title = raw if not re.search(r"[\u4e00-\u9fff]", raw) else ""
    date = str(meta.get("date_label") or year_of(meta) or "").strip()
    holding = str(meta.get("holding_en") or meta.get("source") or "").strip()
    bits = [creator, title, date, holding]
    return ", ".join(b for b in bits if b) + "."


def credit_of(meta):
    holding = str(meta.get("holding") or meta.get("source_short") or "").strip()
    lic = str(meta.get("license") or "").strip()
    return " · ".join(b for b in (holding, lic) if b)


def figure_entry(fid, rid, period=False):
    meta = RECORDS[rid]
    zh = caption_zh(meta)
    en = caption_en(meta)
    if period:
        zh = "同期图版（非作者作品）：" + zh
        en = "Period reference (not by the subject): " + en
    return {
        "id": fid,
        "kind": "record",
        "record": rid,
        "caption_zh": zh,
        "caption_en": en,
        "credit": credit_of(meta),
    }


def diagram_entry(fid, src, cap_zh, cap_en):
    return {
        "id": fid, "kind": "diagram", "src": src,
        "caption_zh": "示意图：" + cap_zh if not cap_zh.startswith("示意图") else cap_zh,
        "caption_en": "Diagram: " + cap_en if not cap_en.lower().startswith("diagram") else cap_en,
        "credit": "本站绘制 · 示意图" if True else "",
    }


def sources_for(fig_records, extra, need):
    out, seen = [], set()
    for rid in fig_records:
        meta = RECORDS.get(rid) or {}
        url = str(meta.get("page_url") or meta.get("source_url") or "").strip()
        if not url or url in seen:
            continue
        seen.add(url)
        out.append({"title": "馆藏对象页：%s" % clean_title(meta.get("title") or rid), "url": url})
    for title, url in extra:
        if url in seen:
            continue
        seen.add(url)
        out.append({"title": title, "url": url})
    return out[: max(need, 0)] if need else out


def first_year(s):
    m = re.search(r"(\d{4})", str(s or ""))
    return int(m.group(1)) if m else None


def related_auto(section, column, ident, year, extra, site="paint"):
    tag = "photo" if str(site or "").startswith("photo") else "paint"
    out, seen = [], set()

    def add(t, i, title):
        key = (t, i)
        if key in seen or i == ident:
            return
        seen.add(key)
        out.append({"type": t, "id": i, "title": title})

    for t, i, title in extra or []:
        add(t, i, title)
    siblings = []
    for (s, c, i), (tz, te, ys, tg) in INDEX.items():
        if s == section and c == column and i != ident and tg == tag:
            y = first_year(ys)
            dist = abs((y or 0) - (year or 0)) if year and y else 9999
            siblings.append((dist, i, tz or te or i))
    siblings.sort(key=lambda x: (x[0], x[1]))
    for dist, i, tz in siblings[:3]:
        add(column, i, tz)
    # a chapter / other column whose title matches the period keywords
    for (s, c, i), (tz, te, ys, tg) in list(INDEX.items()):
        if s != section or c == column or tg != tag:
            continue
        y = first_year(ys)
        if year and y and abs(y - year) <= 30 and c == "chapters":
            add(c, i, tz or i)
            break
    for dist, i, tz in siblings[3:]:
        if len(out) >= 6:
            break
        add(column, i, tz)
    return out[:8]


def norm(s):
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]", "", str(s or "").lower())


def auto_figures(entry, tier):
    names = entry.get("auto_creator") or []
    if isinstance(names, str):
        names = [names]
    keys = [norm(n) for n in names if n]
    flt = entry.get("auto_filter") or {}
    lo, hi = {"S": (12, 20), "A": (8, 12), "B": (5, 8), "C": (1, 3)}.get(tier, (1, 8))
    want = entry.get("fig_target") or hi - (1 if entry.get("diagrams") else 0)
    hits, ctx = [], []
    ymin, ymax = flt.get("year") or (0, 2100)
    for rid, meta in RECORDS.items():
        if not has_image(rid) or meta.get("collection") not in ("photos", "paintings", "objects"):
            continue
        y = year_of(meta)
        if not (ymin <= y <= ymax):
            continue
        ok = True
        for key, vals in flt.items():
            if key == "year":
                continue
            if key == "collection":
                if meta.get("collection") not in vals:
                    ok = False
                    break
                continue
            v = str(meta.get(key) or "")
            if not any(str(x) in v for x in vals):
                ok = False
                break
        if not ok:
            continue
        c = norm(meta.get("creator"))
        if keys and c and any(k and (k in c or c in k) for k in keys):
            hits.append(rid)
        else:
            ctx.append(rid)
    hits.sort(key=lambda r: (bool(re.search(r"·\s*影像\s*\d+", str(RECORDS[r].get("title") or ""))), year_of(RECORDS[r]), r))
    out = hits[:want]
    if len(out) + len(entry.get("diagrams") or []) < lo:
        y0 = year_of(RECORDS[out[0]]) if out else (ymin + ymax) // 2
        pool = ctx if flt else [r for r in ctx if abs(year_of(RECORDS[r]) - y0) <= 12]
        pool.sort(key=lambda r: (year_of(RECORDS[r]), r))
        for r in pool:
            if r in out:
                continue
            out.append(r)
            if len(out) + len(entry.get("diagrams") or []) >= lo:
                break
    return out, set(hits)


def render(entry, check=False):
    site = entry["site"]
    section = entry.get("section", "history")
    column = entry["column"]
    ident = entry["id"]
    tier = entry["tier"]
    figures = []
    fig_records = []
    auto_res = []
    direct = set()
    if entry.get("auto_creator") or entry.get("auto_filter"):
        auto_res, direct = auto_figures(entry, tier)
        for rid in auto_res:
            fid = rid
            figures.append(figure_entry(fid, rid, period=(rid not in direct)))
            fig_records.append(rid)
    for fid, rid in entry.get("figures") or []:
        if rid not in RECORDS:
            print("  !! %s: missing record %s" % (ident, rid))
            continue
        if not has_image(rid):
            print("  !! %s: record %s has no registered image" % (ident, rid))
            continue
        if rid in fig_records:
            continue
        figures.append(figure_entry(fid, rid))
        fig_records.append(rid)
    ctx_extra = []
    for fid, rid in entry.get("context_figures") or []:
        if rid not in RECORDS:
            print("  !! %s: missing context record %s" % (ident, rid))
            continue
        if not has_image(rid):
            print("  !! %s: context record %s has no registered image" % (ident, rid))
            continue
        if rid in fig_records:
            continue
        figures.append(figure_entry(fid, rid, period=True))
        fig_records.append(rid)
        ctx_extra.append(rid)
    for d in entry.get("diagrams") or []:
        figures.append(diagram_entry(*d))
    if not fig_records:
        raise SystemExit("%s: no usable figures" % ident)
    hero = entry.get("hero") or fig_records[0]
    need_sources = {"S": 6, "A": 4, "B": 3, "C": 2}.get(tier, 2)
    sources = sources_for(fig_records, entry.get("sources_extra") or [], need_sources)
    facts = [{"zh": a, "en": b} for a, b in entry.get("facts") or []]
    year = first_year(entry.get("years")) or year_of(RECORDS[fig_records[0]])
    related = entry.get("related") or related_auto(section, column, ident, year, None, entry.get("site"))

    meta = {
        "id": ident,
        "collection": column,
        "site": site,
        "tier": tier,
        "title_zh": entry["zh"],
        "title_en": entry["en"],
        "dek_zh": entry["dek_zh"],
        "dek_en": entry["dek_en"],
        "years_zh": entry.get("years") or "",
        "years_en": entry.get("years") or "",
        "difficulty": entry.get("difficulty") or ("进阶" if tier in ("S", "A") else "入门"),
        "hero": hero,
        "hero_caption_zh": caption_zh(RECORDS[hero]),
        "hero_caption_en": caption_en(RECORDS[hero]),
        "hero_credit": credit_of(RECORDS[hero]),
        "image_pack": "curation/image-packs/%s/%s.json" % (site, ident),
        "figures": figures,
        "key_facts": facts,
        "sources": sources,
        "related": related,
        "review_status": "ai_pre_review",
        "updated": "2026-12-01",
    }

    zh_parts = [entry["body_zh"].strip()]
    en_parts = [entry["body_en"].strip()]
    used = {hero}
    ctx = [r for r in auto_res if r not in direct] + ctx_extra
    if ctx:
        zh_parts.append("页末另附 %d 张同期图版（非本页作者作品），只作年代与风格参照。" % len(ctx))
        en_parts.append("The last %d plates are period references, not works by the subject of this page." % len(ctx))
    for sec in entry.get("sections") or []:
        title_zh, title_en, text_zh, text_en = sec[:4]
        figs = sec[4] if len(sec) > 4 else []
        zh_parts.append("### %s\n\n%s" % (title_zh, text_zh.strip()))
        en_parts.append("### %s\n\n%s" % (title_en, text_en.strip()))
        for fid in figs:
            zh_parts.append("{{figure:%s}}" % fid)
            en_parts.append("{{figure:%s}}" % fid)
            used.add(fid)
    for f in figures:
        if f["id"] in used:
            continue
        zh_parts.append("{{figure:%s}}" % f["id"])
        en_parts.append("{{figure:%s}}" % f["id"])
    owner = "均著录在本页所讨论的对象名下"
    zh_parts.append("本页图版取自站内记录，题名、年代、馆藏与许可均写在图注中；除标明“同期图版（非本页作者作品）”者外，图版%s。全页共 %d 幅图，来源机构与许可状态见各图注。点击图片可看大图，图注末尾的记录链接可回到世纪站核对原件。" % (owner, len(figures)))
    notes = MOVEMENT_NOTES if column == "movements" else READING_NOTES
    zh_parts.append(notes[sum(ord(c) for c in entry['id']) % len(notes)])
    en_parts.append("All plates on this page come from the site's own records; title, date, holding and licence are given in each caption. Plates are described as catalogued: unless marked as a period reference, a plate is a record relevant to the subject, not necessarily an autograph work by the same author. Click a plate to enlarge it; the record link at the end of each caption leads back to the century site.")

    body = "## 中文\n\n%s\n\n## English\n\n%s\n" % ("\n\n".join(zh_parts), "\n\n".join(en_parts))
    front = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False, width=120)
    text = "---\n%s---\n\n%s" % (front, body)

    if check:
        n = len(figures)
        lo, hi = {"S": (12, 20), "A": (8, 12), "B": (5, 8), "C": (1, 3)}.get(tier, (0, 99))
        flag = "OK " if lo <= n <= hi else "LOW"
        print("%s %-32s %s figs=%d src=%d rel=%d" % (flag, ident, tier, n, len(sources), len(related)))
        for f in figures[:6]:
            if f["kind"] == "record":
                print("     · %s" % str(RECORDS.get(f["record"], {}).get("title"))[:60])
        return text

    repo = PAINT if site in ("paint", "painting") else PHOTO
    out = repo / section / column / ("%s.md" % ident)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    pack = {
        "article": "%s/%s/%s/%s" % (site, section, column, ident),
        "site": site, "tier": tier, "updated": "2026-12-01",
        "figures": [{"id": f["id"], "kind": f["kind"],
                     **({"record": f["record"]} if f["kind"] == "record" else {"src": f["src"]})}
                    for f in figures],
        "gaps": entry.get("gaps") or [],
        "notes": entry.get("notes") or "由 gen_knowledge.py 生成，图版来自站内记录。",
    }
    pp = CORE / "curation" / "image-packs" / site / ("%s.json" % ident)
    pp.parent.mkdir(parents=True, exist_ok=True)
    pp.write_text(json.dumps(pack, ensure_ascii=False, indent=1), encoding="utf-8")
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    ns = {"__file__": args.data}
    data = Path(args.data)
    exec(compile(data.read_text(encoding="utf-8"), str(data), "exec"), ns)
    pages = ns["PAGES"]
    print("pages:", len(pages))
    for entry in pages:
        if args.only and args.only not in entry["id"]:
            continue
        render(entry, check=args.check)


if __name__ == "__main__":
    main()



