"""上下文压缩死循环外部监控器 / External livelock monitor for context compaction.

参照 Self-Induced Livelock in LLM Agent Harnesses（arXiv:2612.29384，CMU / SFSU）：
当 harness 把「压缩触发线」设为 window - reserve，而当前任务最小工作集（working set）
大于触发线时，压缩会删掉模型必需的文件证据，模型随后重读这些文件，再次触发压缩，
形成自诱导活锁（实例中单次任务空烧 1.32 亿 token）。

核心防御原则（同论文建议）：
1. 外部监控只看可观测行为（重复读/压循环），只看环境验证到的真实进展才重置熔断器；
2. 停滞但没有严格重复循环时只给 warning，不强杀（避免误杀「慢速推进」的正常任务）。
纯标准库、确定性。
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple


def working_set_diagnosis(working_set_tokens: int, window_tokens: int, reserve_tokens: int) -> Dict:
    """计算触发线是否小于最小工作集，以及安全的 reserve 上限建议。"""
    if working_set_tokens < 0 or window_tokens <= 0 or reserve_tokens < 0:
        raise ValueError("token counts must be non-negative and window_tokens > 0")
    trigger = window_tokens - reserve_tokens
    fits = working_set_tokens <= trigger
    deficit = max(0, working_set_tokens - trigger)
    max_safe_reserve = max(0, window_tokens - working_set_tokens)
    if fits:
        recommendation = "current_margin_safe"
    elif max_safe_reserve > 0:
        recommendation = f"lower_reserve_tokens_at_most_{max_safe_reserve}"
    else:
        recommendation = "working_set_exceeds_window_use_selective_context_not_full_tail_compact"
    return {
        "working_set_tokens": working_set_tokens,
        "window_tokens": window_tokens,
        "reserve_tokens": reserve_tokens,
        "trigger_tokens": trigger,
        "fits": fits,
        "deficit_tokens": deficit,
        "max_safe_reserve_tokens": max_safe_reserve,
        "recommendation": recommendation,
    }


def _find_repeating_tail(ops: Sequence[Tuple[str, str]], max_unit: int, min_repeats: int) -> Tuple[int, int]:
    """在 ops 尾部寻找最小重复单元长度与重复次数（仅匹配含 compact 的周期）。"""
    n = len(ops)
    for unit_len in range(2, max_unit + 1):
        if unit_len > n:
            break
        unit = tuple(ops[n - unit_len:])
        if not any(k == "compact" for k, _ in unit):
            continue
        repeats = 1
        pos = n - unit_len
        while pos >= unit_len and tuple(ops[pos - unit_len:pos]) == unit:
            repeats += 1
            pos -= unit_len
        if repeats >= min_repeats:
            return unit_len, repeats
    return 0, 0


class LivelockMonitor:
    """外部状态监控器：观察动作流，识别「读 → 压 → 重读」重复活锁。"""

    VALID_KINDS = ("read", "write", "compact", "tool")

    def __init__(self, max_unit: int = 8, min_repeats: int = 3, soft_compaction_warning: int = 20) -> None:
        if max_unit < 2 or min_repeats < 2:
            raise ValueError("max_unit >= 2 and min_repeats >= 2 required")
        self.max_unit = int(max_unit)
        self.min_repeats = int(min_repeats)
        self.soft_compaction_warning = int(soft_compaction_warning)
        self._ops: List[Tuple[str, str]] = []
        self._compactions_since_progress = 0
        self.verified_progress_events = 0
        self.interventions = 0
        self.warnings = 0

    def reset(self) -> None:
        self._ops = []
        self._compactions_since_progress = 0

    def record(self, kind: str, target: str = "", verified_progress: bool = False) -> Dict:
        """记录一次外部可观测动作，返回本次监控判定。

        verified_progress=True 表示环境验证到的真实进展（例如单元测试通过、补丁已应用），
        只有这种信号才清空重复序列与压缩计数（对应论文「只在真实进展时重置熔断器」）。
        """
        if kind not in self.VALID_KINDS:
            raise ValueError(f"unknown action kind: {kind}")

        if verified_progress:
            self.verified_progress_events += 1
            self.reset()
            return {
                "decision": "continue",
                "reason": "verified_progress_resets_circuit_breaker",
                "repeated_cycles": 0,
                "unit_length": 0,
                "compactions_since_progress": 0,
                "warning": "",
            }

        self._ops.append((kind, target))
        if len(self._ops) > (self.max_unit * self.min_repeats + 8):
            self._ops = self._ops[-(self.max_unit * self.min_repeats + 4):]
        if kind == "compact":
            self._compactions_since_progress += 1

        unit_len, repeats = _find_repeating_tail(self._ops, self.max_unit, self.min_repeats)
        warning = ""
        if self._compactions_since_progress >= self.soft_compaction_warning and not unit_len:
            warning = f"high_compactions_without_verified_progress ({self._compactions_since_progress})"
            self.warnings += 1

        if unit_len:
            self.interventions += 1
            return {
                "decision": "intervene",
                "reason": "repeating_compact_recheck_cycle",
                "repeated_cycles": repeats,
                "unit_length": unit_len,
                "compactions_since_progress": self._compactions_since_progress,
                "warning": warning,
                "recommendation": {
                    "suppress_compaction": True,
                    "preserve_working_set_files": True,
                    "write_progress_ledger": True,
                    "message": "Livelock suspected: compaction followed by re-reading the same files. Freeze compaction and persist progress ledger outside context.",
                },
            }

        return {
            "decision": "continue",
            "reason": "no_repeating_livelock_pattern",
            "repeated_cycles": 0,
            "unit_length": 0,
            "compactions_since_progress": self._compactions_since_progress,
            "warning": warning,
        }
