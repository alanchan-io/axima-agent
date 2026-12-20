"""统一测试入口 / Unified test entry point.

运行 axima-mem 全部模块的测试，全部通过则打印
``[PASS] axima-mem all tests passed``。

所有测试均使用 tempfile 临时数据库，不污染真实 ~/.axima。
All tests use temporary databases via tempfile and never touch the real ~/.axima.

运行方式 / Run::

    py test_mem.py
    python test_mem.py

纯标准库实现（assert 断言，零第三方依赖）。
Pure standard library (assert-based, zero third-party deps).
"""

from __future__ import annotations

import os
import sys
import tempfile
import traceback

# 确保同目录模块可直接导入（目录名含连字符，不能作为包名）/ Ensure sibling imports.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from memory import MemoryStore, VALID_CATEGORIES, tokenize, relevance_score
from retriever import MemoryRetriever
from exporter import export_json, import_json


def test_memory_store() -> None:
    """测试核心记忆库 / Test the core memory store."""
    assert set(VALID_CATEGORIES) == {"pitfall", "decision", "habit", "note"}
    assert "sqlite" in tokenize("SQLite 路径")
    assert relevance_score(["sqlite"], "sqlite path", [], "") > 0

    with tempfile.TemporaryDirectory() as tmp:
        store = MemoryStore(os.path.join(tmp, "mem.db"))
        id1 = store.add("pitfall", "sqlite 默认路径要 expanduser", project="axima", tags=["sqlite", "path"])
        id2 = store.add("decision", "使用标准库避免重依赖", project=None, tags=["stdlib", "deps"])
        id3 = store.add("habit", "写中英双语 docstring", project="axima-mem", tags=["docstring"])
        id4 = store.add("note", "临时笔记", project="axima", tags=["misc"])

        # 统计 / Stats.
        stats = store.stats()
        assert stats["total"] == 4, stats
        assert stats["by_category"] == {"pitfall": 1, "decision": 1, "habit": 1, "note": 1}
        assert stats["by_project"]["axima"] == 2
        assert stats["total_accesses"] == 0

        # 读取 / Get.
        got = store.get(id1)
        assert got is not None and got["content"].endswith("expanduser")
        assert got["tags"] == ["sqlite", "path"]
        assert store.get(9999) is None

        # 检索：关键词命中 content/tags/project / Search across fields.
        r1 = store.search("sqlite path")
        assert [m["id"] for m in r1][0] == id1, r1
        r2 = store.search("docstring", category="habit")
        assert len(r2) == 1 and r2[0]["id"] == id3
        r3 = store.search("sqlite", project="axima")
        assert len(r3) == 1 and r3[0]["id"] == id1
        assert store.search("") == []

        # 访问统计随检索更新 / Access stats updated by search.
        assert store.get(id1)["access_count"] >= 1
        assert store.get(id1)["accessed_at"]

        # 更新 / Update.
        assert store.update(id1, content="sqlite 默认路径必须 expanduser（已修订）", tags=["sqlite"]) is True
        updated = store.get(id1)
        assert "已修订" in updated["content"]
        assert updated["tags"] == ["sqlite"]
        assert store.update(9999, content="x") is False
        try:
            store.update(id1, category="bogus")
            raise AssertionError("非法分类应抛 ValueError")
        except ValueError:
            pass

        # 删除 / Delete.
        assert store.delete(id4) is True
        assert store.delete(id4) is False
        assert store.get(id4) is None
        assert store.stats()["total"] == 3

        # 列表过滤 / list_all filters.
        assert len(store.list_all(category="habit")) == 1
        assert len(store.list_all(project="axima")) == 1
        assert len(store.list_all()) == 3
        store.close()


def test_retriever() -> None:
    """测试按需检索 / Test on-demand retrieval."""
    with tempfile.TemporaryDirectory() as tmp:
        store = MemoryStore(os.path.join(tmp, "mem.db"))
        a = store.add("pitfall", "处理缓存失效的踩坑经验：先清缓存再重试", project="axima", tags=["cache", "bug"])
        b = store.add("decision", "缓存策略采用 LRU 淘汰", project="axima", tags=["cache", "lru"])
        store.add("habit", "测试一律用临时目录", tags=["test"])

        retriever = MemoryRetriever(store)
        text = retriever.retrieve_for_task("处理缓存相关的问题", max_items=5, max_chars=2000)
        assert "[相关长期记忆" in text
        assert "缓存" in text
        assert "cache" in text

        # 访问热度优先 / Higher access count ranks first.
        store.record_access([b] * 5)
        ranked = retriever.rank("cache", [store.get(a), store.get(b)])
        assert ranked[0]["id"] == b, ranked

        # 字符预算 / Character budget.
        tiny = retriever.retrieve_for_task("缓存", max_chars=10)
        assert len(tiny) < 100, tiny
        assert retriever.retrieve_for_task("") == ""
        store.close()


def test_exporter() -> None:
    """测试导入导出 / Test export & import round-trip."""
    with tempfile.TemporaryDirectory() as tmp:
        db1 = os.path.join(tmp, "src.db")
        db2 = os.path.join(tmp, "dst.db")
        backup = os.path.join(tmp, "backup.json")

        src = MemoryStore(db1)
        src.add("pitfall", "中文内容备份测试", project="axima", tags=["备份", "中文"])
        src.add("decision", "use stdlib json", project=None, tags=["json"])
        src.record_access([1])
        before = src.list_all()

        n = export_json(src, backup)
        assert n == 2
        assert os.path.exists(backup)

        dst = MemoryStore(db2)
        imported = import_json(dst, backup)
        assert imported == 2
        assert dst.list_all() == before, (dst.list_all(), before)
        assert dst.stats()["total_accesses"] == src.stats()["total_accesses"]

        # 坏格式拒绝 / Reject bad format.
        bad = os.path.join(tmp, "bad.json")
        with open(bad, "w", encoding="utf-8") as f:
            f.write('{"format": "other", "entries": []}')
        try:
            import_json(dst, bad)
            raise AssertionError("错误格式应抛 ValueError")
        except ValueError:
            pass

        src.close()
        dst.close()


def main() -> int:
    """运行所有测试 / Run all tests.

    Returns:
        0 表示全部通过，1 表示存在失败 / 0 if all pass, 1 otherwise.
    """
    tests = [
        ("memory_store", test_memory_store),
        ("retriever", test_retriever),
        ("exporter", test_exporter),
    ]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"[PASS] {name}")
        except Exception:  # noqa: BLE001 - 测试入口需捕获全部异常以汇总
            failed += 1
            print(f"[FAIL] {name}")
            traceback.print_exc()

    if failed:
        print(f"[FAIL] axima-mem: {failed}/{len(tests)} tests failed")
        return 1

    print("[PASS] axima-mem all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
