"""前缀缓存对齐 / Prompt Cache Alignment.

大语言模型 API（如 Anthropic Prompt Caching、OpenAI 自动前缀缓存）只对
「完全相同的 prompt 前缀」计费折扣。本模块把对话消息重排为缓存友善布局：
不变内容（系统指令、工具定义、项目规则）锁在最前面，动态内容（时间戳、
行号）被清除，从而最大化可缓存前缀长度，显著节省 token 与延迟。

LLM APIs (Anthropic Prompt Caching, OpenAI automatic prefix caching) only
discount *identical* prompt prefixes. This module rearranges chat messages
into a cache-friendly layout: immutable content (system instructions, tool
definitions, project rules) is locked at the very front, while volatile
content (timestamps, line numbers) is scrubbed, maximizing the cacheable
prefix length and saving tokens/latency.

标准库实现，零重依赖 / Standard library only, no heavy deps.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

# 每回合会变化、应被清除的动态内容模式 / Volatile patterns scrubbed each turn.
_VOLATILE_PATTERNS: Tuple[re.Pattern[str], ...] = (
    # ISO 时间戳 / ISO timestamps: 2026-12-21T12:34:56 / 2026-12-21 12:34:56
    re.compile(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?\b"),
    # 仅日期时间戳 / date-only: 2026-12-21
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    # 时间 HH:MM:SS / clock time
    re.compile(r"\b\d{1,2}:\d{2}:\d{2}(?:\.\d+)?\b"),
    # 行号标注 / line numbers: "line 42", "L123", "行:42"
    re.compile(r"\b(?:line|lineno|Ln?)\s*[:=#]?\s*\d+\b", re.IGNORECASE),
    re.compile(r"行\s*号?\s*[:：]?\s*\d+"),
    # Unix 时间戳 / Unix epoch timestamps (10-13 digits, standalone)
    re.compile(r"\b1[0-9]{9,12}\b"),
)


def _is_static_message(message: Any, static_prefixes: Sequence[str]) -> bool:
    """判断消息是否属于静态前缀 / Decide whether a message belongs to the static prefix.

    匹配规则：消息的 ``content`` 包含任一 ``static_prefixes`` 标记，或消息的
    ``role`` 为 ``system``（系统消息天生是静态的）。

    A message is static if its ``content`` contains any marker from
    ``static_prefixes`` or its ``role`` is ``system`` (system messages are
    inherently static).

    Args:
        message: 消息字典 / A message dict.
        static_prefixes: 静态内容标记列表 / List of static-content markers.

    Returns:
        True 表示静态 / True if static.
    """
    if not isinstance(message, dict):
        return False
    if message.get("role") == "system":
        return True
    content = str(message.get("content", ""))
    return any(marker and marker in content for marker in static_prefixes)


def _scrub_dynamic(text: str) -> str:
    """清除文本中的动态时间戳与行号 / Scrub volatile timestamps and line numbers.

    Args:
        text: 原始文本 / Raw text.

    Returns:
        清除后的文本 / Scrubbed text.
    """
    result = text
    for pattern in _VOLATILE_PATTERNS:
        result = pattern.sub("[dynamic]", result)
    # 折叠连续出现的 [dynamic] 标记 / Collapse repeated markers.
    result = re.sub(r"(?:\[dynamic\]\s*){2,}", "[dynamic] ", result)
    return result


def _estimate_tokens(text: str) -> int:
    """估算 token 数 / Estimate token count.

    使用启发式：中英文混合文本约 2 字符/token，纯英文约 4 字符/token。
    这里用保守的 ceil(len(chars)/2) 作为上界估算，避免低估缓存价值。

    Heuristic: mixed CJK/English text ~2 chars/token, English ~4 chars/token.
    We use a conservative ceil(len(chars)/2) upper bound to avoid understating
    the cache value.

    Args:
        text: 文本 / Text.

    Returns:
        估算 token 数 / Estimated token count.
    """
    if not text:
        return 0
    return max(1, (len(text) + 1) // 2)


def cache_friendly_messages(
    messages: Sequence[Dict[str, Any]],
    static_prefixes: Optional[Sequence[str]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """把消息重排为缓存友善布局，并估算可缓存 token 数。

    Rearrange messages into a cache-friendly layout and estimate cacheable tokens.

    处理流程 / Pipeline:

    1. 分离静态消息（system 或命中 ``static_prefixes``）与动态消息。
       Split static (system / matched markers) and dynamic messages.
    2. 静态消息原样前置（保持原有相对顺序），动态消息后置。
       Static messages first (stable relative order), dynamic messages after.
    3. 对动态消息调用 :func:`_scrub_dynamic` 清除时间戳/行号。
       Scrub volatile timestamps/line numbers from dynamic messages.
    4. 统计可缓存前缀连续长度并返回 stats。
       Compute the cacheable prefix length and return stats.

    Args:
        messages: 消息列表，每个元素为含 ``role`` 与 ``content`` 的字典。
            List of messages, each a dict with ``role`` and ``content``.
        static_prefixes: 静态内容标记（如 ``["AXIMA.md", "TOOL_DEFS"]``）。
            Markers of static content.

    Returns:
        ``(reordered_messages, stats)`` 二元组。``stats`` 包含：
        ``cacheable_tokens``（可缓存前缀 token 估算）、``total_tokens``、
        ``static_messages``（静态消息数）、``dynamic_messages``（动态消息数）。

        A tuple ``(reordered_messages, stats)`` where ``stats`` contains
        ``cacheable_tokens``, ``total_tokens``, ``static_messages`` and
        ``dynamic_messages``.

    Examples:
        >>> msgs = [
        ...     {"role": "user", "content": "hi 2026-12-21 12:00:00"},
        ...     {"role": "system", "content": "RULES v1"},
        ... ]
        >>> reordered, stats = cache_friendly_messages(msgs)
        >>> reordered[0]["role"]
        'system'
        >>> "2026-12-21" in reordered[-1]["content"]
        False
    """
    if static_prefixes is None:
        static_prefixes = ()

    static_messages: List[Dict[str, Any]] = []
    dynamic_messages: List[Dict[str, Any]] = []

    for message in messages:
        if _is_static_message(message, static_prefixes):
            # 静态消息原样保留 / Keep static messages verbatim.
            static_messages.append(dict(message))
        else:
            # 动态消息：复制并清除动态内容 / Copy dynamic messages and scrub volatile content.
            cleaned = dict(message)
            if isinstance(cleaned.get("content"), str):
                cleaned["content"] = _scrub_dynamic(cleaned["content"])
            dynamic_messages.append(cleaned)

    reordered = static_messages + dynamic_messages

    # 统计可缓存 token：从第一条消息起连续静态的部分 / Cacheable prefix = leading static run.
    prefix_text_parts: List[str] = []
    for message in reordered:
        content = message.get("content", "")
        if not isinstance(content, str):
            content = str(content)
        prefix_text_parts.append(f"{message.get('role', '')}: {content}")

    cacheable_tokens = 0
    for message, part in zip(reordered, prefix_text_parts):
        if _is_static_message(message, static_prefixes):
            cacheable_tokens += _estimate_tokens(part)
        else:
            break

    total_tokens = sum(_estimate_tokens(part) for part in prefix_text_parts)

    stats: Dict[str, int] = {
        "cacheable_tokens": cacheable_tokens,
        "total_tokens": total_tokens,
        "static_messages": len(static_messages),
        "dynamic_messages": len(dynamic_messages),
    }
    return reordered, stats


def _self_test() -> None:
    """运行模块内自检 / Run module-level self-check."""
    messages = [
        {"role": "user", "content": "run at line 42, time 2026-12-21 12:34:56"},
        {"role": "user", "content": "TOOL_DEFS: search, read, write"},
        {"role": "assistant", "content": "done at 2026-12-21T13:00:00Z"},
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "AXIMA.md rule: always use stdlib"},
    ]
    reordered, stats = cache_friendly_messages(
        messages, static_prefixes=["TOOL_DEFS", "AXIMA.md"]
    )

    # 静态内容在前（前三条均为静态）/ Static content first (first 3 are static).
    front_text = " ".join(str(m["content"]) for m in reordered[:3])
    assert "You are a helpful assistant" in front_text, front_text
    assert "TOOL_DEFS" in front_text
    assert "AXIMA.md" in front_text
    assert stats["static_messages"] == 3, stats

    # 动态时间戳/行号被移除 / Volatile content scrubbed.
    dynamic_text = " ".join(str(m["content"]) for m in reordered[3:])
    assert "2026-12-21" not in dynamic_text, dynamic_text
    assert "line 42" not in dynamic_text.lower(), dynamic_text
    assert stats["cacheable_tokens"] > 0, stats

    print("[OK] prompt_cache self-test passed")


if __name__ == "__main__":
    _self_test()
