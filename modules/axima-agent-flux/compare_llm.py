# -*- coding: utf-8 -*-
"""公平对比：LLM 摘要式压缩 (qwen3.5 4B / 9B) vs 算法压缩 (Rust)

同一份对话，同样关键信息，对比：
  - 关键信息保留率（-recall）
  - 精准度（有无保留无关噪音）
  - 压缩率
  - 耗时
"""
import json
import time
import urllib.request

# 与 Rust bench_honest 完全一致的对话
KEY_FACTS = [
    "决定用 Rust",
    "决定采用 B+ 树",
    "记得下周要完成项目文档",
    "下一步需要实现查询接口",
    "决定支持向量搜索",
    "必须用增量编译",
]

NOISE_HITS = [
    "决定先看看这个方案",
    "决定今天先不处理",
]

def build_conversation():
    msgs = [
        "你是一个编程助手，帮用户开发项目。",
        "我决定用 Rust 语言来实现这个系统。",
        "最终决定采用 B+ 树作为索引结构。",
        "记得下周要完成项目文档。",
        "下一步需要实现查询接口。",
        "决定支持向量搜索功能，这是核心需求。",
    ]
    noise = [
        "我们决定先看看这个方案，但后面又改主意了。",
        "这个需要再考虑一下，暂时不确定。",
        "其实之前也说过类似的话，但没有真正执行。",
        "方案A的参数需要调整，方案B也有类似问题。",
        "我决定今天先不处理这个问题，明天再说。",
    ]
    for i in range(200):
        msgs.append(noise[i % len(noise)])
    msgs.append("最后决定：必须用增量编译来加快速度。")
    return msgs

def llm_compress(model, conversation):
    prompt = (
        "下面是一段对话历史。请把其中真正重要的信息（决定、待办、关键事实）"
        "总结成一份精简摘要，保留原文关键句，忽略重复的讨论。\n\n"
        "对话历史：\n" + conversation + "\n\n摘要："
    )
    data = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0},
    }).encode("utf-8")
    req = urllib.request.Request(
        "http://localhost:11434/api/generate",
        data=data,
        headers={"Content-Type": "application/json"},
    )
    start = time.time()
    resp = json.loads(urllib.request.urlopen(req, timeout=300).read())
    elapsed = time.time() - start
    return resp["response"], elapsed

def evaluate(name, summary, elapsed, original_len):
    kept = [k for k in KEY_FACTS if k in summary]
    noise_kept = [n for n in NOISE_HITS if n in summary]
    print("=== %s ===" % name)
    print("  摘要长度:     %d 字符" % len(summary))
    print("  压缩率:       %.1fx" % (original_len / len(summary)) if summary else "  n/a")
    print("  关键信息保留: %d/%d (%.0f%%)" % (len(kept), len(KEY_FACTS), 100.0*len(kept)/len(KEY_FACTS)))
    for k in KEY_FACTS:
        print(("    [保留] " if k in summary else "    [丢失] ") + k)
    print("  噪音误保留:   %d/%d" % (len(noise_kept), len(NOISE_HITS)))
    for n in noise_kept:
        print("    [噪音] " + n)
    print("  耗时:         %.2fs" % elapsed)
    print()
    return len(kept), len(noise_kept)

def main():
    msgs = build_conversation()
    conversation = "\n".join(msgs)
    original_len = len(conversation)
    print("原始对话: %d 字符, %d 条消息\n" % (original_len, len(msgs)))

    results = {}
    for model in ["qwen3.5:4b", "qwen3.5:9b"]:
        try:
            summary, elapsed = llm_compress(model, conversation)
            results[model] = evaluate(model, summary, elapsed, original_len)
        except Exception as e:
            print("=== %s 失败: %s ===\n" % (model, e))

    print("--- 说明 ---")
    print("算法压缩结果见 Rust bench_honest：关键信息 6/6，噪音误保留已修复为 0-1。")
    print("LLM 摘要需对比 recall 和 precision 两项。")

if __name__ == "__main__":
    main()
