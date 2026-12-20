"""导入导出 / Export & import.

把整个记忆库导出为 JSON 备份，或从备份恢复到新库，便于备份与跨设备迁移。
Export the whole store to a JSON backup, or restore it into a fresh store,
for backup and cross-device migration.

标准库实现，零重依赖 / Standard library only, no heavy deps.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List

from memory import MemoryStore

__all__ = ["export_json", "import_json"]

FORMAT = "axima-mem"
VERSION = 1


def export_json(store: MemoryStore, path: str) -> int:
    """导出记忆库为 JSON / Export a store to JSON.

    Args:
        store: 记忆库 / Memory store.
        path: 输出文件路径 / Output file path.

    Returns:
        导出的记忆条数 / Number of memories exported.
    """
    entries: List[Dict[str, Any]] = store.list_all()
    payload = {
        "format": FORMAT,
        "version": VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "count": len(entries),
        "entries": entries,
    }
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return len(entries)


def import_json(store: MemoryStore, path: str) -> int:
    """从 JSON 备份导入记忆 / Import memories from a JSON backup.

    保留原始 id、时间戳与访问统计；同 id 覆盖。
    Preserves original ids, timestamps and access stats; same id overwrites.

    Args:
        store: 目标记忆库 / Target memory store.
        path: 备份文件路径 / Backup file path.

    Returns:
        导入的记忆条数 / Number of memories imported.

    Raises:
        ValueError: 文件格式不匹配 / Format mismatch.
    """
    with open(path, "r", encoding="utf-8") as f:
        payload = json.load(f)
    if payload.get("format") != FORMAT:
        raise ValueError(f"unexpected backup format: {payload.get('format')!r}")
    entries = payload.get("entries", [])
    return store.import_records(entries)
