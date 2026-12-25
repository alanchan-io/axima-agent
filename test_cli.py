# -*- coding: utf-8 -*-
"""统一 CLI 冒烟测试 / Unified CLI smoke tests

防止合并/迁移目录后 CLI 路径再次失效。只跑只读、离线命令。
Guards against broken CLI paths after repo consolidation. Read-only, offline only.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
CLI = os.path.join(ROOT, "axima_cli.py")

CASES = [
    ["--help"],
    ["tool", "list"],
    ["mem", "stats"],
    ["skill", "stats"],
    ["compress", "--text", "hello"],
    ["compress", "--prune", "--text", "hello"],
    ["agent", "__nonexistent__"],
]


def main():
    passed = 0
    for args in CASES:
        p = subprocess.run(
            [sys.executable, CLI] + args,
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        ok = p.returncode == 0 and bool(p.stdout.strip())
        print("[%s] axima %s" % ("PASS" if ok else "FAIL", " ".join(args)))
        if not ok:
            print((p.stdout + p.stderr).strip()[-500:])
        else:
            passed += 1
    print("[PASS] %d/%d CLI smoke tests" % (passed, len(CASES)))
    if passed != len(CASES):
        sys.exit(1)


if __name__ == "__main__":
    main()
