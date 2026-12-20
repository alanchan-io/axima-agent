"""工具输出蒸馏 / Tool Output Pruning.

把冗长的工具输出（编译日志、测试日志、命令输出）压缩成 LLM 友好的
精简版本，在保留关键信息（报错、堆栈、头尾）的同时大幅节省 token。
标准库实现，零重依赖。

Compress verbose tool output (build logs, test logs, command output) into
an LLM-friendly digest: keep critical lines (errors, stack traces, head/tail)
while drastically saving tokens. Standard library only, no heavy deps.
"""

from __future__ import annotations

import re
from typing import Iterable, Optional, Sequence

# 默认保留的「关键行」关键词 / Default "keep" keywords for critical lines.
# 用小写子串匹配，命中即认为该行是错误信息，必须保留。
_DEFAULT_ERROR_KEYWORDS = (
    "error",
    "failed",
    "exception",
    "panic",
    "fatal",
    "traceback",
    "critical",
    "assertion",
    "segmentation fault",
    "killed",
    "oom",
    "denied",
)

# Traceback 段头 / Stack trace section header markers.
_TRACEBACK_START = re.compile(r"^\s*Traceback\s*\(most recent call last\):", re.IGNORECASE)


def _is_error_line(line: str, keep_patterns: Optional[Sequence[str]]) -> bool:
    """判断一行是否应作为关键错误行保留 / Decide whether a line is a critical error line.

    Args:
        line: 单行文本 / A single line of text.
        keep_patterns: 用户自定义的额外关键词（大小写不敏感子串）。
            User-supplied extra keywords (case-insensitive substrings).

    Returns:
        True 表示该行必须保留 / True if the line must be kept.
    """
    lowered = line.lower()
    if any(keyword in lowered for keyword in _DEFAULT_ERROR_KEYWORDS):
        return True
    if keep_patterns:
        for pattern in keep_patterns:
            if pattern and pattern.lower() in lowered:
                return True
    return False


def _collect_traceback_blocks(lines: Sequence[str]) -> set[int]:
    """收集所有 Traceback 段的完整行索引 / Collect line indices of full Traceback blocks.

    一个 Traceback 段从匹配 ``Traceback (most recent call last):`` 的行开始，
    一直延续到第一个缩进行的后续代码行之后（Python 标准 traceback 结构）。
    为稳妥起见，保留到遇到空行或下一个非缩进行之前的全部内容。

    A Traceback block starts at a line matching the standard header and continues
    through the indented stack frames until the final exception line (which is
    typically not indented). We keep the header, all indented frames, plus the
    immediately following non-indented exception line.

    Args:
        lines: 全部行 / All lines.

    Returns:
        属于任意 Traceback 段的行索引集合 / Set of indices belonging to a Traceback block.
    """
    keep: set[int] = set()
    i = 0
    n = len(lines)
    while i < n:
        if _TRACEBACK_START.match(lines[i]):
            block_start = i
            keep.add(i)
            i += 1
            # 保留所有缩进行（堆栈帧） / Keep all indented stack frames.
            while i < n and (lines[i].startswith((" ", "\t")) or not lines[i].strip()):
                keep.add(i)
                i += 1
            # 保留紧随其后的异常总结行（非缩进） / Keep the final exception line if non-indented.
            if i < n and lines[i].strip() and not lines[i].startswith((" ", "\t")):
                keep.add(i)
                i += 1
            # 若块起点与当前位置相同（未推进），强制前进以避免死循环。
            if i == block_start + 1 and block_start < n:
                i += 1
        else:
            i += 1
    return keep


def prune_tool_output(
    text: str,
    max_lines: int = 50,
    keep_patterns: Optional[Sequence[str]] = None,
) -> str:
    """蒸馏工具输出：保留错误行、堆栈和头尾摘要，裁掉中间重复信息。

    Distill tool output: keep error lines, stack traces and a head/tail summary,
    pruning the repetitive middle.

    策略 / Strategy:

    1. 行数不超过 ``max_lines`` 时原样返回（仍会清理空行尾随空白）。
       If within the budget, return as-is (trailing empty lines trimmed).
    2. 超长时，选取：头部 ``head`` 行 + 尾部 ``tail`` 行 + 所有错误行 +
       完整 Traceback 段；其余中间行折叠为 ``[...N lines pruned...]``。
       When over budget, keep head + tail + all error lines + full Traceback
       blocks; fold the remaining middle into ``[...N lines pruned...]``.
    3. 保证返回结果不超过 ``max_lines``（若关键行过多，则错误行优先，
       头尾让位，最终仍按预算截断并标注）。
       Guarantee the result respects ``max_lines`` (error lines take priority).

    Args:
        text: 原始工具输出文本 / Raw tool output text.
        max_lines: 蒸馏后最大行数 / Maximum number of lines after pruning.
        keep_patterns: 额外需要保留的行关键词（大小写不敏感子串）。
            Extra keywords whose matching lines are always kept.

    Returns:
        蒸馏后的文本 / The distilled text.

    Examples:
        >>> out = "ok\\n" * 100 + "ERROR: boom\\n"
        >>> "ERROR: boom" in prune_tool_output(out, max_lines=10)
        True
    """
    # 统一换行符并用 splitlines 去除行尾换行 / Normalize newlines and split.
    raw_lines = text.splitlines()

    # 去掉末尾的空行（工具输出常见尾部空白） / Trim trailing blank lines.
    while raw_lines and not raw_lines[-1].strip():
        raw_lines.pop()

    total = len(raw_lines)
    if total <= max_lines:
        return "\n".join(raw_lines)

    # 预算分配：头尾各占约 1/4，其余留给错误行 / Head and tail take ~1/4 each.
    head_size = max(1, max_lines // 4)
    tail_size = max(1, max_lines // 4)

    # 头尾索引集合 / Head and tail index sets.
    head_indices = list(range(0, head_size))
    tail_indices = list(range(total - tail_size, total))

    # 错误行 + 完整 Traceback 段索引 / Error lines and full Traceback block indices.
    critical_indices: set[int] = set()
    for idx, line in enumerate(raw_lines):
        if _is_error_line(line, keep_patterns):
            critical_indices.add(idx)
    critical_indices |= _collect_traceback_blocks(raw_lines)

    # 去重并按原始顺序排序 / Deduplicate and sort by original order.
    # 关键行（错误/堆栈）优先于头尾；用集合合并后再排序。
    kept_indices = sorted(set(head_indices) | set(tail_indices) | critical_indices)

    # 若保留行数超过预算，按优先级裁剪：错误行 > 尾 > 头 / Trim if over budget.
    if len(kept_indices) > max_lines:
        # 优先级：错误行最高，其次尾部，最后头部。
        # Priority: critical lines first, then tail, then head.
        critical_only = sorted(critical_indices)
        tail_only = sorted(set(tail_indices) - critical_indices)
        head_only = sorted(set(head_indices) - critical_indices)

        chosen = set(critical_only)
        remaining = max_lines - len(chosen)

        # 先补尾部，再补头部 / Fill tail first, then head.
        for idx in reversed(tail_only):
            if remaining <= 0:
                break
            chosen.add(idx)
            remaining -= 1
        for idx in head_only:
            if remaining <= 0:
                break
            chosen.add(idx)
            remaining -= 1

        kept_indices = sorted(chosen)

    # 构造结果：逐行遍历，遇到未保留的中间连续段时折叠为标记。
    # Build result: fold contiguous un-kept middle segments into a marker.
    kept_set = set(kept_indices)
    result_lines: list[str] = []
    i = 0
    while i < total:
        if i in kept_set:
            result_lines.append(raw_lines[i])
            i += 1
        else:
            # 统计连续未保留行数 / Count consecutive un-kept lines.
            j = i
            while j < total and j not in kept_set:
                j += 1
            pruned_count = j - i
            result_lines.append(f"[...{pruned_count} lines pruned...]")
            i = j

    # 保护：极端情况下仍超预算则硬截断并标注 / Safety hard-trim.
    if len(result_lines) > max_lines:
        result_lines = result_lines[: max_lines - 1]
        result_lines.append("[...truncated to fit max_lines...]")

    return "\n".join(result_lines)


def _self_test() -> None:
    """运行模块内自检 / Run module-level self-check."""
    # 构造 1000 行编译日志 / Build a 1000-line build log.
    lines = []
    for i in range(1000):
        if i in (200, 500, 800):
            lines.append(f"[ERROR] compilation failed at step {i}")
        else:
            lines.append(f"compiling module {i}: ok")
    log = "\n".join(lines)

    result = prune_tool_output(log, max_lines=50)
    result_lines = result.splitlines()
    assert len(result_lines) < 60, f"期望 <60 行，实际 {len(result_lines)} 行"
    for i in (200, 500, 800):
        expected = f"[ERROR] compilation failed at step {i}"
        assert expected in result, f"丢失错误行: {expected}"
    assert "lines pruned" in result, "缺少裁剪标记"

    # 短文本原样返回 / Short text returned as-is.
    short = "line1\nline2\nline3"
    assert prune_tool_output(short, max_lines=50) == short

    # Traceback 段保留 / Traceback block kept.
    tb = "start\n" + "\n".join(
        [
            "Traceback (most recent call last):",
            '  File "a.py", line 1, in <module>',
            "    raise ValueError('x')",
            "ValueError: x",
        ]
    ) + "\n" + "\n".join(["ok"] * 100)
    tb_result = prune_tool_output(tb, max_lines=20)
    assert "Traceback" in tb_result and "ValueError: x" in tb_result

    print("[OK] tool_pruning self-test passed")


if __name__ == "__main__":
    _self_test()
