# -*- coding: utf-8 -*-
"""Axima 桌面托盘 / Desktop system tray

系统托盘常驻：打开 WebUI / 复制地址 / 退出。关掉浏览器后服务仍在，
对标 DSH desktop 的托盘常驻体验。

优雅降级 / Graceful degradation:
  - 有 pystray + PIL → 真正托盘图标 + 菜单
  - 无 pystray → 提示安装命令，仍可直接启动 WebUI（不阻断）

用法 / Usage:
  python webui/axima_tray.py            # 托盘 + WebUI（推荐）
  python webui/axima_tray.py --no-tray  # 只启动 WebUI
  python webui/axima_tray.py --install-hint  # 显示安装依赖提示
"""
import os
import subprocess
import sys
import threading
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

PORT = int(os.environ.get("AXIMA_WEBUI_PORT", 8765))
URL = "http://127.0.0.1:%d" % PORT

INSTALL_HINT = (
    "桌面托盘需要 pystray + Pillow / Desktop tray needs pystray + Pillow:\n"
    "  pip install pystray Pillow\n"
    "安装后重新运行 / then re-run: python webui/axima_tray.py"
)


def start_webui():
    """在后台线程启动 WebUI server / start the WebUI server in a background thread."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("axima_webui", os.path.join(HERE, "axima-webui.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules["axima_webui"] = mod
    spec.loader.exec_module(mod)
    from http.server import ThreadingHTTPServer
    server = ThreadingHTTPServer(("127.0.0.1", PORT), mod.Handler)
    t = threading.Thread(target=server.serve_forever, daemon=True, name="axima-webui")
    t.start()
    return server


def _make_icon():
    """生成托盘图标（用 logo.png，无则用纯色方块）/ build tray icon from logo."""
    from PIL import Image, ImageDraw
    logo = os.path.join(HERE, "logo.png")
    if os.path.exists(logo):
        try:
            img = Image.open(logo).convert("RGBA")
            return img.resize((64, 64))
        except Exception:
            pass
    img = Image.new("RGBA", (64, 64), (224, 123, 57, 255))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((8, 8, 56, 56), radius=12, fill=(224, 123, 57, 255))
    return img


def run_tray(server):
    """创建托盘图标与菜单 / create the tray icon and menu."""
    import pystray
    from pystray import MenuItem as Item

    def open_ui(icon, item):
        webbrowser.open(URL)

    def copy_url(icon, item):
        try:
            import pyperclip
            pyperclip.copy(URL)
        except Exception:
            print("WebUI 地址 / URL:", URL)

    def quit_app(icon, item):
        icon.stop()
        try:
            server.shutdown()
        except Exception:
            pass

    icon = pystray.Icon(
        "Axima", _make_icon(), "Axima Agent",
        menu=pystray.Menu(
            Item("打开 WebUI / Open", open_ui, default=True),
            Item("复制地址 / Copy URL", copy_url),
            Item("退出 / Quit", quit_app),
        ),
    )
    icon.run()


def main():
    args = sys.argv[1:]
    if "--install-hint" in args:
        print(INSTALL_HINT)
        return

    no_tray = "--no-tray" in args
    print("Axima WebUI 启动中 / starting:", URL)
    server = start_webui()
    try:
        webbrowser.open(URL)
    except Exception:
        pass

    if no_tray:
        print("托盘已禁用 / tray disabled。按 Ctrl+C 退出 / press Ctrl+C to quit.")
        try:
            while True:
                import time
                time.sleep(1)
        except KeyboardInterrupt:
            server.shutdown()
        return

    try:
        import pystray  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        print(INSTALL_HINT)
        print("将以无托盘模式继续 / continuing without tray. 按 Ctrl+C 退出.")
        try:
            while True:
                import time
                time.sleep(1)
        except KeyboardInterrupt:
            server.shutdown()
        return

    run_tray(server)


if __name__ == "__main__":
    main()
