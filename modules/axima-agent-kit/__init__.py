"""Axima Kit — 通用工具与 MCP 插槽 / General Tools & MCP Slot.

导出模块公共接口 / Exports the public API of the module:

- :func:`read_file` / :func:`write_file` / :func:`list_dir` /
  :func:`search_files` / :func:`run_command` — 标准化工具积木
- :class:`ToolRegistry` — 工具注册表 / Tool registry
- :class:`MCPAdapter` — MCP stdio 插槽 / MCP stdio slot

用法 / Usage::

    from axima_kit import ToolRegistry, MCPAdapter, read_file
"""

try:  # 作为包导入 / Imported as a package
    from .tools import read_file, write_file, list_dir, search_files, run_command
    from .registry import ToolRegistry
    from .mcp_adapter import MCPAdapter
except ImportError:  # 目录直接加入 sys.path 时 / Directory added directly to sys.path
    from tools import read_file, write_file, list_dir, search_files, run_command
    from registry import ToolRegistry
    from mcp_adapter import MCPAdapter

__all__ = [
    "read_file",
    "write_file",
    "list_dir",
    "search_files",
    "run_command",
    "ToolRegistry",
    "MCPAdapter",
]

__version__ = "0.1.0"
