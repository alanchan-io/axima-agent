# -*- coding: utf-8 -*-
"""会话管理 / Session Manager

把每轮对话持久化到 ~/.axima/sessions/，支持自动保存、崩溃恢复和会话列表。
Persist each conversation turn to ~/.axima/sessions/, with auto-save,
crash recovery and a session listing.

纯标准库实现，零额外依赖。仅使用 JSON 文件。
Pure standard library implementation, zero extra dependencies. JSON files only.

设计要点 / Design notes:
  - save(name, messages, meta): 显式保存一个具名会话 / save a named session
  - auto_save(messages, meta): 每轮覆盖固定的 _autosave 快照 / overwrite a fixed snapshot
  - recover_latest(): 找到最近一个 meta.interrupted=True 的会话 / find the latest unfinished session
  - list_sessions(): 按修改时间倒序列出 / list sessions sorted by mtime descending

所有写入都是原子的（临时文件 + os.replace），避免崩溃时产生半个 JSON 文件。
All writes are atomic (temp file + os.replace) to avoid half-written JSON on crash.
"""
import json
import os
import re
import tempfile
import time

DEFAULT_DIR = os.path.join(os.path.expanduser("~"), ".axima", "sessions")
AUTO_NAME = "_autosave"


def _sanitize_name(name):
    """清理会话名，防止路径穿越 / Sanitize a session name against path traversal."""
    name = str(name).strip()
    name = re.sub(r'[\\/:*?"<>|]', "_", name)
    name = name.strip("._ ") or "session"
    return name[:80]


class SessionManager:
    """会话管理器 / Session manager.

    base_dir 可注入以方便测试（不影响真实 ~/.axima）。
    base_dir is injectable for testing (never touches the real ~/.axima).
    """

    def __init__(self, base_dir=None):
        self.base_dir = base_dir or DEFAULT_DIR
        os.makedirs(self.base_dir, exist_ok=True)

    # ---------------- 内部工具 / internals ----------------
    def _path(self, name):
        return os.path.join(self.base_dir, _sanitize_name(name) + ".json")

    def _atomic_write(self, path, data):
        """原子写入 JSON / Atomically write JSON."""
        directory = os.path.dirname(path)
        os.makedirs(directory, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".tmp_", dir=directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)

    # ---------------- 公开 API / public API ----------------
    def save(self, name, messages, meta=None):
        """保存具名会话，返回文件路径 / Save a named session, return its path."""
        path = self._path(name)
        data = {
            "name": _sanitize_name(name),
            "messages": list(messages),
            "meta": dict(meta or {}),
            "saved_at": time.time(),
        }
        self._atomic_write(path, data)
        return path

    def load(self, name):
        """加载会话，返回完整字典（含 messages/meta），不存在返回 None。
        Load a session and return the full dict (with messages/meta); None if missing.
        """
        path = self._path(name)
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def list_sessions(self):
        """按修改时间倒序列出会话 / List sessions sorted by mtime descending.

        每项 / Each item: {name, path, saved_at, mtime, message_count, interrupted}
        """
        out = []
        if not os.path.isdir(self.base_dir):
            return out
        for fn in os.listdir(self.base_dir):
            if not fn.endswith(".json") or fn.startswith(".tmp_"):
                continue
            path = os.path.join(self.base_dir, fn)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                stat = os.stat(path)
                meta = data.get("meta") or {}
                out.append({
                    "name": data.get("name", fn[:-5]),
                    "id": data.get("name", fn[:-5]),
                    "path": path,
                    "saved_at": data.get("saved_at"),
                    "mtime": stat.st_mtime,
                    "message_count": len(data.get("messages", [])),
                    "interrupted": bool(meta.get("interrupted", False)),
                    "agent": meta.get("agent", "coding"),
                })
            except (OSError, ValueError):
                continue
        out.sort(key=lambda x: x["mtime"], reverse=True)
        return out

    def auto_save(self, messages, meta=None):
        """每轮对话后覆盖自动保存快照 / Overwrite the auto-save snapshot after each turn.

        meta.interrupted 默认 True（表示会话进行中）；正常退出时传入 False 标记完成。
        meta.interrupted defaults to True (session in progress); pass False on clean exit.
        """
        merged = dict(meta or {})
        merged.setdefault("interrupted", True)
        merged["auto"] = True
        path = self.save(AUTO_NAME, messages, merged)
        return path

    def recover_latest(self):
        """返回最近一个未正常结束（interrupted=True）的会话字典，没有则 None。
        Return the most recent unfinished (interrupted=True) session dict, else None.
        """
        candidates = [s for s in self.list_sessions() if s["interrupted"]]
        if not candidates:
            return None
        # list_sessions 已按 mtime 倒序 / list_sessions is already sorted by mtime desc
        path = candidates[0]["path"]
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def finish(self):
        """把自动保存快照标记为正常结束 / Mark the auto-save snapshot as cleanly finished."""
        data = self.load(AUTO_NAME)
        if not data:
            return None
        meta = dict(data.get("meta") or {})
        meta["interrupted"] = False
        return self.save(AUTO_NAME, data.get("messages", []), meta)


if __name__ == "__main__":
    mgr = SessionManager()
    sessions = mgr.list_sessions()
    print("sessions: %d" % len(sessions))
    for s in sessions:
        print("  %s  %d messages  interrupted=%s" %
              (s["name"], s["message_count"], s["interrupted"]))
