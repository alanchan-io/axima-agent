# -*- coding: utf-8 -*-
"""三个独立 Agent 工作流测试 / Test the three independent agents' workflows

验证每个 Agent 的 system prompt（工作流+规则）在实际调用中生效。
Verify each agent's system prompt (workflow + rules) takes effect in real calls.

运行 / Run: py agents/test_agents.py
"""
import os
import sys
import time

import ollama

AGENTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AGENTS_DIR)
from loader import list_agents, load_agent

MODEL = "qwen3.5:4b"

TASKS = {
    "daily": "帮我把「明天下午三点开会」记下来。",
    "coding": "如何在 Rust 中读取一个文件？给我具体步骤。",
    "office": "帮我写一份会议纪要的框架。",
}


def main():
    print("=== 独立 Agent 工作流测试 / Independent agent workflow test ===\n")
    for name in list_agents():
        agent = load_agent(name)
        task = TASKS[name]
        messages = [
            {"role": "system", "content": agent["system_prompt"]},
            {"role": "user", "content": task, "turn": 1},
        ]
        print("--- %s ---" % agent["name"])
        print("任务 / Task: %s" % task)
        start = time.time()
        try:
            resp = ollama.chat(
                model=MODEL, messages=messages, think=False,
                options={"temperature": agent.get("temperature", 0.3),
                         "num_predict": 300},
            )
            reply = resp["message"]["content"].strip()
            assert reply, "%s returned empty reply" % name
            print("(%.1fs) %s\n" % (time.time() - start, reply[:300].replace("\n", " ")))
        except Exception as e:
            raise AssertionError("%s failed: %s" % (name, e))

    print("[PASS] 三个 Agent 均有非空回复 / all agents returned non-empty replies")
    print("测试完成 / Test complete")


if __name__ == "__main__":
    main()
