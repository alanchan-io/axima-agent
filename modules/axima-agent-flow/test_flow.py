"""统一测试入口 / Unified test entry point.

运行 axima-agent-flow 全部测试，全部通过则打印
``[PASS] axima-agent-flow all tests passed``。

纯标准库（unittest 风格断言，零第三方依赖），使用临时目录。
Pure standard library (unittest-style assertions, zero third-party deps),
temporary directories only.

运行方式 / Run::

    py test_flow.py
    python test_flow.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import traceback
from typing import List

# 确保同目录模块可直接导入 / Ensure sibling imports.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flow import Flow, FlowError


def test_run_all_steps() -> None:
    flow = Flow("f", ["a", "b", "c"])
    executed: List[str] = []
    ok = flow.run(lambda step: executed.append(step))
    assert ok is True
    assert executed == ["a", "b", "c"]
    assert flow.complete is True


def test_failure_stops_and_records() -> None:
    flow = Flow("f", ["a", "b", "c"])

    def handler(step: str) -> None:
        if step == "b":
            raise RuntimeError("boom")

    ok = flow.run(handler)
    assert ok is False
    assert flow.failed_step == "b"
    assert flow.state("a").status == "done"
    assert flow.state("b").status == "failed"
    assert flow.state("b").last_error == "boom"
    assert flow.state("c").status == "pending"


def test_resume_skips_done_steps() -> None:
    flow = Flow("f", ["a", "b"])
    executed: List[str] = []

    def fail_first(step: str) -> None:
        executed.append(step)
        if step == "a":
            raise RuntimeError("fail")

    flow.run(fail_first)
    assert flow.state("a").status == "failed"

    # 模拟恢复：把 a 标完成，再跑一次
    flow.state("a").status = "done"
    executed.clear()
    ok = flow.run(lambda step: executed.append(step))
    assert ok is True
    assert executed == ["b"]


def test_attempts_counted() -> None:
    flow = Flow("f", ["a"])
    flow.run(lambda step: None)
    # resume skips done steps; force a rerun to count another attempt.
    flow.run(lambda step: None, resume=False)
    assert flow.state("a").attempts == 2


def test_unknown_step_raises() -> None:
    flow = Flow("f", ["a"])
    try:
        flow.state("missing")
        raise AssertionError("expected FlowError")
    except FlowError as exc:
        assert "unknown" in str(exc)


def test_checkpoint_roundtrip() -> None:
    flow = Flow("f", ["a", "b"])
    flow.run(lambda step: None)
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "checkpoint.json")
        flow.save_checkpoint(path)
        loaded = Flow.load_checkpoint(path)
        assert loaded.name == "f"
        assert loaded.steps == ["a", "b"]
        assert loaded.complete is True
        assert loaded.state("a").attempts == 1


def main() -> int:
    tests = [
        test_run_all_steps,
        test_failure_stops_and_records,
        test_resume_skips_done_steps,
        test_attempts_counted,
        test_unknown_step_raises,
        test_checkpoint_roundtrip,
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
        print(f"[FAIL] axima-agent-flow: {failures} test(s) failed")
        return 1
    print("[PASS] axima-agent-flow all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
