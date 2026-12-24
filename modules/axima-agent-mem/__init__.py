"""Axima Mem — 跨项目长期记忆库 / Cross-project long-term memory store.

导出公共接口 / Exports the public API:

- :class:`MemoryStore` — SQLite 记忆库 / SQLite memory store
- :class:`MemoryRetriever` — 按需检索 / On-demand retrieval
- :func:`export_json` / :func:`import_json` — JSON 备份与恢复 / Backup

用法 / Usage::

    from memory import MemoryStore
    from retriever import MemoryRetriever
    from exporter import export_json, import_json
"""

try:  # 作为包导入 / Imported as a package
    from .memory import MemoryStore
    from .retriever import MemoryRetriever
    from .exporter import export_json, import_json
except ImportError:  # 目录直接加入 sys.path / Directory added directly to sys.path
    from memory import MemoryStore
    from retriever import MemoryRetriever
    from exporter import export_json, import_json

__all__ = ["MemoryStore", "MemoryRetriever", "export_json", "import_json"]

__version__ = "0.1.0"
