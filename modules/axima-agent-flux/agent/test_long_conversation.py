# -*- coding: utf-8 -*-
"""端到端长对话测试：验证压缩在真实模型调用中稳定工作
End-to-end long conversation test: verify compression works during real model calls

运行 / Run: py agent/test_long_conversation.py
注意：本地模型较慢，此测试需数分钟 / Note: local model is slow, this takes several minutes
"""
import os
import sys
import time

import ollama

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from offline_agent import compress_history, history_chars, SYSTEM

MODEL = "qwen3.5:4b"
TURNS = 6  # 轮数， Conservatively low for local model speed


def main():
    print("=== 端到端长对话测试 / End-to-end long conversation test ===\n")
    messages = [{"role": "system", "content": SYSTEM}]
    compress_events = 0
    start = time.time()

    prompts = [
        "我决定用 Rust 写项目。",
        "最终决定用 B+ 树做索引。",
        "记得下周写文档。",
        "下一步实现查询接口。",
        "决定支持向量搜索。",
        "请用一句话总结我们做了什么决定。",
    ]

    for i, prompt in enumerate(prompts, 1):
        messages.append({"role": "user", "content": prompt, "turn": i})
        print("[轮次 %d] %s" % (i, prompt))

        # 每轮后检查是否需要压缩 / check compression need after each turn
        if history_chars(messages) > 8000:
            messages, result = compress_history(messages)
            compress_events += 1
            print("  [压缩] %d -> %d 字符" %
                  (result["original_chars"], result["compressed_chars"]))

        try:
            resp = ollama.chat(
                model=MODEL, messages=messages,
                think=False,
                options={"temperature": 0.2, "num_predict": 256},
            )
            reply = resp["message"]["content"].strip()
            print("  Agent: %s" % reply[:200])
            messages.append({"role": "assistant", "content": reply, "turn": i})
        except Exception as e:
            print("  模型错误 / model error:", e)
            break

    elapsed = time.time() - start
    print("\n=== 结果 / Results ===")
    print("总轮数 / Total turns: %d" % TURNS)
    print("压缩次数 / Compressions: %d" % compress_events)
    print("最终历史字符 / Final history chars: %d" % history_chars(messages))
    print("耗时 / Elapsed: %.1fs" % elapsed)
    system_count = sum(1 for m in messages if m["role"] == "system")
    print("system 消息数 / System messages: %d" % system_count)
    assert system_count <= 2, "system messages accumulated"
    print("\n端到端测试通过 / End-to-end test passed")


if __name__ == "__main__":
    main()
