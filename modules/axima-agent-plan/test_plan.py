"""统一测试入口 / Unified test entry point.

运行 axima-agent-plan 全部测试，全部通过则打印
``[PASS] axima-agent-plan all tests passed``。

纯标准库（unittest 风格断言，零第三方依赖），使用临时目录。
Pure standard library (unittest-style assertions, zero third-party deps),
temporary directories only.

运行方式 / Run::

    py test_plan.py
    python test_plan.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import traceback

# 确保同目录模块可直接导入 / Ensure sibling imports.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from plan import Plan, PlanError, Step


def test_topological_order() -> None:
    plan = Plan(goal="build")
    plan.add(Step(id="a"))
    plan.add(Step(id="b", depends_on=["a"]))
    plan.add(Step(id="c", depends_on=["b"]))
    assert plan.order() == ["a", "b", "c"]


def test_order_is_stable_for_independent_steps() -> None:
    plan = Plan()
    plan.add(Step(id="x"))
    plan.add(Step(id="y"))
    plan.add(Step(id="z"))
    assert plan.order() == ["x", "y", "z"]


def test_cycle_detection() -> None:
    plan = Plan()
    plan.add(Step(id="a", depends_on=["b"]))
    plan.add(Step(id="b", depends_on=["a"]))
    try:
        plan.order()
        raise AssertionError("expected PlanError for cycle")
    except PlanError as exc:
        assert "cycle" in str(exc)


def test_unknown_dependency_raises() -> None:
    plan = Plan()
    plan.add(Step(id="a", depends_on=["missing"]))
    try:
        plan.order()
        raise AssertionError("expected PlanError for unknown dependency")
    except PlanError as exc:
        assert "unknown" in str(exc)


def test_ready_respects_dependencies() -> None:
    plan = Plan()
    plan.add(Step(id="a"))
    plan.add(Step(id="b", depends_on=["a"]))
    assert plan.ready() == ["a"]
    plan.complete("a")
    assert plan.ready() == ["b"]
    assert plan.is_complete is False
    plan.complete("b")
    assert plan.is_complete is True


def test_retry_returns_pending_then_failed() -> None:
    plan = Plan()
    plan.add(Step(id="a", retries=1))
    assert plan.fail("a") is True
    assert plan.get("a").status == "pending"
    assert plan.fail("a") is False
    assert plan.get("a").status == "failed"


def test_duplicate_id_raises() -> None:
    plan = Plan()
    plan.add(Step(id="a"))
    try:
        plan.add(Step(id="a"))
        raise AssertionError("expected PlanError for duplicate id")
    except PlanError as exc:
        assert "duplicate" in str(exc)


def test_json_roundtrip() -> None:
    plan = Plan(goal="ship")
    plan.add(Step(id="a", description="first"))
    plan.add(Step(id="b", depends_on=["a"], retries=2))
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "plan.json")
        plan.write_json(path)
        loaded = Plan.read_json(path)
        assert loaded.goal == "ship"
        assert [s.id for s in loaded.steps] == ["a", "b"]
        assert loaded.get("b").depends_on == ["a"]
        assert loaded.get("b").retries == 2


def main() -> int:
    tests = [
        test_topological_order,
        test_order_is_stable_for_independent_steps,
        test_cycle_detection,
        test_unknown_dependency_raises,
        test_ready_respects_dependencies,
        test_retry_returns_pending_then_failed,
        test_duplicate_id_raises,
        test_json_roundtrip,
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
        print(f"[FAIL] axima-agent-plan: {failures} test(s) failed")
        return 1
    print("[PASS] axima-agent-plan all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
