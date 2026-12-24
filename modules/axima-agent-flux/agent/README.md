# 离线智能体 / Offline Agent

零 API 成本，完全本地运行，无需 Claude Code 或任何付费接口。
Zero API cost, fully local, with no need for Claude Code or any paid interface.

## 原理 / How it works

```
用户输入 / User input → 本地 qwen3.5（Ollama）→ 回复 / Response
                              ↑
                    历史过长时自动压缩 / auto-compress when history is long
```

- **模型 / Model**：本地 Ollama qwen3.5:4b / 9b，已安装且免费 / installed and free
- **压缩 / Compression**：Axima-Flux 引擎，历史超过 8000 字符时自动压缩，减少 token 占用并保留关键信息 / compresses when history exceeds 8000 characters
- **场景 / Scenarios**：日常、代码、办公三种，各有独立提示词与工具集 / daily, coding, office, each with its own prompt and tool set
- **界面 / Interfaces**：终端 CLI 与图形界面 GUI 并存 / both terminal CLI and graphical GUI
- **工具 / Tools**：read_file / write_file / append_file / list_dir / search_files / run_cmd / web_note

## 启动 / Launch

```bash
# 默认模型 qwen3.5:4b（速度快）/ default model, fast
py agent/offline_agent.py

# 使用 9b（质量更高，速度较慢）/ higher quality, slower
py agent/offline_agent.py --model qwen3.5:9b

# 关闭压缩以作对比 / disable compression for comparison
py agent/offline_agent.py --no-compress

# 加载已保存的会话 / load a saved session
py agent/offline_agent.py --load session.json

# 选择场景 / select scenario
py agent/offline_agent.py --scenario daily
py agent/offline_agent.py --scenario coding
py agent/offline_agent.py --scenario office

# 启动图形界面 / launch the GUI
py agent/offline_agent.py --gui
py agent/offline_agent.py --gui --scenario daily
```

输入 `quit` 退出，输入 `save` 保存会话，输入 `stats` 查看统计。
Type `quit` to exit, `save` to save the session, `stats` to view statistics.

## 工具调用 / Tool invocation

需要工具时，模型输出一行 JSON：
When a tool is needed, the model outputs a single line of JSON:

```json
{"tool":"read_file","args":{"path":"test.txt"}}
```

智能体自动执行工具，并将结果返回模型以继续推理。
The agent executes the tool automatically and feeds the result back to the model for continued reasoning.

## 三种场景 / Three scenarios

| 场景 / Scenario | 说明 / Description | 工具 / Tools |
|---|---|---|
| 日常 / daily | 日常对话、问答、记事、提醒 / chat, Q&A, notes | read_file, write_file, append_file, list_dir, web_note |
| 代码 / coding | 编程、文件操作、命令执行、代码搜索 / programming, files, commands | 全部工具 / all tools |
| 办公 / office | 文档、表格、会议纪要、写作 / documents, notes, writing | read_file, write_file, append_file, list_dir, web_note |

在 CLI 中可用 `scenario daily|coding|office` 命令实时切换场景。
In the CLI, use `scenario daily|coding|office` to switch scenarios at runtime.

## 两种界面 / Two interfaces

- **终端 CLI**：`py agent/offline_agent.py`，适合命令行用户与脚本集成。
  Terminal CLI: suitable for command-line users and script integration.
- **图形界面 GUI**：`py agent/offline_agent.py --gui`，基于 tkinter，零额外依赖。
  Graphical GUI: based on tkinter, zero extra dependencies.

GUI 支持场景下拉选择、模型输入、对话显示、工具调用展示，模型调用在后台线程执行以免界面卡顿。
The GUI supports scenario selection, model input, conversation display, and tool-call display; model calls run in a background thread to keep the interface responsive.

## 为何需要压缩 / Why compression is needed

本地模型的上下文长度有限（qwen3.5 约为 256K）。对话越长：
Local models have limited context length (qwen3.5 is about 256K). As conversations grow:

- 速度越慢，因为需要处理更多 token / slower, due to more tokens
- 越容易遗漏早期关键信息，即摘要漂移 / more likely to lose early key information (summarization drift)

Axima-Flux 采用确定性提取，保留决定、待办与结构化细节，避免漂移，同时减少 token 占用。
Axima-Flux uses deterministic extraction to preserve decisions, todos, and structured details, avoiding drift while reducing token usage.

## 模型对比 / Model comparison

| 模型 / Model | 速度 / Speed | 质量 / Quality | 显存 / VRAM |
|---|---|---|---|
| qwen3.5:4b | 快 / Fast | 基本可用 / Adequate | ~3GB |
| qwen3.5:9b | 慢 / Slow | 更佳 / Better | ~6GB |

两者均完全免费（本地运行）。
Both are completely free (running locally).
