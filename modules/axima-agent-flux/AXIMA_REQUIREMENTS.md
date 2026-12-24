# Axima 系列完整需求文档 / Full Requirements

记录至今所有需求，作为开发依据。最后更新 2026-12-21。

## 一、定位

Axima = 可验证的上下文压缩技术系列。核心壁垒：**确定性压缩**（零模型、零成本、可验证、多轮不漂移）。
对标 Claude Code / DSH，做到「他们有的我们都要有，他们没有的我们也要有」。

## 二、产品形态

1. **单一 EXE**：`release/Axima-GUI.exe`（18MB，windowed，双击不弹终端，自动开浏览器）
2. **安装版**：EXE 可安装（待办）
3. **CLI**：`axima` 命令（WSL/Git Bash）、`axima.cmd`（CMD）、`axima.ps1`（PowerShell）
4. **压缩 MCP**：让 Claude Code / DSH 共用 Axima 压缩

## 三、UI 界面（对标 DSH / Claude 桌面版）

### 已实现
- 深色主题、现代布局（左侧项目栏 + 主对话 + 右侧面板）
- 首启向导：选语言 + 配置 API
- 场景图标 tab（日常/代码/办公，切换自动新对话）
- 输入框**左下角**：`+` 附件 / 权限「允許完全訪問 ▾」/ 工作文件夹
- 输入框**右下角**：模型 ▾ / 思考程度 ▾（都是下拉清单，非循环切换）
- 设置总页：帳號 / API與模型 / 外觀語言 / 壓縮 / 權限 / 模塊測試 / 記憶 / 開發者
- 斜杠命令：`/compact` `/undo` `/new` `/agent` `/model` `/parallel` `/modules` `/moduletest` `/help`
- 多语言（繁中/简中/English）
- 桌面通知、主动提问卡片、并发任务
- 压缩门槛可设（token 数 / 百分比）
- 15 个模块可调用 + 一键自测（15/15 通过）

### 进行中（前端 Agent）
- 项目工作区页面（点项目进入：大输入框 + 右侧 檔案指示/記憶/排程/檔案夾）
- 左右侧栏可折叠
- 文件预览面板（右侧）
- 文件夹路径选择 + Git 分支切换
- 项目右键菜单（置顶/排序/编辑/封存/删除）
- 等待状态显示

### 已完成（本轮）
- 安装器：`installer/Axima-Setup.exe`（29MB，tkinter 向导，装到 %LOCALAPPDATA%\Programs\Axima + 桌面/开始菜单快捷方式）
- 需求文档：本文件
- 吉祥物设计：共 16 个方案（4+6 图标/几何 + 6 动物），等用户选定后做成 PNG/ICO
  - 动物方案：狐狸/黑猫/熊猫/章鱼/企鹅/猫头鹰
  - 用户可自己用其他 AI 生成

### 待办
- 吉祥物定稿（等用户选）
- 语言/插件设定统一在设置页（首启只做初始选择）
- 首启文字去掉「不限 DeepSeek」（用户觉得奇怪）

## 四、数据模型（两层工作区）

- **项目工作区 (project)**：虚拟容器，多个对话 + 记忆 + 档案指示 + 排程 + 文件夹绑定
- **文件工作区 (folder)**：真实 OS 路径，可选路径，Git 分支，AI 读写
- 未绑定文件夹的对话 → 写项目记忆
- 指定文件夹的对话 → 写到该文件夹
- 一个文件夹可有多个对话

存储：`~/.axima/projects/<project>/{meta.json, memory.json, sessions/<agent>/<date>/<title>.json}`
`~/.axima/folders.json`

## 五、API 与模型

- 支持任何 OpenAI 兼容 API（不写死厂商）
- 网址自动识别获取模型列表（`/v1/models` 动态拉取）
- **首启文字不要写「不限 DeepSeek」**（用户觉得奇怪）
- 当前模型列表 38 个（deepseek-v4.1-flash 等）

## 六、Agent 能力（对标）

| 能力 | 状态 |
|---|---|
| 工具循环 + 风险确认 | ✅ |
| 确定性压缩 + 检查点 | ✅ / 部分 |
| 会话迁移（Claude/Codex） | 待办 |
| 成本/TPS 可观测 | 部分 |
| 截图/开应用/输命令（computer use） | 待办 |
| 多模态（图片/文件） | 结构已有 |
| Skills 自沉淀 | ✅ |
| 跨项目记忆 | ✅ |
| 插件系统（可改整个页面） | 部分 |

## 七、测试要求

- 每次大改后完整回归：test_agent(11) + test_p1(9) + test_p2(16) + webui test(24) + Rust(23)
- 用埋点-验证法测试压缩（COMPRESSION_TEST_PROMPTS.md）
- 三 Agent 对比：Claude Code / DSH / Axima
