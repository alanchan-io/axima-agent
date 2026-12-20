# -*- coding: utf-8 -*-
"""权限确认菜单 / Permission confirmation menu.

与 axima-guard 的 ConfirmManager 配合：本模块的 confirm_menu 可作为其
``prompter`` 注入，返回 "once"/"deny"/"always" 三种决策字符串，与
ConfirmManager.ALLOW_ONCE/DENY/ALWAYS 完全一致。

Works with axima-guard's ConfirmManager: ``confirm_menu`` can be injected as
its ``prompter`` and returns "once"/"deny"/"always", matching the manager's
ALLOW_ONCE/DENY/ALWAYS constants exactly.
"""
from __future__ import annotations

from typing import Callable, List, Optional, Sequence, Tuple

try:  # 作为包导入 / imported as a package
    from .theme import BOLD, RESET, WARN, YELLOW
except ImportError:  # 目录直接加入 sys.path / directory added directly to sys.path
    from theme import BOLD, RESET, WARN, YELLOW

# 决策值，与 axima-guard.confirm 保持一致 / decisions aligned with axima-guard.
ALLOW_ONCE = "once"
DENY = "deny"
ALWAYS = "always"

# 默认选项：(快捷键, 返回值, 说明) / defaults: (key, value, label)
DEFAULT_CHOICES: List[Tuple[str, str, str]] = [
    ("a", ALLOW_ONCE, "允许一次 / allow once"),
    ("d", DENY, "拒绝 / deny"),
    ("y", ALWAYS, "永远允许 / always allow"),
]


def confirm_menu(
    action: str,
    detail: str,
    choices: Optional[Sequence[Tuple[str, str, str]]] = None,
    input_func: Optional[Callable[[str], str]] = None,
    output: Optional[Callable[[str], None]] = None,
) -> str:
    """显示风险提示与选项菜单，返回用户选择 / Show a risk menu, return choice.

    打印 ``⚠ 风险操作确认`` 提示、操作与详情，以及选项列表；随后读取用户输入
    （大小写不敏感、自动去空白）。非法输入、EOF 或 Ctrl-C 一律视为拒绝，
    保证默认安全。

    Prints a ``⚠`` warning with action/detail and the option list, then reads
    the user's choice (case-insensitive, trimmed). Invalid input, EOF or
    Ctrl-C all default to deny — safe by default.

    Args:
        action: 操作名称 / action name.
        detail: 操作详情 / action detail.
        choices: 自定义选项序列，元素为 (key, value, label)；默认使用 a/d/y。
                 / custom (key, value, label) triples; defaults to a/d/y.
        input_func: 可注入的输入函数，默认 input / injectable input, defaults to input.
        output: 可注入的输出函数，默认 print / injectable writer, defaults to print.

    Returns:
        选中项对应的 value（如 "once"/"deny"/"always"）/ the chosen value.
    """
    options = list(choices) if choices else DEFAULT_CHOICES
    emit = output if output is not None else print

    emit("")
    emit(f"{YELLOW}{WARN} 风险操作确认 / Risky action confirmation{RESET}")
    emit(f"{BOLD}操作 / Action:{RESET} {action}")
    emit(f"{BOLD}详情 / Detail:{RESET} {detail[:200]}")
    for key, _value, label in options:
        emit(f"  [{key}] {label}")

    keys = "/".join(key for key, _value, _label in options)
    getter = input_func if input_func is not None else input
    try:
        raw = getter(f"  选择 / choice [{keys}]: ")
    except (EOFError, KeyboardInterrupt):
        return DENY

    choice = (raw or "").strip().lower()
    for key, value, _label in options:
        if choice == key.strip().lower():
            return value
    return DENY


__all__ = [
    "confirm_menu",
    "ALLOW_ONCE", "DENY", "ALWAYS", "DEFAULT_CHOICES",
]
