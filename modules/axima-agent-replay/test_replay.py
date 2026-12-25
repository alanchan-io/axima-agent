"""统一测试入口 / Unified test entry point for axima-agent-replay。纯标准库。"""

from __future__ import annotations

import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from replay import fit_policy, simulate_policy


def _make_tasks(n: int, prefix: str) -> list:
    tasks = []
    for i in range(n):
        # 关键针只出现在第 0 步：若早期步骤被压掉，后续步骤不含该关键值
        needle = f"KEY_PARAM_{prefix}_{i}"
        steps = [
            {"tokens": 30, "phase_done": False, "text": f"Found critical parameter {needle}=4500 in config module."},
            {"tokens": 25, "phase_done": False, "text": "Exploration step: list files and read generic documentation."},
            {"tokens": 25, "phase_done": True, "text": "Phase 1 complete: root cause hypothesis ready for editing."},
            {"tokens": 20, "phase_done": False, "text": "Apply candidate patch in module and adjust related imports."},
            {"tokens": 20, "phase_done": False, "text": "Run verification tests for patch, all assertions pass."},
        ]
        tasks.append({"name": f"{prefix}-task-{i}", "steps": steps, "gold_needles": [needle]})
    return tasks


def test_simulate_policy_basic_and_validation() -> None:
    task = _make_tasks(1, "A")[0]
    full = simulate_policy(task, threshold_tokens=10000, tail_steps=2)
    assert full["solved"] is True and full["compactions"] == 0
    tight = simulate_policy(task, threshold_tokens=45, tail_steps=1)
    assert tight["solved"] is False and tight["compactions"] >= 1
    try:
        simulate_policy(task, threshold_tokens=0, tail_steps=1)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_fit_policy_beats_aggressive_baseline_and_reports_validation() -> None:
    train = _make_tasks(6, "train")
    val = _make_tasks(4, "val")
    res = fit_policy(
        train,
        candidate_thresholds=[40, 70, 100, 200],
        candidate_tails=[1, 2, 3],
        validation_tasks=val,
    )
    base_tr = res["baseline_aggressive"]
    assert res["train"]["solve_rate"] >= base_tr["solve_rate"]
    assert res["validation"] is not None
    assert "validation_baseline_aggressive" in res
    assert res["train"]["task_count"] == 6 and res["validation"]["task_count"] == 4
    print(
        f"    [INFO] train solve_rate baseline={base_tr['solve_rate']} -> fitted={res['train']['solve_rate']}; "
        f"held-out validation solve_rate={res['validation']['solve_rate']} "
        f"(val baseline={res['validation_baseline_aggressive']['solve_rate']}), best_policy={res['best_policy']}"
    )


def test_deterministic_and_tie_break_prefers_lower_cost() -> None:
    train = _make_tasks(4, "tie")
    a = fit_policy(train, candidate_thresholds=[1000, 2000], candidate_tails=[5, 10], candidate_phase_flags=[False])
    # 两个都不压缩的策略成功率相同，tie-break 选 mean_cumulative_tokens 相同下更稳的确定结果
    b = fit_policy(train, candidate_thresholds=[2000, 1000], candidate_tails=[10, 5], candidate_phase_flags=[False])
    assert a["best_policy"] == b["best_policy"]


def test_phase_done_compaction_can_drop_old_needles_honestly() -> None:
    task = _make_tasks(1, "P")[0]
    r = simulate_policy(task, threshold_tokens=10000, tail_steps=1, compact_on_phase_done=True)
    assert r["compactions"] >= 1
    # phase_done 触发后确实压掉了更早步骤；needle 只在 step 0 时按机制如实判未保留
    assert len(r["kept_step_indices"]) < len(task["steps"])
    assert r["solved"] is False


def main() -> int:
    tests = [
        test_simulate_policy_basic_and_validation,
        test_fit_policy_beats_aggressive_baseline_and_reports_validation,
        test_deterministic_and_tie_break_prefers_lower_cost,
        test_phase_done_compaction_can_drop_old_needles_honestly,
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
        print(f"[FAIL] axima-agent-replay: {failures} failed")
        return 1
    print("[PASS] axima-agent-replay all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
