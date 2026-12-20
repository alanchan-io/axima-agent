# -*- coding: utf-8 -*-
"""统一测试入口 / Unified test entry point.

运行 axima-term 全部模块的测试，全部通过则打印
``[PASS] axima-term all tests passed``。所有测试通过注入完成
（delay=0 / input_func），不依赖真实终端交互或睡眠。

Runs all axima-term tests; prints ``[PASS] axima-term all tests passed``
when everything passes. All tests use injection (delay=0 / input_func) —
no real terminal interaction or sleeping.

运行方式 / Run::

    py test_term.py
    python test_term.py
"""
from __future__ import annotations

import os
import re
import sys
import traceback

# 确保同目录模块可直接导入（目录名含连字符，不能作为包名）/ Ensure sibling imports.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import theme
from render import color, diff_view, status_bar, stream_print
from prompt import (
    ALLOW_ONCE, ALWAYS, DEFAULT_CHOICES, DENY, confirm_menu,
)

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _strip_ansi(text: str) -> str:
    """去除 ANSI 转义码，便于断言纯文本 / Strip ANSI codes for plain-text asserts."""
    return _ANSI_RE.sub("", text)


def test_theme() -> None:
    """测试主题常量存在 / Test theme constants exist."""
    for name in ("RED", "GREEN", "YELLOW", "BLUE", "DIM", "BOLD", "RESET"):
        assert isinstance(getattr(theme, name), str) and getattr(theme, name), name
    for name in ("CHECK", "CROSS", "WARN", "ARROW", "BULLET"):
        assert isinstance(getattr(theme, name), str) and getattr(theme, name), name
    assert theme.CHECK == "\u2713" and theme.CROSS == "\u2717"
    assert theme.WARN == "\u26a0"
    assert theme.COLOR_CODES["red"] == theme.RED
    assert theme.COLOR_CODES["bold"] == theme.BOLD


def test_color() -> None:
    """测试颜色辅助 / Test the color helper."""
    out = color("hello", "red")
    assert out.startswith(theme.RED) and out.endswith(theme.RESET)
    assert "hello" in out
    # 未知名称按原码透传 / Unknown code passed through.
    assert color("x", theme.GREEN).startswith(theme.GREEN)


def test_diff_view() -> None:
    """测试逐行 diff / Test line-by-line diff."""
    old = "same line\nremoved line\n"
    new = "same line\nadded line\n"
    out = diff_view(old, new)

    # 含新增/删除行与颜色 / Contains + and - lines with colors.
    assert "+" in out and "-" in out
    assert theme.GREEN in out and theme.RED in out
    assert "+ added line" in out
    assert "- removed line" in out

    # 统一宽度：去除 ANSI 后每行等长 / Uniform width after stripping ANSI.
    plain = _strip_ansi(out).splitlines()
    widths = {len(line) for line in plain}
    assert len(widths) == 1, f"行宽不一致 / inconsistent widths: {widths}"


def test_stream_print() -> None:
    """测试打字机输出（注入，delay=0）/ Test streaming with injection, delay=0."""
    text = "Axima terminal streaming test."
    collected: list[str] = []
    result = stream_print(text, delay=0, output=collected.append)

    assert "".join(collected) == text
    assert len(collected) == 1, "delay=0 应一次性输出 / delay=0 emits at once"
    assert result == text


def test_status_bar() -> None:
    """测试状态列含数字 / Test status bar contains numbers."""
    bar = status_bar(128, 64, 1.23, extra="model: axima")
    assert "128" in bar and "64" in bar
    assert "1.23" in bar
    assert "model: axima" in bar
    assert theme.DIM in bar and bar.endswith(theme.RESET)


def test_confirm_menu() -> None:
    """测试确认菜单返回值（注入 input_func）/ Test menu return values via injection."""
    silent = lambda _s: None  # noqa: E731 - 测试用静默输出函数

    assert confirm_menu("delete", "/tmp/x", input_func=lambda _p: "a", output=silent) == ALLOW_ONCE
    assert confirm_menu("delete", "/tmp/x", input_func=lambda _p: "y", output=silent) == ALWAYS
    assert confirm_menu("delete", "/tmp/x", input_func=lambda _p: "d", output=silent) == DENY

    # 大写与空白容错 / Case-insensitive and trimmed.
    assert confirm_menu("delete", "/tmp/x", input_func=lambda _p: "  Y  ", output=silent) == ALWAYS

    # 非法输入默认拒绝 / Invalid input defaults to deny.
    assert confirm_menu("delete", "/tmp/x", input_func=lambda _p: "z", output=silent) == DENY

    # 自定义选项 / Custom choices.
    custom = [("1", "yes", "是 / yes"), ("2", "no", "否 / no")]
    assert confirm_menu("delete", "/tmp/x", choices=custom,
                        input_func=lambda _p: "1", output=silent) == "yes"
    assert confirm_menu("delete", "/tmp/x", choices=custom,
                        input_func=lambda _p: "2", output=silent) == "no"

    # 菜单展示 ⚠ 与选项 / Menu shows ⚠ and options.
    shown: list[str] = []
    confirm_menu("delete_file", "/tmp/x", input_func=lambda _p: "d", output=shown.append)
    joined = "\n".join(shown)
    assert theme.WARN in joined
    assert "[a]" in joined and "[d]" in joined and "[y]" in joined


def main() -> int:
    """运行所有测试 / Run all tests.

    Returns:
        0 表示全部通过，1 表示存在失败 / 0 if all pass, 1 otherwise.
    """
    tests = [
        ("theme", test_theme),
        ("color", test_color),
        ("diff_view", test_diff_view),
        ("stream_print", test_stream_print),
        ("status_bar", test_status_bar),
        ("confirm_menu", test_confirm_menu),
    ]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"[PASS] {name}")
        except Exception:  # noqa: BLE001 - 测试入口需捕获全部异常以汇总
            failed += 1
            print(f"[FAIL] {name}")
            traceback.print_exc()

    if failed:
        print(f"[FAIL] axima-term: {failed}/{len(tests)} tests failed")
        return 1

    print("[PASS] axima-term all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
