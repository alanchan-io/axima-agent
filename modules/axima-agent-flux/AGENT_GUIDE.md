# Axima Agent 使用指南 / User Guide

完整教程：CLI、GUI、配置、三个独立 Agent、所有命令。
Complete guide: CLI, GUI, configuration, three independent agents, all commands.

---

## 零、单一 EXE（CLI + GUI）

`release/axima.exe`（19MB）同时包含 CLI 和 GUI：

```
axima.exe              无参数 → 启动 GUI
axima.exe --gui        启动 GUI
axima.exe --help       CLI 帮助
axima.exe tool list    CLI 子命令
axima.exe agent coding 启动 coding Agent
```

双击或 `axima.exe` 开 GUI；命令行加参数走 CLI。

---

## 一、安装 / Installation

### 1. 安装统一 CLI

项目在 `C:\Users\alanc\WorkBuddy\2026-12-20-21-15-01\axima`，启动器在 `~/.local/bin/`。

**Windows CMD / PowerShell**：
```cmd
axima --help
```
（若提示找不到，确认 `%USERPROFILE%\.local\bin` 在 PATH 中）

**WSL / Git Bash**：
```bash
axima --help
```
（启动器会自动检测 Python 与 `/mnt/c` 路径）

### 2. 配置模型 / Configure model

编辑 `context-compress/agent/config.json`：
```json
{
  "backend": "api",
  "api_base_url": "https://api.pateway.ai/v1",
  "api_key": "你的密钥",
  "api_model": "deepseek-v4.1-flash-1214"
}
```
或用 CLI：`axima agent coding` 后输入，或 GUI 设置页。

---

## 二、CLI 命令 / CLI commands

```
axima --help                    显示所有命令
axima agent daily|coding|office 启动对应 Agent（独立对话）
axima agent --model <名>         覆盖模型
axima gui                       启动图形界面
axima web search "关键词"        网络搜索
axima web fetch <url>           抓取网页并蒸馏为文本
axima skill list                列出已沉淀的 Skills
axima skill add --scenario ... --steps "步骤1|步骤2"
axima skill match --query "..." 匹配可复用 Skill
axima mem add --content "..."   保存跨项目记忆
axima mem search --query "..."  检索记忆
axima compress                  压缩 stdin 的文本
axima compress --prune          蒸馏工具输出（保留报错行）
axima bench replay --file <json> 回放评测轨迹
axima tool list                 列出所有工具
```

### 三个独立 Agent

每个 Agent 本身就是场景，有独立的工作流和规则（不是切换模式）：

| Agent | 用途 |
|---|---|
| `daily` | 日常对话、问答、记事、上网 |
| `coding` | 编程、文件操作、命令、代码搜索 |
| `office` | 文档、会议纪要、写作 |

定义文件：`agents/<name>/agent.json` + `workflow.md` + `rules.md`。改 md 即可改行为，无需改代码。

### Agent 内命令（对话中）

```
undo        撤销上一轮
branch [N]  从第 N 轮分叉
tools       列出可用工具（含 MCP）
save        保存会话
quit        退出
```

---

## 三、GUI 界面 / GUI Interface

### WebUI + 桌面托盘（推荐 / Recommended）

现代网页界面（对标 DSH/Claude，含执行时间线、思考过程折叠、键盘导航）：

```bash
# 直接启动 WebUI
python webui/axima-webui.py

# 托盘常驻（关浏览器后服务仍在，可通过托盘重开 / 退出）
python webui/axima_tray.py
```

托盘功能需要 `pystray` + `Pillow`：`pip install pystray Pillow`。
未安装时会打印安装提示，但仍以无托盘模式正常启动服务（优雅降级）。

首启向导为三步：语言 → API/本地模型 → 默认场景。留空 API Key 会自动使用本地 Ollama。

### tkinter GUI（旧版 / Legacy）

启动：`axima gui`（Windows）或 `axima gui`（WSL 会提示改用 Windows 的 CMD/PowerShell，因为 tkinter 只在 Windows Python 有）。

### 布局 / Layout

```
┌─────────────────────────────────────────────────────────────┐
│ Axima Agent  v3.0                                           │
├──────────────┬──────────────────────────────────────────────┤
│ 侧边栏        │ 顶部工具栏                                    │
│              │ [代码助手] 模型:deepseek 后端:api  Token:1.2k │
│ ● 日常助手    ├──────────────────────────────────────────────┤
│ ● 代码助手 ←  │                                              │
│ ● 办公助手    │        对话区（气泡式）                        │
│              │                                              │
│ ── 会话 ──    │  用户消息 →  ┌────────────────┐              │
│ 会话1 10:30   │              │ 我决定用 Rust  │  (靠右浅蓝)   │
│ 会话2 昨天    │              └────────────────┘              │
│              │                                              │
│              │  Agent ←  ┌──────────────────────────┐       │
│ [保存会话]    │           │ # Rust B+ 树实现思路     │       │
│ [新对话]     │           │ ## 1. 核心设计...       │       │
│              │           └──────────────────────────┘       │
│              │                                              │
│              │  ▸ 工具: read_file  (可折叠卡片)              │
│              ├──────────────────────────────────────────────┤
│              │ 输入框（Ctrl+Enter 发送 / Enter 换行）         │
│              │ [发送] [停止]                                │
└──────────────┴──────────────────────────────────────────────┘
```

### 界面元素说明

- **左侧边栏**：三个 Agent 按钮（点击切换，高亮当前）、会话列表（点击加载历史）、保存/新建按钮
- **顶部工具栏**：当前 Agent 名、模型、后端、Token 估算、压缩状态、设置按钮
- **对话区**：用户消息靠右（浅蓝气泡）、Agent 消息靠左（深色气泡）、时间戳、简易 Markdown（标题/粗体/列表/代码块）、工具调用为可折叠卡片、自动滚动
- **底部**：多行输入、Ctrl+Enter 发送、发送/停止按钮（busy 时可中止）
- **设置页**（顶部"设置"按钮进入）：后端、API 地址/Key/模型、网站、压缩阈值、多 Agent 开关、MCP 服务器 JSON、保存/测试连接
- **权限确认**：删除文件/运行命令等风险操作会弹出窗口，可选「允许一次 / 拒绝 / 永远允许」（白名单持久化）

---

## 四、安全 / Security

- 文件工具沙箱：路径限制在项目目录，防 `../` 穿越和符号链接逃逸
- 危险命令拦截：`rm -rf`、`shutdown` 等被挡
- 上网 SSRF 防护：禁止访问 localhost / 内网 / 元数据服务（含各种 IP 编码绕过）
- API Key 不进入 git（config.json 已 gitignore）
- 高风险操作需确认（「永远允许」写入 `~/.axima/allowlist.json`）

---

## 五、相关仓库 / Related repos

- Axima-Agent（整合）: https://github.com/alanchan-io/Axima-Agent
- Axima-Flux（压缩引擎）: https://github.com/alanchan-io/Axima-Flux
- Axima-RT / axima-rt-*（渲染）: https://github.com/alanchan-io/Axima-RT
