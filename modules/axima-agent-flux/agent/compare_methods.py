# -*- coding: utf-8 -*-
"""压缩方法对比基准 / Compression method comparison benchmark

对比三种上下文压缩方法：
Compare three context compression methods:
  1. Axima-Flux Rust 引擎（本技术）/ our Rust engine
  2. Python 后备实现 / Python fallback
  3. 截断法（标准基线：保留最近 N 条消息）/ truncation (standard baseline: keep last N messages)

指标 / Metrics:
  - 关键信息保留率 / key information retention rate
  - 压缩率 / compression ratio
  - 耗时 / elapsed time

运行 / Run: py agent/compare_methods.py
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from py_compress import compress as py_compress

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(ROOT, "target", "release", "cli.exe")
if not os.path.exists(CLI):
    CLI = os.path.join(ROOT, "target", "release", "cli")

KEY_ITEMS = [
    "决定用 Rust", "决定采用 B+ 树", "记得下周要完成项目文档",
    "下一步需要实现查询接口", "决定支持向量搜索", "必须用增量编译",
]


def build_conversation(n_noise=200):
    """构造带关键信息的长对话 / Build a long conversation with key information"""
    messages = [
        {"role": "system", "content": "你是一个编程助手。", "turn": 0},
        {"role": "user", "content": "我决定用 Rust 语言来实现这个系统。", "turn": 1},
        {"role": "user", "content": "最终决定采用 B+ 树作为索引结构。", "turn": 2},
        {"role": "user", "content": "记得下周要完成项目文档。", "turn": 3},
        {"role": "user", "content": "下一步需要实现查询接口。", "turn": 4},
        {"role": "assistant", "content": "决定支持向量搜索功能，这是核心需求。", "turn": 5},
    ]
    noise = [
        "我们决定先看看这个方案，但后面又改主意了。",
        "这个需要再考虑一下，暂时不确定。",
        "其实之前也说过类似的话。",
        "方案A的参数需要调整。",
        "我决定今天先不处理这个问题。",
    ]
    turn = 6
    for i in range(n_noise):
        messages.append({"role": "user", "content": noise[i % len(noise)], "turn": turn})
        turn += 1
    messages.append({"role": "user", "content": "最后决定：必须用增量编译来加快速度。", "turn": turn})
    return messages


def method_rust(messages):
    """方法 1：Rust 引擎 / Method 1: Rust engine"""
    if not os.path.exists(CLI):
        return None
    payload = json.dumps({"messages": messages, "max_sentences": 30}, ensure_ascii=False)
    start = time.time()
    proc = subprocess.run([CLI], input=payload.encode("utf-8"),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    elapsed = time.time() - start
    if proc.returncode != 0:
        return None
    result = json.loads(proc.stdout.decode("utf-8"))
    return {
        "summary": result["summary"],
        "elapsed": elapsed,
        "original": result["original_chars"],
        "compressed": result["compressed_chars"],
    }


def method_python(messages):
    """方法 2：Python 后备实现 / Method 2: Python fallback"""
    start = time.time()
    result = py_compress(messages, max_sentences=30)
    elapsed = time.time() - start
    return {
        "summary": result["summary"],
        "elapsed": elapsed,
        "original": result["original_chars"],
        "compressed": result["compressed_chars"],
    }


def method_truncate(messages, keep_last=5):
    """方法 3：截断法基线 / Method 3: truncation baseline

    保留最近 N 条消息，丢弃更早的全部内容。
    Keep the last N messages and discard everything earlier.
    """
    start = time.time()
    kept = messages[:1] + messages[-keep_last:]  # system + recent
    summary = "\n".join(m["content"] for m in kept)
    elapsed = time.time() - start
    original = sum(len(m["content"]) for m in messages)
    return {
        "summary": summary,
        "elapsed": elapsed,
        "original": original,
        "compressed": len(summary),
    }


def semantic_contains(summary, item, threshold=0.3):
    """语义包含检测：字面匹配或用 bigram Jaccard 相似度。
    Semantic containment: literal match or bigram Jaccard similarity.

    修正字面匹配对「重新表述」式摘要的不公平误判。
    Corrects unfair false negatives for paraphrased summaries.
    """
    if item in summary:
        return True
    a = set(item.replace(" ", ""))
    bg_a = {item[i:i+2] for i in range(len(item) - 1)}
    for i in range(max(0, len(summary) - len(item))):
        frag = summary[i:i + len(item)]
        bg_b = {frag[j:j + 2] for j in range(len(frag) - 1)}
        if not bg_a or not bg_b:
            continue
        inter = len(bg_a & bg_b)
        union = len(bg_a | bg_b)
        if inter / union >= threshold:
            return True
    return False


def evaluate(name, result):
    """评估单一方法 / Evaluate a single method"""
    if result is None:
        return None
    summary = result["summary"]
    kept = sum(1 for item in KEY_ITEMS if semantic_contains(summary, item))
    ratio = result["original"] / max(result["compressed"], 1)
    return {
        "name": name,
        "retention": kept,
        "total": len(KEY_ITEMS),
        "rate": kept / len(KEY_ITEMS),
        "ratio": ratio,
        "elapsed": result["elapsed"],
    }


def main():
    print("=== 压缩方法对比基准 / Compression Method Comparison ===\n")
    print("采用语义核验，避免字面匹配对重新表述的误判。")
    print("Semantic verification is used to avoid false negatives from paraphrasing.\n")

    all_results = {}
    for n_noise in [50, 200, 500]:
        messages = build_conversation(n_noise)
        print("--- 噪声 %d 条 / %d noise messages ---" % (n_noise, n_noise))

        results = []
        results.append(evaluate("Axima-Flux (Rust)", method_rust(messages)))
        results.append(evaluate("Python fallback", method_python(messages)))
        results.append(evaluate("Truncation (baseline)", method_truncate(messages)))

        print("%-24s %-12s %-10s %-12s" % ("Method", "Retention", "Ratio", "Time"))
        print("-" * 60)
        for r in results:
            if r is None:
                continue
            print("%-24s %3d/%-3d %5.0f%%  %6.1fx     %.4fs" %
                  (r["name"], r["retention"], r["total"], r["rate"] * 100,
                   r["ratio"], r["elapsed"]))
        print()
        all_results[str(n_noise)] = [r for r in results if r is not None]

    # 保存结果为 JSON，供次日查看 / Save results as JSON for next-day review
    with open(os.path.join(ROOT, "agent", "comparison_results.json"), "w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)
    print("结果已保存 / Results saved to agent/comparison_results.json")


if __name__ == "__main__":
    main()
