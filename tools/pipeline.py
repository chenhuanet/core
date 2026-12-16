# -*- coding: utf-8 -*-
"""管线编排：build → audit_links → audit → gate → sync，任一步失败即停。

audit P3-4：原先这五步靠人工按序执行，漏跑 audit 直接 sync 不会被拦截
（gate 只校验报告存在）。本脚本串联全链路并强制顺序，任一步非零退出即中止。

用法：
    python repos/core/tools/pipeline.py            # 全链路（含 sync 写盘）
    python repos/core/tools/pipeline.py --dry-run  # sync 只打印计划
    python repos/core/tools/pipeline.py --no-sync  # 只到 gate，不 sync
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]          # C:/Users/chenhua/Desktop/chenhua
TOOLS = ROOT / "repos" / "core" / "tools"
WAVES = ROOT / "workspace" / "waves"

# (label, argv, cwd) —— 顺序即管线顺序
STEPS = [
    ("build",   [sys.executable, str(TOOLS / "build_v32.py")],            ROOT),
    ("links",   [sys.executable, str(TOOLS / "audit_links_v32.py")],      ROOT),
    ("audit",   [sys.executable, str(TOOLS / "audit_v32.py")],            ROOT),
    ("course",  [sys.executable, str(TOOLS / "audit_course_v32.py")],     ROOT),
    ("gate",    [sys.executable, str(TOOLS / "audit_gate_v32.py")],       ROOT),
]
SYNC = [sys.executable, str(WAVES / "sync_release_clean.py")]


def run(label, argv, cwd):
    print("\n=== %s ===" % label, flush=True)
    r = subprocess.run(argv, cwd=str(cwd))
    if r.returncode != 0:
        print("!! %s 失败（exit %d），管线中止" % (label, r.returncode), flush=True)
        sys.exit(r.returncode)
    print("== %s OK ==" % label, flush=True)


def main():
    dry = "--dry-run" in sys.argv
    no_sync = "--no-sync" in sys.argv
    for label, argv, cwd in STEPS:
        run(label, argv, cwd)
    if no_sync:
        print("\n--no-sync：跳过 sync，管线结束（gate 已 PASS）", flush=True)
        return
    sync_argv = SYNC + (["--dry-run"] if dry else ["--yes"])
    run("sync" + (" (dry-run)" if dry else ""), sync_argv, ROOT)
    print("\n管线全链路完成。", flush=True)


if __name__ == "__main__":
    main()
