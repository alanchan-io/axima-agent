# -*- coding: utf-8 -*-
"""全面评估：速度 + 质量 + 压缩 / Full evaluation: speed + quality + compression

对比两方：
Compare two parties:
  A. 我的 Agent（走 config.json 配置的后端，当前为付费 API deepseek-v4.1-flash）
  B. Claude Code（经 CC Switch 代理，本地 qwen3.5:4b）
注意：两者模型不同，对比反映「架构+模型」综合表现，非同模型公平对比。
Note: different models; comparison reflects combined architecture+model, not a same-model fair test.

质量评估维度 / Quality dimensions:
  1. 要点覆盖率 / key-point coverage：回答覆盖预定义要点的比例
  2. 结构化 / structure：标题/列表/代码块
  3. 简洁度 / conciseness：长度合理性
  4. 越界检测 / scope compliance：是否做了不该做的事

运行 / Run: py agent/full_eval.py
"""
import json
import os
import re
import sys
import time
import urllib.request

import ollama

AGENT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(AGENT_DIR)
sys.path.insert(0, AGENT_DIR)
sys.path.insert(0, os.path.join(ROOT, "agents"))

from loader import load_agent  # noqa: E402
from py_compress import compress as py_compress  # noqa: E402

MODEL = "qwen3.5:4b"
PROXY = "http://127.0.0.1:15721/v1/messages"

# 任务定义：分短任务（快速单步）与长任务（多步骤/规划/长上下文）
# Task definitions: short (quick single-step) vs long (multi-step/planning/long context)
TASKS = {
    "daily": {
        "short": {
            "prompt": "我决定周末去爬山，记得周六上午出发。给我一个简短的周末计划。",
            "points": ["周六", "上午", "爬山", "出发"],
            "forbid": ["```", "def ", "fn "],
        },
        "long": {
            "prompt": "帮我规划一个三天两夜的登山旅行：第一天从广州出发到韶关，住山下民宿；第二天早上爬山，下午看丹霞地貌，晚上写日记；第三天上午整理照片、复盘装备清单，下午返程。要求：每天分上午/下午/晚上列出安排，标注需要准备的物品，并给出预算估算和天气备选方案。",
            "points": ["第一天", "第二天", "第三天", "上午", "下午", "晚上", "预算", "天气", "装备"],
            "forbid": ["```", "def ", "fn "],
        },
    },
    "coding": {
        "short": {
            "prompt": "我决定用 Rust 实现 B+ 树，最终决定用 Vec 存储节点。给我实现思路。",
            "points": ["Vec", "节点", "插入", "查找", "Rust"],
            "forbid": [],
        },
        "long": {
            "prompt": "设计一个完整的 Rust B+ 树实现方案（用 Vec<Node> 做节点池）：需要覆盖(1)节点结构（内部节点/叶子节点/叶子链表），(2)搜索与范围查询，(3)插入与节点分裂，(4)删除与节点合并，(5)并发安全策略，(6)测试用例设计。每个部分给出关键数据结构和伪代码，并分析时间复杂度和潜在的借用检查器问题。",
            "points": ["Vec", "节点", "分裂", "合并", "插入", "删除", "范围查询", "并发", "测试", "复杂度"],
            "forbid": [],
        },
    },
    "office": {
        "short": {
            "prompt": "帮我写一份项目周会的会议纪要开头，主题是上下文压缩。",
            "points": ["会议", "主题", "上下文压缩", "参会"],
            "forbid": ["```rust", "fn main"],
        },
        "long": {
            "prompt": "为「上下文压缩技术季度评审」写一份完整的会议纪要模板：包含会议主题、时间地点、参会人员（主持/记录/技术/产品）、议程（上季度成果回顾、压缩算法对比数据、本季度目标、风险与依赖）、每项议程的讨论要点占位、决议事项表、待办事项表（含负责人和截止日期）、以及下次会议时间。要求结构完整、可直接填写使用。",
            "points": ["会议主题", "时间", "地点", "参会", "议程", "决议", "待办", "负责人", "截止", "下次会议"],
            "forbid": ["```rust", "fn main"],
        },
    },
}


def semantic_hit(text, point):
    """语义命中：字面包含，或字符 bigram 相似度 >= 0.3"""
    if point in text:
        return True
    bg_a = {point[i:i + 2] for i in range(len(point) - 1)}
    for i in range(max(0, len(text) - len(point))):
        frag = text[i:i + len(point)]
        bg_b = {frag[j:j + 2] for j in range(len(frag) - 1)}
        if bg_a and bg_b:
            union = len(bg_a | bg_b)
            if union and len(bg_a & bg_b) / union >= 0.3:
                return True
    return False


def quality_score(reply, task_def):
    """质量评分 / Quality scoring"""
    points = task_def["points"]
    covered = sum(1 for p in points if semantic_hit(reply, p))
    coverage = covered / len(points)

    has_structure = bool(re.search(r'(^|\n)\s*[#*\-\d]', reply))
    list_count = len(re.findall(r'(^|\n)\s*[-*\d]', reply))

    words = len(re.findall(r'\w+', reply))
    concise = 1.0 if words <= 250 else (0.6 if words <= 500 else 0.3)

    violations = sum(1 for f in task_def["forbid"] if f in reply)

    score = coverage * 0.5 + (0.2 if has_structure else 0) + concise * 0.2 + (0.1 if not violations else 0)
    return {
        "coverage": covered, "total_points": len(points),
        "coverage_rate": coverage, "structured": has_structure,
        "list_count": list_count, "words": words,
        "violations": violations, "score": round(score, 3),
    }


def run_our_agent(scenario, task, use_compression=False, history_noise=0, max_tokens=512):
    """我的 Agent：独立定义 + 可选压缩"""
    agent = load_agent(scenario)
    messages = [{"role": "system", "content": agent["system_prompt"]}]

    # 可选：注入噪音历史并压缩，测试压缩对质量的影响
    compress_info = None
    if use_compression and history_noise > 0:
        for i in range(history_noise):
            # 中性噪音：压缩应保留决定/待办，丢弃无信息讨论
            messages.append({"role": "user", "content": f"第{i}轮讨论：我们聊了聊方案{i}的情况，数据看起来还行。", "turn": i})
            messages.append({"role": "assistant", "content": f"好的，已了解方案{i}。", "turn": i})
        before = sum(len(m["content"]) for m in messages)
        cresult = py_compress(messages[1:], max_sentences=20)
        messages = [
            {"role": "system", "content": agent["system_prompt"]},
            {"role": "system", "content": "[压缩历史]\n" + cresult["summary"]},
        ]
        compress_info = {"before": before, "after": cresult["compressed_chars"]}

    from offline_agent import parse_tool_call, run_tool
    from config import load_config
    from model_provider import chat as provider_chat

    cfg = load_config()  # 走当前配置的后端（本地 Ollama 或新 API）
    messages.append({"role": "user", "content": task, "turn": 999})
    start = time.time()
    err = None
    try:
        # 工具循环，与真实 Agent (agents/run.py) 行为一致。
        # Tool loop, matching the real agent's behavior in agents/run.py.
        for _ in range(5):
            reply = provider_chat(cfg, messages,
                                  num_predict=max_tokens,
                                  temperature=agent.get("temperature", 0.3))
            tool = parse_tool_call(reply)
            if tool is None:
                break
            result = run_tool(tool["tool"], tool.get("args", {}), agent["tools"])
            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content": "[工具结果] " + result})
        else:
            # 工具循环耗尽：移除历史工具 JSON，要求直接回答原任务。
            # Tool loop exhausted: strip tool JSON, ask to answer directly.
            clean = [m for m in messages if m["role"] != "assistant"
                     or not m["content"].strip().startswith("{")]
            clean.append({"role": "user", "content":
                          "请不要调用任何工具，直接回答原任务：" + task})
            reply = provider_chat(cfg, clean, num_predict=512)
    except Exception as e:
        reply, err = "", str(e)
    return reply, time.time() - start, compress_info, err


def run_claude_code(scenario, task, use_compression=False, history_noise=0, max_tokens=512):
    """Claude Code 经 CC Switch 代理（可选加同样的压缩，公平对比）"""
    agent = load_agent(scenario)
    compress_info = None
    system = agent["system_prompt"]
    messages = [{"role": "user", "content": task}]
    if use_compression and history_noise > 0:
        # 注入与我方 Agent 相同的噪音历史并压缩，公平对比。
        noise = []
        for i in range(history_noise):
            noise.append({"role": "user", "content": f"第{i}轮讨论：我们聊了聊方案{i}的情况，数据看起来还行。", "turn": i})
            noise.append({"role": "assistant", "content": f"好的，已了解方案{i}。", "turn": i})
        before = sum(len(m["content"]) for m in noise)
        cresult = py_compress(noise, max_sentences=20)
        system = system + "\n\n[压缩历史]\n" + cresult["summary"]
        compress_info = {"before": before, "after": cresult["compressed_chars"]}
    payload = {
        "model": MODEL, "max_tokens": max_tokens,
        "system": system,
        "messages": messages,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        PROXY, data=data,
        headers={"Content-Type": "application/json",
                 "x-api-key": "ollama", "anthropic-version": "2023-06-01"},
    )
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            result = json.loads(r.read().decode("utf-8"))
        reply = "".join(b.get("text", "") for b in result.get("content", [])
                        if b.get("type") == "text")
        err = None
    except Exception as e:
        reply, err = "", str(e)
    return reply, time.time() - start, compress_info, err


def main():
    print("=" * 70)
    print("全面评估 / Full evaluation: speed + quality + compression")
    from config import load_config
    _cfg = load_config()
    _model = _cfg.get("api_model") if _cfg.get("backend") == "api" else _cfg.get("ollama_model")
    print("我的 Agent 后端 / Our agent backend: %s (%s)" % (_cfg["backend"], _model))
    print("Claude Code: 经 CC Switch 代理（应与我方同 API）/ via CC Switch proxy (same API as ours)")
    print("=" * 70 + "\n")

    all_results = []
    for scenario, task_set in TASKS.items():
      for length, task_def in task_set.items():
        task = task_def["prompt"]
        print("### 场景 / Scenario: %s [%s task]" % (scenario, length.upper()))
        print("任务 / Task: %s\n" % task)

        # 长任务给更多 token 预算 / longer tasks get a bigger token budget
        max_tokens = 1024 if length == "long" else 512
        methods = [
            ("Our Agent (no compression)", lambda: run_our_agent(scenario, task, max_tokens=max_tokens)),
            ("Our Agent (with compression)", lambda: run_our_agent(scenario, task, True, 40, max_tokens=max_tokens)),
            ("Claude Code (no compression)", lambda: run_claude_code(scenario, task, max_tokens=max_tokens)),
            ("Claude Code (with compression)", lambda: run_claude_code(scenario, task, True, 40, max_tokens=max_tokens)),
        ]

        for name, fn in methods:
            reply, elapsed, compress_info, err = fn()
            if err:
                print("[%s] 错误 / error: %s\n" % (name, err))
                all_results.append({"scenario": scenario, "method": name, "error": err})
                continue
            q = quality_score(reply, task_def)
            print("[%s]" % name)
            print("  速度 / speed: %.1fs | 质量 / quality: %.3f | 要点 / points: %d/%d" %
                  (elapsed, q["score"], q["coverage"], q["total_points"]))
            print("  结构化 / structured: %s | 列表 / lists: %d | 词数 / words: %d | 越界 / violations: %d" %
                  (q["structured"], q["list_count"], q["words"], q["violations"]))
            if compress_info:
                print("  压缩 / compression: %d -> %d chars" %
                      (compress_info["before"], compress_info["after"]))
            print("  回复预览 / preview: %s\n" % reply[:150].replace("\n", " "))
            all_results.append({
                "scenario": scenario, "length": length, "method": name,
                "elapsed": elapsed, "quality": q, "compress": compress_info,
                "reply": reply,
            })

    out = os.path.join(AGENT_DIR, "full_eval_results.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)
    print("结果已保存 / Results saved to agent/full_eval_results.json")


if __name__ == "__main__":
    main()
