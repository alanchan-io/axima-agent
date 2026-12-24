"""统一测试入口 / Unified test entry point.

运行 axima-agent-eval 全部测试，全部通过则打印
``[PASS] axima-agent-eval all tests passed``。

纯标准库（unittest 风格断言，零第三方依赖）。
Pure standard library (unittest-style assertions, zero third-party deps).

运行方式 / Run::

    py test_eval.py
    python test_eval.py
"""

from __future__ import annotations

import os
import sys
import traceback

# 确保同目录模块可直接导入 / Ensure sibling imports.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from eval import (
    QualityGate,
    max_length,
    min_length,
    must_contain,
    must_not_contain,
    non_empty,
    valid_json,
)


def test_all_rules_pass() -> None:
    gate = QualityGate("g")
    gate.add(min_length(3)).add(max_length(10)).add(non_empty())
    result = gate.evaluate("hello")
    assert result.passed is True
    assert result.issues == []
    assert result.score == 1.0


def test_min_max_length_fail() -> None:
    gate = QualityGate("g")
    gate.add(min_length(5)).add(max_length(3))
    result = gate.evaluate("abcd")
    assert result.passed is False
    assert len(result.issues) == 2
    assert result.score == 0.0


def test_must_contain_and_not_contain() -> None:
    gate = QualityGate("g")
    gate.add(must_contain("error", "code")).add(must_not_contain("secret"))
    result = gate.evaluate("an error")  # missing "code"
    assert result.passed is False
    assert any("missing terms" in i for i in result.issues)

    gate2 = QualityGate("g2")
    gate2.add(must_contain("ok")).add(must_not_contain("secret"))
    assert gate2.evaluate("ok output").passed is True
    assert gate2.evaluate("ok secret").passed is False


def test_valid_json() -> None:
    gate = QualityGate("g")
    gate.add(valid_json())
    assert gate.evaluate('{"a": 1}').passed is True
    assert gate.evaluate("not json").passed is False


def test_non_empty() -> None:
    gate = QualityGate("g")
    gate.add(non_empty())
    assert gate.evaluate("   ").passed is False
    assert gate.evaluate("x").passed is True


def test_empty_gate_passes() -> None:
    gate = QualityGate("empty")
    result = gate.evaluate("anything")
    assert result.passed is True
    assert result.score == 1.0


def test_result_to_dict() -> None:
    gate = QualityGate("g")
    gate.add(min_length(10))
    data = gate.evaluate("x").to_dict()
    assert data["passed"] is False
    assert isinstance(data["issues"], list)
    assert 0.0 <= data["score"] <= 1.0


def main() -> int:
    tests = [
        test_all_rules_pass,
        test_min_max_length_fail,
        test_must_contain_and_not_contain,
        test_valid_json,
        test_non_empty,
        test_empty_gate_passes,
        test_result_to_dict,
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
        print(f"[FAIL] axima-agent-eval: {failures} test(s) failed")
        return 1
    print("[PASS] axima-agent-eval all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
