# -*- coding: utf-8 -*-
"""Axima GUI 启动器 / GUI-only launcher

双击 EXE 用：启动本地 WebUI 服务 + 打开浏览器，不弹终端。
Double-click EXE: start local WebUI server + open browser, no console window.
"""
import os
import sys
import threading
import time
import webbrowser

if getattr(sys, "frozen", False):
    BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    import faulthandler
    log = os.path.join(os.environ.get("TEMP", os.path.expanduser("~")), "axima_gui_debug.log")
    try:
        lf = open(log, "w", encoding="utf-8")
        faulthandler.enable(lf)
    except Exception:
        pass
else:
    BASE = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "webui"))
sys.path.insert(0, os.path.join(BASE, "agent"))
sys.path.insert(0, os.path.join(BASE, "agents"))
# axima 扁平模块 / flattened axima modules
for m in ("axima-kit", "axima-flux", "axima-mem", "axima-evolve", "axima-bench"):
    p = os.path.join(BASE, m)
    if os.path.isdir(p):
        sys.path.insert(0, p)

PORT = int(os.environ.get("AXIMA_WEBUI_PORT", 8765))
URL = "http://127.0.0.1:%d" % PORT


def main():
    import importlib.util
    spec = importlib.util.spec_from_file_location("axima_webui", os.path.join(BASE, "webui", "axima-webui.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    from http.server import ThreadingHTTPServer
    server = ThreadingHTTPServer(("127.0.0.1", PORT), mod.Handler)

    def open_browser():
        time.sleep(0.8)
        webbrowser.open(URL)

    threading.Thread(target=open_browser, daemon=True).start()
    server.serve_forever()


if __name__ == "__main__":
    main()
