# -*- coding: utf-8 -*-
"""终端渲染工具 / Terminal rendering utilities.

提供四类渲染能力：带色 diff 对照、逐字打字机输出、单行 token 状态列，
以及统一的 ANSI 颜色辅助。仅依赖 Python 标准库与 ANSI 转义码。

Provides colored diff views, typewriter-style streaming output, a compact
one-line token status bar, and a small ANSI color helper. Pure standard
library; ANSI escape codes only, zero external dependencies.
"""
from __future__ import annotations

import difflib
import sys
import time
from typing import Callable, Optional

try:  # 作为包导入 / imported as a package
    from .theme import (
        BLUE, COLOR_CODES, CLOCK, DIM, GREEN, IN, OUT, RED, RESET, SEP, YELLOW,
    )
except ImportError:  # 目录直接加入 sys.path / directory added directly to sys.path
    from theme import (
        BLUE, COLOR_CODES, CLOCK, DIM, GREEN, IN, OUT, RED, RESET, SEP, YELLOW,
    )


def color(text: str, code: str) -> str:
    """用指定样式包裹文本，并在末尾复位 / Wrap text with a style and reset.

    ``code`` 可为 theme 中的名称（如 "red"/"green"/"dim"/"bold"），
    也可直接传入 ANSI 转义码；未知名称按原样处理，保证不会打断输出。

    ``code`` may be a theme name (e.g. "red", "green", "dim", "bold") or a
    raw ANSI code; unknown names are passed through so output never breaks.

    Args:
        text: 待着色文本 / text to wrap.
        code: 颜色名称或 ANSI 码 / color name or ANSI code.

    Returns:
        着色后的字符串 / styled string.
    """
    ansi = COLOR_CODES.get(str(code).lower(), str(code))
    return f"{ansi}{text}{RESET}"


def diff_view(old: str, new: str) -> str:
    """逐行 diff 对照，绿色为新增、红色为删除，统一宽度对齐。

    Line-by-line diff: green for additions (+), red for deletions (-),
    with all lines padded to a uniform width.

    使用 difflib.SequenceMatcher 找出 opcode，再按行生成 ``+ `` / ``- `` /
    ``  `` 三种前缀。上下文行以暗色显示。返回可直接打印的多行字符串。

    Args:
        old: 原始文本 / original text.
        new: 修改后文本 / modified text.

    Returns:
        带色 diff 文本 / colored diff text.
    """
    old_lines = old.splitlines()
    new_lines = new.splitlines()
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines)

    rows: list[tuple[str, str, str]] = []  # (prefix, content, kind)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for line in old_lines[i1:i2]:
                rows.append(("  ", line, "equal"))
        else:
            if tag in ("delete", "replace"):
                for line in old_lines[i1:i2]:
                    rows.append(("- ", line, "delete"))
            if tag in ("insert", "replace"):
                for line in new_lines[j1:j2]:
                    rows.append(("+ ", line, "insert"))

    # 统一宽度：按最长内容补齐，保证前缀后的列对齐。
    width = max((len(content) for _, content, _ in rows), default=0)
    styled: list[str] = []
    for prefix, content, kind in rows:
        padded = prefix + content.ljust(width)
        if kind == "insert":
            styled.append(color(padded, GREEN))
        elif kind == "delete":
            styled.append(color(padded, RED))
        else:
            # 上下文行用暗色，降低视觉权重 / dim the unchanged context.
            styled.append(color(padded, DIM))
    return "\n".join(styled)


def stream_print(
    text: str,
    delay: float = 0.01,
    output: Optional[Callable[[str], None]] = None,
) -> str:
    """打字机效果逐字符输出 / Print text character by character.

    ``output`` 可注入用于捕获输出（便于测试）；``delay <= 0`` 时立即一次性
    输出全部文本，不产生任何 time.sleep 调用。无论哪种模式，都会输出完整文本。

    ``output`` may be injected to capture writes (for tests). When
    ``delay <= 0`` the full text is emitted at once with no sleep. The complete
    text is emitted in every mode.

    Args:
        text: 待输出文本 / text to stream.
        delay: 每字符间隔秒数 / seconds between characters.
        output: 可选输出函数，默认写 stdout / optional writer, defaults to stdout.

    Returns:
        实际输出的完整文本 / the full text that was emitted.
    """
    if output is None:
        emit = _stdout_writer
    else:
        emit = output

    if delay <= 0:
        emit(text)
        return text

    for char in text:
        emit(char)
        time.sleep(delay)
    return text


def _stdout_writer(text: str) -> None:
    """默认输出函数：写 stdout 并刷新 / Default writer: write and flush stdout."""
    sys.stdout.write(text)
    sys.stdout.flush()


def status_bar(
    tokens_in: int,
    tokens_out: int,
    elapsed: float,
    extra: Optional[str] = None,
) -> str:
    """生成单行 token 状态列 / Build a one-line token status bar.

    形如 ``↓ in 128 │ ↑ out 64 │ ⏱ 1.23s``，附带可选附加信息。整行以暗色
    显示，不打印，调用者决定何时输出。

    Looks like ``↓ in 128 │ ↑ out 64 │ ⏱ 1.23s`` with optional extra info.
    The whole line is dimmed and returned (not printed) for flexible use.

    Args:
        tokens_in: 输入 token 数 / number of input tokens.
        tokens_out: 输出 token 数 / number of output tokens.
        elapsed: 耗时（秒）/ elapsed time in seconds.
        extra: 可选附加文本 / optional extra text.

    Returns:
        单行状态字符串 / single-line status string.
    """
    parts = [
        f"{IN} in {tokens_in}",
        f"{OUT} out {tokens_out}",
        f"{CLOCK} {float(elapsed):.2f}s",
    ]
    if extra:
        parts.append(str(extra))
    return color(SEP.join(parts), DIM)


__all__ = ["color", "diff_view", "stream_print", "status_bar"]
