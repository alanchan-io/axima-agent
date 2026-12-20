"""分层记忆 / Layered Memory.

把 Agent 的记忆分成三层，按需检索、按预算注入，避免把全部上下文塞进 prompt：

- ``workspace``（工作区）：当前任务的进度与临时状态，随任务结束可丢弃。
- ``experience``（经验库）：历史经验（成功/失败教训），可跨任务复用。
- ``rules``（项目规范）：AXIMA.md 等不变的项目规则，始终优先注入。

Split agent memory into three layers, retrieved on demand and injected within
a token budget, avoiding stuffing all context into the prompt:

- ``workspace``: current task progress and scratch state, disposable per task.
- ``experience``: reusable lessons from past tasks (successes and failures).
- ``rules``: immutable project rules (e.g. AXIMA.md), always injected first.

标准库实现，零重依赖 / Standard library only, no heavy deps.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence


def _estimate_tokens(text: str) -> int:
    """估算 token 数（与 prompt_cache 一致的启发式）/ Estimate token count.

    使用保守的 ceil(len(chars)/2) 作为估算，避免低估注入成本。
    Uses a conservative ceil(len(chars)/2) to avoid understating injection cost.

    Args:
        text: 文本 / Text.

    Returns:
        估算 token 数 / Estimated token count.
    """
    return max(1, (len(text) + 1) // 2) if text else 0


@dataclass
class MemoryEntry:
    """单条记忆条目 / A single memory entry.

    Attributes:
        content: 记忆正文 / Memory text.
        tags: 关键词标签，用于检索 / Keyword tags for retrieval.
        source: 来源标识（可选）/ Optional source identifier.
    """

    content: str
    tags: List[str] = field(default_factory=list)
    source: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典 / Serialize to a dict."""
        return {"content": self.content, "tags": list(self.tags), "source": self.source}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MemoryEntry":
        """从字典反序列化 / Deserialize from a dict."""
        return cls(
            content=str(data.get("content", "")),
            tags=list(data.get("tags", [])),
            source=str(data.get("source", "")),
        )


class LayeredMemory:
    """三层记忆容器 / Three-layer memory container.

    提供添加、检索、注入、持久化接口。检索采用简单关键词匹配（分词 + 交集
    打分），零依赖且足够用于经验库场景。

    Provides add / retrieve / inject / persistence APIs. Retrieval uses simple
    keyword matching (tokenization + overlap scoring) — dependency-free and
    sufficient for an experience store.

    Examples:
        >>> mem = LayeredMemory()
        >>> mem.add_experience("Use stdlib only", tags=["python", "deps"])
        >>> injected = mem.inject_relevant("avoid heavy deps in python", max_tokens=100)
        >>> "stdlib" in injected
        True
    """

    def __init__(self) -> None:
        """初始化空的三层记忆 / Initialize empty three-layer memory."""
        self.workspace: List[MemoryEntry] = []
        self.experience: List[MemoryEntry] = []
        self.rules: List[MemoryEntry] = []

    # ------------------------------------------------------------------ 添加
    def add_workspace(
        self,
        content: str,
        tags: Optional[Sequence[str]] = None,
        source: str = "",
    ) -> MemoryEntry:
        """添加一条工作区记忆（当前任务进度）/ Add a workspace memory entry.

        Args:
            content: 记忆正文 / Memory text.
            tags: 关键词标签 / Keyword tags.
            source: 来源标识 / Source identifier.

        Returns:
            新增的条目 / The created entry.
        """
        entry = MemoryEntry(content=content, tags=list(tags or []), source=source)
        self.workspace.append(entry)
        return entry

    def add_experience(
        self,
        content: str,
        tags: Optional[Sequence[str]] = None,
        source: str = "",
    ) -> MemoryEntry:
        """添加一条经验库记忆（历史经验）/ Add an experience memory entry.

        Args:
            content: 经验正文 / Experience text.
            tags: 关键词标签 / Keyword tags.
            source: 来源标识 / Source identifier.

        Returns:
            新增的条目 / The created entry.
        """
        entry = MemoryEntry(content=content, tags=list(tags or []), source=source)
        self.experience.append(entry)
        return entry

    def load_rules(self, path_or_text: str, is_path: Optional[bool] = None) -> MemoryEntry:
        """加载项目规范（如 AXIMA.md）到 rules 层。

        Load project rules (e.g. AXIMA.md) into the rules layer.

        Args:
            path_or_text: 文件路径或规则正文 / File path or rule text.
            is_path: 是否按路径处理；None 时自动判断（存在的文件按路径处理）。
                Whether to treat input as a path; auto-detected when None.

        Returns:
            新增的规则条目 / The created rule entry.

        Raises:
            FileNotFoundError: 显式指定路径且文件不存在时。
                If a path is explicitly given but the file does not exist.
        """
        if is_path is None:
            is_path = os.path.isfile(path_or_text)
        if is_path:
            if not os.path.isfile(path_or_text):
                raise FileNotFoundError(path_or_text)
            with open(path_or_text, "r", encoding="utf-8") as fh:
                content = fh.read()
            source = path_or_text
        else:
            content = path_or_text
            source = "inline"

        entry = MemoryEntry(content=content, tags=["rules"], source=source)
        self.rules.append(entry)
        return entry

    # ------------------------------------------------------------------ 检索
    @staticmethod
    def _tokenize(text: str) -> set[str]:
        """把文本切成小写词元 / Tokenize text into lowercase terms.

        同时支持英文单词与中文（按单字切分，便于关键词命中）。
        Supports both English words and Chinese (split per character).

        Args:
            text: 输入文本 / Input text.

        Returns:
            词元集合 / Set of terms.
        """
        text = text.lower()
        english = set(re.findall(r"[a-z0-9_]+", text))
        chinese = set(re.findall(r"[\u4e00-\u9fff]", text))
        return english | chinese

    def _score(self, query_terms: set[str], entry: MemoryEntry) -> int:
        """计算条目与查询的相关性得分 / Score an entry against the query.

        得分 = 标签命中数 * 2 + 正文命中数。
        Score = (tag hits * 2) + (content hits).

        Args:
            query_terms: 查询词元 / Query terms.
            entry: 候选条目 / Candidate entry.

        Returns:
            相关性得分（非负）/ Non-negative relevance score.
        """
        tag_terms: set[str] = set()
        for tag in entry.tags:
            tag_terms |= self._tokenize(tag)
        content_terms = self._tokenize(entry.content)
        return len(query_terms & tag_terms) * 2 + len(query_terms & content_terms)

    def retrieve(self, query: str, top_k: int = 5) -> List[MemoryEntry]:
        """按关键词相关性检索全部三层记忆 / Retrieve across all layers by keyword relevance.

        Args:
            query: 查询字符串 / Query string.
            top_k: 最多返回条数 / Maximum number of entries to return.

        Returns:
            按得分降序排列的条目列表 / Entries sorted by descending score.
        """
        query_terms = self._tokenize(query)
        if not query_terms:
            return []
        scored = [(self._score(query_terms, e), e) for e in self.experience + self.workspace + self.rules]
        scored = [(s, e) for s, e in scored if s > 0]
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [entry for _, entry in scored[:top_k]]

    def inject_relevant(self, query: str, max_tokens: int = 500) -> str:
        """按查询与预算注入最相关的记忆，返回格式化文本。

        Inject the most relevant memories within a token budget, returning a
        formatted string.

        注入顺序：rules 层始终优先（项目规范不可遗漏），随后按检索得分从高到低
        注入 experience 与 workspace，直到用尽 ``max_tokens`` 预算。

        Rules are always injected first (project rules must not be missed),
        followed by experience/workspace in descending relevance, until the
        ``max_tokens`` budget is exhausted.

        Args:
            query: 查询字符串 / Query string.
            max_tokens: token 预算 / Token budget.

        Returns:
            格式化后的注入文本 / Formatted injection text.
        """
        if max_tokens <= 0:
            return ""

        parts: List[str] = []
        used = 0

        # 1) 规则层始终优先 / Rules layer always first.
        for entry in self.rules:
            block = f"[rules] {entry.content}"
            cost = _estimate_tokens(block)
            if used + cost > max_tokens:
                break
            parts.append(block)
            used += cost

        # 2) 按相关性注入其余层 / Inject remaining layers by relevance.
        for entry in self.retrieve(query, top_k=20):
            if entry in self.rules:
                continue
            layer = "workspace" if entry in self.workspace else "experience"
            block = f"[{layer}] {entry.content}"
            cost = _estimate_tokens(block)
            if used + cost > max_tokens:
                continue
            parts.append(block)
            used += cost

        return "\n".join(parts)

    # ------------------------------------------------------------------ 持久化
    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典 / Serialize to a dict."""
        return {
            "workspace": [e.to_dict() for e in self.workspace],
            "experience": [e.to_dict() for e in self.experience],
            "rules": [e.to_dict() for e in self.rules],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LayeredMemory":
        """从字典反序列化 / Deserialize from a dict."""
        mem = cls()
        mem.workspace = [MemoryEntry.from_dict(d) for d in data.get("workspace", [])]
        mem.experience = [MemoryEntry.from_dict(d) for d in data.get("experience", [])]
        mem.rules = [MemoryEntry.from_dict(d) for d in data.get("rules", [])]
        return mem

    def save(self, path: str) -> None:
        """保存记忆到 JSON 文件 / Save memory to a JSON file.

        Args:
            path: 目标文件路径 / Target file path.
        """
        parent = os.path.dirname(os.path.abspath(path))
        if parent and not os.path.isdir(parent):
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path: str) -> "LayeredMemory":
        """从 JSON 文件加载记忆 / Load memory from a JSON file.

        Args:
            path: 源文件路径 / Source file path.

        Returns:
            恢复的 LayeredMemory 实例 / The restored LayeredMemory instance.
        """
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return cls.from_dict(data)

    def __len__(self) -> int:
        """返回三层记忆总条目数 / Return total entry count across layers."""
        return len(self.workspace) + len(self.experience) + len(self.rules)


def _self_test() -> None:
    """运行模块内自检 / Run module-level self-check."""
    import tempfile

    mem = LayeredMemory()
    mem.add_workspace("Task: implement axima-flux", tags=["task", "flux"])
    mem.add_experience("Use stdlib only to avoid heavy deps", tags=["python", "deps"])
    mem.add_experience("Always write tests before release", tags=["testing"])
    mem.load_rules("Project rule: never commit secrets", is_path=False)

    # 按 query 检索命中 / Query retrieval hits the expected experience.
    results = mem.retrieve("avoid heavy deps in python")
    assert any("stdlib" in e.content for e in results), results

    # 注入内容含规则与命中经验 / Injection contains rules and hit experience.
    injected = mem.inject_relevant("avoid heavy deps in python", max_tokens=500)
    assert "[rules]" in injected, injected
    assert "stdlib" in injected, injected

    # 保存/加载往返 / Save-load round trip.
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "memory.json")
        mem.save(path)
        loaded = LayeredMemory.load(path)
        assert len(loaded) == len(mem), (len(loaded), len(mem))
        assert any("stdlib" in e.content for e in loaded.experience)

    print("[OK] layered_memory self-test passed")


if __name__ == "__main__":
    # 支持以脚本方式运行（相对导入需要绝对化的兜底）。
    _self_test()
