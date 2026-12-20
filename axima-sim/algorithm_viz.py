"""演算法视觉化：冒泡排序快照与 ASCII 柱状图 / Algorithm visualization.

:func:`bubble_sort_steps` 记录冒泡排序每一步的数组快照，
:func:`ascii_chart` 把一组数值画成终端可直接查看的 ASCII 柱状图。
用于把抽象演算法变成「看得见」的过程，便于教学与调试。

``bubble_sort_steps`` records an array snapshot after every swap of bubble
sort; ``ascii_chart`` renders numeric values as a terminal-friendly ASCII bar
chart. Both turn abstract algorithms into something you can actually watch.

纯标准库 / Pure Python standard library, zero third-party dependencies.
"""

from __future__ import annotations

from typing import List, Sequence


def bubble_sort_steps(arr: Sequence[float]) -> List[List[float]]:
    """冒泡排序的每步数组快照 / Snapshots of the array during bubble sort.

    返回列表的第 0 项是初始数组，其后每次交换追加一份新快照，
    因此最后一项即为排好序的数组（输入数组本身不被修改）。

    Element 0 is the initial array; a fresh snapshot is appended after each
    swap, so the final element is the sorted array. The input is not mutated.
    """
    a = list(arr)
    steps = [list(a)]
    n = len(a)
    for i in range(n):
        swapped = False
        for j in range(n - 1 - i):
            if a[j] > a[j + 1]:
                a[j], a[j + 1] = a[j + 1], a[j]
                swapped = True
                steps.append(list(a))
        if not swapped:  # 已有序，提前结束 / already sorted, stop early.
            break
    return steps


def ascii_chart(values: Sequence[float], width: int = 40) -> str:
    """把数值序列画成 ASCII 柱状图 / Render values as an ASCII bar chart.

    每根柱子用 ``#`` 填充，长度按 ``value / max(values) * width`` 缩放；
    返回多行字符串，首列为索引。负值按 0 处理。

    Each bar uses ``#`` characters scaled by ``value / max(values) * width``.
    Returns a multi-line string with an index column; negatives clamp to zero.
    """
    values = list(values)
    if not values:
        return ""
    if width <= 0:
        raise ValueError("width must be positive / width 必须为正")

    peak = max(values)
    if peak <= 0:
        peak = 1.0

    lines = []
    for i, v in enumerate(values):
        bar_len = int(round(max(v, 0) / peak * width))
        lines.append(f"{i:>3} | {'#' * bar_len} {v}")
    return "\n".join(lines)
