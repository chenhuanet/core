# -*- coding: utf-8 -*-
"""G0 门禁 2.0：课程内容审计（多站可扩展）。

检查项（与《全站内容体系整合总规划》§G0 一致）：
  - frontmatter 必填字段
  - stage/order 连续且唯一
  - prereq / entries / related 可解析
  - 上一课/下一课完整（源数据与 release 渲染页双向核对）
  - 中英配对（双语页与双文章节）
  - 来源数（每课至少 1 条来源）
  - 反复段落、时效词（价格 / 排名 / 当前最新版本）
不设字数阈值。

用法：python repos/core/tools/audit_course_v32.py
输出：workspace/data/v32-course-audit.json
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "workspace" / "data"
RELEASE = ROOT / "workspace" / "release"

PHOTO_REPO = ROOT / "repos" / "photography-history-and-craft"
# 已接入课程层的站点；后续站点接入时在此追加即可。
COURSE_SITES = {
    "ai": {
        "repo": ROOT / "repos" / "ai-image-generation-guide",
        "course": ROOT / "repos" / "ai-image-generation-guide" / "course",
        "release": RELEASE / "ai",
    },
    "photography": {
        "repo": PHOTO_REPO,
        "course": PHOTO_REPO / "craft_course",
        "release": RELEASE / "photography",
    },
    "photo-history": {
        "repo": PHOTO_REPO,
        "course": PHOTO_REPO / "history_course",
        "release": RELEASE / "photo",
    },
    "painting": {
        "repo": ROOT / "repos" / "painting-history-and-craft",
        "course": ROOT / "repos" / "painting-history-and-craft" / "craft_course",
        "release": RELEASE / "painting",
    },
}

REQUIRED_FIELDS = [
    "id", "kind", "stage", "order", "title_zh", "title_en",
    "dek_zh", "dek_en", "objectives_zh", "objectives_en",
    "practice_zh", "practice_en", "checklist_zh", "checklist_en",
    "entries", "date", "license", "license_url",
]
RENDER_MARKERS = ["course-nav", "course-goals", "course-practice", "course-check", "course-refs"]
TIME_PATTERNS = [
    r"[¥￥]\s*\d", r"\$\s*\d", r"\d+\s*元",
    r"最便宜的?(?:工具|平台|模型|显卡|云服务|会员|订阅)",
    r"(?:目前|当前|截至).{0,8}(?:最新版本|排名第|行业第一)",
    r"全网第一", r"排行榜第",
]
TIME_RE = [re.compile(p) for p in TIME_PATTERNS]
FM_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)


def split_frontmatter(text):
    m = FM_RE.match(text)
    if not m:
        return None, text
    try:
        fm = yaml.safe_load(m.group(1))
    except Exception:
        return None, text[m.end():]
    return fm if isinstance(fm, dict) else None, text[m.end():]


def collect_entry_ids(repo):
    """站点内全部非课程词条 id（含 learn 路线页 id）。"""
    ids = set()
    for p in repo.rglob("*.md"):
        if any("course" in part for part in p.parts):
            continue
        try:
            fm, _ = split_frontmatter(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if fm and isinstance(fm.get("id"), str):
            ids.add(fm["id"])
    return ids


def audit_site(site, spec):
    errors = []
    course = spec["course"]
    repo = spec["repo"]
    release = spec["release"]
    files = sorted(course.glob("*.md"))
    lessons = {}
    duplicates = []
    for p in files:
        text = p.read_text(encoding="utf-8")
        fm, body = split_frontmatter(text)
        if fm is None:
            errors.append("frontmatter unreadable: %s" % p.name)
            continue
        if fm.get("kind") != "lesson":
            continue
        lid = str(fm.get("id") or "")
        if not lid:
            errors.append("missing id: %s" % p.name)
            continue
        if lid in lessons:
            duplicates.append(lid)
        if p.stem != lid:
            errors.append("filename/id mismatch: %s (%s)" % (p.name, lid))
        for key in REQUIRED_FIELDS:
            v = fm.get(key)
            if v is None or v == "" or v == [] or v == {}:
                errors.append("%s: missing field %s" % (p.name, key))
        lessons[lid] = {"path": p, "fm": fm, "body": body, "text": text}
    for lid in duplicates:
        errors.append("duplicate lesson id: %s" % lid)

    if not lessons:
        errors.append("no lessons found in %s" % course)

    entry_ids = collect_entry_ids(repo)

    # stage/order 连续唯一
    by_stage = defaultdict(list)
    for lid, rec in lessons.items():
        fm = rec["fm"]
        try:
            st, od = int(fm.get("stage")), int(fm.get("order"))
        except Exception:
            errors.append("%s: stage/order not int" % lid)
            continue
        by_stage[st].append((od, lid))
    ordered = []
    stage_numbers = sorted(by_stage)
    if stage_numbers and stage_numbers != list(range(1, len(stage_numbers) + 1)):
        # 允许 stage 从 0 起？课程阶段按 1..N；发现缺阶段时报告。
        if stage_numbers != list(range(stage_numbers[0], stage_numbers[0] + len(stage_numbers))):
            errors.append("stage numbers not contiguous: %r" % stage_numbers)
    for st in stage_numbers:
        items = sorted(by_stage[st])
        orders = [o for o, _ in items]
        if orders != list(range(1, len(orders) + 1)):
            errors.append("stage %d order not contiguous/unique: %r" % (st, orders))
        for o, lid in items:
            ordered.append({"id": lid, "stage": st, "order": o})
    seq = [x["id"] for x in ordered]

    # prereq / entries / related 可解析；双语、来源、时效、反复段落
    para_map = defaultdict(list)
    for lid, rec in lessons.items():
        fm, body, text = rec["fm"], rec["body"], rec["text"]
        prereq = fm.get("prereq") or []
        if not isinstance(prereq, list):
            prereq = [prereq]
        for q in prereq:
            if q not in lessons:
                errors.append("%s: prereq unresolved %r" % (lid, q))
            if q == lid:
                errors.append("%s: prereq self-reference" % lid)
        entries = fm.get("entries") or []
        if not isinstance(entries, list):
            entries = [entries]
        for e in entries:
            if e not in entry_ids:
                errors.append("%s: entry unresolved %r" % (lid, e))
        related = fm.get("related") or []
        if not isinstance(related, list):
            related = [related]
        for r in related:
            if r not in lessons and r not in entry_ids:
                errors.append("%s: related unresolved %r" % (lid, r))
        if "## 中文" not in body:
            errors.append("%s: missing ## 中文" % lid)
        if "## English" not in body:
            errors.append("%s: missing ## English" % lid)
        src_m = re.search(r"(?:### 来源|^\*\*Sources\*\*)\s*\n(.*?)(?=\n#{1,3}\s|\n\*\*[^*\n]+\*\*\s*\n|\Z)", body, re.S | re.M)
        if not src_m:
            errors.append("%s: missing source section (### 来源 / **Sources**)" % lid)
        else:
            n_src = len([ln for ln in src_m.group(1).splitlines() if ln.strip().startswith("- ")])
            if n_src < 1:
                errors.append("%s: no source entries" % lid)
        for rx in TIME_RE:
            m = rx.search(text)
            if m:
                errors.append("%s: time-sensitive phrasing %r" % (lid, m.group(0)))
        for ln in body.splitlines():
            s = ln.strip()
            if not s or s.startswith("#") or s.startswith("- ") or s.startswith("|"):
                continue
            if len(s) >= 80 and "http" not in s and "（A 级" not in s and "(Grade" not in s:
                para_map[s].append(lid)
    for para, lids in para_map.items():
        uniq = sorted(set(lids))
        if len(uniq) > 1:
            errors.append("repeated paragraph in %s: %s" % (",".join(uniq[:4]), para[:48]))

    # release 渲染页：中英配对、组件标记、上一课/下一课链接
    idx_file = release / "course" / "index.html"
    idx_html = idx_file.read_text(encoding="utf-8") if idx_file.exists() else ""
    if not idx_file.exists():
        errors.append("missing course index: %s" % idx_file)
    for i, lid in enumerate(seq):
        prev_id = seq[i - 1] if i > 0 else None
        next_id = seq[i + 1] if i + 1 < len(seq) else None
        zh = release / "course" / (lid + ".html")
        en = release / "en" / "course" / (lid + ".html")
        if not zh.exists():
            errors.append("%s: missing zh page" % lid)
        else:
            html = zh.read_text(encoding="utf-8")
            for mk in RENDER_MARKERS:
                if ('class="%s' % mk) not in html and (" %s" % mk) not in html:
                    errors.append("%s: zh page missing %s" % (lid, mk))
            if prev_id and prev_id not in html:
                errors.append("%s: zh page missing prev link %s" % (lid, prev_id))
            if next_id and next_id not in html:
                errors.append("%s: zh page missing next link %s" % (lid, next_id))
        if not en.exists():
            errors.append("%s: missing en page" % lid)
        else:
            html = en.read_text(encoding="utf-8")
            for mk in RENDER_MARKERS:
                if ('class="%s' % mk) not in html and (" %s" % mk) not in html:
                    errors.append("%s: en page missing %s" % (lid, mk))
            if prev_id and prev_id not in html:
                errors.append("%s: en page missing prev link %s" % (lid, prev_id))
            if next_id and next_id not in html:
                errors.append("%s: en page missing next link %s" % (lid, next_id))
        if idx_html and lid not in idx_html:
            errors.append("%s: missing from course index" % lid)
    return {
        "lessons": len(lessons),
        "stages": len(stage_numbers),
        "release_zh": str(release / "course"),
        "release_en": str(release / "en" / "course"),
        "errors": errors,
    }


def main():
    report = {"ok": True, "sites": {}, "errors": []}
    for site, spec in COURSE_SITES.items():
        if not spec["course"].exists():
            # 未来站点的课程目录尚未建立：跳过，待对应批次接入后再纳入门禁。
            print("COURSE %s skipped (no course dir yet)" % site)
            continue
        info = audit_site(site, spec)
        report["sites"][site] = info
        if info["errors"]:
            report["ok"] = False
            report["errors"].extend("%s: %s" % (site, e) for e in info["errors"])
        print("COURSE %s lessons=%d stages=%d errors=%d" % (site, info["lessons"], info["stages"], len(info["errors"])))
        for e in info["errors"][:30]:
            print("  -", e)
    print("COURSE_AUDIT_OK", report["ok"])
    out = DATA / "v32-course-audit.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())