# -*- coding: utf-8 -*-
"""MCP 客户端 / MCP Client

让 Agent 连接外部 MCP 服务器（stdio JSON-RPC），并调用其工具。
Allow the agent to connect to external MCP servers (stdio JSON-RPC) and call their tools.

配置来自 config.json 的 mcp_servers 列表，格式：
Configuration from config.json mcp_servers list:
  [{"name": "xxx", "command": "node", "args": ["server.js"]}]
"""
import json
import subprocess
import threading


class MCPClient:
    def __init__(self, name, command, args=None):
        self.name = name
        self.command = command
        self.args = args or []
        self.process = None
        self.request_id = 0
        self.lock = threading.Lock()

    def start(self):
        """启动 MCP server 进程 / Start the MCP server process"""
        try:
            self.process = subprocess.Popen(
                [self.command] + self.args,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                bufsize=1,
            )
            self.request("initialize", {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "Axima-agent", "version": "0.1.0"},
            })
            self.notify("notifications/initialized", {})
            return self.process is not None and self.process.poll() is None
        except Exception:
            return False

    def stop(self):
        if self.process:
            try:
                self.process.terminate()
            except Exception:
                pass
            self.process = None

    def _make_request(self, method, params):
        self.request_id += 1
        return {"jsonrpc": "2.0", "id": self.request_id, "method": method, "params": params}

    def request(self, method, params):
        """发送 JSON-RPC 请求并等待响应（带超时，避免永久阻塞）。
        Send a JSON-RPC request and wait for a response with a timeout.
        """
        if not self.process or self.process.poll() is not None:
            return None
        req = self._make_request(method, params)
        with self.lock:
            try:
                self.process.stdin.write(json.dumps(req, ensure_ascii=False) + "\n")
                self.process.stdin.flush()
                # 用线程读 stdout，避免服务器不响应时永久阻塞。
                # Read stdout in a thread so a silent server cannot block forever.
                result = {}
                def _read():
                    try:
                        result["line"] = self.process.stdout.readline()
                    except Exception:
                        result["line"] = ""
                t = threading.Thread(target=_read, daemon=True)
                t.start()
                t.join(timeout=10)
                if not t.is_alive() and result.get("line"):
                    return json.loads(result["line"])
                return None
            except Exception:
                return None

    def notify(self, method, params):
        if not self.process:
            return
        try:
            self.process.stdin.write(json.dumps({
                "jsonrpc": "2.0", "method": method, "params": params,
            }, ensure_ascii=False) + "\n")
            self.process.stdin.flush()
        except Exception:
            pass

    def list_tools(self):
        """列出可用工具 / List available tools"""
        resp = self.request("tools/list", {})
        if not resp:
            return []
        return resp.get("result", {}).get("tools", [])

    def call_tool(self, name, arguments):
        """调用工具 / Call a tool"""
        resp = self.request("tools/call", {"name": name, "arguments": arguments})
        if not resp:
            return None
        result = resp.get("result", {})
        content = result.get("content", [])
        return "".join(c.get("text", "") for c in content if c.get("type") == "text")


class MCPManager:
    """管理多个 MCP 服务器 / Manage multiple MCP servers"""

    def __init__(self, configs):
        self.clients = []
        for cfg in configs:
            client = MCPClient(
                cfg.get("name", "mcp"),
                cfg.get("command", ""),
                cfg.get("args", []),
            )
            ok = client.start()
            # 即使 initialize 未正常响应，只要进程存活就保留（部分 server 不响应 initialize）
            # Keep the client if the process is alive even when initialize did not respond
            if ok or (client.process is not None and client.process.poll() is None):
                self.clients.append(client)

    def all_tools(self):
        """返回所有工具的扁平列表 / Return a flat list of all tools"""
        tools = []
        for client in self.clients:
            for tool in client.list_tools():
                tools.append((client, tool))
        return tools

    def call_tool(self, name, arguments):
        """按名称调用工具（跨所有服务器）/ Call a tool by name across all servers"""
        for client in self.clients:
            for tool in client.list_tools():
                if tool.get("name") == name:
                    return client.call_tool(name, arguments)
        return "unknown MCP tool: " + name

    def stop_all(self):
        for client in self.clients:
            client.stop()


if __name__ == "__main__":
    from config import load_config
    cfg = load_config()
    mgr = MCPManager(cfg.get("mcp_servers", []))
    print("已连接 MCP 服务器 / Connected MCP servers:", len(mgr.clients))
    for client, tool in mgr.all_tools():
        print("  %s: %s" % (client.name, tool.get("name")))
    mgr.stop_all()
