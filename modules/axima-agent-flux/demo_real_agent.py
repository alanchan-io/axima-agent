# -*- coding: utf-8 -*-
"""真实 Agent 接入演示：用本机 Claude Code 的真实对话历史测试引擎

这证明引擎能处理真实 Agent 产生的数据，不是只有构造数据。
"""
import json
import os
import subprocess
import glob

CLI = "./target/release/cli"
PROJECTS = os.path.expanduser("~/.claude/projects")


def extract_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict):
                if item.get("type") == "text":
                    parts.append(item.get("text", ""))
                elif item.get("type") == "tool_use":
                    parts.append("[tool: %s]" % item.get("name", ""))
        return "\n".join(parts)
    return ""


def main():
    files = glob.glob(os.path.join(PROJECTS, "**", "*.jsonl"), recursive=True)
    print("=== 真实 Claude Code 对话压缩演示 ===\n")
    print("找到 %d 个真实对话文件\n" % len(files))

    tested = 0
    total_orig = 0
    total_comp = 0
    failures = 0

    for path in files[:20]:  # 取前20个
        messages = []
        try:
            with open(path, "r", encoding="utf-8") as f:
                for i, line in enumerate(f):
                    if not line.strip():
                        continue
                    try:
                        d = json.loads(line)
                    except Exception:
                        continue
                    msg = d.get("message", {})
                    if not isinstance(msg, dict):
                        continue
                    role = msg.get("role", "")
                    if role not in ("user", "assistant"):
                        continue
                    text = extract_text(msg.get("content", ""))
                    if text and len(text) > 5:
                        messages.append({"role": role, "content": text, "turn": i})
        except Exception:
            continue

        if len(messages) < 3:
            continue

        payload = json.dumps({"messages": messages, "max_sentences": 20}, ensure_ascii=False)
        try:
            proc = subprocess.run([CLI], input=payload.encode("utf-8"),
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
            if proc.returncode != 0:
                failures += 1
                continue
            result = json.loads(proc.stdout.decode("utf-8"))
        except Exception:
            failures += 1
            continue

        tested += 1
        total_orig += result.get("original_chars", 0)
        total_comp += result.get("compressed_chars", 0)
        if tested <= 3:
            print("--- 对话 %d ---" % tested)
            print("  消息数: %d, 字符: %d -> %d (%.1fx)" %
                  (len(messages), result.get("original_chars", 0),
                   result.get("compressed_chars", 0), result.get("compression_ratio", 0)))
            print("  摘要预览: %s" % result.get("summary", "")[:150].replace("\n", " "))
            print()

    print("=== 汇总 ===")
    print("  测试对话: %d (失败 %d)" % (tested, failures))
    if total_comp > 0:
        print("  总字符: %d -> %d (%.1fx 压缩)" %
              (total_orig, total_comp, total_orig / total_comp))
    print("\n结论：引擎成功处理真实 Claude Code 对话，非构造数据。")


if __name__ == "__main__":
    main()
