"""统一测试入口 / Unified test entry point.

运行 axima-agent-redact 全部测试，全部通过则打印
``[PASS] axima-agent-redact all tests passed``。

测试数据为真实场景日志样例（格式正确的测试凭据，非真实密钥）。
纯标准库 / Standard library only.
"""

from __future__ import annotations

import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from redact import RedactionReport, redact, restore, verify

CORPUS = os.path.join(HERE, "corpus.txt")


def _load() -> str:
    with open(CORPUS, "r", encoding="utf-8") as handle:
        return handle.read()


def test_real_corpus_redacts_all_secrets() -> None:
    """真实日志：所有敏感项都被脱敏 / Real log: all secrets redacted."""
    text = _load()
    cleaned, report = redact(text)
    assert isinstance(report, RedactionReport)
    assert "sk-abcdefghijklmnopqrstuvwxyz123456" not in cleaned
    assert "AKIA1234567890ABCDEF" not in cleaned
    assert "ghp_abcdefghijklmnopqrstuvwxyz1234567890" not in cleaned
    assert "alice@example.com" not in cleaned
    assert "13800138000" not in cleaned
    assert "192.168.1.100" not in cleaned
    assert "PRIVATE KEY" not in cleaned
    assert report.total >= 8
    print(f"    [INFO] redacted {report.total} items: {report.counts}")


def test_deterministic() -> None:
    """确定性：同输入同输出 / Deterministic output."""
    text = _load()
    a, ra = redact(text)
    b, rb = redact(text)
    assert a == b
    assert ra.to_dict() == rb.to_dict()


def test_no_secret_leaks_in_report() -> None:
    """报告本身不泄露原始值 / Report must not leak originals."""
    _, report = redact(_load())
    data = report.to_dict()
    assert "sk-abcdefghijklmnopqrstuvwxyz123456" not in str(data)


def test_reversible_roundtrip() -> None:
    """可逆模式：脱敏后可还原 / Reversible roundtrip."""
    original = "联系 alice@example.com 或 bob@test.org"
    cleaned, report = redact(original, reversible=True)
    assert "[REDACTED_EMAIL#1]" in cleaned
    assert "[REDACTED_EMAIL#2]" in cleaned
    assert restore(cleaned, original) == original
    assert report.total == 2


def test_verify_helper() -> None:
    text = "key sk-abcdefghijklmnopqrstuvwxyz123456"
    assert verify(text, {"OPENAI_KEY": 1})
    assert not verify(text, {"OPENAI_KEY": 2})


def test_no_false_positive_on_plain_text() -> None:
    """普通文本不误伤 / No false positives on plain text."""
    cleaned, report = redact("这是一个普通句子，没有敏感信息。")
    assert cleaned == "这是一个普通句子，没有敏感信息。"
    assert report.total == 0


def test_tamper_detection_analogy() -> None:
    """反向验证：若规则漏掉某类，测试应失败（此处用 verify 断言类别计数）。"""
    text = "ip 192.168.1.100 and email a@b.com"
    assert verify(text, {"IPV4": 1, "EMAIL": 1})
    assert not verify(text, {"IPV4": 1})  # 漏掉 EMAIL 应被检出


def main() -> int:
    tests = [
        test_real_corpus_redacts_all_secrets,
        test_deterministic,
        test_no_secret_leaks_in_report,
        test_reversible_roundtrip,
        test_verify_helper,
        test_no_false_positive_on_plain_text,
        test_tamper_detection_analogy,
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
        print(f"[FAIL] axima-agent-redact: {failures} test(s) failed")
        return 1
    print("[PASS] axima-agent-redact all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
