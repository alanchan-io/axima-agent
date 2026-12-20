# -*- coding: utf-8 -*-
"""Axima 全模块测试 / Test all Axima modules

运行所有五个模块的测试，汇总结果。
Run tests for all five modules and summarize results.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))

MODULES = [
    ("axima-wire", "test_wire.py"),
    ("axima-mem", "test_mem.py"),
    ("axima-kit", "test_kit.py"),
    ("axima-evolve", "test_evolve.py"),
    ("axima-flux", "test_flux.py"),
    ("axima-map", "test_map.py"),
    ("axima-guard", "test_guard.py"),
    ("axima-bench", "test_bench.py"),
    ("axima-term", "test_term.py"),
    ("axima-sim", "test_sim.py"),
]

# axima-agent 没有独立测试文件，直接跑三个演示脚本
AGENT_SCRIPTS = ["plan_act.py", "model_router.py", "hooks.py"]


def main():
    print("=" * 60)
    print("Axima 全模块测试 / Axima all-module tests")
    print("=" * 60)
    failed = []

    for module, test_file in MODULES:
        path = os.path.join(ROOT, module, test_file)
        print("\n### %s" % module)
        p = subprocess.run([sys.executable, path], capture_output=True, text=True)
        tail = (p.stdout + p.stderr).strip().split("\n")[-6:]
        print("\n".join("  " + line for line in tail))
        if p.returncode != 0:
            failed.append(module)

    print("\n### axima-agent integration test")
    itest = os.path.join(ROOT, "axima-agent", "integration_test.py")
    p = subprocess.run([sys.executable, itest], capture_output=True, text=True)
    print("\n".join("  " + line for line in (p.stdout + p.stderr).strip().split("\n")[-12:]))
    if p.returncode != 0:
        failed.append("axima-agent/integration")

    print("\n### axima-agent")
    for script in AGENT_SCRIPTS:
        path = os.path.join(ROOT, "axima-agent", script)
        p = subprocess.run([sys.executable, path], capture_output=True, text=True)
        print("  %s: %s" % (script, "OK" if p.returncode == 0 else "FAIL"))
        if p.returncode != 0:
            failed.append("axima-agent/" + script)

    print("\n" + "=" * 60)
    if failed:
        print("失败 / FAILED:", ", ".join(failed))
        sys.exit(1)
    print("[PASS] Axima 全部模块测试通过 / all modules passed")


if __name__ == "__main__":
    main()
