# -*- coding: utf-8 -*-
"""工具动态发现 / Dynamic tool discovery

用 ToolRegistry 替代静态硬编码的工具列表：支持运行时注册/注销工具，从
config 的 mcp_servers 与内置工具自动发现，并生成 system prompt 工具描述段。

Replace hard-coded tool lists with a dynamic ToolRegistry: register/unregister
tools at runtime, auto-discover built-in tools and tools from config's
mcp_servers, and generate a tool-description section for the system prompt.
"""
import os
import sys

_AGENT_DIR = os.path.dirname(os.path.abspath(__file__))
if _AGENT_DIR not in sys.path:
    sys.path.insert(0, _AGENT_DIR)

# 内置工具：名称 -> (参数名->描述, 工具描述)
# Built-in tools: name -> (param-name -> description, tool description)
BUILTIN_TOOLS = {
    "read_file": ({"path": "文件路径 / file path"}, "读取文件内容 / Read a file"),
    "write_file": ({"path": "文件路径 / file path", "content": "内容 / content"},
                   "写入文件 / Write a file"),
    "append_file": ({"path": "文件路径 / file path", "content": "内容 / content"},
                    "追加文件 / Append to a file"),
    "list_dir": ({"path": "目录路径 / directory path"}, "列出目录 / List a directory"),
    "search_files": ({"path": "目录路径 / directory path", "pattern": "搜索词 / pattern"},
                     "搜索文件内容 / Search file contents"),
    "run_cmd": ({"cmd": "命令 / command"}, "执行命令 / Run a command"),
    "web_note": ({"title": "标题 / title", "content": "内容 / content"},
                 "保存笔记 / Save a local note"),
    "web_fetch": ({"url": "网址 / URL", "max_chars": "最大字符数 / max chars"},
                  "抓取网页 / Fetch a web page"),
    "web_search": ({"query": "搜索词 / query"}, "联网搜索 / Web search"),
    "web_api": ({"url": "网址 / URL", "method": "方法 / method",
                 "headers": "请求头 / headers", "body": "请求体 / body"},
                "调用 API / Call a web API"),
}


class ToolRegistry:
    """动态工具注册表 / Dynamic tool registry."""

    def __init__(self, allowed_tools=None, config=None):
        """初始化注册表 / Initialize the registry.

        Args:
            allowed_tools: 内置工具白名单；None 表示不限制。
                           Whitelist for built-in tools; None means unrestricted.
            config: 可选配置 dict；传入时自动发现工具。
                    Optional config dict; tools are auto-discovered when given.
        """
        self.allowed_tools = allowed_tools
        self._tools = {}          # name -> {fn, schema, source, description}
        self._mcp_manager = None
        if config is not None:
            self.discover(config)

    # ---------- 注册 / Registration ----------

    def register(self, name, fn, schema=None, source="custom", description=None):
        """注册工具 / Register a tool.

        schema 可为参数名->描述的 dict、JSON Schema dict 或字符串描述。
        schema can be a param->description dict, a JSON Schema dict or a string.
        """
        if not name or not callable(fn):
            return False
        self._tools[name] = {
            "fn": fn,
            "schema": schema if schema is not None else {},
            "source": source,
            "description": description or (fn.__doc__ or "").strip().split("\n")[0],
        }
        return True

    def unregister(self, name):
        """注销工具；成功 True，不存在 False / Unregister a tool."""
        if name in self._tools:
            del self._tools[name]
            return True
        return False

    def has(self, name):
        """工具是否已注册 / Whether a tool is registered."""
        return name in self._tools

    # ---------- 自动发现 / Auto discovery ----------

    @staticmethod
    def _builtin_fn(name):
        """生成调用内置工具的闭包 / Build a closure that calls a built-in tool."""
        def fn(**kwargs):
            from offline_agent import run_tool
            return run_tool(name, kwargs)
        fn.__doc__ = BUILTIN_TOOLS.get(name, (None, name))[1]
        return fn

    @staticmethod
    def _mcp_fn(manager, name):
        """生成调用 MCP 工具的闭包 / Build a closure that calls an MCP tool."""
        def fn(**kwargs):
            return manager.call_tool(name, kwargs)
        fn.__doc__ = "MCP tool: " + name
        return fn

    def discover(self, config=None):
        """自动发现内置工具与 MCP 工具，返回新发现的名称列表。

        Auto-discover built-in tools and MCP tools; return newly found names.
        """
        if config is None:
            try:
                from config import load_config
                config = load_config()
            except Exception:
                config = {}
        if not isinstance(config, dict):
            config = {}

        found = []

        # 内置工具 / built-in tools
        names = self.allowed_tools if self.allowed_tools is not None else BUILTIN_TOOLS
        for name in names:
            if name in BUILTIN_TOOLS and name not in self._tools:
                params, desc = BUILTIN_TOOLS[name]
                self.register(name, self._builtin_fn(name), params,
                              source="builtin", description=desc)
                found.append(name)

        # MCP 工具 / MCP tools
        servers = config.get("mcp_servers", []) or []
        if servers:
            try:
                from mcp_client import MCPManager
                manager = MCPManager(servers)
                self._mcp_manager = manager
                for _client, tool in manager.all_tools():
                    name = tool.get("name")
                    if not name:
                        continue
                    schema = tool.get("inputSchema", {})
                    self.register(name, self._mcp_fn(manager, name), schema,
                                  source="mcp", description=tool.get("description", ""))
                    found.append(name)
            except Exception:
                # MCP 服务器不可用不应影响其余工具 / unavailable MCP servers must not break discovery
                self._mcp_manager = None

        return found

    # ---------- 调用 / Invocation ----------

    def call(self, name, **kwargs):
        """按名称调用工具，返回结果字符串 / Call a tool by name."""
        entry = self._tools.get(name)
        if not entry:
            return "unknown tool: " + name
        if (entry["source"] == "builtin" and self.allowed_tools is not None
                and name not in self.allowed_tools):
            return "tool not allowed in this scenario: " + name
        try:
            return entry["fn"](**kwargs)
        except Exception as e:
            return "error: " + str(e)

    # ---------- system prompt 描述 / Prompt description ----------

    def discover_all(self):
        """返回所有工具及其 schema / Return all tools with their schemas."""
        return {name: {"schema": entry["schema"], "source": entry["source"],
                       "description": entry["description"]}
                for name, entry in self._tools.items()}

    def describe(self):
        """生成 system prompt 工具描述段 / Generate tool-description section."""
        lines = ["## 可用工具 / Available tools"]
        for name, entry in self._tools.items():
            schema = entry["schema"]
            if isinstance(schema, dict):
                props = schema.get("properties", schema)
                params = ", ".join(props.keys()) if isinstance(props, dict) else ""
            else:
                params = str(schema)
            lines.append("- %s(%s): %s" % (name, params, entry["description"]))
        lines.append('需要工具时只输出一行 JSON / When a tool is needed, output one JSON line:')
        lines.append('{"tool": "工具名 / tool name", "args": {...}}')
        lines.append("否则正常回复 / Otherwise reply normally.")
        return "\n".join(lines)

    # describe 的别名 / alias
    system_prompt_section = describe

    def names(self):
        """返回所有已注册工具名 / Return all registered tool names."""
        return list(self._tools.keys())

    def close(self):
        """停止 MCP 服务器进程 / Stop MCP server processes."""
        if self._mcp_manager is not None:
            self._mcp_manager.stop_all()
            self._mcp_manager = None

    def __len__(self):
        return len(self._tools)

    def __repr__(self):
        return "ToolRegistry(tools=%d)" % len(self._tools)
