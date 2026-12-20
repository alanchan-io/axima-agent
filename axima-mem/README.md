# Axima Mem

跨项目长期记忆库 / Cross-project long-term memory store.

把记忆从单次对话中抽离，用同一个 SQLite 文件长期保存跨项目通用的**踩坑经验、
架构决策、个人编码习惯**，让所有 Axima 工具共享同一个「长期大脑」。

Extract memory from a single conversation into one long-lived SQLite file that
stores cross-project pitfalls, architecture decisions and personal coding
habits — a shared long-term brain for all Axima tools.

## 设计原则 / Principles

- 纯标准库（`sqlite3`/`json`/`re`），零重依赖 / Standard library only, no heavy deps
- 本地优先：默认 `~/.axima/mem.db`，路径可配置 / Local-first, configurable path
- 按需检索：关键词匹配 + 相关度/热度/近期综合排序 / On-demand ranked retrieval
- 可备份：JSON 导出导入，跨设备迁移 / JSON backup & restore across devices

## 模块 / Modules

| 文件 | 说明 |
|---|---|
| `memory.py` | `MemoryStore`：SQLite 增删改查、关键词检索、统计 / Core store |
| `retriever.py` | `MemoryRetriever`：按任务检索并生成可注入 prompt 的文本 / Retrieval |
| `exporter.py` | `export_json` / `import_json`：JSON 备份与恢复 / Backup |
| `test_mem.py` | 统一测试入口 / Unified test entry |

## 数据模型 / Schema

`id, category, project, content, tags(JSON), created_at, accessed_at, access_count`

- `category` ∈ `pitfall | decision | habit | note`
- 关键词检索覆盖 `content + tags + project`，命中项刷新 `accessed_at` 并递增 `access_count`

## 用法 / Usage

```python
from memory import MemoryStore
from retriever import MemoryRetriever
from exporter import export_json, import_json

store = MemoryStore()  # 默认 ~/.axima/mem.db
store.add("pitfall", "Windows 路径用正斜杠", project="axima", tags=["windows", "path"])

text = MemoryRetriever(store).retrieve_for_task("处理 Windows 路径", max_chars=1500)
# 把 text 注入 prompt / Inject text into prompt

export_json(store, "backup.json")
# ... 在另一台设备 / on another device ...
import_json(MemoryStore("/new/path/mem.db"), "backup.json")
```

## 测试 / Tests

```bash
py test_mem.py     # 全部通过打印 [PASS] axima-mem all tests passed
```

所有测试使用 `tempfile` 临时数据库，不污染真实 `~/.axima`。
All tests use temporary databases and never touch the real `~/.axima`.
