# -*- coding: utf-8 -*-
"""Axima 插件市场 + 热重载 / Plugin market with hot reload

对标 DSH 的「一切皆插件」+ 内置市场，但保持轻量、零依赖：
  - 插件是 plugins/<name>.json 声明（cmd / desc / action / enabled）
  - 支持发现、安装（从内建 catalog 或 URL）、启用/禁用、卸载
  - 热重载：监听目录 mtime，文件变化自动重载（无需重启）
  - 卸载可撤销：禁用只是标记，不删文件

纯标准库，零外部依赖。
"""
import json
import os
import threading
import time
import urllib.request

# 插件根目录 / plugin root
PLUGIN_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plugins"
)

# 内建 catalog（离线可用）/ built-in catalog (offline capable)
BUILTIN_CATALOG = {
    "hello": {
        "cmd": "/hello", "desc": "示例插件：打招呼 / Example: say hello",
        "action": "echo", "params": {"text": "Hello from Axima!"},
    },
    "wordcount": {
        "cmd": "/wordcount", "desc": "统计文本字数 / Count words in text",
        "action": "echo", "params": {"text": "/wordcount <text>"},
    },
    "timestamp": {
        "cmd": "/timestamp", "desc": "返回当前时间 / Return current time",
        "action": "echo", "params": {"text": "/timestamp"},
    },
}


def _safe_name(name):
    """安全文件名：只允许字母数字下划线连字符 / safe filename."""
    import re
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(name))


class PluginMarket:
    """插件市场：发现 / 安装 / 启用 / 禁用 / 卸载 / 热重载。"""

    def __init__(self, plugin_dir=None):
        self.plugin_dir = plugin_dir or PLUGIN_DIR
        self._plugins = {}
        self._mtime = None
        self._lock = threading.RLock()
        os.makedirs(self.plugin_dir, exist_ok=True)
        self.reload(force=True)

    def _scan(self):
        """扫描目录，返回 {name: meta} 与目录 mtime 签名。"""
        found = {}
        sig_parts = []
        try:
            for fn in sorted(os.listdir(self.plugin_dir)):
                if not fn.endswith(".json"):
                    continue
                path = os.path.join(self.plugin_dir, fn)
                try:
                    st = os.stat(path)
                    sig_parts.append("%s:%d" % (fn, int(st.st_mtime * 1000)))
                    with open(path, "r", encoding="utf-8") as f:
                        d = json.load(f)
                    d.setdefault("name", fn[:-5])
                    d.setdefault("enabled", True)
                    found[fn[:-5]] = d
                except (OSError, ValueError):
                    continue
        except OSError:
            pass
        return found, "|".join(sig_parts)

    def reload(self, force=False):
        """热重载：mtime 变化才重载，返回是否真的重载。"""
        with self._lock:
            found, sig = self._scan()
            if not force and sig == self._mtime:
                return False
            self._plugins = found
            self._mtime = sig
            return True

    def list(self, include_disabled=True):
        """列出插件 / list plugins."""
        self.reload()
        with self._lock:
            items = list(self._plugins.values())
            if not include_disabled:
                items = [p for p in items if p.get("enabled")]
            return [dict(p) for p in items]

    def get(self, name):
        self.reload()
        with self._lock:
            p = self._plugins.get(name)
            return dict(p) if p else None

    def install(self, name, source=None):
        """安装插件：source 为内建 catalog 名或 URL，缺省用内建 catalog。"""
        name = _safe_name(name)
        meta = None
        if source and str(source).startswith(("http://", "https://")):
            try:
                with urllib.request.urlopen(source, timeout=8) as r:
                    meta = json.loads(r.read().decode("utf-8"))
            except Exception as e:
                return False, "下载失败 / download failed: %s" % e
        else:
            key = source or name
            meta = BUILTIN_CATALOG.get(key)
            if not meta:
                return False, "catalog 中无此插件 / not in catalog: %s" % key
        meta = dict(meta)
        meta.setdefault("name", name)
        meta.setdefault("enabled", True)
        meta["installed_at"] = time.time()
        path = os.path.join(self.plugin_dir, name + ".json")
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False, indent=2)
        except OSError as e:
            return False, "写入失败 / write failed: %s" % e
        self.reload(force=True)
        return True, "已安装 / installed: %s" % name

    def set_enabled(self, name, enabled):
        """启用/禁用插件（不删文件，可撤销）。"""
        self.reload()
        with self._lock:
            p = self._plugins.get(name)
            if not p:
                return False
            p["enabled"] = bool(enabled)
            path = os.path.join(self.plugin_dir, name + ".json")
            try:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(p, f, ensure_ascii=False, indent=2)
            except OSError:
                return False
            self.reload(force=True)
            return True

    def uninstall(self, name):
        """卸载插件（删除声明文件）。"""
        name = _safe_name(name)
        path = os.path.join(self.plugin_dir, name + ".json")
        try:
            os.remove(path)
        except OSError:
            return False
        self.reload(force=True)
        return True

    def commands(self):
        """返回已启用插件的命令映射 {cmd: meta}。"""
        self.reload()
        with self._lock:
            return {p["cmd"]: dict(p) for p in self._plugins.values()
                    if p.get("enabled") and p.get("cmd")}


if __name__ == "__main__":
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        m = PluginMarket(plugin_dir=d)
        # 安装内建插件
        ok, msg = m.install("hello")
        assert ok and len(m.list()) == 1
        assert "/hello" in m.commands()
        print("[OK] 安装 + 发现:", msg)
        # 热重载：外部写入文件后自动发现
        with open(os.path.join(d, "extra.json"), "w", encoding="utf-8") as f:
            json.dump({"cmd": "/extra", "desc": "external"}, f)
        assert "/extra" in m.commands()
        print("[OK] 热重载发现外部插件")
        # 禁用 / 卸载
        assert m.set_enabled("hello", False)
        assert "/hello" not in m.commands()
        print("[OK] 禁用（可撤销）")
        assert m.uninstall("hello")
        assert m.get("hello") is None
        print("[OK] 卸载")
    print("\n全部插件市场自检通过 / All plugin-market self-tests passed")
