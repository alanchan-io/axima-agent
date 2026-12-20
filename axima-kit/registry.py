"""工具注册表 / Tool Registry.

把标准化工具积木按名字注册，记录 schema（供 MCP ``tools/list`` 使用），
统一通过 ``call`` 调用。换其他 Agent 框架时只需替换注册的工具即可，
注册与调用协议保持不变。

Register standardized tool building blocks by name, record their schemas
(for MCP ``tools/list``), and dispatch calls through ``call``. Swapping Agent
frameworks only requires re-registering tools — the registration/call protocol
stays the same.

标准库实现，零重依赖 / Standard library only, no heavy deps.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional


class ToolRegistry:
    """轻量工具注册表 / Lightweight tool registry.

    每个工具以 ``{name: {"fn": fn, "schema": schema}}`` 保存；``schema``
    会被规范化为 MCP 期望的
    ``{"name", "description", "inputSchema"}`` 结构。
    Each tool is stored as ``{"fn": fn, "schema": schema}``; the schema is
    normalized to the MCP shape ``{"name", "description", "inputSchema"}``.
    """

    def __init__(self) -> None:
        self._tools: Dict[str, Dict[str, Any]] = {}

    @staticmethod
    def _normalize_schema(name: str, schema: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """补全 schema 字段，避免 MCP 输出缺字段 / Fill in missing schema fields."""
        base: Dict[str, Any] = {
            "name": name,
            "description": "",
            "inputSchema": {"type": "object", "properties": {}},
        }
        if schema:
            base.update(schema)
        base["name"] = name  # 名字以注册键为准 / registry key wins
        return base

    def register(
        self, name: str, fn: Callable[..., Any], schema: Optional[Dict[str, Any]] = None
    ) -> None:
        """注册工具 / Register a tool.

        Args:
            name: 工具名 / Tool name.
            fn: 可调用对象 / Callable.
            schema: 可选参数说明 / Optional MCP-style schema.
        """
        if not name or not isinstance(name, str):
            raise ValueError("工具名必须是非空字符串 / name must be a non-empty string")
        if not callable(fn):
            raise TypeError("工具必须可调用 / fn must be callable")
        self._tools[name] = {
            "fn": fn,
            "schema": self._normalize_schema(name, schema),
        }

    def unregister(self, name: str) -> bool:
        """注销工具，存在并返回 True / Unregister a tool; True if removed."""
        return self._tools.pop(name, None) is not None

    def get(self, name: str) -> Optional[Dict[str, Any]]:
        """取工具记录 ``{"fn", "schema"}``，不存在返回 None。

        Get the tool record ``{"fn", "schema"}``; ``None`` if missing.
        """
        return self._tools.get(name)

    def call(self, name: str, **kwargs: Any) -> Any:
        """按名字调用工具；工具不存在抛 KeyError，异常原样抛出。

        Call a tool by name; raise ``KeyError`` if missing, propagate tool
        exceptions to the caller (MCP adapter catches them).
        """
        record = self._tools.get(name)
        if record is None:
            raise KeyError(f"未注册的工具 / unknown tool: {name}")
        return record["fn"](**kwargs)

    def list_tools(self) -> List[Dict[str, Any]]:
        """返回 MCP ``tools/list`` 用的 schema 列表（副本）/ Return schema list."""
        return [dict(record["schema"]) for record in self._tools.values()]
