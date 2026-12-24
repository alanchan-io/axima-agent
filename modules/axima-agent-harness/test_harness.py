"""统一测试入口 / Unified test entry point.

运行全部测试，全部通过则打印 ``[PASS] axima-agent-harness all tests passed``。

语料为真实 Axima 文本，纯标准库。
"""

from __future__ import annotations

import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from harness import (
    CaseResult,
    VerifiableResult,
    count_tokens,
    legacy_estimate_tokens,
    run_eval,
    verify_result,
)


def _cases():
    return [
        ("压缩", "Axima 可验证压缩", lambda o: "压缩" in str(o)),
        ("检索", "Axima 使用 BM25 检索", lambda o: "BM25" in str(o)),
        ("免费", "Axima 完全免费", lambda o: "免费" in str(o)),
    ]


def _candidate(x):
    s = str(x)
    if "压缩" in s:
        return "Axima 可验证压缩工具"
    if "BM25" in s:
        return "BM25 词频检索"
    return "Axima 免费开源"


def test_cjk_token_counting() -> None:
    assert count_tokens("hello world") == 2
    assert count_tokens("中文分词") == 4
    assert count_tokens("Axima 可验证压缩") == 6  # Axima + 5 中文字
    print("    [INFO] CJK-aware counting verified")


def test_cjk_corrects_legacy_underestimate() -> None:
    """中文：新计数应显著大于旧估算（旧法系统性低估）。"""
    chinese = "中文分词与上下文压缩技术"
    assert count_tokens(chinese) > legacy_estimate_tokens(chinese)
    print(f"    [INFO] Chinese: legacy={legacy_estimate_tokens(chinese)} cjk={count_tokens(chinese)}")


def test_english_similar_to_legacy() -> None:
    # 英文按词，同「每4字符」接近
    assert count_tokens("hello world") == 2
    assert legacy_estimate_tokens("hello world") == 3


def test_run_eval_and_verify() -> None:
    result = run_eval(_cases(), _candidate, corpus_fingerprint="fp-123")
    assert isinstance(result, VerifiableResult)
    assert result.num_cases == 3
    assert result.passed == 3
    assert result.accuracy == 1.0
    assert verify_result(result)
    print(f"    [INFO] eval: {result.passed}/{result.num_cases} passed")


def test_result_has_corpus_fingerprint() -> None:
    result = run_eval(_cases(), _candidate, corpus_fingerprint="fp-abc")
    assert result.corpus_fingerprint == "fp-abc"
    assert len(result.commitment) == 64


def test_reverse_tamper_accuracy() -> None:
    """反向验证：篡改指标应验不过。"""
    result = run_eval(_cases(), _candidate, corpus_fingerprint="fp-123")
    result.accuracy = 0.99
    assert not verify_result(result)


def test_reverse_tamper_case() -> None:
    """反向验证：篡改用例结果应验不过。"""
    result = run_eval(_cases(), _candidate, corpus_fingerprint="fp-123")
    result.cases[0].passed = False
    assert not verify_result(result)


def test_reverse_tamper_fingerprint() -> None:
    """反向验证：篡改语料指纹应验不过。"""
    result = run_eval(_cases(), _candidate, corpus_fingerprint="fp-123")
    result.corpus_fingerprint = "fp-evil"
    assert not verify_result(result)


def test_empty_cases() -> None:
    result = run_eval([], _candidate)
    assert result.num_cases == 0 and result.accuracy == 0.0
    assert verify_result(result)


def test_deterministic() -> None:
    assert count_tokens("Axima 可验证压缩") == count_tokens("Axima 可验证压缩")
    r1 = run_eval(_cases(), _candidate, "fp")
    r2 = run_eval(_cases(), _candidate, "fp")
    assert r1.commitment == r2.commitment


def main() -> int:
    tests = [
        test_cjk_token_counting,
        test_cjk_corrects_legacy_underestimate,
        test_english_similar_to_legacy,
        test_run_eval_and_verify,
        test_result_has_corpus_fingerprint,
        test_reverse_tamper_accuracy,
        test_reverse_tamper_case,
        test_reverse_tamper_fingerprint,
        test_empty_cases,
        test_deterministic,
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
        print(f"[FAIL] axima-agent-harness: {failures} failed")
        return 1
    print("[PASS] axima-agent-harness all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
