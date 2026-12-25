"""离线回放触发策略优化 / Offline replay policy search for when to compact.

对应 AutoCompact（arXiv:2610.02163）研究的「何时压缩（When）」决策问题。
诚实声明：本模块**不做** GRPO / 强化学习训练模型权重，而是对记录好的确定性轨迹做
离线回放网格搜索，寻找在训练轨迹上「成功率最高、累计成本最低」的触发阈值与保留尾长，
并把验证集指标独立报告（防过拟合虚报）。纯标准库、完全确定性。
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence


def simulate_policy(
    task: Dict,
    threshold_tokens: int,
    tail_steps: int,
    compact_on_phase_done: bool = False,
) -> Dict:
    """在单条任务轨迹上回放压缩策略。

    每步结构：{"tokens": int, "phase_done": bool, "text": str}。
    当已保留步骤 token 总和超过 threshold_tokens，或（开启 compact_on_phase_done 且当前步骤
    标记 phase_done=True）时，丢弃最早的历史步骤、仅保留尾部 tail_steps 步。
    若丢失 gold_needles 所在的步骤，任务判为未解决（solved=False）。
    """
    if threshold_tokens < 1 or tail_steps < 0:
        raise ValueError("threshold_tokens >= 1 and tail_steps >= 0 required")

    steps: List[Dict] = list(task.get("steps", []))
    needles: List[str] = list(task.get("gold_needles", []))
    kept: List[int] = []
    compactions = 0
    cumulative_tokens = 0

    for i, st in enumerate(steps):
        kept.append(i)
        cur_tokens = sum(steps[j]["tokens"] for j in kept)
        trigger = cur_tokens > threshold_tokens
        if compact_on_phase_done and st.get("phase_done"):
            trigger = True
        if trigger and len(kept) > tail_steps:
            kept = kept[-tail_steps:] if tail_steps > 0 else []
            compactions += 1
        cumulative_tokens += sum(steps[j]["tokens"] for j in kept)

    final_text = "\n".join(steps[j]["text"] for j in kept)
    solved = all(nd in final_text for nd in needles)
    final_tokens = sum(steps[j]["tokens"] for j in kept)
    return {
        "solved": solved,
        "compactions": compactions,
        "final_tokens": final_tokens,
        "cumulative_tokens": cumulative_tokens,
        "kept_step_indices": kept,
    }


def _evaluate_policy(tasks: Sequence[Dict], policy: Dict) -> Dict:
    runs = [
        simulate_policy(
            t,
            policy["threshold_tokens"],
            policy["tail_steps"],
            policy.get("compact_on_phase_done", False),
        )
        for t in tasks
    ]
    n = max(len(runs), 1)
    return {
        "task_count": len(runs),
        "solve_rate": round(sum(1 for r in runs if r["solved"]) / n, 6),
        "mean_cumulative_tokens": round(sum(r["cumulative_tokens"] for r in runs) / n, 2),
        "mean_compactions": round(sum(r["compactions"] for r in runs) / n, 2),
    }


def _objective(metrics: Dict):
    # 先保成功率，再省累计输入 token，再少触发压缩，最后偏好更保守（更大阈值、更长尾）
    return (
        metrics["solve_rate"],
        -metrics["mean_cumulative_tokens"],
        -metrics["mean_compactions"],
        -metrics.get("threshold", 0),
    )


def fit_policy(
    train_tasks: Sequence[Dict],
    candidate_thresholds: Optional[Sequence[int]] = None,
    candidate_tails: Optional[Sequence[int]] = None,
    candidate_phase_flags: Sequence[bool] = (False, True),
    validation_tasks: Optional[Sequence[Dict]] = None,
) -> Dict:
    """网格搜索最佳触发策略，并单独报告验证集表现。"""
    thresholds = sorted(set(int(x) for x in (candidate_thresholds or [40, 80, 120, 200])))
    tails = sorted(set(int(x) for x in (candidate_tails or [1, 2, 3])))
    phases = [bool(p) for p in candidate_phase_flags]
    for t in tails:
        if t < 0:
            raise ValueError("candidate_tails must be non-negative")

    best_policy = None
    best_metrics = None
    best_score = None
    evaluated = 0

    for th in thresholds:
        for tl in tails:
            for ph in phases:
                pol = {"threshold_tokens": th, "tail_steps": tl, "compact_on_phase_done": ph}
                m = _evaluate_policy(train_tasks, pol)
                score = (
                    m["solve_rate"],
                    -m["mean_cumulative_tokens"],
                    -m["mean_compactions"],
                    th,
                    tl,
                    -int(ph),
                )
                evaluated += 1
                if best_score is None or score > best_score:
                    best_score = score
                    best_policy = pol
                    best_metrics = m

    assert best_policy is not None and best_metrics is not None
    result = {
        "best_policy": best_policy,
        "train": best_metrics,
        "grid_size": evaluated,
        "baseline_aggressive": _evaluate_policy(train_tasks, {
            "threshold_tokens": thresholds[0],
            "tail_steps": tails[0],
            "compact_on_phase_done": False,
        }),
        "validation": None,
    }
    if validation_tasks is not None:
        result["validation"] = _evaluate_policy(validation_tasks, best_policy)
        result["validation_baseline_aggressive"] = result["baseline_aggressive"] and _evaluate_policy(validation_tasks, {
            "threshold_tokens": thresholds[0],
            "tail_steps": tails[0],
            "compact_on_phase_done": False,
        })
    return result
