"""核心长期记忆库 / Core long-term memory store.

用一个 SQLite 文件持久化「跨项目通用」的记忆：踩坑经验、架构决策、个人
编码习惯与随手笔记。所有 Axima 工具共享同一个长期大脑，与单次对话的临时
上下文解耦。

Persist cross-project memories in a single SQLite file: pitfalls, architecture
decisions, personal coding habits and ad-hoc notes. All Axima tools can share
one long-term brain, decoupled from any single conversation's scratch context.

标准库实现，零重依赖 / Standard library only, no heavy deps.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence

__all__ = [
    "MemoryStore",
    "VALID_CATEGORIES",
    "tokenize",
    "relevance_score",
]

# 允许的记忆分类 / Allowed memory categories.
VALID_CATEGORIES = ("pitfall", "decision", "habit", "note")

# 关键词切分：英文/数字按词，中文按单字 / Keyword tokenizer: words for ASCII, chars for CJK.
_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]")


def _now() -> str:
    """当前 UTC 时间（ISO 8601，可字典序排序）/ Current UTC time (sortable ISO 8601)."""
    return datetime.now(timezone.utc).isoformat()


def tokenize(text: Optional[str]) -> List[str]:
    """把文本切成检索关键词（去重、保序）/ Tokenize text into search keywords.

    英文按词、中文按单字切分，并补充中文相邻双字词以提升短语匹配率。
    ASCII is split into words, CJK into single chars, plus CJK bigrams for
    better phrase matching.

    Args:
        text: 输入文本 / Input text.

    Returns:
        关键词列表 / List of keywords.
    """
    if not text:
        return []
    tokens: List[str] = [m.group(0).lower() for m in _TOKEN_RE.finditer(text)]
    # 中文双字词 / CJK bigrams.
    for run in re.findall(r"[\u4e00-\u9fff]+", text):
        for i in range(len(run) - 1):
            tokens.append(run[i : i + 2])
    # 去重保序 / Deduplicate preserving order.
    return list(dict.fromkeys(tokens))


def relevance_score(
    keywords: Sequence[str],
    content: Optional[str],
    tags: Sequence[str],
    project: Optional[str],
) -> float:
    """计算关键词与一条记忆的相关度 / Score keywords against one memory.

    标签命中权重最高、项目次之、正文最低，并给正文词频少量加分。
    Tag hits weigh most, project next, content least; small frequency bonus.

    Args:
        keywords: 检索关键词 / Search keywords.
        content: 记忆正文 / Memory content.
        tags: 标签列表 / Tag list.
        project: 项目名 / Project name.

    Returns:
        相关度分数（>=0）/ Relevance score (>= 0).
    """
    content_l = (content or "").lower()
    tags_l = " ".join(str(t) for t in (tags or [])).lower()
    project_l = (project or "").lower()
    score = 0.0
    for kw in keywords:
        if kw in tags_l:
            score += 4.0
        if kw in project_l:
            score += 3.0
        if kw in content_l:
            score += 1.0 + min(content_l.count(kw), 5) * 0.1
    return score


def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    """把数据库行转为字典（tags 解析为 list）/ Convert a row to a dict (tags parsed)."""
    data = dict(row)
    try:
        parsed = json.loads(data.get("tags") or "[]")
    except (ValueError, TypeError):
        parsed = []
    data["tags"] = parsed if isinstance(parsed, list) else []
    return data


def _default_db_path() -> str:
    """默认数据库路径 ~/.axima/mem.db / Default DB path."""
    return os.path.join(os.path.expanduser("~"), ".axima", "mem.db")


class MemoryStore:
    """跨项目长期记忆库 / Cross-project long-term memory store.

    用一个 SQLite 表存储记忆，提供增删查改、关键词检索与统计。
    Stores memories in one SQLite table with CRUD, keyword search and stats.

    Args:
        db_path: 数据库文件路径，默认 ~/.axima/mem.db；传 ``":memory:"``
            使用内存库 / DB file path (default ~/.axima/mem.db);
            ``":memory:"`` for an in-memory DB.
    """

    def __init__(self, db_path: Optional[str] = None) -> None:
        self.db_path = db_path or _default_db_path()
        if self.db_path != ":memory:":
            parent = os.path.dirname(os.path.abspath(self.db_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._create_table()

    def _create_table(self) -> None:
        """建表（幂等）/ Create the table (idempotent)."""
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS memories (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                category     TEXT NOT NULL,
                project      TEXT,
                content      TEXT NOT NULL,
                tags         TEXT NOT NULL DEFAULT '[]',
                created_at   TEXT NOT NULL,
                accessed_at  TEXT NOT NULL,
                access_count INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        self.conn.commit()

    def close(self) -> None:
        """关闭连接 / Close the connection."""
        self.conn.close()

    def __enter__(self) -> "MemoryStore":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def add(
        self,
        category: str,
        content: str,
        project: Optional[str] = None,
        tags: Optional[Sequence[str]] = None,
    ) -> int:
        """新增一条记忆 / Add a memory.

        Args:
            category: 分类（pitfall/decision/habit/note）/ Category.
            content: 记忆正文 / Memory content.
            project: 项目名（可选，None 表示跨项目通用）/ Project (optional).
            tags: 标签列表 / Tag list.

        Returns:
            新记忆的 id / New memory id.

        Raises:
            ValueError: 分类非法 / Invalid category.
        """
        if category not in VALID_CATEGORIES:
            raise ValueError(
                f"invalid category {category!r}, expected one of {VALID_CATEGORIES}"
            )
        now = _now()
        cur = self.conn.execute(
            """INSERT INTO memories
               (category, project, content, tags, created_at, accessed_at, access_count)
               VALUES (?, ?, ?, ?, ?, ?, 0)""",
            (
                category,
                project,
                content,
                json.dumps(list(tags or []), ensure_ascii=False),
                now,
                now,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def get(self, id: int) -> Optional[Dict[str, Any]]:
        """按 id 取记忆，不存在返回 None / Get a memory by id, None if missing."""
        row = self.conn.execute("SELECT * FROM memories WHERE id = ?", (id,)).fetchone()
        return _row_to_dict(row) if row is not None else None

    def update(self, id: int, **fields: Any) -> bool:
        """更新指定字段 / Update given fields.

        只允许更新 category/content/project/tags，参数化列名防注入。
        Only category/content/project/tags are updatable; column names are
        whitelisted to avoid injection.

        Returns:
            True 表示记录存在并已更新 / True if the record existed.
        """
        allowed = {"category", "content", "project", "tags"}
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return self.get(id) is not None
        if "category" in updates and updates["category"] not in VALID_CATEGORIES:
            raise ValueError(f"invalid category {updates['category']!r}")
        if "tags" in updates:
            updates["tags"] = json.dumps(list(updates["tags"] or []), ensure_ascii=False)
        sets = ", ".join(f"{k} = ?" for k in updates)
        cur = self.conn.execute(
            f"UPDATE memories SET {sets} WHERE id = ?",
            (*updates.values(), id),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def delete(self, id: int) -> bool:
        """删除一条记忆 / Delete a memory; True if a row was removed."""
        cur = self.conn.execute("DELETE FROM memories WHERE id = ?", (id,))
        self.conn.commit()
        return cur.rowcount > 0

    def search(
        self,
        query: str,
        category: Optional[str] = None,
        project: Optional[str] = None,
        top_k: int = 5,
        track_access: bool = True,
    ) -> List[Dict[str, Any]]:
        """关键词检索记忆（content + tags + project）/ Keyword search.

        按相关度降序返回，可选分类/项目过滤；默认记录命中项的访问统计。
        Returns matches ranked by relevance (desc), with optional filters;
        records access stats for returned items by default.

        Args:
            query: 查询文本 / Query text.
            category: 分类过滤 / Category filter.
            project: 项目过滤 / Project filter.
            top_k: 最多返回条数 / Max results.
            track_access: 是否更新 accessed_at/access_count /
                Whether to update access stats.

        Returns:
            命中记忆字典列表 / List of matched memory dicts.
        """
        keywords = tokenize(query)
        if not keywords:
            return []
        where: List[str] = []
        params: List[Any] = []
        if category is not None:
            where.append("category = ?")
            params.append(category)
        if project is not None:
            where.append("project = ?")
            params.append(project)
        sql = "SELECT * FROM memories" + (" WHERE " + " AND ".join(where) if where else "")
        rows = [ _row_to_dict(r) for r in self.conn.execute(sql, params).fetchall() ]

        scored = [
            (relevance_score(keywords, r["content"], r["tags"], r["project"]), r)
            for r in rows
        ]
        scored = [(s, r) for s, r in scored if s > 0]
        scored.sort(key=lambda pair: pair[0], reverse=True)
        results = [r for _, r in scored[:top_k]]

        if results and track_access:
            self.record_access([r["id"] for r in results])
        return results

    def record_access(self, ids: Iterable[int]) -> None:
        """记录访问：access_count +1、刷新 accessed_at / Record accesses."""
        now = _now()
        self.conn.executemany(
            "UPDATE memories SET access_count = access_count + 1, accessed_at = ? WHERE id = ?",
            [(now, i) for i in ids],
        )
        self.conn.commit()

    def list_all(
        self,
        category: Optional[str] = None,
        project: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """列出全部记忆（可选过滤），按 id 升序 / List all memories by id."""
        where: List[str] = []
        params: List[Any] = []
        if category is not None:
            where.append("category = ?")
            params.append(category)
        if project is not None:
            where.append("project = ?")
            params.append(project)
        sql = "SELECT * FROM memories" + (" WHERE " + " AND ".join(where) if where else "")
        sql += " ORDER BY id ASC"
        return [ _row_to_dict(r) for r in self.conn.execute(sql, params).fetchall() ]

    def import_records(self, records: Iterable[Dict[str, Any]]) -> int:
        """整条恢复记忆（保留 id/时间戳/访问数）/ Restore full records.

        用于导入备份，保留原始 id 与统计字段；同 id 覆盖。
        Used by import; preserves original ids/stats; same id overwrites.

        Returns:
            导入条数 / Number of records imported.
        """
        count = 0
        for r in records:
            tags = r.get("tags", [])
            if isinstance(tags, str):
                tags_json = tags
            else:
                tags_json = json.dumps(list(tags or []), ensure_ascii=False)
            self.conn.execute(
                """INSERT OR REPLACE INTO memories
                   (id, category, project, content, tags, created_at, accessed_at, access_count)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    int(r["id"]),
                    r["category"],
                    r.get("project"),
                    r["content"],
                    tags_json,
                    r.get("created_at") or _now(),
                    r.get("accessed_at") or _now(),
                    int(r.get("access_count", 0)),
                ),
            )
            count += 1
        self.conn.commit()
        return count

    def stats(self) -> Dict[str, Any]:
        """统计概览 / Summary stats.

        Returns:
            含 total、by_category、by_project、total_accesses 的字典 /
            Dict with total, by_category, by_project, total_accesses.
        """
        rows = self.conn.execute(
            "SELECT category, project, access_count FROM memories"
        ).fetchall()
        by_category: Dict[str, int] = {}
        by_project: Dict[str, int] = {}
        total_accesses = 0
        for r in rows:
            by_category[r["category"]] = by_category.get(r["category"], 0) + 1
            key = r["project"] if r["project"] is not None else "(global)"
            by_project[key] = by_project.get(key, 0) + 1
            total_accesses += int(r["access_count"])
        return {
            "total": len(rows),
            "by_category": by_category,
            "by_project": by_project,
            "total_accesses": total_accesses,
        }
