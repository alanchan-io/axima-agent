# -*- coding: utf-8 -*-
"""示例 3：从 Python 调用压缩引擎，两种方式
Example 3: Calling the compression engine from Python via two approaches
运行命令 / Run: py examples/python_example.py
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "agent"))
from py_compress import compress as py_compress

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(ROOT, "target", "release", "cli.exe")

MESSAGES = [
    {"role": "system", "content": "你是一个编程助手。", "turn": 0},
    {"role": "user", "content": "我决定用 Rust 实现。", "turn": 1},
    {"role": "user", "content": "最终决定用 B+ 树。", "turn": 2},
    {"role": "user", "content": "记得下周写文档。", "turn": 3},
    {"role": "user", "content": "我们决定先看看方案，但改主意了。", "turn": 4},
]


def via_cli():
    """方式 A：调用 Rust CLI（快，需要编译）"""
    if not os.path.exists(CLI):
        print("[CLI] 未编译，跳过。先运行: cargo build --release --bin cli")
        return
    payload = json.dumps({"messages": MESSAGES, "verify": ["决定用 Rust", "记得下周写文档"]},
                         ensure_ascii=False)
    proc = subprocess.run([CLI], input=payload.encode("utf-8"),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    if proc.returncode == 0:
        result = json.loads(proc.stdout.decode("utf-8"))
        print("=== 方式 A: Rust CLI ===")
        print("摘要:", result["summary"])
        print("验证: %d/%d" % (result["verify"]["kept"], result["verify"]["total"]))
        print("压缩: %.1fx" % result["compression_ratio"])


def via_python():
    """方式 B：直接用 Python 实现（零依赖，任何环境可跑）"""
    result = py_compress(MESSAGES)
    print("\n=== 方式 B: Python 实现 ===")
    print("摘要:", result["summary"])
    print("决定:", result["decisions"])
    print("待办:", result["todos"])
    print("压缩: %.1fx" % result["compression_ratio"])
    print("引擎:", result["engine"])


if __name__ == "__main__":
    via_cli()
    via_python()
