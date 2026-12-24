# Agent 对比报告 / Agent Comparison Report

生成时间 / Generated: 2026-12-21
对比对象 / Comparison: 本 Agent vs Claude Code（经 CC Switch 本地模型）
两者均使用本地 qwen3.5:4b / Both use local qwen3.5:4b

---

## 一、CC Switch 本地模型配置 / CC Switch local model configuration

已通过 CC Switch 将 Claude Code 的模型切换为本地 Ollama qwen3.5:4b。
Claude Code was switched to local Ollama qwen3.5:4b via CC Switch.

- CC Switch 代理 / proxy: 127.0.0.1:15721
- 本地模型 / local model: qwen3.5:4b（Ollama 127.0.0.1:11434）
- 连接测试 / connection test: **成功 / success**（20.4 秒 / seconds）
- 配置已备份 / configuration backed up: `backups/`

---

## 二、Agent 对比结果 / Agent comparison results

| 场景 / Scenario | 我的 Agent / Our Agent | Claude Code 经 CC Switch | 观察 / Observation |
|---|---|---|---|
| 日常 / Daily | 13.8s，正常回复 | 38.9s，正常回复 | 本 Agent 快 2.8 倍 / 2.8x faster |
| 代码 / Coding | 44.4s，正常思路 | 95.1s，输出工具 JSON | 本 Agent 快 2.1 倍且直接执行 / faster and executes tools |
| 办公 / Office | 149.5s，完整纪要 | 180.0s 超时 / timeout | 本 Agent 完成，Claude 超时 / completed vs timeout |

原始数据 / Raw data: `agent/agent_comparison.json`

### 关键发现 / Key findings

1. **速度优势**：本 Agent 在三种场景下均更快，日常场景快 2.8 倍。
   Our agent is faster in all scenarios, up to 2.8x in daily tasks.

2. **工具执行**：Claude Code 经代理时把工具调用输出为文本（代理不执行工具循环），
   本 Agent 自带工具循环，能真正执行工具。
   Claude Code via proxy emits tool calls as text; our agent executes tools via its own loop.

3. **稳定性**：办公场景 Claude Code 经代理超时（180s），本 Agent 完成。
   In the office scenario, Claude Code timed out while our agent completed.

4. **上下文压缩**：本 Agent 集成 Axima-Flux，长对话自动压缩；
   Claude Code 经代理使用其自带压缩，但本地 4b 下表现较慢。
   Our agent integrates Axima-Flux for automatic compression.

---

## 三、新增功能 / New features

1. **自定义 API 与网站配置**：支持 Ollama 与 OpenAI 兼容 API，GUI/CLI 可配置。
   Custom API and website configuration for Ollama and OpenAI-compatible APIs.
2. **MCP 客户端**：可连接外部 MCP 服务器并调用其工具。
   MCP client to connect to external MCP servers and call their tools.
3. **多 Agent 协作**：主 Agent 分派任务给日常/代码/办公子 Agent 并汇总。
   Multi-agent collaboration with daily/coding/office sub-agents and synthesis.
4. **Claude 桌面式 GUI**：对话页 + 设置页，支持场景/后端/API/多 Agent 配置。
   Claude-desktop-like GUI with chat and settings tabs.

---

## 四、修复的问题 / Issues fixed

1. MCP 服务器对通知消息输出空行，打乱客户端响应读取 → 已修复。
   MCP server emitted empty lines for notifications, desynchronizing clients; fixed.
2. Ollama provider 配置指向另一台机器 → 已改本地并验证连接。
   Ollama provider pointed to another machine; changed to local and verified.

---

## 五、如何复现 / How to reproduce

```bash
# 对比测试（需 CC Switch 代理运行）
py agent/compare_agents.py

# 多 Agent 测试
py agent/multi_agent.py "任务描述"

# MCP 客户端测试
py agent/test_agent.py

# 启动 GUI
py agent/offline_agent.py --gui
```
