# -*- coding: utf-8 -*-
"""Agent 对比测试：我的 Agent vs Claude Code（经 CC Switch 本地模型）
Agent comparison: our Agent vs Claude Code via CC Switch local model

两者均使用本地 qwen3.5:4b，对比：
Both use local qwen3.5:4b; compare:
  - 回答质量 / response quality
  - 耗时 / latency
  - 上下文压缩能力 / context compression ability

运行 / Run: py agent/compare_agents.py
"""
import json
import os
import sys
import time
import urllib.request

import ollama

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scenarios import get_scenario, list_scenarios
from offline_agent import compress_history, history_chars

MODEL = "qwen3.5:4b"
PROXY = "http://127.0.0.1:15721/v1/messages"

TASKS = {
    "daily": "我决定周末去爬山，记得周六上午出发。给我一个简短的周末计划。",
    "coding": "我决定用 Rust 实现 B+ 树，最终决定用 Vec 存储节点。给我实现思路。",
    "office": "帮我写一份项目周会的会议纪要开头，主题是上下文压缩。",
}


def our_agent(scenario_key, task):
    """我的 Agent：Ollama + 场景提示 + 压缩 / Our agent: Ollama + scenario + compression"""
    cfg = get_scenario(scenario_key)
    messages = [
        {"role": "system", "content": cfg["system"]},
        {"role": "user", "content": task, "turn": 1},
    ]
    start = time.time()
    try:
        resp = ollama.chat(
            model=MODEL, messages=messages, think=False,
            options={"temperature": 0.3, "num_predict": 300},
        )
        reply = resp["message"]["content"]
    except Exception as e:
        return "[错误 / error] " + str(e), time.time() - start, 0
    return reply, time.time() - start, history_chars(messages)


def claude_via_proxy(scenario_key, task):
    """Claude Code 风格：经 CC Switch 代理 + Anthropic 格式
    Claude Code style: via CC Switch proxy with Anthropic format
    """
    cfg = get_scenario(scenario_key)
    payload = {
        "model": MODEL,
        "max_tokens": 300,
        "system": cfg["system"],
        "messages": [{"role": "user", "content": task}],
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        PROXY, data=data,
        headers={"Content-Type": "application/json",
                 "x-api-key": "ollama",
                 "anthropic-version": "2023-06-01"},
    )
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            result = json.loads(r.read().decode("utf-8"))
        # 提取 text 块，忽略 thinking 块 / extract text blocks, ignore thinking
        text = "".join(
            b.get("text", "") for b in result.get("content", [])
            if b.get("type") == "text"
        )
        return text, time.time() - start, 0
    except Exception as e:
        return "[错误 / error] " + str(e), time.time() - start, 0


def main():
    print("=== Agent 对比测试 / Agent comparison ===\n")
    print("两者均使用本地 qwen3.5:4b / Both use local qwen3.5:4b\n")

    results = []
    for key, name, _ in list_scenarios():
        task = TASKS[key]
        print("--- 场景 / Scenario: %s ---" % name)
        print("任务 / Task: %s\n" % task)

        reply_a, t_a, _ = our_agent(key, task)
        print("[我的 Agent / Our Agent] (%.1fs)" % t_a)
        print("  %s\n" % reply_a[:250].replace("\n", " "))

        reply_b, t_b, _ = claude_via_proxy(key, task)
        print("[Claude Code 经 CC Switch] (%.1fs)" % t_b)
        print("  %s\n" % reply_b[:250].replace("\n", " "))

        results.append({
            "scenario": key,
            "our_time": t_a, "claude_time": t_b,
            "our_reply": reply_a[:500], "claude_reply": reply_b[:500],
        })

    with open(os.path.join(os.path.dirname(__file__), "agent_comparison.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("对比结果已保存 / Comparison saved to agent/agent_comparison.json")


if __name__ == "__main__":
    main()
