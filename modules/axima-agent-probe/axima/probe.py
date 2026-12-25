"""规则探针收敛判断与子任务边界压缩 / Rubric probe & subtask boundary compaction.

参照 SelfCompact（arXiv:2606.23525，NeurIPS 2026）：不是按固定步数或窗口比例硬压，
而是在「闭合推理单元」边界——即规则评审探针判定子任务已收束——才压缩历史轨迹，
并保留原始任务描述与最近若干轮原文。纯标准库、确定性、零 LLM。
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

_ERROR_MARKERS = ("ERROR", "FAIL", "Traceback", "Exception:")


def format_history(task: str, steps: Sequence[str]) -> str:
    body = "\n".join(f"{i + 1}. {s}" for i, s in enumerate(steps))
    return f"Task: {task}\n{body}" if body else f"Task: {task}"


def evaluate_rubric(steps: Sequence[str], rubric: Dict) -> Dict:
    """逐条评估规则探针（不用外部模型），返回 0..1 评分与明细。

    rubric 支持的规则键：
    - required_keywords: list[str]（全部出现在历史中为通过）
    - required_regex: list[str]（正则命中）
    - forbid_recent_error: bool（最近 recent_window 步无 ERROR/FAIL/Traceback）
    - recent_window: int（默认 2）
    - min_steps: int（至少执行了多少步）
    """
    joined = "\n".join(steps)
    checks: Dict[str, Dict] = {}
    items: List[float] = []

    keywords = list(rubric.get("required_keywords", []))
    if keywords:
        found = [k for k in keywords if k in joined]
        ratio = len(found) / len(keywords)
        passed = len(found) == len(keywords)
        checks["required_keywords"] = {"passed": passed, "ratio": round(ratio, 4), "missing": [k for k in keywords if k not in found]}
        items.append(ratio)

    patterns = list(rubric.get("required_regex", []))
    if patterns:
        import re
        matched = [p for p in patterns if re.search(p, joined)]
        ratio = len(matched) / len(patterns)
        checks["required_regex"] = {"passed": len(matched) == len(patterns), "ratio": round(ratio, 4), "matched_count": len(matched)}
        items.append(ratio)

    if rubric.get("forbid_recent_error"):
        w = int(rubric.get("recent_window", 2))
        recent = "\n".join(steps[-w:]) if w > 0 else ""
        clean = not any(m in recent for m in _ERROR_MARKERS)
        checks["forbid_recent_error"] = {"passed": clean}
        items.append(1.0 if clean else 0.0)

    min_steps = rubric.get("min_steps")
    if min_steps is not None:
        ok = len(steps) >= int(min_steps)
        checks["min_steps"] = {"passed": ok, "actual": len(steps), "required": int(min_steps)}
        items.append(1.0 if ok else 0.0)

    score = sum(items) / len(items) if items else 0.0
    return {
        "score": round(score, 6),
        "passed_all": bool(items) and all(items),
        "checks": checks,
    }


def _extract_bullets(old_steps: Sequence[str], keywords: Sequence[str], max_bullets: int = 6) -> List[str]:
    bullets: List[str] = []
    seen = set()
    for step in old_steps:
        # 按句子/分号切分，保留包含关键状态的短句
        parts = [p.strip() for p in step.replace("；", ";").replace("。", ";").split(";") if p.strip()]
        for part in parts:
            if part in seen:
                continue
            if (keywords and any(k in part for k in keywords)) or not keywords:
                seen.add(part)
                bullets.append(part)
                if len(bullets) >= max_bullets:
                    return bullets
    return bullets


def selfcompact(
    task: str,
    steps: Sequence[str],
    rubric: Dict,
    budget_chars: int = 800,
    keep_last_steps: int = 2,
    pass_threshold: float = 1.0,
) -> Dict:
    """SelfCompact 式压缩：仅当规则探针判定收束且上下文超预算时才压缩。

    保留原始 task 不变 + 工作态摘要（# Subtask Summary）+ 最近 keep_last_steps 步原文。
    """
    steps = list(steps)
    old_text = format_history(task, steps)
    rubric_res = evaluate_rubric(steps, rubric)
    converged = rubric_res["score"] >= pass_threshold

    if not converged:
        reason = "rubric_not_converged"
    elif len(steps) <= keep_last_steps:
        reason = "too_few_steps"
    elif len(old_text) <= budget_chars:
        reason = "within_budget"
    else:
        reason = "compacted"

    if reason != "compacted":
        return {
            "compacted": False,
            "reason": reason,
            "rubric": rubric_res,
            "text": old_text,
            "old_chars": len(old_text),
            "new_chars": len(old_text),
            "removed_steps": 0,
            "summary_bullets": [],
        }

    keep_n = max(0, keep_last_steps)
    head = steps[: len(steps) - keep_n] if keep_n else steps
    tail = steps[len(steps) - keep_n:] if keep_n else []
    keywords = list(rubric.get("summary_keywords") or rubric.get("required_keywords", []))
    bullets = _extract_bullets(head, keywords)

    lines = [f"Task: {task}", "# Subtask Summary"]
    lines.append(f"- Subtask converged (rubric score {rubric_res['score']}), compacted {len(head)} steps.")
    for b in bullets:
        lines.append(f"- {b}")
    if tail:
        lines.append("Recent steps:")
        for s in tail:
            lines.append(f"- {s}")
    new_text = "\n".join(lines)

    return {
        "compacted": True,
        "reason": reason,
        "rubric": rubric_res,
        "text": new_text,
        "old_chars": len(old_text),
        "new_chars": len(new_text),
        "removed_steps": len(head),
        "summary_bullets": bullets,
    }
