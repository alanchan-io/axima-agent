"""按需检索 / On-demand retrieval.

把任务描述转成关键词，从长期记忆库捞出相关记忆，综合「相关度 + 访问热度 +
近期访问」重新排序，最后拼成可直接注入 prompt 的文本（带字符预算）。

Turn a task description into keywords, fetch related memories, re-rank by
relevance + access frequency + recency, and compose prompt-injectable text
within a character budget.

标准库实现，零重依赖 / Standard library only, no heavy deps.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from memory import MemoryStore, relevance_score, tokenize

__all__ = ["MemoryRetriever"]


def _recency_bonus(ts: Optional[str]) -> float:
    """近期访问加分（30 天内线性衰减，0~0.5）/ Recency bonus (0~0.5, 30-day decay)."""
    if not ts:
        return 0.0
    try:
        past = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if past.tzinfo is None:
            past = past.replace(tzinfo=timezone.utc)
        days = (datetime.now(timezone.utc) - past).days
    except (ValueError, TypeError):
        return 0.0
    return max(0.0, 1.0 - days / 30.0) * 0.5


class MemoryRetriever:
    """长期记忆按需检索器 / On-demand long-term memory retriever.

    Args:
        store: 记忆库实例；为 None 时创建默认库 /
            Memory store instance; creates the default store when None.
    """

    def __init__(self, store: Optional[MemoryStore] = None) -> None:
        self.store = store if store is not None else MemoryStore()

    def rank(self, task_desc: str, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """综合排序候选记忆 / Re-rank candidates.

        分数 = 相关度 + 访问热度(log) + 近期访问加分，降序返回。
        Score = relevance + log access frequency + recency, sorted desc.

        Args:
            task_desc: 任务描述 / Task description.
            candidates: 候选记忆 / Candidate memories.

        Returns:
            排序后的记忆 / Sorted memories.
        """
        keywords = tokenize(task_desc)

        def combined(mem: Dict[str, Any]) -> float:
            rel = relevance_score(
                keywords, mem.get("content"), mem.get("tags", []), mem.get("project")
            )
            freq = math.log1p(max(0, int(mem.get("access_count", 0))))
            return rel + freq * 0.4 + _recency_bonus(mem.get("accessed_at"))

        return sorted(candidates, key=combined, reverse=True)

    def retrieve_for_task(
        self, task_desc: str, max_items: int = 5, max_chars: int = 2000
    ) -> str:
        """为任务检索记忆并生成可注入文本 / Retrieve memories for a task.

        Args:
            task_desc: 任务描述 / Task description.
            max_items: 最多注入几条 / Max memories to inject.
            max_chars: 文本字符预算 / Character budget.

        Returns:
            可注入 prompt 的文本；无相关记忆时返回空串 /
            Prompt-injectable text, or "" when nothing is relevant.
        """
        if not task_desc or not task_desc.strip():
            return ""
        # 先按相关度多取候选，不做访问统计（避免污染排序依据）/
        # Fetch extra relevance-ranked candidates without tracking access yet.
        candidates = self.store.search(task_desc, top_k=max(max_items * 4, 20), track_access=False)
        if not candidates:
            return ""
        ranked = self.rank(task_desc, candidates)[:max_items]
        # 记录本次实际注入的记忆访问 / Record access for the ones actually injected.
        self.store.record_access([m["id"] for m in ranked])

        header = "[相关长期记忆 / Relevant long-term memories]"
        lines = [header]
        used = len(header)
        for i, m in enumerate(ranked, 1):
            project = m.get("project")
            block = f"\n{i}. [{m['category']}]" + (f" @{project}" if project else "")
            block += f" {m['content']}"
            if m.get("tags"):
                block += f"  (tags: {', '.join(str(t) for t in m['tags'])})"
            if used + len(block) > max_chars:
                break
            lines.append(block)
            used += len(block)
        return "\n".join(lines)
