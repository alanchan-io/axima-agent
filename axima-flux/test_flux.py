"""统一测试入口 / Unified test entry point.

运行 axima-flux 全部模块的测试，全部通过则打印
``[PASS] axima-flux all tests passed``。

运行方式 / Run::

    py test_flux.py
    python test_flux.py

纯标准库实现（unittest 风格断言，零第三方依赖）。
Pure standard library (unittest-style asserts, zero third-party deps).
"""

from __future__ import annotations

import os
import sys
import tempfile
import traceback

# 确保同目录模块可直接导入（目录名含连字符，不能作为包名）/ Ensure sibling imports.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tool_pruning import prune_tool_output
from prompt_cache import cache_friendly_messages
from layered_memory import LayeredMemory


def test_tool_pruning() -> None:
    """测试工具输出蒸馏 / Test tool output pruning."""
    # 1000 行编译日志，含 3 行 error / 1000-line build log with 3 error lines.
    lines = []
    for i in range(1000):
        if i in (200, 500, 800):
            lines.append(f"[ERROR] compilation failed at step {i}")
        else:
            lines.append(f"compiling module {i}: ok")
    log = "\n".join(lines)

    result = prune_tool_output(log, max_lines=50)
    result_lines = result.splitlines()
    assert len(result_lines) < 60, f"蒸馏后应 <60 行，实际 {len(result_lines)}"
    for i in (200, 500, 800):
        expected = f"[ERROR] compilation failed at step {i}"
        assert expected in result, f"丢失错误行: {expected}"
    assert "lines pruned" in result

    # 自定义保留关键词 / Custom keep pattern.
    log2 = "warning line\n" * 40 + "CUSTOM_MARKER here\n" + "ok\n" * 40
    result2 = prune_tool_output(log2, max_lines=20, keep_patterns=["CUSTOM_MARKER"])
    assert "CUSTOM_MARKER" in result2

    # Traceback 段保留 / Traceback preserved.
    tb = "start\n" + "\n".join(
        [
            "Traceback (most recent call last):",
            '  File "a.py", line 1, in <module>',
            "    raise ValueError('x')",
            "ValueError: x",
        ]
    ) + "\n" + "ok\n" * 100
    tb_result = prune_tool_output(tb, max_lines=20)
    assert "Traceback" in tb_result and "ValueError: x" in tb_result

    # 短文本原样返回 / Short text unchanged.
    short = "a\nb\nc"
    assert prune_tool_output(short, max_lines=50) == short


def test_prompt_cache() -> None:
    """测试前缀缓存对齐 / Test prompt cache alignment."""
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

    # 静态内容在前 / Static content first.
    front = " ".join(str(m["content"]) for m in reordered[:3])
    assert "You are a helpful assistant" in front
    assert "TOOL_DEFS" in front
    assert "AXIMA.md" in front
    assert stats["static_messages"] == 3

    # 动态时间戳/行号被移除 / Volatile content scrubbed.
    dynamic_text = " ".join(str(m["content"]) for m in reordered[3:])
    assert "2026-12-21" not in dynamic_text
    assert "line 42" not in dynamic_text.lower()
    assert stats["cacheable_tokens"] > 0
    assert stats["total_tokens"] >= stats["cacheable_tokens"]


def test_layered_memory() -> None:
    """测试分层记忆 / Test layered memory."""
    mem = LayeredMemory()
    mem.add_workspace("Task: implement axima-flux", tags=["task", "flux"])
    mem.add_experience("Use stdlib only to avoid heavy deps", tags=["python", "deps"])
    mem.add_experience("Always write tests before release", tags=["testing"])
    mem.load_rules("Project rule: never commit secrets", is_path=False)

    # query 检索命中 / Query retrieval hits.
    results = mem.retrieve("avoid heavy deps in python")
    assert any("stdlib" in e.content for e in results), results

    # 注入含规则与命中经验 / Injection contains rules and hit experience.
    injected = mem.inject_relevant("avoid heavy deps in python", max_tokens=500)
    assert "[rules]" in injected
    assert "stdlib" in injected

    # 预算为 0 时返回空 / Zero budget returns empty.
    assert mem.inject_relevant("anything", max_tokens=0) == ""

    # 保存/加载往返 / Save-load round trip.
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "memory.json")
        mem.save(path)
        loaded = LayeredMemory.load(path)
        assert len(loaded) == len(mem)
        assert any("stdlib" in e.content for e in loaded.experience)
        assert any("never commit secrets" in e.content for e in loaded.rules)


def main() -> int:
    """运行所有测试 / Run all tests.

    Returns:
        0 表示全部通过，1 表示存在失败 / 0 if all pass, 1 otherwise.
    """
    tests = [
        ("tool_pruning", test_tool_pruning),
        ("prompt_cache", test_prompt_cache),
        ("layered_memory", test_layered_memory),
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
        print(f"[FAIL] axima-flux: {failed}/{len(tests)} tests failed")
        return 1

    print("[PASS] axima-flux all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
