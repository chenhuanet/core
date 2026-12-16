# -*- coding: utf-8 -*-
"""v3.2 gate: reads release audits and the build manifest, fails on any blocking condition."""
import json
import sys
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sitekit as K  # noqa: E402

DATA = K.ROOT / "workspace" / "data"
FAIL = []


def load(name):
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def main():
    audit = load("v32-audit.json")
    links = load("v32-links.json")
    manifest = load("build-manifest.json")
    course = load("v32-course-audit.json")
    for name, obj in (("v32-audit.json", audit), ("v32-links.json", links), ("build-manifest.json", manifest), ("v32-course-audit.json", course)):
        if obj is None:
            FAIL.append("missing " + name)
    # A present-but-empty report is not a pass: audit_v32/audit_links_v32 must
    # have explicitly written ok=true. Missing or false ok is a hard fail.
    if not (audit is not None and audit.get("ok") is True):
        FAIL.append("audit.ok is not true")
    if not (links is not None and links.get("ok") is True):
        FAIL.append("links.ok is not true")
    if not (course is not None and course.get("ok") is True):
        FAIL.append("course.ok is not true")
    if course and course.get("errors"):
        for err in course["errors"][:20]:
            FAIL.append("course: " + str(err))
    if audit:
        for key in ("bad_counts", "nav_mismatch", "bad_h1", "bad_canonical", "bad_hreflang",
                    "missing_pair", "bad_version", "lang_query", "record_in_content_site", "link_in_record_site"):
            if audit.get(key):
                FAIL.append("audit.%s=%d" % (key, len(audit[key])))
    if links:
        for key in ("broken_links", "broken_images", "asset_hash_mismatch"):
            if links.get(key):
                FAIL.append("links.%s=%d" % (key, len(links[key])))
    if manifest:
        if manifest.get("build_id") != K.BUILD_ID:
            FAIL.append("build_id mismatch")
        if manifest.get("ui_manifest_hash") != __import__("hashlib").sha256((K.CORE / "ui-manifest.json").read_bytes()).hexdigest():
            FAIL.append("ui_manifest_hash mismatch")
        # Expected repo count derived from sites.json instead of a magic 15:
        # 5 record sites + 6 content sites + 3 content repos + core = 15.
        expected_repos = len(K.SITES.get("record_sites", {})) + len(K.SITES.get("content_sites", {})) + 4
        if manifest.get("active_repos") != expected_repos:
            FAIL.append("active_repos != %d (%r)" % (expected_repos, manifest.get("active_repos")))
        if manifest.get("git_repos") != expected_repos:
            FAIL.append("git_repos != %d (%r)" % (expected_repos, manifest.get("git_repos")))
        for site, info in manifest.get("sites", {}).items():
            if not info.get("exists"):
                FAIL.append("site missing: " + site)
    print("GATE", "PASS" if not FAIL else "FAIL")
    for f in FAIL:
        print(" -", f)
    out = DATA / "v32-gate.json"
    out.write_text(json.dumps({"ok": not FAIL, "failures": FAIL}, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())
