"""统一测试入口 / Unified test entry point.

运行 axima-agent-trace 全部测试，全部通过则打印
``[PASS] axima-agent-trace all tests passed``。

纯标准库（unittest 风格断言，零第三方依赖），使用临时目录。
Pure standard library (unittest-style assertions, zero third-party deps),
temporary directories only.

运行方式 / Run::

    py test_trace.py
    python test_trace.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import traceback

# 确保同目录模块可直接导入 / Ensure sibling imports.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from trace import Timer, Trace, TraceEvent, read_jsonl


def test_record_llm_and_tool() -> None:
    trace = Trace(session_id="s1")
    trace.record_llm("gpt", input_tokens=10, output_tokens=5, duration_ms=20.0)
    trace.record_tool("search", duration_ms=7.0)

    assert len(trace.events) == 2
    assert trace.events[0].kind == "llm"
    assert trace.events[1].kind == "tool"
    assert trace.total_tokens == 15
    assert trace.total_duration_ms == 27.0
    assert trace.success is True


def test_failure_marks_trace_unsuccessful() -> None:
    trace = Trace()
    trace.record_tool("bad", success=False, error="boom")
    assert trace.success is False
    assert trace.events[0].error == "boom"


def test_jsonl_roundtrip() -> None:
    trace = Trace(session_id="s2")
    trace.record_llm("claude", input_tokens=3, output_tokens=4, metadata={"lang": "zh"})
    trace.record_tool("read", success=True)

    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "trace.jsonl")
        returned = trace.write_jsonl(path)
        assert os.path.exists(returned)

        loaded = read_jsonl(path)
        assert len(loaded) == 2
        assert loaded[0].kind == "llm"
        assert loaded[0].name == "claude"
        assert loaded[0].input_tokens == 3
        assert loaded[0].metadata["lang"] == "zh"
        assert loaded[1].kind == "tool"


def test_to_dict_has_summary_fields() -> None:
    trace = Trace(session_id="s3")
    trace.record_llm("m", input_tokens=1, output_tokens=2)
    data = trace.to_dict()
    assert data["session_id"] == "s3"
    assert data["total_tokens"] == 3
    assert data["success"] is True
    assert isinstance(data["events"], list)
    assert len(data["events"]) == 1


def test_timer_records_elapsed_ms() -> None:
    with Timer() as t:
        sum(range(100))
    assert t.elapsed_ms >= 0


def test_add_custom_event() -> None:
    trace = Trace()
    event = TraceEvent(kind="llm", name="custom", started_at=1.0, input_tokens=2)
    trace.add(event)
    assert trace.events[0] is event
    assert trace.total_tokens == 2


def main() -> int:
    tests = [
        test_record_llm_and_tool,
        test_failure_marks_trace_unsuccessful,
        test_jsonl_roundtrip,
        test_to_dict_has_summary_fields,
        test_timer_records_elapsed_ms,
        test_add_custom_event,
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
        print(f"[FAIL] axima-agent-trace: {failures} test(s) failed")
        return 1
    print("[PASS] axima-agent-trace all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
