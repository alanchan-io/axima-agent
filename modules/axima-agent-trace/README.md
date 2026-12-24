<div align="center"><img src="https://raw.githubusercontent.com/alanchan-io/Axima/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent-trace · Agent 执行轨迹记录

记录 LLM 调用、工具调用、token 用量与耗时，导出 JSONL 供评测与技能沉淀使用。

## 这是什么 / What is it

**中文**：`axima-agent-trace` 是 Axima 系列的可观测性模块。它用纯标准库记录一次 Agent 执行中的 LLM 调用与工具调用，统计 token 与耗时，并可导出为 JSONL。导出的轨迹可直接交给 `axima-agent-bench`（评测）与 `axima-agent-evolve`（从成功轨迹沉淀 skill）。

**English**: `axima-agent-trace` is the observability module of the Axima series. It records LLM and tool calls of an agent run using only the standard library, tracks token and timing totals, and exports to JSONL. Exported traces feed `axima-agent-bench` (evaluation) and `axima-agent-evolve` (skill extraction).

## 如何使用 / How to use

**中文**：

```python
from trace import Trace

trace = Trace(session_id="run-1")
trace.record_llm("gpt-4o", input_tokens=120, output_tokens=45, duration_ms=830)
trace.record_tool("search", duration_ms=12, metadata={"query": "axima"})

print(trace.total_tokens)      # 165
print(trace.success)           # True
trace.write_jsonl("trace.jsonl")
```

**English**: Import `Trace`, call `record_llm` / `record_tool`, read `total_tokens` / `success`, and `write_jsonl` to persist.

## 单独使用 / Standalone use

**中文**：克隆本仓库即可使用，零第三方依赖。运行 `python test_trace.py` 验证。

**English**: Clone this repo; zero third-party dependencies. Run `python test_trace.py` to verify.

## 接入其他 Axima 模块 / Integration

**中文**：`trace.to_dict()` 返回可序列化摘要（含 `total_tokens`、`success`、`events`）；`read_jsonl()` 可把导出的轨迹读回为 `TraceEvent` 列表，供 bench / evolve 消费。

**English**: `trace.to_dict()` returns a serializable summary; `read_jsonl()` loads exported traces back into `TraceEvent` objects for bench / evolve.

## 许可 / License

MIT © 2026 alanchan-io
