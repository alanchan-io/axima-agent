# Axima 完整使用教程（中文版）

> 这是一份从零开始的详细教程。所有步骤都可以在 Windows 11 / macOS / Linux 上执行。
> 本教程只讲中文；英文版请见 `TUTORIAL_EN.md`。
> 适用版本：Axima-Flux（压缩引擎）+ Axima-agent（三场景 Agent）+ WebUI。

---

## 目录

1. [了解 Axima 系列](#1-了解-axima-系列)
2. [安装与环境准备](#2-安装与环境准备)
3. [第一次启动：三步向导](#3-第一次启动三步向导)
4. [CLI 完全指南](#4-cli-完全指南)
5. [WebUI 完全指南](#5-webui-完全指南)
6. [三个独立 Agent](#6-三个独立-agent)
7. [上下文压缩](#7-上下文压缩)
8. [插件市场与热重载](#8-插件市场与热重载)
9. [多 Agent 协作与任务板](#9-多-agent-协作与任务板)
10. [系统工程能力](#10-系统工程能力)
11. [可观测性与遥测](#11-可观测性与遥测)
12. [桌面托盘](#12-桌面托盘)
13. [会话格式与迁移](#13-会话格式与迁移)
14. [常见问题排查](#14-常见问题排查)

---

## 1. 了解 Axima 系列

Axima 是一个「可验证上下文压缩引擎 + 轻量 Agent」系列。核心组成：

| 组件 | 路径 | 作用 |
|---|---|---|
| Axima-Flux | `context-compress/` | Rust 压缩引擎 + Python 封装 + WebUI + Agent |
| Axima-agent | `axima/axima-agent/` | 三场景 Agent 的规划/钩子/路由 |
| axima-rt-* | GitHub 22 个仓库 | 实时渲染技术模块（BVH、路径追踪等） |
| 其他模块 | `axima/` | mem/evolve/flux/guard/kit/map/bench/wire/sim/term/spec |

**核心优势**：零模型、零成本、可验证的确定性压缩。决策/待办/事实以 `[决定]/[待办]/[事实]` 结构化保留。

**定位**：不是要取代 Claude Code，而是「压缩内核 + 轻量 Agent」。模型能力由你自己选择的模型决定。

---

## 2. 安装与环境准备

### 2.1 前置条件

- Python 3.10+（推荐 3.12）
- 可选：Rust（编译 Rust 引擎）；Ollama（本地模型）；API Key（云端模型）

检查 Python 版本：

```bash
python --version
```

### 2.2 获取代码

```bash
git clone https://github.com/alanchan-io/axima-agent-flux.git
cd axima-agent-flux
```

### 2.3 安装 CLI 启动器

项目提供 Bash / CMD / PowerShell 三种启动器，位于 `~/.local/bin/`：

```bash
# macOS / Linux / WSL：把下面这行加到 ~/.bashrc 或 ~/.zshrc
export PATH="$HOME/.local/bin:$PATH"

# 验证
axima --help
```

Windows 用户用 `axima.cmd`（CMD）或 `axima.ps1`（PowerShell）。

### 2.4 配置模型

配置文件在 `agent/config.json`：

```json
{
  "backend": "api",
  "api_base_url": "https://api.pateway.ai/v1",
  "api_key": "你的密钥",
  "api_model": "deepseek-v4.1-flash",
  "compress_threshold": 8000,
  "thinking_level": "high"
}
```

- `backend: "api"` → 用云端 API（需要 api_key）
- `backend: "ollama"` → 用本地 Ollama（零成本，无需 key）

交互式配置：

```bash
python agent/offline_agent.py --api-setup
```

**安全提示**：api_key 只存本地，遥测会自动打码，绝不会上传。

---

## 3. 第一次启动：三步向导

WebUI 首次打开会显示三步向导：

**第 1 步：选择语言** — 繁體中文 / 简体中文 / English。

**第 2 步：设置 API** — 填 Base URL、API Key、模型名。
- 留空 API Key → 自动切换到本地 Ollama 模式
- 提示：密钥只存本地，绝不上传

**第 3 步：选择默认场景** — 代码助手 / 日常助手 / 办公助手。

完成后点击「开始」，向导会写入配置并记住你的选择。以后不再显示。

如果想跳过向导：

```bash
# URL 加参数
http://127.0.0.1:8765/?skip=1
```

---

## 4. CLI 完全指南

查看所有命令：

```bash
axima --help
```

共有 8 个子命令：`agent` `web` `skill` `mem` `compress` `bench` `tool` `gui`。

### 4.1 agent — 启动对话 Agent

```bash
axima agent coding     # 代码助手
axima agent daily      # 日常助手
axima agent office     # 办公助手
```

进入后直接输入消息，输入 `quit` 退出。特殊命令：`save`（保存会话）、`stats`（统计）、`scenario daily|coding|office`（切换场景）。

### 4.2 web — 上网

```bash
axima web fetch https://example.com
axima web search "Rust B+ tree"
```

### 4.3 skill — 技能管理

```bash
axima skill list     # 列出技能
axima skill add      # 添加技能
axima skill match    # 匹配技能
axima skill stats    # 统计
```

### 4.4 mem — 记忆库

```bash
axima mem add "用户偏好用 Rust"     # 添加记忆
axima mem search "Rust"            # 搜索
axima mem list                     # 列出
axima mem stats                    # 统计
```

### 4.5 compress — 上下文压缩

从标准输入读取并压缩：

```bash
echo "我们决定用Rust。待办：测试。事实：X。" | axima compress
```

输出：

```
[决定] 我们决定用Rust
[待办] 待办：测试
[事实] 事实：X
```

也可以压缩文件：

```bash
python axima_cli.py compress --file conversation.txt
```

### 4.6 bench — 评测

```bash
axima bench --file prompts.txt
```

### 4.7 tool — 工具列表

```bash
axima tool list
```

### 4.8 gui — 图形界面

```bash
axima gui
```

注意：WSL 下 tkinter GUI 可能不可用，会提示改用 Windows 的 CMD/PowerShell。

---

## 5. WebUI 完全指南

### 5.1 启动

```bash
python webui/axima-webui.py
```

默认地址 `http://127.0.0.1:8765`，启动后自动打开浏览器。换端口：

```bash
AXIMA_WEBUI_PORT=9000 python webui/axima-webui.py
```

### 5.2 界面布局

- **左侧栏**：Agent 切换（代码/日常/办公）、项目列表、历史会话、设置
- **顶部栏**：当前 Agent、token 数、上下文进度条、压缩按钮
- **对话区**：消息气泡、执行时间线、思考过程折叠块
- **输入框**：斜杠命令、模型/思考程度/权限/文件夹下拉、附件按钮

### 5.3 发送消息

1. 在输入框输入消息
2. 按 `Ctrl+Enter` 发送（或点击 ↑ 按钮）
3. 等待期间会显示阶段状态（思考中 → 执行工具 → 整合结果）
4. 完成后显示执行时间线（工具调用、参数、结果、耗时）和最终回复

### 5.4 键盘快捷键

| 快捷键 | 功能 |
|---|---|
| `Ctrl+Enter` | 发送消息 |
| `Ctrl+K` | 聚焦输入框 |
| `↑` / `↓` | 浏览已发送的历史消息 |
| `Esc` | 关闭弹窗/下拉 |
| `/` | 触发斜杠命令补全 |
| `Tab` | 补全选中的斜杠命令 |

### 5.5 斜杠命令

在输入框输入 `/` 查看命令列表：

- `/compact` — 压缩当前对话
- `/undo` — 撤销上一轮
- `/new` — 新会话
- `/agent daily|coding|office` — 切换场景
- `/model` — 模型选择
- `/parallel q1|q2` — 并发提问
- `/modules` — 列出模块
- `/moduletest` — 测试所有模块
- `/help` — 所有命令

### 5.6 执行时间线与思考过程

Agent 执行工具时，会在对话区显示一个「AGENT 执行过程」卡片，点开可看每一步：
- 工具名与参数
- 返回结果（截断到 400 字）
- 耗时
- 是否剪枝 / 是否溢出恢复

如果模型返回思考内容（reasoning_content），会显示「◇ 思考过程」折叠块，点击展开。

---

## 6. 三个独立 Agent

三个 Agent 各有独立的 system prompt、工作流、规则，由 `agents/loader.py` 组装。

### 6.1 代码助手（coding）

- 工具：`read_file` `write_file` `append_file` `list_dir` `search_files` `run_cmd` `web_fetch` `web_search` `web_api`
- 工作流：理解需求 → 判断是否需要工具 → 制定计划 → 执行修改 → 测试验证 → 报告结果
- 规则：先读后写、最小改动、不臆测、必须验证、本地执行
- 温度：0.2（更确定）

### 6.2 日常助手（daily）

- 工具：文件工具 + `web_note` + 联网工具（无 `run_cmd`）
- 工作流：理解意图 → 检查记忆 → 执行动作 → 简洁回复
- 规则：友好简洁、不编造、**记忆连续性**（主动记录偏好）、隐私边界
- 温度：0.4（更自然）

### 6.3 办公助手（office）

- 工具：文件工具 + `web_note` + 联网工具
- 工作流：理解需求 → 收集信息 → 草拟内容 → 格式化输出 → 保存文档
- 规则：结构化输出、不编造数据（用占位符）、信息不全先询问、专业语气
- 温度：0.3

切换方式：点击左侧 Agent 标签，或用 `/agent` 命令。

---

## 7. 上下文压缩

### 7.1 什么是可验证压缩

传统压缩用模型生成摘要，每次付费、不保证保真。Axima 用确定性算法：
- 评分竞争 + 双通道保留 + 去重 + 撤销检测
- 输出结构化标签 `[决定]/[待办]/[事实]`
- 附可验证报告：dropped_count / compression_ratio

### 7.2 手动压缩

WebUI：点顶部 ▤ 按钮，或输入 `/compact`。

CLI：`echo "..." | axima compress`。

### 7.3 自动压缩

当 token 超过 `compress_threshold`（默认 8000）时自动压缩。配置：

```json
"compress_threshold": 8000
```

### 7.4 工具结果预剪枝

超长工具结果（>8192 字符）会先做 head/middle/tail 剪枝，保留头 4096 + 尾 1024，中间省略。很多情况下剪完就够，不用再压缩。

### 7.5 溢出恢复

如果模型返回 `CONTEXT_WINDOW_EXCEEDED` 类错误，系统会自动压缩并重试一次。执行时间线会显示「溢出恢复」步骤。

---

## 8. 插件市场与热重载

### 8.1 插件格式

插件是 `plugins/<name>.json` 文件：

```json
{
  "cmd": "/hello",
  "desc": "示例插件",
  "action": "echo",
  "params": {"text": "Hello!"},
  "enabled": true
}
```

### 8.2 内建插件

catalog 有 `hello` / `wordcount` / `timestamp` 三个示例。

### 8.3 通过 API 管理

```bash
# 列出插件
curl http://127.0.0.1:8765/api/plugins

# 安装
curl -X POST http://127.0.0.1:8765/api/plugin \
  -H "Content-Type: application/json" \
  -d '{"action":"install","name":"hello"}'

# 禁用 / 启用 / 卸载
curl -X POST http://127.0.0.1:8765/api/plugin \
  -H "Content-Type: application/json" -d '{"action":"disable","name":"hello"}'
```

### 8.4 热重载

插件目录的文件变化会被自动检测（mtime 签名），不需要重启服务。禁用只是标记 `enabled: false`，不删文件，随时可恢复。

---

## 9. 多 Agent 协作与任务板

### 9.1 并行分派

`agent/multi_agent.py` 会把任务分派给三个场景 Agent 并行执行，再汇总：

```bash
python agent/multi_agent.py "请从日常、代码、办公三个角度分析这个任务"
```

### 9.2 Plan-Act 规划

`axima/axima-agent/plan_act.py` 提供 DAG 任务图：先只读规划，再逐步执行。

### 9.3 共享任务板（TeamBoard）

`agent_engine.TeamBoard` 提供带 owner / blockedBy / CAS revision 的共享任务 DAG：

```bash
# 查看任务板
curl http://127.0.0.1:8765/api/team

# 新增任务
curl -X POST http://127.0.0.1:8765/api/team/task \
  -H "Content-Type: application/json" \
  -d '{"id":"t1","title":"读文件","owner":"coding"}'
```

CAS revision 防止并发更新丢失：认领/完成任务时带 `expected_revision`，不匹配则拒绝。

---

## 10. 系统工程能力

`agent/agent_engine.py` 提供 5+1 个能力，已接入 WebUI：

| 能力 | 作用 |
|---|---|
| EventLog | 仅追加日志、压缩检查点、回放/rewind（可逆性） |
| ToolPruner | 工具结果预剪枝 |
| OverflowGuard | 溢出恢复闭环 |
| RepeatGuard | 重复工具提醒（循环卫生） |
| HookBus | 优先级 + waterfall 拦截/改写 + 撤销 |
| TeamBoard | 共享任务 DAG + CAS |

运行自检：

```bash
python agent/agent_engine.py
```

---

## 11. 可观测性与遥测

`webui/telemetry.py` 提供 otel 风格遥测：

- **批量事件通道**：结构化事件，满 50 条自动落盘
- **字节上限日志通道**：`.telemetry.jsonl`，上限 1MB，超限保留最新
- **脱敏**：API key / token / 密码自动打码
- **环境快照**：平台、Python 版本、shell、sandbox 标记

查看状态：

```bash
curl http://127.0.0.1:8765/api/telemetry
```

遥测只存本地，绝不上传。

---

## 12. 桌面托盘

托盘常驻，关掉浏览器后服务仍在：

```bash
python webui/axima_tray.py
```

菜单：打开 WebUI / 复制地址 / 退出。

需要 pystray + Pillow：

```bash
pip install pystray Pillow
```

未安装时会自动降级为无托盘模式，仍正常启动服务并打印安装提示。

只启动 WebUI 不要托盘：

```bash
python webui/axima_tray.py --no-tray
```

---

## 13. 会话格式与迁移

会话格式版本化（`webui/session_format.py`）：

- 当前版本：`SESSION_FORMAT_VERSION = 2`
- 旧格式（V1，无版本字段）加载时自动迁移到 V2
- 迁移保留溯源：`migrated_from` / `migrated_at`

V2 增加：统一 meta 结构、消息补 turn 字段、evidence_tag。

运行自检：

```bash
python webui/session_format.py
```

---

## 14. 常见问题排查

### Q1：模型返回空回复

推理模型（如 deepseek-v4.1-flash）可能把内容放在 reasoning_content。系统已降级提取，通常不会出现。如果仍空，检查 `disable_thinking` 设置。

### Q2：Ollama 连接失败

确认 Ollama 已启动：

```bash
ollama serve
```

或在配置里改用 `backend: "api"`。

### Q3：测试失败

`test_scenarios.py` / `test_agents.py` 会调用真实模型，需要先启动 Ollama。其他测试不需要模型。

### Q4：找不到 axima 命令

确认 `~/.local/bin` 在 PATH 中：

```bash
export PATH="$HOME/.local/bin:$PATH"
```

### Q5：WebUI 打不开

检查端口是否被占用：

```bash
AXIMA_WEBUI_PORT=9000 python webui/axima-webui.py
```

### Q6：插件修改没生效

插件目录有热重载，但如果有缓存延迟，可调用 `/api/plugins` 触发 reload。

---

## 附录：测试

```bash
# 系统工程自检
python agent/agent_engine.py

# 插件市场自检
python agent/plugin_market.py

# 遥测自检
python webui/telemetry.py

# 会话格式自检
python webui/session_format.py

# WebUI API 测试（无需真实模型）
python webui/test_new_api.py

# Agent 核心测试
python agent/test_agent.py
python agent/test_p1.py
python agent/test_p2.py

# Rust 引擎测试
cargo test --release
```

---

**英文完整教程请见 `TUTORIAL_EN.md`。**
