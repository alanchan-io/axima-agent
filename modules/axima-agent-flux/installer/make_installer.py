# -*- coding: utf-8 -*-
"""Axima 安装器生成器 / Installer builder

生成一个自包含安装向导 EXE（Python + tkinter），把 Axima-GUI.exe 安装到
%LOCALAPPDATA%\Programs\Axima，创建桌面/开始菜单快捷方式。
不依赖 Inno Setup / NSIS，纯标准库。

用法 / Usage:
  py installer/make_installer.py        # 生成 installer/Axima-Setup.exe
"""
import os
import sys
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EXE_SRC = os.path.join(ROOT, "release", "Axima-GUI.exe")
OUT = os.path.join(HERE, "Axima-Setup.exe")

SETUP_PY = r'''# -*- coding: utf-8 -*-
"""Axima 安装向导 / Axima setup wizard"""
import os, sys, shutil, subprocess, tkinter as tk
from tkinter import ttk, messagebox

if getattr(sys, "frozen", False):
    BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
else:
    BASE = os.path.dirname(os.path.abspath(__file__))
APP_EXE = os.path.join(BASE, "Axima-GUI.exe")
DEST = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Programs", "Axima")

def shortcut(name, target, icon):
    try:
        import pythoncom
        from win32com.client import Dispatch
        sh = Dispatch("WScript.Shell")
        sc = sh.CreateShortCut(name)
        sc.TargetPath = target
        sc.IconLocation = icon
        sc.save()
    except Exception:
        pass

def install():
    if not os.path.exists(APP_EXE):
        messagebox.showerror("错误", "找不到 Axima-GUI.exe")
        return
    os.makedirs(DEST, exist_ok=True)
    shutil.copy2(APP_EXE, os.path.join(DEST, "Axima-GUI.exe"))
    logo = os.path.join(BASE, "logo.ico")
    if os.path.exists(logo):
        shutil.copy2(logo, os.path.join(DEST, "logo.ico"))
        icon = os.path.join(DEST, "logo.ico")
    else:
        icon = os.path.join(DEST, "Axima-GUI.exe")
    exe = os.path.join(DEST, "Axima-GUI.exe")
    desktop = os.path.join(os.path.expanduser("~"), "Desktop", "Axima Agent.lnk")
    shortcut(desktop, exe, icon)
    start = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows",
                         "Start Menu", "Programs", "Axima Agent.lnk")
    if os.path.isdir(os.path.dirname(start)):
        shortcut(start, exe, icon)
    messagebox.showinfo("完成", "Axima Agent 已安装到:\n" + DEST + "\n\n桌面和开始菜单已创建快捷方式。")
    root.destroy()

root = tk.Tk()
root.title("Axima Agent 安装")
root.geometry("420x260")
root.resizable(False, False)
ttk.Label(root, text="Axima Agent", font=("Segoe UI", 18, "bold")).pack(pady=(24, 4))
ttk.Label(root, text="可验证的上下文压缩智能体", foreground="#888").pack()
ttk.Label(root, text="安装到: " + DEST, foreground="#666").pack(pady=16)
ttk.Button(root, text="安装 / Install", command=install).pack(pady=8)
ttk.Button(root, text="取消", command=root.destroy).pack()
root.mainloop()
'''


def main():
    if not os.path.exists(EXE_SRC):
        print("ERROR: 找不到", EXE_SRC)
        print("请先运行: pyinstaller 打包 Axima-GUI.exe")
        return
    tmp = os.path.join(HERE, "_setup_src.py")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(SETUP_PY)
    venv = r"C:\Users\alanc\.workbuddy\binaries\python\envs\axima-build\Scripts\python.exe"
    py = venv if os.path.exists(venv) else sys.executable
    import subprocess
    cmd = [py, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed",
           "--name", "Axima-Setup", "--distpath", HERE,
           "--workpath", os.path.join(HERE, "_build"),
           "--specpath", os.path.join(HERE, "_build"),
           "--add-data", EXE_SRC + ";.",
           "--add-data", os.path.join(ROOT, "webui", "logo.ico") + ";.",
           tmp]
    print("Building installer...")
    subprocess.run(cmd, check=False)
    print("Installer:", OUT)


if __name__ == "__main__":
    main()
