# Axima Term — 暗色极简终端机元件库 / Dark Minimal Terminal Components

Axima 系列 CLI 的视觉与手感共用库：漂亮的 Diff 对照、串流打字渲染、
权限确认菜单、即时 Token 消耗状态列。

A shared component library for the Axima CLI family: pretty diff views,
streaming typewriter rendering, permission confirmation menus, and a live
token-usage status bar.

纯 **Python 3 标准库**实现，仅使用 ANSI escape code，零外部依赖。
Pure **Python 3 standard library** only; ANSI escape codes, zero external deps.

## 模块 / Modules

| 文件 / File | 说明 / Description |
| --- | --- |
| `theme.py` | 暗色主题常量：ANSI 颜色码与 ✓ ✗ ⚠ → 等符号 / Dark theme constants: ANSI codes and glyphs |
| `render.py` | 渲染工具：`diff_view` / `stream_print` / `status_bar` / `color` / Rendering utilities |
| `prompt.py` | 权限确认菜单 `confirm_menu`（与 axima-guard 配合）/ Permission confirmation menu |
| `test_term.py` | 统一测试入口 / Unified test entry point |

## 用法 / Usage

```python
from axima_term import diff_view, stream_print, status_bar, color, confirm_menu

# 带色 diff：绿色 + 新增，红色 - 删除，统一宽度对齐
print(diff_view("hello\nworld", "hello\nthere"))

# 打字机输出（delay=0 时立即全部输出，便于测试）
stream_print("Loading...", delay=0.01)

# 单行状态列：↓ in 128 │ ↑ out 64 │ ⏱ 1.23s
print(status_bar(128, 64, 1.23, extra="model: axima"))

# 权限确认：返回 "once" / "deny" / "always"
decision = confirm_menu("delete_file", "/tmp/x.txt")
```

目录名 `axima-term` 含连字符，不能作为包名导入；把本目录加入 `sys.path`
后可直接 `from render import ...` 使用，或在重命名为 `axima_term` 后作为包导入。
The directory name `axima-term` contains a hyphen and is not a valid package
name; add this directory to `sys.path` to import modules directly, or rename it
to `axima_term` to import as a package.

## 与 axima-guard 配合 / Integration with axima-guard

`confirm_menu` 的返回值与 `axima-guard.confirm` 中的 `ALLOW_ONCE` / `DENY` /
`ALWAYS` 完全一致，可直接作为 `ConfirmManager` 的 `prompter` 注入：

```python
from axima_term import confirm_menu
from axima_guard import ConfirmManager

cm = ConfirmManager(prompter=lambda action, detail: confirm_menu(action, detail))
```

## 测试 / Tests

```bash
py test_term.py
# 全部通过输出 / all-pass output:
# [PASS] axima-term all tests passed
```

所有测试通过注入完成（`delay=0` 与 `input_func`），不依赖真实终端交互或睡眠。
All tests use injection (`delay=0` and `input_func`); no real terminal input
or sleeping required.
