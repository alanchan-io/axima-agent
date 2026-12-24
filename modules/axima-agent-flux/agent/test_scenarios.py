# -*- coding: utf-8 -*-
"""三种场景真实模型测试 / Real-model test for three scenarios

验证场景提示词在实际模型调用中生效。
Verify that scenario prompts take effect in real model calls.

运行 / Run: py agent/test_scenarios.py
注意：本地模型较慢 / Note: local model is slow
"""
import sys
import time

import ollama

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from scenarios import get_scenario, list_scenarios

MODEL = "qwen3.5:4b"

PROMPTS = {
    "daily": "你好，今天有什么建议？",
    "coding": "如何在 Rust 中实现一个 B+ 树？",
    "office": "帮我写一份会议纪要的开头。",
}


def main():
    print("=== 三种场景真实模型测试 / Three-scenario real model test ===\n")
    for key, name, _ in list_scenarios():
        cfg = get_scenario(key)
        messages = [
            {"role": "system", "content": cfg["system"]},
            {"role": "user", "content": PROMPTS[key], "turn": 1},
        ]
        start = time.time()
        try:
            resp = ollama.chat(
                model=MODEL, messages=messages, think=False,
                options={"temperature": 0.3, "num_predict": 200},
            )
            reply = resp["message"]["content"].strip()
            assert reply, "%s returned empty reply" % key
            elapsed = time.time() - start
            print("[%s / %s] (%.1fs)" % (name, key, elapsed))
            print("  %s\n" % reply[:300].replace("\n", " "))
        except Exception as e:
            raise AssertionError("%s failed: %s" % (key, e))

    print("[PASS] 三种场景均有非空回复 / all scenarios returned non-empty replies")
    print("三种场景测试完成 / Three-scenario test complete")


if __name__ == "__main__":
    main()
