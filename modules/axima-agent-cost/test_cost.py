"""统一测试入口 / Unified test entry point.

运行 axima-agent-cost 全部测试，全部通过则打印
``[PASS] axima-agent-cost all tests passed``。

纯标准库（unittest 风格断言，零第三方依赖）。
Pure standard library (unittest-style assertions, zero third-party deps).

运行方式 / Run::

    py test_cost.py
    python test_cost.py
"""

from __future__ import annotations

import os
import sys
import traceback

# 确保同目录模块可直接导入 / Ensure sibling imports.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cost import Budget, CostError, CostTracker, Price


def test_price_cost() -> None:
    p = Price(input=2.5, output=10.0)
    # 1000 in + 1000 out = 2.5 + 10 = 12.5
    assert abs(p.cost(1000, 1000) - 0.0125) < 1e-9
    assert abs(p.cost(0, 0) - 0.0) < 1e-9


def test_tracker_record_and_totals() -> None:
    t = CostTracker()
    u1 = t.record("gpt-4o", 1000, 1000)   # 12.5
    u2 = t.record("gpt-4o-mini", 1000, 0)  # 0.15
    assert abs(u1.cost - 0.0125) < 1e-9
    assert abs(u2.cost - 0.00015) < 1e-9
    assert abs(t.total_cost - 0.01265) < 1e-9
    assert t.total_tokens == 3000
    assert len(t.usage) == 2


def test_by_model() -> None:
    t = CostTracker()
    t.record("gpt-4o", 1000, 0)
    t.record("gpt-4o", 1000, 0)
    t.record("gpt-4o-mini", 1000, 0)
    by = t.by_model()
    assert abs(by["gpt-4o"] - 0.005) < 1e-9
    assert abs(by["gpt-4o-mini"] - 0.00015) < 1e-9


def test_unknown_model_raises() -> None:
    t = CostTracker()
    try:
        t.record("unknown-model", 10, 10)
        raise AssertionError("expected CostError")
    except CostError as exc:
        assert "unknown" in str(exc)


def test_custom_pricing_override() -> None:
    t = CostTracker(pricing={"gpt-4o": Price(1.0, 1.0)})
    u = t.record("gpt-4o", 1000, 1000)
    assert abs(u.cost - 0.002) < 1e-9


def test_budget_check_and_enforce() -> None:
    t = CostTracker()
    b = Budget(limit=0.02, tracker=t)
    t.record("gpt-4o", 1000, 1000)  # 0.0125
    assert b.check(0.0004) is True
    assert b.check(0.01) is False
    b.enforce(0.0004)  # no raise
    try:
        b.enforce(0.01)
        raise AssertionError("expected CostError")
    except CostError as exc:
        assert "budget" in str(exc)


def test_usage_to_dict() -> None:
    t = CostTracker()
    u = t.record("gpt-4o", 10, 5)
    data = u.to_dict()
    assert data["model"] == "gpt-4o"
    assert data["input_tokens"] == 10
    assert data["output_tokens"] == 5
    assert "cost" in data


def main() -> int:
    tests = [
        test_price_cost,
        test_tracker_record_and_totals,
        test_by_model,
        test_unknown_model_raises,
        test_custom_pricing_override,
        test_budget_check_and_enforce,
        test_usage_to_dict,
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
        print(f"[FAIL] axima-agent-cost: {failures} test(s) failed")
        return 1
    print("[PASS] axima-agent-cost all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
