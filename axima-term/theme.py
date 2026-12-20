# -*- coding: utf-8 -*-
"""暗色极简终端主题常量 / Dark minimal terminal theme constants.

集中管理 ANSI 颜色转义码与统一符号，供 axima-term 各渲染模块共用。
避免各模块硬编码控制序列，保证 Axima 系列 CLI 视觉与手感一致。

Centralizes ANSI escape codes and shared glyphs for all axima-term renderers,
so the Axima CLI family keeps a consistent dark, minimal look and feel.
"""

# --- ANSI 转义基础 / ANSI escape basics -------------------------------------
ESC = "\x1b["          # ESC 前缀 / escape prefix
RESET = ESC + "0m"     # 复位所有样式 / reset all styles

# --- 前景色 / Foreground colors ---------------------------------------------
RED = ESC + "31m"
GREEN = ESC + "32m"
YELLOW = ESC + "33m"
BLUE = ESC + "34m"
MAGENTA = ESC + "35m"
CYAN = ESC + "36m"
WHITE = ESC + "37m"
GRAY = ESC + "90m"     # 亮黑（暗灰）/ bright black (dim gray)

# --- 样式 / Styles ------------------------------------------------------------
DIM = ESC + "2m"       # 暗淡（次要信息）/ dim (secondary info)
BOLD = ESC + "1m"      # 加粗 / bold
ITALIC = ESC + "3m"    # 斜体 / italic
UNDERLINE = ESC + "4m"  # 下划线 / underline

# --- 符号 / Glyphs -------------------------------------------------------------
CHECK = "\u2713"       # ✓ 成功 / success
CROSS = "\u2717"       # ✗ 失败 / failure
WARN = "\u26a0"        # ⚠ 警告 / warning
ARROW = "\u2192"       # → 指向 / points to
BULLET = "\u2022"      # • 项目符号 / bullet
IN = "\u2193"          # ↓ 输入（token）/ input tokens
OUT = "\u2191"         # ↑ 输出（token）/ output tokens
CLOCK = "\u23f1"       # ⏱ 耗时 / elapsed time
SEP = " \u2502 "       # │ 状态列分隔符 / status-bar separator

# --- 名称 -> 颜色码 映射 / name -> code map -----------------------------------
# 供 render.color() 按名称查询 / Used by render.color() for name lookup.
COLOR_CODES = {
    "red": RED,
    "green": GREEN,
    "yellow": YELLOW,
    "blue": BLUE,
    "magenta": MAGENTA,
    "cyan": CYAN,
    "white": WHITE,
    "gray": GRAY,
    "dim": DIM,
    "bold": BOLD,
    "italic": ITALIC,
    "underline": UNDERLINE,
}

__all__ = [
    "ESC", "RESET",
    "RED", "GREEN", "YELLOW", "BLUE", "MAGENTA", "CYAN", "WHITE", "GRAY",
    "DIM", "BOLD", "ITALIC", "UNDERLINE",
    "CHECK", "CROSS", "WARN", "ARROW", "BULLET", "IN", "OUT", "CLOCK", "SEP",
    "COLOR_CODES",
]
