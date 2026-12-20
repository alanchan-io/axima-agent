"""Axima Flux — 极致省 Token 与记忆层 / Extreme Token Saving & Memory Layer.

导出模块公共接口 / Exports the public API of the module:

- :func:`prune_tool_output` — 工具输出蒸馏 / Tool output pruning
- :func:`cache_friendly_messages` — 前缀缓存对齐 / Prompt cache alignment
- :class:`LayeredMemory` — 分层记忆 / Layered memory

用法 / Usage::

    from axima_flux import prune_tool_output, cache_friendly_messages, LayeredMemory
"""

try:  # 作为包导入（目录被重命名/复制到合法包名时）/ Imported as a package
    from .tool_pruning import prune_tool_output
    from .prompt_cache import cache_friendly_messages
    from .layered_memory import LayeredMemory
except ImportError:  # 目录直接加入 sys.path 时 / Directory added directly to sys.path
    from tool_pruning import prune_tool_output
    from prompt_cache import cache_friendly_messages
    from layered_memory import LayeredMemory

__all__ = [
    "prune_tool_output",
    "cache_friendly_messages",
    "LayeredMemory",
]

__version__ = "0.1.0"
