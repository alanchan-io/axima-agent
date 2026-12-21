# Agent 对比：DSH vs Axima + 三 Agent 压缩连接指南

## 一、DSH Agent 是什么 / What is DSH

DSH = DeepSeek Harness（深度求索的 Agent 框架，类似 Claude Code）。
最出名的 UI 是 **dsh-TUI**（ccch1mneyyy/dsh-TUI，MIT，6520 stars）——
Claude Code 风格的**全屏终端 UI**，不是网页/GUI。

## 二、DSH UI 布局（可借鉴 / borrow these）

dsh-TUI 的界面元素（按值得抄的程度排序）：

| 元素 | 说明 | 我方现状 | 建议 |
|---|---|---|---|
| **Live state 状态栏** | 上下文进度条、TPS、cache 命中率、token、成本估算、Git/会话信息 | 有 token 显示，无进度条/成本 | 抄：加上下文进度条 + 成本 |
| **Context bar 颜色** | 按内容构成着色，压缩后清除过时估算 | 无 | 抄：压缩后刷新统计 |
| **Timeline rail** | 每一轮可点击跳转，rewind/fork | 有 undo/branch（CLI），GUI 无 | 抄：GUI 加时间线 |
| **Side panel (Ctrl+B)** | 8 个内置面板，可拖拽分栏 | 无 | 部分抄：会话/工具侧栏 |
| **工具卡片** | 结构化工具调用卡，可折叠 | 有可折叠卡片 | 已有 |
| **流式 Markdown** | 思考流式展开 | 有（一次性渲染） | 可加流式 |
| **Session manager** | /resume /new /compact /export /btw，跨 Agent 迁移 | 有 session manager，无导出 | 抄：/export |
| **像素鲸鱼顶栏** | 品牌宠物 | 无 | 可选：品牌元素 |
| **权限持久化** | 允许一次/拒绝/永远允许，记在 ~/.dsh-tui/ | 有 axima-guard | 已有 |
| **会话迁移** | 从 Claude Code / Codex 导入历史（含压缩检查点） | 无 | 抄：对我们测试很有用 |

**核心差异（差在哪）**：
1. **可观测性**：DSH 把「上下文用了多少、成本多少、压缩效果」实时可视化；我方只有 token 数字。
2. **压缩检查点**：DSH 把压缩做成可回溯的 checkpoint（`migrate` 能保留 source 的 compaction checkpoint）；我方压缩后历史被替换，不可回溯。
3. **多后端统一**：DSH 一个界面能驱动 DSH/Claude/Codex 三个后端；我方三个 Agent 是独立场景，不统一。
4. **会话迁移**：DSH 能导入其他 Agent 的历史；我方没有。
5. **长会话工程**：DSH 用事件驱动投影 + 虚拟化 + 有界缓存，长会话 O(可见窗口)；我方是线性列表。

**最值得抄的三件事**（投入小、收益大）：
1. 上下文进度条 + 压缩后统计刷新
2. 压缩检查点（保留压缩前快照，可 rewind）
3. GUI 时间线（每轮可点击）

## 三、三 Agent 压缩连接指南 / Connect compression

目标：让 Claude Code、DSH、Axima Agent 都能用 Axima 压缩，公平对比。

### 方法 A：MCP 服务器（通用，推荐）

Axima 提供压缩 MCP 服务器 `compress_mcp_server.py`，暴露两个工具：
- `axima_compress(text, ratio)` — ratio 用 0.8/0.5/0.3 对应您的三次压缩
- `axima_compress_messages(messages_json)`

配置（三个 Agent 都支持 MCP）：

```json
{
  "mcpServers": {
    "axima-compress": {
      "command": "py",
      "args": ["C:/Users/alanc/WorkBuddy/2026-12-20-21-15-01/context-compress/compress_mcp_server.py"]
    }
  }
}
```

- **Claude Code**：写进 `~/.claude.json` 或项目 `.mcp.json` 的 `mcpServers`。
- **DSH**：写进 DSH profile 的 MCP 配置（或 `dsh plugin` 挂载）。
- **Axima Agent**：写进 `agent/config.json` 的 `mcp_servers`。

挂好后，在任一 Agent 里说「用 axima_compress 压缩刚才的对话，ratio=0.5」即可。

### 方法 B：OpenAI 兼容 API（让外部 Agent 把 Axima 当模型）

```
py webui/axima_openai_api.py     # http://127.0.0.1:8001/v1
```
在 Claude Code / DSH 里把这个地址配成 OpenAI 兼容端点，模型名 `axima-coding/daily/office`。
（详见 `webui/OPENWEBUI_SETUP.md`）

### 方法 C：原生压缩（公平对比基线）

如果只想看各 Agent **自己的**压缩能力（不接 Axima）：
- Claude Code：`/compact`
- DSH：`/compact`
- Axima Agent：自动 TokenBudget 压缩，或 `axima compress`

建议：先用方法 C 测各 Agent 原生压缩，再用方法 A 让三个都走 Axima 压缩，
对比「原生 vs 统一 Axima」的差异。

## 四、测试对照 / Test matrix

| 测试 | Claude Code | DSH | Axima Agent |
|---|---|---|---|
| 短任务 S1/S2/S3 | 原生 | 原生 | 原生 |
| 长任务 L1→L2→L3 + V1/V2/V3（原生压缩） | /compact | /compact | 自动 |
| 长任务 + axima_compress（统一压缩） | MCP | MCP | 内置 |

按 `COMPRESSION_TEST_PROMPTS.md` 的标准答案打分，画表对比。
