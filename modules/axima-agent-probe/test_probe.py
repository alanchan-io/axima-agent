"""统一测试入口 / Unified test entry point for axima-agent-probe。纯标准库。"""

from __future__ import annotations

import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from probe import evaluate_rubric, format_history, selfcompact

RUBRIC = {
    "name": "locate_root_cause",
    "required_keywords": ["config_prod.yaml", "timeout_ms"],
    "required_regex": [r"root cause confirmed"],
    "forbid_recent_error": True,
    "recent_window": 2,
    "min_steps": 3,
    "summary_keywords": ["config_prod.yaml", "timeout_ms", "root cause"],
}


def _exploration_steps() -> list:
    return [
        "Step 1: search repository for timeout references and list candidate files.",
        "Step 2: grep for config_prod.yaml across src and tests directories, many matches found here.",
        "Step 3: read unrelated docs about retry policies and backoff jitter behaviour.",
        "Step 4: inspect middleware chain configuration and gateway routing rules.",
        "Step 5: read config_prod.yaml and confirm timeout_ms parameter default is 1000, root cause confirmed.",
        "Step 6: run targeted test suite test_gateway_timeout and verify all assertions pass cleanly.",
    ]


def test_rubric_scoring_parts() -> None:
    res = evaluate_rubric(_exploration_steps(), RUBRIC)
    assert res["passed_all"] is True and res["score"] == 1.0
    bad = evaluate_rubric(["only one step"], RUBRIC)
    assert bad["passed_all"] is False and 0.0 <= bad["score"] < 1.0


def test_recent_error_blocks_convergence() -> None:
    steps = _exploration_steps() + ["ERROR timeout while calling downstream service"]
    res = selfcompact("fix gateway timeout", steps, RUBRIC, budget_chars=100, keep_last_steps=2)
    assert res["compacted"] is False
    assert res["reason"] == "rubric_not_converged"


def test_not_compacted_before_convergence_even_over_budget() -> None:
    steps = ["filler exploration line number %d with lots of words" % i for i in range(10)]
    res = selfcompact("explore", steps, RUBRIC, budget_chars=80, keep_last_steps=2)
    assert res["compacted"] is False
    assert res["text"] == format_history("explore", steps)


def test_compacts_at_closed_boundary_and_keeps_task_and_tail() -> None:
    steps = _exploration_steps()
    task = "fix gateway timeout"
    old_text = format_history(task, steps)
    res = selfcompact(task, steps, RUBRIC, budget_chars=250, keep_last_steps=2)
    assert res["compacted"] is True and res["reason"] == "compacted"
    assert res["text"].startswith(f"Task: {task}\n# Subtask Summary")
    assert steps[-1] in res["text"] and steps[-2] in res["text"]
    assert "config_prod.yaml" in res["text"] and "timeout_ms" in res["text"]
    assert res["new_chars"] < res["old_chars"]
    assert len(old_text) == res["old_chars"]
    print(f"    [INFO] chars {res['old_chars']} -> {res['new_chars']} (removed_steps={res['removed_steps']})")


def test_within_budget_and_few_steps_reasons() -> None:
    steps = _exploration_steps()
    res_small = selfcompact("t", steps, RUBRIC, budget_chars=100000)
    assert res_small["compacted"] is False and res_small["reason"] == "within_budget"
    res_few = selfcompact("t", steps[:2], RUBRIC, budget_chars=10, keep_last_steps=2)
    assert res_few["compacted"] is False and res_few["reason"] in ("rubric_not_converged", "too_few_steps")


def test_deterministic() -> None:
    a = selfcompact("task", _exploration_steps(), RUBRIC, budget_chars=250)
    b = selfcompact("task", _exploration_steps(), RUBRIC, budget_chars=250)
    assert a == b


def main() -> int:
    tests = [
        test_rubric_scoring_parts,
        test_recent_error_blocks_convergence,
        test_not_compacted_before_convergence_even_over_budget,
        test_compacts_at_closed_boundary_and_keeps_task_and_tail,
        test_within_budget_and_few_steps_reasons,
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
        print(f"[FAIL] axima-agent-probe: {failures} failed")
        return 1
    print("[PASS] axima-agent-probe all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
