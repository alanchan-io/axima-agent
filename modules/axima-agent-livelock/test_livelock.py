"""统一测试入口 / Unified test entry point for axima-agent-livelock。纯标准库。"""

from __future__ import annotations

import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from livelock import LivelockMonitor, working_set_diagnosis


def test_working_set_diagnosis_paper_case() -> None:
    # 论文案例：40,000 窗口 - 16,384 预留 = 23,616 触发线，工作集 25,303 超线
    d = working_set_diagnosis(working_set_tokens=25303, window_tokens=40000, reserve_tokens=16384)
    assert d["trigger_tokens"] == 23616
    assert d["fits"] is False
    assert d["deficit_tokens"] == 1687
    assert d["max_safe_reserve_tokens"] == 14697

    ok = working_set_diagnosis(working_set_tokens=10000, window_tokens=40000, reserve_tokens=4000)
    assert ok["fits"] is True and ok["deficit_tokens"] == 0
    try:
        working_set_diagnosis(-1, 100, 10)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_pi_style_loop_intervenes_early() -> None:
    mon = LivelockMonitor(max_unit=8, min_repeats=3)
    cycle = [("read", "file_a.py"), ("read", "file_b.py"), ("compact", ""), ("read", "file_a.py"), ("compact", "")]
    decision = None
    steps_to_intervene = None
    for step in range(1, 200):
        kind, target = cycle[(step - 1) % len(cycle)]
        r = mon.record(kind, target)
        if r["decision"] == "intervene":
            decision = r
            steps_to_intervene = step
            break
    assert decision is not None
    assert decision["reason"] == "repeating_compact_recheck_cycle"
    assert decision["recommendation"]["suppress_compaction"] is True
    assert steps_to_intervene is not None and steps_to_intervene <= 30
    print(f"    [INFO] pi-style loop intercepted at step {steps_to_intervene} (cycles={decision['repeated_cycles']})")


def test_normal_productive_agent_zero_false_positives() -> None:
    mon = LivelockMonitor(max_unit=6, min_repeats=3)
    interventions = 0
    for i in range(200):
        mon.record("read", f"src/mod_{i % 12}.py")
        r = mon.record("write", f"src/mod_{i % 12}.py", verified_progress=(i % 5 == 0))
        if r["decision"] == "intervene":
            interventions += 1
    assert interventions == 0 and mon.interventions == 0


def test_only_verified_progress_resets_counter() -> None:
    mon = LivelockMonitor(max_unit=4, min_repeats=3)
    # 跑 2 个完整循环后遇到一次「未验证」动作，不应重置
    pattern = [("read", "a"), ("compact", ""), ("read", "b"), ("compact", "")]
    for k, t in pattern * 2:
        r = mon.record(k, t)
        assert r["decision"] == "continue"
    # 未验证的普通 tool 调用不会重置熔断计数
    r_mid = mon.record("tool", "ls")
    assert r_mid["compactions_since_progress"] >= 4
    # 环境验证的真实进展会重置
    r_prog = mon.record("write", "src/fix.py", verified_progress=True)
    assert r_prog["compactions_since_progress"] == 0
    assert r_prog["reason"] == "verified_progress_resets_circuit_breaker"


def test_soft_warning_does_not_kill_slow_but_nonrepeating_work() -> None:
    mon = LivelockMonitor(max_unit=4, min_repeats=3, soft_compaction_warning=5)
    decisions = []
    warnings = 0
    for i in range(30):
        r1 = mon.record("read", f"distinct_file_{i}.py")
        r2 = mon.record("compact", "")
        decisions.extend([r1["decision"], r2["decision"]])
        if r2["warning"]:
            warnings += 1
    assert "intervene" not in decisions
    assert warnings >= 1  # 给出警告但不强杀


def test_invalid_kind_raises() -> None:
    mon = LivelockMonitor()
    try:
        mon.record("invalid")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def main() -> int:
    tests = [
        test_working_set_diagnosis_paper_case,
        test_pi_style_loop_intervenes_early,
        test_normal_productive_agent_zero_false_positives,
        test_only_verified_progress_resets_counter,
        test_soft_warning_does_not_kill_slow_but_nonrepeating_work,
        test_invalid_kind_raises,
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
        print(f"[FAIL] axima-agent-livelock: {failures} failed")
        return 1
    print("[PASS] axima-agent-livelock all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
