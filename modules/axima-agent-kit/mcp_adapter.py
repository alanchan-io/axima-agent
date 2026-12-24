"""MCP 插槽 / MCP Slot (stdio JSON-RPC 2.0).

把 :class:`ToolRegistry` 暴露成相容 MCP 的服务器：逐行读取 stdin，
处理 ``initialize`` / ``tools/list`` / ``tools/call`` / ``ping``，输出
JSON-RPC 响应。换其他 Agent 框架时，只要对方支持 MCP，即可直接挂载。

Expose a :class:`ToolRegistry` as an MCP-compatible server: read stdin line
by line, handle ``initialize`` / ``tools/list`` / ``tools/call`` / ``ping`` and
emit JSON-RPC responses. Any MCP-capable Agent framework can mount it directly.

关键修复经验（参考 mcp.rs）/ Key fixes (mirroring ``mcp.rs``):
- 字符串 id 必须保留引号，否则拼出的 JSON 非法 / string ids must stay quoted;
- ``ping`` 是请求，必须返回 ``{}`` 结果 / ping is a request, returns ``{}``;
- 输入里的 ``\\uXXXX``（含代理对）需正确解码 / decode ``\\uXXXX`` in input.

这里直接使用标准库 ``json``，天然满足以上三点（loads 解码、dumps 正确
加引号）；Notation 类消息无响应，返回空串以免打乱客户端读取。
Uses the stdlib ``json`` module, which satisfies all three points natively;
notifications return an empty string so the client reader stays in sync.

标准库实现，零重依赖 / Standard library only, no heavy deps.
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, IO, Optional

from registry import ToolRegistry


class MCPAdapter:
    """把工具注册表桥接为 MCP stdio 服务器 / Bridge a registry to MCP stdio."""

    def __init__(
        self,
        registry: ToolRegistry,
        server_name: str = "axima-kit",
        version: str = "0.1.0",
    ) -> None:
        self.registry = registry
        self.server_name = server_name
        self.version = version

    # ---------- JSON-RPC 组装 / JSON-RPC builders ----------

    @staticmethod
    def _rpc_result(id_value: Any, result: Any) -> str:
        """构造成功响应 / Build a success response."""
        return json.dumps(
            {"jsonrpc": "2.0", "id": id_value, "result": result},
            ensure_ascii=False,
        )

    @staticmethod
    def _rpc_error(id_value: Any, code: int, message: str) -> str:
        """构造错误响应 / Build an error response."""
        return json.dumps(
            {
                "jsonrpc": "2.0",
                "id": id_value,
                "error": {"code": code, "message": message},
            },
            ensure_ascii=False,
        )

    def _initialize_result(self) -> Dict[str, Any]:
        """initialize 结果 / initialize result."""
        return {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": self.server_name, "version": self.version},
        }

    def _handle_tools_call(self, params: Dict[str, Any], id_value: Any) -> str:
        """执行 tools/call，转换为 MCP content 块 / Execute a tool call."""
        name = params.get("name")
        if not isinstance(name, str):
            return self._rpc_error(id_value, -32602, "invalid tool name")
        if self.registry.get(name) is None:
            return self._rpc_error(id_value, -32602, "unknown tool")

        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return self._rpc_error(id_value, -32602, "arguments must be an object")

        try:
            result = self.registry.call(name, **arguments)
        except Exception as exc:  # noqa: BLE001 - 工具异常转为 MCP isError 内容
            text = f"工具执行失败 / tool error: {exc}"
            return self._rpc_result(
                id_value,
                {"content": [{"type": "text", "text": text}], "isError": True},
            )

        # 工具积木返回 {ok, data, error}；ok=False 时标记 isError。
        is_error = isinstance(result, dict) and result.get("ok") is False
        text = json.dumps(result, ensure_ascii=False, indent=2)
        content: Dict[str, Any] = {
            "content": [{"type": "text", "text": text}]
        }
        if is_error:
            content["isError"] = True
        return self._rpc_result(id_value, content)

    # ---------- 主入口 / Main entry ----------

    def handle_line(self, line: str) -> str:
        """处理一行 JSON-RPC 请求，返回响应字符串（通知返回空串）。

        Process one line of JSON-RPC request; return a response string
        (empty string for notifications).
        """
        if not line or not line.strip():
            return ""
        try:
            request = json.loads(line)
        except (ValueError, TypeError) as exc:
            return self._rpc_error(None, -32700, f"parse error: {exc}")
        if not isinstance(request, dict):
            return self._rpc_error(None, -32600, "invalid request")

        method = request.get("method")
        id_value: Any = request.get("id")
        if not isinstance(method, str):
            return self._rpc_error(id_value, -32600, "invalid request")

        # 通知类消息无响应 / Notifications have no response.
        if method.startswith("notifications/"):
            return ""

        if method == "initialize":
            return self._rpc_result(id_value, self._initialize_result())
        if method == "ping":
            # ping 是请求，必须返回 {} / ping is a request, must return {}.
            return self._rpc_result(id_value, {})
        if method == "tools/list":
            return self._rpc_result(id_value, {"tools": self.registry.list_tools()})
        if method == "tools/call":
            params = request.get("params") or {}
            if not isinstance(params, dict):
                return self._rpc_error(id_value, -32602, "invalid params")
            return self._handle_tools_call(params, id_value)
        return self._rpc_error(id_value, -32601, "method not found")

    def run(self, stdin: Optional[IO[str]] = None, stdout: Optional[IO[str]] = None) -> None:
        """运行 stdio 循环：逐行处理并刷新输出 / Run the stdio loop."""
        stdin = stdin if stdin is not None else sys.stdin
        stdout = stdout if stdout is not None else sys.stdout
        for raw_line in stdin:
            response = self.handle_line(raw_line)
            if not response:
                continue
            stdout.write(response + "\n")
            stdout.flush()


def main(registry: Optional[ToolRegistry] = None) -> None:
    """CLI 入口：用空注册表启动 MCP stdio 服务器 / CLI entry point."""
    MCPAdapter(registry if registry is not None else ToolRegistry()).run()


if __name__ == "__main__":
    main()
