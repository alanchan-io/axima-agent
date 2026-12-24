# -*- coding: utf-8 -*-
"""Axima 单一 EXE 入口 / Single EXE entry point

无参数或 --gui → 启动 GUI；其他参数 → 走 CLI。
No args or --gui → GUI; otherwise → CLI.
"""
import os
import sys

if getattr(sys, "frozen", False):
    import faulthandler
    log = os.path.join(os.environ.get("TEMP", os.path.expanduser("~")), "axima_debug.log")
    try:
        lf = open(log, "w", encoding="utf-8")
        faulthandler.enable(lf)
        # 控制台 exe 保留正常 stdout/stderr，不重定向（否则 CLI 输出不可见）
        # Keep normal stdout/stderr for console exe; only enable faulthandler.
    except Exception:
        pass

ROOT = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, "frozen", False):
    # PyInstaller onefile: 模块解压到 _MEIPASS / modules extracted to _MEIPASS
    BASE = getattr(sys, "_MEIPASS", ROOT)
    ROOT = BASE
AXIMA = os.path.dirname(ROOT)
AGENTS = os.path.join(ROOT, "agents")
WEBUI = os.path.join(ROOT, "webui")
for p in (ROOT, AGENTS, WEBUI, os.path.join(ROOT, "agent"),
          os.path.join(ROOT, "axima-kit"),
          os.path.join(ROOT, "axima-flux"),
          os.path.join(ROOT, "axima-mem"),
          os.path.join(ROOT, "axima-evolve"),
          os.path.join(ROOT, "axima-bench")):
    if p not in sys.path:
        sys.path.insert(0, p)


# 显式导入让 PyInstaller 静态分析所有依赖
# Explicit imports so PyInstaller discovers all transitive dependencies
if getattr(sys, "frozen", False):
    try:
        import queue, threading, ollama, tkinter, tkinter.ttk, tkinter.scrolledtext
        import tkinter.messagebox, tkinter.filedialog, webbrowser, http.server
        import json, csv, datetime, base64, mimetypes, difflib
    except Exception:
        pass


def main():
    # Windows 控制台默认 cp950/cp936，无法输出简体中文 → 强制 UTF-8
    # Windows console defaults to cp950/cp936; force UTF-8 for output
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    argv = sys.argv[1:]
    # 无参数或 --gui → GUI / no args or --gui → GUI
    if not argv or (len(argv) == 1 and argv[0] in ("--gui", "-g", "gui")):
        try:
            from agent_gui import launch_gui
            launch_gui()
        except Exception as e:
            print("GUI 启动失败 / GUI failed:", e)
            print("改用 CLI: axima.exe --help")
        return
    # 其他 → 统一 CLI / otherwise → unified CLI
    from axima_cli import main as cli_main
    sys.argv[0] = "axima"
    cli_main()


if __name__ == "__main__":
    main()
