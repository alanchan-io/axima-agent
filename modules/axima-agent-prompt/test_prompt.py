"""统一测试入口 / Unified test entry point.

运行 axima-agent-prompt 全部测试，全部通过则打印
``[PASS] axima-agent-prompt all tests passed``。

纯标准库（unittest 风格断言，零第三方依赖），使用临时目录。
Pure standard library (unittest-style assertions, zero third-party deps),
temporary directories only.

运行方式 / Run::

    py test_prompt.py
    python test_prompt.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import traceback

# 确保同目录模块可直接导入 / Ensure sibling imports.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from prompt import ABTest, Prompt, PromptError, PromptRegistry


def test_variables_and_render() -> None:
    p = Prompt(name="greet", template="Hi {name}, you are {age}.")
    assert p.variables() == ["name", "age"]
    assert p.render(name="Alan", age=30) == "Hi Alan, you are 30."


def test_render_missing_variable_raises() -> None:
    p = Prompt(name="greet", template="Hi {name}.")
    try:
        p.render()
        raise AssertionError("expected PromptError for missing variable")
    except PromptError as exc:
        assert "missing" in str(exc)


def test_registry_versions_and_render() -> None:
    reg = PromptRegistry()
    reg.register(Prompt(name="sys", template="v1 {x}", version="1"))
    reg.register(Prompt(name="sys", template="v2 {x}", version="2"))
    assert reg.versions("sys") == ["1", "2"]
    assert reg.render("sys", "1", x="a") == "v1 a"
    assert reg.render("sys", "2", x="b") == "v2 b"


def test_duplicate_registration_raises() -> None:
    reg = PromptRegistry()
    reg.register(Prompt(name="sys", template="a", version="1"))
    try:
        reg.register(Prompt(name="sys", template="b", version="1"))
        raise AssertionError("expected PromptError for duplicate")
    except PromptError as exc:
        assert "already" in str(exc)


def test_json_roundtrip() -> None:
    reg = PromptRegistry()
    reg.register(Prompt(name="sys", template="Hello {x}", version="3", tags=["prod"]))
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "prompts.json")
        reg.write_json(path)
        loaded = PromptRegistry.read_json(path)
        assert loaded.get("sys", "3").template == "Hello {x}"
        assert loaded.get("sys", "3").tags == ["prod"]


def test_abtest_is_deterministic() -> None:
    ab = ABTest("subject", ["a", "b"])
    first = ab.assign("user-123")
    for _ in range(10):
        assert ab.assign("user-123") == first
    assert ab.assign("user-123") in ["a", "b"]


def test_abtest_empty_variants_raises() -> None:
    try:
        ABTest("x", [])
        raise AssertionError("expected PromptError for empty variants")
    except PromptError as exc:
        assert "variant" in str(exc)


def main() -> int:
    tests = [
        test_variables_and_render,
        test_render_missing_variable_raises,
        test_registry_versions_and_render,
        test_duplicate_registration_raises,
        test_json_roundtrip,
        test_abtest_is_deterministic,
        test_abtest_empty_variants_raises,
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
        print(f"[FAIL] axima-agent-prompt: {failures} test(s) failed")
        return 1
    print("[PASS] axima-agent-prompt all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
