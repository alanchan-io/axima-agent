# Axima Map

代码理解层 / Code understanding layer — 让 Agent 看懂代码「结构」而不只搜「文字」。
Lets an agent understand code *structure*, not just search text.

## 模块 / Modules

| 文件 | 职责 / Responsibility |
|---|---|
| `ast_index.py` | AST 语法树索引：函数签名、参数、类、调用关系、行号 / AST index: signatures, params, classes, calls, line numbers |
| `repo_map.py` | 仓库地图：import 依赖图 + 简化 PageRank + 按 query 选 top-k 文件 / Repo map: import graph + simplified PageRank + top-k files by query |
| `hybrid_search.py` | 混合检索：BM25 关键字 + 字符 bigram Jaccard 语义近似，alpha 加权 / Hybrid search: BM25 + bigram Jaccard semantics, alpha fusion |
| `lsp_bridge.py` | LSP 桥接：JSON-RPC over stdio，超时与优雅降级 / LSP bridge: JSON-RPC over stdio, timeouts, graceful degradation |

## 快速使用 / Quick start

```python
from axima_map import ASTIndex, RepoMap, HybridSearch, LSPBridge

# AST: 谁调用了 login / who calls login
idx = ASTIndex(); idx.index_repo("myproject")
print(idx.get_function("login"))
print(idx.get_callers("helper"))

# 仓库地图：挑最相关的文件 / pick the most relevant files
rm = RepoMap().build("myproject")
print(rm.top_files("login retry", k=3))

# 混合检索 / hybrid search
hs = HybridSearch().index(["def login(): retry ...", "def render(): ..."])
print(hs.search("login retry", top_k=2, alpha=0.6))

# LSP：未配置 server 时安全降级 / safe degradation without a server
print(LSPBridge().diagnostics("a.py").status)  # "unavailable"
```

## 设计原则 / Design principles

- **零重依赖**：核心仅用标准库；tree-sitter、LSP server 均为可选，按需导入并降级。
  Stdlib only at the core; tree-sitter and LSP servers are optional and degrade gracefully.
- **结构优先**：先解析 AST / import 图，再做关键词检索，避免「只看文字」。
  Structure first: parse AST / import graphs before keyword search.
- **语义可替换**：`hybrid_search` 的字符 bigram Jaccard 可换成真实 embedding 向量。
  The bigram Jaccard semantic signal can be swapped for real embeddings.

## 测试 / Tests

```bash
python test_map.py
```

统一入口覆盖四个模块：AST 签名与调用关系、仓库 top_files 排序、混合检索排序、LSP 降级行为。
The unified entry covers all four modules: AST signatures and call relations,
repo top_files ranking, hybrid search ranking, and LSP degradation.
