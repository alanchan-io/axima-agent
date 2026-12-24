"""统一测试入口 / Unified test entry point.

运行 axima-agent-cache 全部测试，全部通过则打印
``[PASS] axima-agent-cache all tests passed``。

纯标准库（unittest 风格断言，零第三方依赖），使用临时目录。
Pure standard library (unittest-style assertions, zero third-party deps),
temporary directories only.

运行方式 / Run::

    py test_cache.py
    python test_cache.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
import traceback

# 确保同目录模块可直接导入 / Ensure sibling imports.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cache import Entry, FileCache, MemoryCache, make_key


def test_make_key_deterministic() -> None:
    a = make_key("m", [{"role": "user", "content": "hi"}], temperature=0.5)
    b = make_key("m", [{"role": "user", "content": "hi"}], temperature=0.5)
    assert a == b
    assert len(a) == 64


def test_make_key_params_order_independent() -> None:
    a = make_key("m", "x", temperature=0.5, top_p=1.0)
    b = make_key("m", "x", top_p=1.0, temperature=0.5)
    assert a == b


def test_make_key_differs_on_input() -> None:
    a = make_key("m", "hello")
    b = make_key("m", "world")
    assert a != b


def test_memory_cache_hit_miss() -> None:
    c = MemoryCache(ttl=60.0)
    assert c.get("k") is None
    c.set("k", {"answer": 42})
    assert c.get("k") == {"answer": 42}
    assert c.size == 1
    c.clear()
    assert c.get("k") is None


def test_memory_cache_ttl_expiry() -> None:
    c = MemoryCache(ttl=0.01)
    c.set("k", "v")
    assert c.get("k") == "v"
    time.sleep(0.02)
    assert c.get("k") is None
    assert c.size == 0


def test_entry_is_expired() -> None:
    past = Entry(value="v", expires_at=time.time() - 1)
    future = Entry(value="v", expires_at=time.time() + 100)
    assert past.is_expired() is True
    assert future.is_expired() is False


def test_file_cache_persists() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "cache.json")
        c1 = FileCache(path, ttl=60.0)
        c1.set("k", {"text": "cached"})
        c2 = FileCache(path, ttl=60.0)
        assert c2.get("k") == {"text": "cached"}


def test_file_cache_expiry_and_clear() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "cache.json")
        c = FileCache(path, ttl=0.01)
        c.set("k", "v")
        time.sleep(0.02)
        assert c.get("k") is None
        c.set("k2", "v2")
        c.clear()
        assert c.get("k2") is None


def main() -> int:
    tests = [
        test_make_key_deterministic,
        test_make_key_params_order_independent,
        test_make_key_differs_on_input,
        test_memory_cache_hit_miss,
        test_memory_cache_ttl_expiry,
        test_entry_is_expired,
        test_file_cache_persists,
        test_file_cache_expiry_and_clear,
    ]
    failures = 0
    for fn in tests:
        try:
            fn()
            print(f"[PASS] {fn.__name__}")
        except Exception:
            failures += 1
            print(f"[FAIL] {fn.__name__}")
            traceback.print_exc()

    if failures:
        print(f"[FAIL] axima-agent-cache: {failures} test(s) failed")
        return 1
    print("[PASS] axima-agent-cache all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
