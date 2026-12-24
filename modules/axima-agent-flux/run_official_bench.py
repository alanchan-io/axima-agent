# -*- coding: utf-8 -*-
"""用 Compact-Bench 官方数据集 (e2/sessions.jsonl) 跑我们的引擎
Track: Recurring-Detail Retention (146 sessions, 9330 atoms)

流程：
  1. 读取每个 session 的 H（历史）和 atoms（需保留的细节）
  2. 把 H 转成我们的 Message 格式，调用 CLI 压缩
  3. 核验 atoms 的 value 有多少被逐字保留
  4. 汇总保留率，与论文数据对比（LLM <=16%, 机械提取 79.1%）
"""
import json
import os
import subprocess
import sys
import time

# 自动适配平台：Windows 用 .exe，其它用无后缀
CLI = "./target/release/cli.exe" if os.name == "nt" else "./target/release/cli"
DATA = "official_data/sessions.jsonl"


def extract_text(content):
    """从 content（list 或 str）提取文本"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict):
                t = item.get("text", "")
                if t:
                    parts.append(t)
        return "\n".join(parts)
    return ""


def run_session(session, max_sessions=None):
    """跑一个 session，返回 (kept, total)"""
    H = session.get("H", [])
    atoms = session.get("atoms", [])

    # 转消息
    messages = []
    for i, m in enumerate(H):
        if not isinstance(m, dict):
            continue
        role = m.get("role", "user")
        text = extract_text(m.get("content", ""))
        if text:
            messages.append({"role": role, "content": text, "turn": i})

    if not messages or not atoms:
        return None

    # 调用 CLI
    payload = json.dumps({"messages": messages, "max_sentences": 100}, ensure_ascii=False)
    try:
        proc = subprocess.run(
            [CLI],
            input=payload.encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
        )
        if proc.returncode != 0:
            return None
        # strict=False：CLI 输出偶发未转义控制字符，容错解析避免误判 session 失败
        result = json.loads(proc.stdout.decode("utf-8"), strict=False)
        summary = result.get("summary", "")
    except Exception as e:
        print("  error:", e, file=sys.stderr)
        return None

    # 核验 atoms 逐字保留
    kept = 0
    total = 0
    for atom in atoms:
        value = atom.get("value", "")
        if not value:
            continue
        total += 1
        if value in summary:
            kept += 1
    return kept, total


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    print("=== Compact-Bench 官方数据集测试 ===")
    print("Track: Recurring-Detail Retention\n")

    total_kept = 0
    total_atoms = 0
    sessions_run = 0
    sessions_failed = 0
    start = time.time()

    with open(DATA, "r", encoding="utf-8") as f:
        for line_no, line in enumerate(f):
            if limit and sessions_run >= limit:
                break
            try:
                session = json.loads(line)
            except Exception:
                continue
            result = run_session(session)
            if result is None:
                sessions_failed += 1
                continue
            kept, total = result
            total_kept += kept
            total_atoms += total
            sessions_run += 1
            if sessions_run % 10 == 0:
                rate = 100.0 * total_kept / total_atoms if total_atoms else 0
                print("  已处理 %d sessions: %d/%d (%.1f%%)" %
                      (sessions_run, total_kept, total_atoms, rate), flush=True)

    elapsed = time.time() - start
    print("\n=== 最终结果 ===")
    print("  Sessions: %d (失败 %d)" % (sessions_run, sessions_failed))
    print("  Atoms 保留: %d/%d (%.1f%%)" %
          (total_kept, total_atoms, 100.0 * total_kept / total_atoms if total_atoms else 0))
    print("  耗时: %.1fs" % elapsed)
    print("\n  论文基线: LLM 摘要 <=16.0%, 机械提取 79.1%")


if __name__ == "__main__":
    main()
