# -*- coding: utf-8 -*-
"""纯 Python 压缩器 / Pure Python Compressor —— Axima-Flux 的后备实现 / fallback implementation

当 Rust CLI 不可用时作为替代方案，核心算法与 Rust 版本一致。
Used as a substitute when the Rust CLI is unavailable; the core algorithm matches the Rust version.

- 双通道保留：决定、待办、结构化细节强制保留 / dual-channel retention: decisions, todos, details are kept
- 撤销检测：丢弃表达改主意或不确定的句子 / revoke detection: discard reverted or uncertain sentences
- 去重 / deduplication
- 可验证报告 / verifiable report

零依赖，可在任何 Python 环境中运行。
Zero dependencies; runs in any Python environment.
"""
import re

DECISION = ["决定", "确定用", "最终", "采用", "decided", "agreed", "决定咗", "揀咗", "落实"]
TODO = ["要做", "需要", "待办", "下一步", "记得", "明天", "跟住要", "聽日", "TODO", "need to", "will "]
REVOKE = ["改主意", "不确定", "先看看", "再考虑", "暂时", "放一放", "暂缓", "待定", "未肯定", "睇下先", "maybe", "not sure", "tbd",
          "之前也说过", "类似的话", "说过类似", "说过很多次", "再说了", "回头再说"]


def is_detail(s):
    """结构化细节检测（对齐 Rust 版）"""
    if re.search(r'\.(rs|py|js|sql|toml|json|md)\b', s):
        return True
    if 'http://' in s or 'https://' in s:
        return True
    if re.search(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b', s):
        return True
    if re.search(r'\w+=\d+', s):
        return True
    if 'ERROR_' in s or 'PR-' in s:
        return True
    if re.search(r'\b[a-zA-Z0-9_-]{6,}\b', s) and re.search(r'\d', s) and re.search(r'[a-zA-Z]', s):
        return True
    return False


def classify(s):
    if is_detail(s):
        return "detail"
    if any(m in s for m in REVOKE):
        return "revoke"
    if any(m in s for m in DECISION):
        return "decision"
    if any(m in s for m in TODO):
        return "todo"
    return "fact"


def content_to_text(content):
    """把消息内容统一为纯文本（兼容多模态 list content）。
    Normalize message content to text (handles multimodal list content).
    """
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict):
                parts.append(part.get("text", "") or "")
            else:
                parts.append(str(part))
        return " ".join(p for p in parts if p)
    return str(content) if content is not None else ""


def split_sentences(text):
    """按中文标点切分，不按英文句点切分，以免切断 IP 地址、URL 与文件路径。
    Split on Chinese punctuation only, not on English periods, to avoid breaking IP addresses, URLs, and paths."""
    text = content_to_text(text)
    return [s.strip() for s in re.split(r'[。！？;；]', text) if s.strip()]


def compress(messages, max_sentences=30):
    """压缩消息列表，返回结果 dict。

    与 Rust 版对齐：双通道保留 + 评分竞争 + 去重。
    Aligned with the Rust version: dual-channel retention + scoring + dedup.
    """
    import re as _re
    kept = []       # list of (kind, turn, text)
    dropped = []
    seen = set()
    system_verbatim = []
    forced = []     # decision/todo/detail
    normal = []     # fact, scored by frequency + recency

    max_turn = max((m.get("turn", 0) for m in messages), default=1)

    for m in messages:
        content = m.get("content", "")
        role = m.get("role", "")
        turn = m.get("turn", 0)
        if role == "system":
            system_verbatim.append(content_to_text(content))
            continue
        for sent in split_sentences(content):
            kind = classify(sent)
            if kind == "revoke":
                dropped.append(sent)
                continue
            if sent in seen:
                dropped.append(sent)
                continue
            seen.add(sent)
            if kind in ("decision", "todo", "detail"):
                forced.append((kind, turn, sent))
            else:
                normal.append((kind, turn, sent))

    # 强制通道：按 turn 倒序（新的优先），受 max_sentences 限制
    forced.sort(key=lambda x: -x[1])
    for item in forced:
        if len(kept) < max_sentences:
            kept.append(item)
        else:
            dropped.append(item[2])

    # 普通句：词频 + 位置 + 时间衰减评分
    freq = {}
    for _, _, text in normal:
        for w in _re.findall(r'\w+', text):
            if len(w) > 1:
                freq[w] = freq.get(w, 0) + 1
    total = max(len(normal), 1)
    scored = []
    for i, (kind, turn, text) in enumerate(normal):
        words = [w for w in _re.findall(r'\w+', text) if len(w) > 1]
        tf = sum(freq.get(w, 0) for w in words) / max(len(words), 1)
        pos = 1.0 - (i / total)
        recency = turn / max(max_turn, 1)
        score = tf * 0.5 + pos * 0.3 + recency * 0.2
        scored.append((score, kind, turn, text))
    scored.sort(key=lambda x: -x[0])
    remaining = max_sentences - len(kept)
    for score, kind, turn, text in scored[:max(remaining, 0)]:
        kept.append((kind, turn, text))
    for _, kind, turn, text in scored[max(remaining, 0):]:
        dropped.append(text)

    # 按 turn 排序（保持可读性）
    kept.sort(key=lambda x: x[1])

    decisions = [s for k, _, s in kept if k == "decision"]
    todos = [s for k, _, s in kept if k == "todo"]
    facts = [s for k, _, s in kept if k in ("detail", "fact")]

    parts = []
    if system_verbatim:
        parts.append(" ".join(system_verbatim))
    for label, items in [("决定", decisions), ("待办", todos), ("事实", facts)]:
        if items:
            parts.append("[%s] %s" % (label, " ".join(items)))
    summary = "\n".join(parts)

    original = sum(len(m.get("content", "")) for m in messages)
    return {
        "summary": summary,
        "decisions": decisions,
        "todos": todos,
        "facts": facts,
        "dropped_count": len(dropped),
        "original_chars": original,
        "compressed_chars": len(summary),
        "compression_ratio": original / max(len(summary), 1),
        "engine": "python",
    }


if __name__ == "__main__":
    import json, sys
    data = json.loads(sys.stdin.read())
    print(json.dumps(compress(data.get("messages", []), data.get("max_sentences", 30)), ensure_ascii=False))
