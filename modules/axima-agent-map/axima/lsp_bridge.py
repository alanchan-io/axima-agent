# -*- coding: utf-8 -*-
"""LSP 桥接接口 / LSP bridge interface

用 subprocess 与 LSP server 通过 JSON-RPC over stdio 通信的框架，含超时控制；
server 不可用时优雅降级返回提示，因此接口在未配置 server 时也可安全调用。
Framework that talks to an LSP server over JSON-RPC/stdio via subprocess with
timeouts. When the server is unavailable it degrades gracefully to a hint, so
the interface is safe to call even without a configured server.
"""
from __future__ import annotations

import json
import pathlib
import queue
import subprocess
import threading
import time
from dataclasses import dataclass
from typing import Any, List, Optional


@dataclass
class LSPResult:
    """统一的 LSP 调用结果 / Unified LSP call result.

    status 取值：``ok`` / ``unavailable`` / ``timeout`` / ``error``。
    """

    status: str
    data: Any = None
    message: str = ""

    def to_dict(self) -> dict:
        """转为字典 / Convert to a dict."""
        return {"status": self.status, "data": self.data, "message": self.message}


class LSPBridge:
    """LSP server 桥接 / Bridge to an LSP server.

    ``server_cmd`` 是启动 LSP server 的命令行（如 ``["pyright-langserver", "--stdio"]``）；
    为 None 时所有方法走降级路径，不启动任何进程。
    ``server_cmd`` is the command line that starts the LSP server; when None,
    every method takes the degraded path and no process is started.
    """

    def __init__(self, server_cmd: Optional[List[str]] = None,
                 timeout: float = 5.0, root: Optional[str] = None) -> None:
        self.server_cmd = server_cmd
        self.timeout = timeout
        self.root = root
        self._proc: Optional[subprocess.Popen] = None
        self._responses: queue.Queue = queue.Queue()
        self._reader: Optional[threading.Thread] = None
        self._req_id = 0
        self._lock = threading.Lock()

    def _uri(self, file: str) -> str:
        """本地路径转 file:// URI / Convert a local path to a file:// URI."""
        return pathlib.Path(file).resolve().as_uri()

    def _reader_loop(self) -> None:
        """后台线程：读取 stdout 的 JSON-RPC 响应 / Background reader of stdout responses."""
        try:
            assert self._proc is not None
            for line in self._proc.stdout:  # type: ignore[union-attr]
                if not line.strip():
                    continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if "id" in msg:
                    self._responses.put(msg)
        except Exception:
            pass

    def _start(self) -> bool:
        """启动 server 并完成 initialize 握手 / Start the server and initialize it."""
        if self._proc is not None and self._proc.poll() is None:
            return True
        if not self.server_cmd:
            return False
        try:
            self._proc = subprocess.Popen(
                self.server_cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
        except (OSError, ValueError):
            self._proc = None
            return False

        self._reader = threading.Thread(target=self._reader_loop, daemon=True)
        self._reader.start()
        init = self._request("initialize", {
            "processId": None,
            "rootUri": self._uri(self.root) if self.root else None,
            "capabilities": {},
        })
        if init.status == "ok":
            self._notify("initialized", {})
        return init.status == "ok"

    def _notify(self, method: str, params: dict) -> None:
        """发送 JSON-RPC 通知（无 id，不等待响应）/ Send a JSON-RPC notification."""
        if self._proc is None:
            return
        msg = {"jsonrpc": "2.0", "method": method, "params": params}
        self._proc.stdin.write(json.dumps(msg) + "\n")  # type: ignore[union-attr]
        self._proc.stdin.flush()  # type: ignore[union-attr]

    def _request(self, method: str, params: dict) -> LSPResult:
        """发送 JSON-RPC 请求并等待响应（带超时）/ Send a request and wait with a timeout."""
        if self._proc is None:
            return self._unavailable(method)
        with self._lock:
            self._req_id += 1
            req_id = self._req_id
        msg = {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}
        try:
            self._proc.stdin.write(json.dumps(msg) + "\n")  # type: ignore[union-attr]
            self._proc.stdin.flush()  # type: ignore[union-attr]
        except (OSError, ValueError) as exc:
            return LSPResult("error", None, "写入 LSP 失败 / write failed: %s" % exc)

        deadline = time.time() + self.timeout
        while True:
            remaining = deadline - time.time()
            if remaining <= 0:
                return LSPResult("timeout", None,
                                 "LSP 请求超时 / request timed out: %s" % method)
            try:
                resp = self._responses.get(timeout=remaining)
            except queue.Empty:
                continue
            if resp.get("id") != req_id:
                continue
            if "error" in resp:
                return LSPResult("error", None, str(resp["error"]))
            return LSPResult("ok", resp.get("result"), "")

    @staticmethod
    def _unavailable(method: str) -> LSPResult:
        """降级提示 / Degraded hint when the server is unavailable."""
        return LSPResult(
            "unavailable",
            None,
            "LSP server 未配置或不可用，%s 降级返回 / LSP server unavailable, "
            "%s degraded" % (method, method),
        )

    def goto_definition(self, file: str, line: int, col: int) -> LSPResult:
        """跳转到定义 / Go to definition at ``(line, col)`` (0-based)."""
        if not self._start():
            return self._unavailable("goto_definition")
        return self._request("textDocument/definition", {
            "textDocument": {"uri": self._uri(file)},
            "position": {"line": line, "character": col},
        })

    def find_references(self, symbol: str) -> LSPResult:
        """按符号名查找引用（使用 workspace/symbol）/ Find references by symbol name."""
        if not self._start():
            return self._unavailable("find_references")
        return self._request("workspace/symbol", {"query": symbol})

    def diagnostics(self, file: str) -> LSPResult:
        """获取文件诊断信息 / Get diagnostics for a file."""
        if not self._start():
            return self._unavailable("diagnostics")
        return self._request("textDocument/diagnostic", {
            "textDocument": {"uri": self._uri(file)},
        })

    def close(self) -> None:
        """关闭 LSP server 进程 / Close the LSP server process."""
        if self._proc is not None:
            try:
                self._request("shutdown", {})
                self._notify("exit", {})
            except Exception:
                pass
            try:
                self._proc.terminate()
            except Exception:
                pass
            self._proc = None


if __name__ == "__main__":
    bridge = LSPBridge()  # 无 server，走降级路径 / no server -> degraded path
    for result in (
        bridge.goto_definition("demo.py", 0, 0),
        bridge.find_references("login"),
        bridge.diagnostics("demo.py"),
    ):
        print(result.to_dict())
