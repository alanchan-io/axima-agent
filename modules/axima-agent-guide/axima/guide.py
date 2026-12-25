"""对比轨迹压缩指南优化 / Contrastive trajectory compression guide optimization.

参照 ACON（arXiv:2510.00615）「用全上下文成功 vs 压缩失败的对比样本，找出压缩漏掉了什么状态，
据此更新压缩保留指南」的机制。纯标准库、零 LLM：
每轮用当前指南压缩，找出压缩后丢失的 needle 所在上下文行，对比这些「成功关键行」与
「非关键背景行」的 token 频次，用平滑 Naive-Bayes log-odds 计算特征 token 权重；
迭代数轮直到关键状态被保住。诚实声明：优化的是离线特征权重指南，不是 LLM 自然语言提示。
"""

from __future__ import annotations

import math
import re
from typing import Dict, List, Optional, Sequence

_ASCII_OR_PATH = re.compile(r"[A-Za-z0-9_][\w.\\/-]*", re.UNICODE)
_COST_RE = re.compile(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]")


def _tokens(text: str) -> List[str]:
    """英文词/路径整体保留；连续中文取滑动二元组（bigram），兼顾专有名词整段匹配。"""
    out: List[str] = []
    for m in _ASCII_OR_PATH.finditer(text):
        out.append(m.group(0).lower())
    for run in re.findall(r"[\u4e00-\u9fff]+", text):
        if len(run) == 1:
            out.append(run)
        else:
            for i in range(len(run) - 1):
                out.append(run[i:i + 2])
    return out


_NEG_WORDS = {"no", "not", "never", "without", "neither", "禁止", "不要", "不可", "不能", "不得"}


def token_class(tok: str) -> str:
    t = tok.lower()
    if "/" in t or "\\" in t or t.endswith((".py", ".json", ".yaml", ".yml", ".toml", ".md")):
        return "path"
    if "=" in t:
        return "param"
    if any(ch.isdigit() for ch in t):
        return "number"
    if t in _NEG_WORDS:
        return "negation"
    if "_" in t:
        return "ident"
    return "other"


def default_guide() -> Dict[str, float]:
    return {}


def _token_cost(text: str) -> int:
    return max(1, len(_COST_RE.findall(text)))


def compress_with_guide(
    lines: Sequence[str],
    budget_tokens: int,
    guide: Optional[Dict[str, float]] = None,
) -> Dict:
    """按行特征权重指南贪心选行，严格不超 budget_tokens，按原顺序输出。"""
    if budget_tokens < 0:
        raise ValueError("budget_tokens must be >= 0")
    g = guide or {}
    clean = [ln for ln in lines if ln.strip()]
    n = len(clean)
    costs = [_token_cost(ln) for ln in clean]
    if not g:
        # 基线：均匀权重下按性价比（等价于倾向短行）挑选
        scores = [1.0 for _ in range(n)]
    else:
        scores = []
        for ln in clean:
            s = sum(max(g.get(t, 0.0), 0.0) for t in _tokens(ln))
            scores.append(s + 1e-3)

    order = sorted(range(n), key=lambda i: (-(scores[i] / costs[i]), costs[i], i))
    chosen = []
    used = 0
    for i in order:
        if used + costs[i] <= budget_tokens:
            chosen.append(i)
            used += costs[i]
    chosen.sort()
    text = "\n".join(clean[i] for i in chosen)
    return {
        "text": text,
        "kept_indices": chosen,
        "kept_lines": len(chosen),
        "total_lines": n,
        "tokens_used": used,
        "budget_tokens": budget_tokens,
    }


def _recall_of(pairs: Sequence[Dict], budget_tokens: int, guide: Optional[Dict[str, float]]) -> Dict:
    recalls = []
    toks = []
    for p in pairs:
        res = compress_with_guide(p["lines"], budget_tokens, guide)
        needles = p.get("needles", [])
        if needles:
            hit = sum(1 for nd in needles if nd in res["text"])
            recalls.append(hit / len(needles))
        else:
            recalls.append(1.0)
        toks.append(res["tokens_used"])
    return {
        "mean_recall": round(sum(recalls) / len(recalls), 6) if recalls else 1.0,
        "num_pairs": len(pairs),
        "mean_tokens": round(sum(toks) / max(len(toks), 1), 2),
    }


def evaluate_guide(pairs: Sequence[Dict], budget_tokens: int, guide: Optional[Dict[str, float]] = None) -> Dict:
    """计算指定权重指南下的关键针平均召回率与平均保留 token。"""
    return _recall_of(pairs, budget_tokens, guide or {})


def optimize_guide(
    pairs: Sequence[Dict],
    budget_tokens: int,
    base_weights: Optional[Dict[str, float]] = None,
    epochs: int = 8,
    step_size: float = 1.0,
) -> Dict:
    """迭代对比反馈学习特征权重指南。

    每轮：用当前指南压缩 → 收集仍丢失 needle 所在的关键行与已选中的非 needle 背景行 →
    计算平滑 log-odds 增量权重并叠加（累积保留历史有效特征）→ 直到无提升或达 epochs。
    step_size 控制单轮增量学习率（默认 1.0）。
    """
    guide: Dict[str, float] = dict(base_weights or {})
    base_eval = _recall_of(pairs, budget_tokens, guide)
    history = [base_eval["mean_recall"]]
    alpha = 1.0

    for _ in range(max(0, epochs)):
        pos_counts: Dict[str, int] = {}
        neg_counts: Dict[str, int] = {}
        n_pos = 0
        n_neg = 0
        vocab = set()

        any_missed = False
        for p in pairs:
            needles = p.get("needles", [])
            lines = [ln for ln in p["lines"] if ln.strip()]
            res = compress_with_guide(lines, budget_tokens, guide)
            missed = [nd for nd in needles if nd not in res["text"]]
            kept_lines = {lines[i] for i in res["kept_indices"]}
            if missed:
                any_missed = True
                for ln in lines:
                    toks = set(_tokens(ln))
                    if any(nd in ln for nd in missed):
                        for t in toks:
                            pos_counts[t] = pos_counts.get(t, 0) + 1
                            n_pos += 1
                            vocab.add(t)
            for ln in kept_lines:
                if not any(nd in ln for nd in needles):
                    for t in set(_tokens(ln)):
                        neg_counts[t] = neg_counts.get(t, 0) + 1
                        n_neg += 1
                        vocab.add(t)

        if not any_missed or not vocab:
            break

        best_step = None
        best_recall = _recall_of(pairs, budget_tokens, guide)["mean_recall"]
        candidate_guide = dict(guide)
        # 计算当前 log-odds 权重并与已有 guide 加权合并
        updated = dict(candidate_guide)
        for t in vocab:
            p_pos = (pos_counts.get(t, 0) + alpha) / (n_pos + alpha * len(vocab))
            p_neg = (neg_counts.get(t, 0) + alpha) / (n_neg + alpha * len(vocab))
            log_odds = math.log(p_pos / p_neg)
            updated[t] = max(0.0, updated.get(t, 0.0) + step_size * max(log_odds, 0.0))
        candidate_guide = updated
        cand_recall = _recall_of(pairs, budget_tokens, candidate_guide)["mean_recall"]
        if cand_recall > best_recall:
            guide = candidate_guide
            best_recall = cand_recall
            history.append(best_recall)
        else:
            # 若未改善，加倍学习率再尝试一次（仍确定性）
            step_size *= 2.0
            updated = dict(guide)
            for t in vocab:
                p_pos = (pos_counts.get(t, 0) + alpha) / (n_pos + alpha * len(vocab))
                p_neg = (neg_counts.get(t, 0) + alpha) / (n_neg + alpha * len(vocab))
                log_odds = math.log(p_pos / p_neg)
                updated[t] = max(0.0, updated.get(t, 0.0) + step_size * max(log_odds, 0.0))
            cand_recall2 = _recall_of(pairs, budget_tokens, updated)["mean_recall"]
            if cand_recall2 > best_recall:
                guide = updated
                best_recall = cand_recall2
            history.append(best_recall)

    final_eval = _recall_of(pairs, budget_tokens, guide)
    return {
        "guide": guide,
        "before": base_eval,
        "after": final_eval,
        "recall_history": history,
        "improvement": round(final_eval["mean_recall"] - base_eval["mean_recall"], 6),
        "budget_tokens": budget_tokens,
    }
