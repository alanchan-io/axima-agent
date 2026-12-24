# -*- coding: utf-8 -*-
"""多智能体协作 / Multi-agent collaboration

主智能体将任务分派给不同场景的子智能体（日常/代码/办公），汇总结果。
A coordinator dispatches a task to sub-agents of different scenarios
(daily / coding / office) and aggregates their results.

所有子智能体均使用本地 Ollama 模型，零 API 成本。
All sub-agents use the local Ollama model, with zero API cost.

用法 / Usage:
  py agent/multi_agent.py "请从日常、代码、办公三个角度分析这个任务"
"""
import sys
import time

import ollama

from config import load_config, get_model
from model_provider import chat as provider_chat

import os
AGENTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "agents")
import sys
sys.path.insert(0, AGENTS_DIR)
from loader import list_agents, load_agent

SCENARIO_KEYS = list_agents()


def run_subagent(scenario_key, task, model):
    """运行单个子智能体（走统一 provider，支持 API 后端）
    Run a single sub-agent via the unified provider (supports API backends).
    """
    agent = load_agent(scenario_key)
    messages = [
        {"role": "system", "content": agent["system_prompt"] + "\n请从你的场景角度回答问题，简洁明确。"},
        {"role": "user", "content": task, "turn": 1},
    ]
    start = time.time()
    try:
        cfg = load_config()
        if model:
            if cfg["backend"] == "api":
                cfg["api_model"] = model
            else:
                cfg["ollama_model"] = model
        reply = provider_chat(cfg, messages,
                              num_predict=agent.get("max_tokens", 300),
                              temperature=agent.get("temperature", 0.3))
        return {
            "scenario": scenario_key,
            "reply": reply,
            "elapsed": time.time() - start,
            "error": None,
        }
    except Exception as e:
        return {
            "scenario": scenario_key,
            "reply": "",
            "elapsed": time.time() - start,
            "error": str(e),
        }


def run_multi_agent(task, model=None, scenarios=None, synthesize=True):
    """运行多智能体协作 / Run multi-agent collaboration

    分派任务给多个场景子智能体，可选由主智能体汇总。
    Dispatch the task to sub-agents of multiple scenarios, optionally synthesize.
    """
    cfg = load_config()
    model = model or get_model(cfg)
    scenarios = scenarios or SCENARIO_KEYS

    print("=== 多智能体协作 / Multi-agent collaboration ===")
    print("任务 / Task: %s\n" % task)

    # 并行执行子智能体，显著缩短总耗时（本地模型尤甚）。
    # Run sub-agents in parallel to cut total latency (especially for local models).
    from concurrent.futures import ThreadPoolExecutor
    start_all = time.time()
    with ThreadPoolExecutor(max_workers=len(scenarios)) as pool:
        futures = [pool.submit(run_subagent, key, task, model) for key in scenarios]
        results = [f.result() for f in futures]

    for result in results:
        name = load_agent(result["scenario"])["name"]
        print("[子智能体 / Sub-agent] %s" % name)
        if result["error"]:
            print("  错误 / error: %s" % result["error"])
        else:
            print("  (%.1fs) %s" % (result["elapsed"], result["reply"][:150].replace("\n", " ")))
    print("并行耗时 / parallel elapsed: %.1fs\n" % (time.time() - start_all))

    final = None
    if synthesize and len(results) > 1:
        # 主智能体汇总 / coordinator synthesizes
        combined = "\n\n".join(
            "[%s] %s" % (load_agent(r["scenario"])["name"], r["reply"])
            for r in results if r["reply"]
        )
        messages = [
            {"role": "system", "content": "你是一个协调者。请将以下多位专家的回答综合成一份简洁统一的答复。"},
            {"role": "user", "content": "原任务 / Task: %s\n\n专家回答 / Expert answers:\n%s" % (task, combined)},
        ]
        try:
            cfg = load_config()
            if model:
                if cfg["backend"] == "api":
                    cfg["api_model"] = model
                else:
                    cfg["ollama_model"] = model
            final = provider_chat(cfg, messages, num_predict=400)
            print("=== 汇总结果 / Synthesized result ===")
            print(final[:600])
        except Exception as e:
            print("汇总失败 / synthesis failed:", e)

    return results, final


if __name__ == "__main__":
    task = " ".join(sys.argv[1:]) or "请用三个场景的角度分析如何为 Agent 设计上下文压缩功能。"
    run_multi_agent(task)
