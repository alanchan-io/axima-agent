# 如何调用 Axima-Flux / How to Use Axima-Flux

本教程说明如何将压缩引擎接入您的项目，由基础到进阶，共四种方式。
This guide explains how to integrate the compression engine into your project, from basic to advanced, in four approaches.

---

## 方式 1：Rust 库 / Approach 1: Rust Library

适用场景：Rust 项目，需要可验证压缩与增量压缩的全部功能。
Use case: Rust projects requiring the full feature set of verifiable and incremental compression.

### 安装 / Installation

```toml
# Cargo.toml
[dependencies]
axima-flux = { git = "https://github.com/alanchan-io/axima-flux" }
```

### 基本用法 / Basic usage

```rust
use axima_flux::{Compressor, CompressConfig, Message};

let messages = vec![
    Message::new("system", "你是一个编程助手。", 0),
    Message::new("user", "我决定用 Rust。", 1),
    Message::new("user", "记得写文档。", 2),
];

let result = Compressor::new(CompressConfig::default()).compress(&messages);

println!("{}", result.summary);       // 压缩后的摘要 / compressed summary
println!("{:?}", result.decisions);   // 提取的决定 / extracted decisions
println!("{:?}", result.todos);       // 提取的待办 / extracted todos
```

### 验证关键信息 / Verifying key information

这是本项目的核心差异化功能。
This is the core differentiator of this project.

```rust
let report = result.verify(&["决定用 Rust"]);
assert!(report.is_complete());  // 未丢失即通过 / passes if nothing is missing
```

### 增量压缩 / Incremental compression

用于解决多轮摘要漂移问题。
Used to solve multi-round summarization drift.

```rust
use axima_flux::IncrementalCompressor;

let mut inc = IncrementalCompressor::new(CompressConfig::default());
inc.compress_incremental(&[Message::new("user", "决定用 Rust", 1)]);
inc.compress_incremental(&[Message::new("user", "决定用 B+ 树", 2)]);
// 早期信息不会丢失 / early information is preserved
assert!(inc.verify_ledger(&["决定用 Rust"]).is_complete());
```

完整示例：`examples/basic.rs`、`examples/incremental.rs`
运行命令：`cargo run --release --example basic`

---

## 方式 2：命令行工具 / Approach 2: CLI

适用场景：Python / JavaScript / Go / Shell 项目，或希望快速试用。
Use case: Python / JavaScript / Go / Shell projects, or quick evaluation.

### 编译 / Build

```bash
cargo build --release --bin cli
```

### 调用 / Invocation

输入 JSON，输出 JSON。
Accepts JSON input and produces JSON output.

```bash
echo '{
  "messages": [
    {"role": "user", "content": "我决定用 Rust。", "turn": 1},
    {"role": "user", "content": "记得写文档。", "turn": 2}
  ],
  "verify": ["决定用 Rust"]
}' | ./target/release/cli
```

### 输出 / Output

```json
{
  "summary": "[决定] 我决定用 Rust。\n[待办] 记得写文档。",
  "decisions": ["我决定用 Rust。"],
  "todos": ["记得写文档。"],
  "facts": [],
  "dropped_count": 0,
  "original_chars": 28,
  "compressed_chars": 26,
  "compression_ratio": 1.08,
  "verify": {"total": 1, "kept": 1, "retention_rate": 1.0, "missing": []}
}
```

### Python 调用示例 / Python invocation example

```python
import json, subprocess

payload = json.dumps({"messages": messages, "verify": keys}, ensure_ascii=False)
r = subprocess.run(["./target/release/cli"], input=payload.encode(),
                   stdout=subprocess.PIPE)
result = json.loads(r.stdout)
```

完整示例：`examples/python_example.py`

---

## 方式 3：MCP 服务器 / Approach 3: MCP Server

适用场景：Claude Code、Cursor、ChatGPT 等支持 MCP 的智能体。
Use case: Agents that support MCP, such as Claude Code, Cursor, and ChatGPT.

### 编译 / Build

```bash
cargo build --release --bin mcp
```

### 配置 / Configuration

在智能体的 MCP 配置文件中添加：
Add the following to the agent's MCP configuration file:

```json
{
  "mcpServers": {
    "axima-flux": {
      "command": "/path/to/axima-flux/target/release/mcp"
    }
  }
}
```

### 智能体调用 / Agent invocation

智能体将看到 `compress_context` 工具，传入 messages 数组即可。
The agent will see the `compress_context` tool and can pass a messages array to it.

```json
{"messages": [{"role": "user", "content": "...", "turn": 1}]}
```

---

## 方式 4：纯 Python / Approach 4: Pure Python

适用场景：无 Rust 环境、希望立即使用、离线智能体。
Use case: No Rust environment, immediate usage, or offline agents.

### 复制模块 / Copy the module

```bash
cp agent/py_compress.py your_project/
```

### 调用 / Invocation

```python
from py_compress import compress

messages = [
    {"role": "user", "content": "我决定用 Rust。", "turn": 1},
    {"role": "user", "content": "记得写文档。", "turn": 2},
]
result = compress(messages)
print(result["summary"])
print(result["decisions"])
```

完整示例：`examples/python_example.py`

---

## 输入格式 / Input format

### messages（必需 / required）

```json
[
  {"role": "system" | "user" | "assistant", "content": "文本", "turn": 数字}
]
```

- `role`：消息角色。system 消息将逐字保留。/ Message role. System messages are kept verbatim.
- `content`：消息文本。/ Message text.
- `turn`：轮次编号，用于时间衰减，数值越大表示越新。/ Turn index for recency weighting; larger values indicate newer messages.

### verify（可选 / optional）

```json
["关键信息1", "关键信息2"]
```

传入关键片段，返回验证报告（保留数量与丢失列表）。
Pass key fragments to receive a verification report (number preserved and missing list).

### max_sentences（可选 / optional）

最多保留的句子数量，默认值为 12。数值越大，保留越多，压缩率越低。
Maximum number of sentences to keep, default 12. Larger values preserve more content and lower the compression ratio.

---

## 输出格式 / Output format

| 字段 / Field | 说明 / Description |
|---|---|
| `summary` | 压缩后的摘要，含 `[决定]` / `[待办]` / `[事实]` 结构 / Compressed summary with decision / todo / fact sections |
| `decisions` | 提取的决定列表 / Extracted decisions |
| `todos` | 提取的待办列表 / Extracted todos |
| `facts` | 提取的事实与细节列表 / Extracted facts and details |
| `dropped` | 被丢弃的信息，可审计 / Discarded information, auditable |
| `verify` | 验证报告，含保留率与丢失列表 / Verification report with retention rate and missing list |
| `stats` | 压缩统计，含字符数与压缩率 / Compression statistics with character counts and ratio |

---

## 选择建议 / Selection guide

| 情况 / Scenario | 推荐方式 / Recommended approach |
|---|---|
| Rust 项目，需要全部功能 / Rust project, full features | 方式 1 / Approach 1 |
| 其他语言，追求速度 / Other languages, prioritizing speed | 方式 2（CLI）/ Approach 2 (CLI) |
| 智能体接入 / Agent integration | 方式 3（MCP）/ Approach 3 (MCP) |
| 无 Rust 环境，立即使用 / No Rust, immediate use | 方式 4（Python）/ Approach 4 (Python) |
| 离线零成本智能体 / Offline zero-cost agent | `agent/offline_agent.py` |

---

## 常见问题 / FAQ

**问：压缩会丢失关键信息吗？/ Q: Does compression lose key information?**

答：使用 `verify()` 核验。引擎会明确列出保留与丢弃的信息，这是与 LLM 摘要最大的区别。
A: Use `verify()` to check. The engine explicitly lists what was kept and discarded, which is the key difference from LLM summarization.

**问：支持哪些语言？/ Q: Which languages are supported?**

答：普通话、粤语、英文。粤语关键词是主流自然语言处理长期忽略的部分。
A: Mandarin, Cantonese, and English. Cantonese keywords are a long-neglected area in mainstream NLP.

**问：需要模型吗？/ Q: Is a model required?**

答：不需要。纯算法实现，零 API 成本。
A: No. It is a pure algorithmic implementation with zero API cost.

**问：可以与 LLM 一起使用吗？/ Q: Can it be used together with an LLM?**

答：可以。其定位是「第一层确定性压缩」：先用引擎提取关键信息，再交给 LLM 润色。
A: Yes. It is positioned as "first-layer deterministic compression": extract key information with the engine, then refine with an LLM.
