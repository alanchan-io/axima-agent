# Axima Flux

极致省 Token 与记忆层 / Extreme Token Saving & Memory Layer

Axima 系列的一个模块：在不牺牲关键信息的前提下，压缩上下文、对齐前缀缓存、
按需注入分层记忆，从而大幅降低 LLM 调用的 token 成本。

A module of the Axima suite: compress context, align prompt caches, and inject
layered memory on demand — drastically reducing LLM token cost without losing
critical information.

**零重依赖 / Zero heavy dependencies**：仅用 Python 3 标准库 / Python 3 stdlib only.

---

## 模块 / Modules

### 1. `tool_pruning.py` — 工具输出蒸馏 / Tool Output Pruning

把冗长的工具输出（编译日志、测试日志）压成 LLM 友好摘要。

Compress verbose tool output (build/test logs) into an LLM-friendly digest.

- 保留关键报错行（error / failed / exception / panic / fatal 等）
  Keep critical error lines (error / failed / exception / panic / fatal, etc.)
- 保留完整 Traceback 堆栈段 / Keep full Traceback blocks
- 超长时返回「头部 + `[...N lines pruned...]` + 尾部 + 报错行」
  Over budget: head + `[...N lines pruned...]` + tail + error lines
- 错误行优先，保证不超 `max_lines` / Errors take priority, respect `max_lines`

```python
from tool_pruning import prune_tool_output

digest = prune_tool_output(huge_build_log, max_lines=50)
```

### 2. `prompt_cache.py` — 前缀缓存对齐 / Prompt Cache Alignment

把消息重排为缓存友善布局，最大化可缓存前缀。

Rearrange messages into a cache-friendly layout to maximize the cacheable prefix.

- 系统指令 / 工具定义 / 项目规则锁定在最前
  System instructions / tool definitions / project rules locked at the front
- 正则清除每回合变化的时间戳、行号
  Regex-scrub volatile timestamps and line numbers
- 返回重排消息与 `stats`（`cacheable_tokens` 估算）
  Return reordered messages and `stats` (with `cacheable_tokens` estimate)

```python
from prompt_cache import cache_friendly_messages

messages, stats = cache_friendly_messages(
    messages, static_prefixes=["TOOL_DEFS", "AXIMA.md"]
)
print(stats["cacheable_tokens"])
```

### 3. `layered_memory.py` — 分层记忆 / Layered Memory

三层记忆，按需检索、按预算注入。

Three memory layers, retrieved on demand and injected within a token budget.

| 层 / Layer | 用途 / Purpose |
|---|---|
| `workspace` | 当前任务进度（可丢弃）/ Current task progress (disposable) |
| `experience` | 历史经验库（可复用）/ Reusable lessons |
| `rules` | 项目规范 AXIMA.md（始终优先注入）/ Project rules (always injected first) |

- `add_workspace` / `add_experience`：添加记忆 / Add memories
- `load_rules(path_or_text)`：加载规范 / Load rules
- `retrieve(query, top_k)`：关键词检索 / Keyword retrieval
- `inject_relevant(query, max_tokens)`：按预算注入 / Budgeted injection
- `save(path)` / `load(path)`：JSON 持久化 / JSON persistence

```python
from layered_memory import LayeredMemory

mem = LayeredMemory()
mem.add_experience("Use stdlib only", tags=["python", "deps"])
mem.load_rules("rules: no secrets", is_path=False)
context = mem.inject_relevant("avoid heavy deps", max_tokens=500)
```

### 4. `__init__.py`

统一导出 `prune_tool_output`、`cache_friendly_messages`、`LayeredMemory`。

Re-exports `prune_tool_output`, `cache_friendly_messages`, `LayeredMemory`.

---

## 测试 / Testing

```bash
py test_flux.py
# 全部通过输出 / All-pass output:
# [PASS] axima-flux all tests passed
```

测试覆盖：1000 行编译日志蒸馏、静态内容前置、时间戳清除、
经验检索命中、JSON 往返等。
Tests cover: 1000-line log pruning, static-first ordering, timestamp scrubbing,
experience retrieval hits, and JSON round-trips.

---

## 设计原则 / Design Principles

1. 零重依赖：只用标准库 / Stdlib only
2. 信息无损：错误与规则绝不因压缩丢失 / No loss of errors or rules
3. 可验证：每个模块有测试 / Every module has tests
4. 可组合：模块独立可用，由 axima-agent 整合 / Composable, integrated by axima-agent
