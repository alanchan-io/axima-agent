"""统一测试入口 / Unified test entry point for axima-agent-guide。纯标准库。"""

from __future__ import annotations

import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from guide import (
    token_class,
    compress_with_guide,
    default_guide,
    evaluate_guide,
    optimize_guide,
)


def _contrastive_pairs() -> list:
    pairs = []
    scenarios = [
        ("API 超时配置", ["src/gateway/config_prod.yaml", "timeout_ms=4500", "E_TIMEOUT_1042"], "general chatter"),
        ("用户权限问题", ["src/auth/policy_v3.py", "role_id=ADM_7788", "E_AUTH_2091"], "meeting notes"),
        ("账单汇率异常", ["src/billing/rates_prod.json", "rate_limit=12000", "E_BILL_3390"], "weather report"),
        ("缓存键冲突", ["src/cache/keys_prod.py", "namespace=ns_order_v2", "E_CACHE_5512"], "office lunch"),
        ("消息队列积压", ["src/mq/queues_prod.yaml", "max_retries=17", "E_MQ_7712"], "trip plan"),
        ("证书过期告警", ["src/tls/cert_chain.pem", "days_left=9", "E_TLS_6604"], "coffee break"),
    ]
    for title, facts, noise in scenarios:
        early = [
            f"任务背景：{title}",
            f"关键路径文件 {facts[0]} 必须修改",
            f"关键参数 {facts[1]} 已确认",
            f"错误码 {facts[2]} 与根因直接相关",
        ]
        noise_lines = [f"{noise} paragraph {i} contains generic filler words" for i in range(10)]
        tail = [
            "最后一条普通总结笔记不需要作为核心参数",
            "收尾杂记 still more ordinary notes here",
        ]
        lines = early + noise_lines + tail
        needles = list(facts)
        pairs.append({
            "scenario": title,
            "lines": lines,
            "needles": needles,
            "full_succeeds": True,
            "compressed_failed": True,
        })
    return pairs


def test_token_class_classification() -> None:
    assert token_class("src/app.py") == "path"
    assert token_class("a/b/c") == "path"
    assert token_class("timeout=500") == "param"
    assert token_class("1042") == "number"
    assert token_class("timeout_ms") == "ident"
    assert token_class("never") == "negation"
    assert token_class("hello") == "other"


def test_budget_strictly_respected_and_order_kept() -> None:
    lines = ["alpha beta gamma", "delta epsilon", "zeta eta theta iota", "kappa"]
    res = compress_with_guide(lines, budget_tokens=6, guide=None)
    assert res["tokens_used"] <= 6
    assert res["kept_indices"] == sorted(res["kept_indices"])
    assert compress_with_guide(lines, budget_tokens=0)["text"] == ""
    try:
        compress_with_guide(lines, budget_tokens=-1)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_optimize_guide_improves_contrastive_recall() -> None:
    pairs = _contrastive_pairs()
    # 预算设为刚好能装下每对样本前 4 行关键事实行，避免「预算物理上装不下」造成的不可达
    import re
    def _cost(ln: str) -> int:
        return len(re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]", ln))
    budgets_needed = [
        sum(_cost(ln) for ln in p["lines"][:4])
        for p in pairs
    ]
    budget = int(max(budgets_needed))
    # 验证对照对在未优化指南下确实失败（对比样本前提成立）
    base = evaluate_guide(pairs, budget, default_guide())
    assert base["mean_recall"] < 1.0
    result = optimize_guide(pairs, budget_tokens=budget, epochs=25)
    after = result["after"]
    assert after["mean_recall"] > base["mean_recall"], (base, after)
    assert result["improvement"] > 0
    assert result["guide"], "learned guide must be non-empty"
    for p in pairs:
        res = compress_with_guide(p["lines"], budget, result["guide"])
        assert res["tokens_used"] <= budget
    print(
        f"    [INFO] contrastive recall: {base['mean_recall']} -> {after['mean_recall']} "
        f"(improvement={result['improvement']:+.4f}, budget={budget})"
    )


def test_deterministic_optimization() -> None:
    pairs = _contrastive_pairs()
    a = optimize_guide(pairs, budget_tokens=90, epochs=10)
    b = optimize_guide(pairs, budget_tokens=90, epochs=10)
    assert a["guide"] == b["guide"] and a["after"] == b["after"]


def test_empty_pairs_handled() -> None:
    res = optimize_guide([], budget_tokens=10, epochs=2)
    assert res["after"]["num_pairs"] == 0


def main() -> int:
    tests = [
        test_token_class_classification,
        test_budget_strictly_respected_and_order_kept,
        test_optimize_guide_improves_contrastive_recall,
        test_deterministic_optimization,
        test_empty_pairs_handled,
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
        print(f"[FAIL] axima-agent-guide: {failures} failed")
        return 1
    print("[PASS] axima-agent-guide all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
