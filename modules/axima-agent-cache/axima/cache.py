"""LLM 响应缓存 / LLM response cache.

确定性缓存 key（sha256）、TTL 过期、内存与文件缓存。只缓存
JSON 可序列化的数据，不用 pickle——避免反序列化任意代码的风险。
Deterministic cache keys (sha256), TTL expiry, memory and file caches.
Only JSON-serializable data is cached — no pickle, avoiding arbitrary-code
deserialization risk.

标准库实现，零重依赖 / Standard library only, no heavy deps.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional


def make_key(model: str, messages: Any, **params: Any) -> str:
    """生成确定性缓存 key / Build a deterministic cache key.

    用排序后的 JSON 序列化保证等价输入得到同一 key。
    Sorted JSON serialization ensures equivalent inputs give the same key.
    """
    payload = json.dumps(
        {"model": model, "messages": messages, "params": params},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass
class Entry:
    """一条缓存条目 / A cache entry."""

    value: Any
    expires_at: float

    def is_expired(self, now: Optional[float] = None) -> bool:
        """是否已过期 / Whether the entry has expired."""
        return (now if now is not None else time.time()) >= self.expires_at


class MemoryCache:
    """进程内 TTL 缓存 / In-process TTL cache."""

    def __init__(self, ttl: float = 300.0) -> None:
        self.ttl = ttl
        self._entries: Dict[str, Entry] = {}

    def get(self, key: str) -> Optional[Any]:
        """取缓存值，未命中或过期返回 None / Get value; None on miss/expiry."""
        entry = self._entries.get(key)
        if entry is None:
            return None
        if entry.is_expired():
            del self._entries[key]
            return None
        return entry.value

    def set(self, key: str, value: Any) -> None:
        """写入缓存（覆盖已有 key）/ Set a value (overwrites)."""
        self._entries[key] = Entry(value=value, expires_at=time.time() + self.ttl)

    def clear(self) -> None:
        """清空缓存 / Clear all entries."""
        self._entries.clear()

    @property
    def size(self) -> int:
        """条目数（含未清理的过期条目）/ Entry count (incl. uncleaned expired)."""
        return len(self._entries)


class FileCache:
    """基于 JSON 文件的持久化缓存 / JSON-file-backed persistent cache.

    文件格式为 ``{"key": {"value": ..., "expires_at": ...}}``，只用 JSON，
    加载时不会执行代码。
    File format is ``{"key": {"value": ..., "expires_at": ...}}``; JSON only,
    no code execution on load.
    """

    def __init__(self, path: str | Path, ttl: float = 300.0) -> None:
        self.path = Path(path)
        self.ttl = ttl
        self._entries: Dict[str, Entry] = self._load()

    def _load(self) -> Dict[str, Entry]:
        if not self.path.exists():
            return {}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return {}
        result: Dict[str, Entry] = {}
        for key, item in raw.items():
            if isinstance(item, dict) and "value" in item and "expires_at" in item:
                result[str(key)] = Entry(value=item["value"], expires_at=float(item["expires_at"]))
        return result

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            key: {"value": e.value, "expires_at": e.expires_at}
            for key, e in self._entries.items()
        }
        self.path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def get(self, key: str) -> Optional[Any]:
        """取缓存值，未命中或过期返回 None / Get value; None on miss/expiry."""
        entry = self._entries.get(key)
        if entry is None:
            return None
        if entry.is_expired():
            del self._entries[key]
            self._save()
            return None
        return entry.value

    def set(self, key: str, value: Any) -> None:
        """写入缓存并持久化 / Set a value and persist."""
        self._entries[key] = Entry(value=value, expires_at=time.time() + self.ttl)
        self._save()

    def clear(self) -> None:
        """清空缓存 / Clear all entries."""
        self._entries.clear()
        self._save()
