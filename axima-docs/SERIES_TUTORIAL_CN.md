# Axima 全系列完整教程（中文版）

> 覆盖 **整个 Axima 系列**：1 个核心技术 + 12 个 Agent 模块 + 22 个 RT 渲染模块。
> 从零开始、step-by-step，每个模块都有可复制运行的示例。
> 英文版见 `SERIES_TUTORIAL_EN.md`（完全分开，不采用逐行对照）。
> 日期 2026-12-21。

---

## 目录

- [第一部分：认识全系列](#第一部分认识全系列)
- [第二部分：快速开始](#第二部分快速开始)
- [第三部分：统一 CLI](#第三部分统一-cli)
- [第四部分：AI 底座四模块](#第四部分ai-底座四模块)
- [第五部分：核心能力五模块](#第五部分核心能力五模块)
- [第六部分：规格与孵化](#第六部分规格与孵化)
- [第七部分：RT 渲染模块（22 个）](#第七部分rt-渲染模块22-个)
- [第八部分：模块组合实战](#第八部分模块组合实战)
- [第九部分：安装部署与测试](#第九部分安装部署与测试)
- [第十部分：常见问题](#第十部分常见问题)

---

# 第一部分：认识全系列

## 1.1 系列全景

Axima 是「**可验证上下文压缩技术栈 + Agent 生态 + WebGPU 混合渲染引擎**」。

```
Axima 系列
├── 核心技术（1）
│   └── Axima-Flux       可验证确定性压缩引擎
├── Agent 技术（12）
│   ├── AI 底座：wire / mem / kit / evolve
│   ├── 核心能力：flux(map) / guard / bench / agent
│   └── 规格孵化：spec / term / sim / lab / docs
└── 渲染技术（22 + 主仓库）
    └── Axima-RT (Axima-RT) — WebGPU 混合光栅+路径追踪
```

## 1.2 模块一览表

| 模块 | 定位 | 关键能力 |
|---|---|---|
| **Axima-Flux** | 压缩引擎 | 评分竞争+双通道+去重+撤销检测，零模型零成本 |
| **Axima-SPEC** | 规格书 | 5 份纯文档，定义跨语言行为契约 |
| **Axima-Agent** | 主 Agent | 三场景独立 workflow/rules、工具循环、WebUI |
| **Axima-KIT** | 工具积木 | 工具注册表、SSRF 防护、MCP 插槽 |
| **Axima-WIRE** | 模型封装 | 格式差异、串流解析、重试退避、速率限制 |
| **Axima-GUARD** | 安全容错 | 影子 Git、三级权限、沙箱、Fuzzy Patch |
| **Axima-MEM** | 长期记忆 | SQLite 跨项目记忆、语义检索、JSON 备份 |
| **Axima-MAP** | 代码理解 | AST、Repo Map、混合检索、LSP 桥接 |
| **Axima-EVOLVE** | 自动进化 | Skill 自沉淀、成功率追踪、淘汰失效 |
| **Axima-BENCH** | 可重放评测 | Trace Replay、Token/正确率、TDD 闭环 |
| **Axima-TERM** | CLI 视觉 | Diff 对照、串流打印、进度显示 |
| **Axima-SIM** | 数值模拟 | 物理沙盒、粒子、算法可视化 |
| **Axima-LAB** | 实验孵化 | 新技术原型 |
| **Axima-DOCS** | 系列文档 | 总览、报告、RFC |
| **Axima-RT \*** | 渲染 | 22 个 WebGPU 渲染模块 |

## 1.3 设计原则

1. **零重依赖**：核心用标准库，可选依赖按需加载
2. **可验证**：每个技术都有测试与评测支撑
3. **本地优先**：支持本地 Ollama 与付费 API
4. **模块化**：各模块独立可用，Agent 层整合

---

# 第二部分：快速开始

## 2.1 获取代码

```bash
# 主仓库（整合全部技术）
git clone https://github.com/alanchan-io/Axima-Agent.git

# 或只用压缩引擎
git clone https://github.com/alanchan-io/axima-agent-flux.git

# 渲染引擎
git clone https://github.com/alanchan-io/Axima-RT.git
```

## 2.2 环境要求

- Python 3.10+（推荐 3.12）
- 可选：Rust（编译压缩引擎）、Ollama（本地模型）、Node.js（RT 模块）

检查：

```bash
python --version
```

## 2.3 按目标选路径

| 你想做什么 | 从哪开始 |
|---|---|
| 压缩长对话、省 token | Axima-Flux（第四/五部分 flux） |
| 要一个能干活的 Agent | Axima-Agent + WebUI（第三部分） |
| 让 Agent 懂你的代码库 | Axima-MAP（第五部分） |
| 让 Agent 记住跨项目经验 | Axima-MEM（第四部分） |
| 做 3D 渲染 | Axima-RT（第七部分） |
| 验证压缩真的有效 | Axima-BENCH（第五部分） |

## 2.4 重要：模块导入方式（必读）

各模块目录名带连字符（如 `axima-mem`），**不是合法 Python 包名**。源码内部使用「平铺导入」
（`from memory import MemoryStore`），需要先把模块目录加入 `sys.path`：

```python
import sys
sys.path.insert(0, "/path/to/axima/axima-mem")
from memory import MemoryStore
```

注意：`axima-map/README.md` 写的 `from axima_map import ...` 需要目录改名为下划线
或做符号链接才能直接用；按测试文件的方式平铺导入最稳妥。统一 CLI（`axima_cli.py`）
已在顶部把所有模块路径加入 `sys.path`，所以通过 `axima` 命令调用无需手动处理。

---

# 第三部分：统一 CLI

## 3.1 安装启动器

启动器在 `~/.local/bin/`（Bash / CMD / PowerShell 三种）：

```bash
export PATH="$HOME/.local/bin:$PATH"
axima --help
```

## 3.2 八个命令总览

```bash
axima agent       # 启动 Agent
axima web         # 上网 fetch / search
axima skill       # Skill 管理
axima mem         # 跨项目记忆
axima compress    # 上下文压缩
axima bench       # 评测
axima tool        # 工具列表 / MCP
axima gui         # 图形界面
```

## 3.3 逐项用法

### agent

```bash
axima agent coding     # 代码助手
axima agent daily      # 日常助手
axima agent office     # 办公助手
```

进入后直接输入消息。特殊命令：`save` / `stats` / `scenario daily|coding|office` / `quit`。

### web

```bash
axima web fetch https://example.com
axima web search "Rust B+ tree"
```

### skill

```bash
axima skill list      # 列出
axima skill add       # 添加
axima skill match     # 匹配
axima skill stats     # 统计
```

### mem

```bash
axima mem add "用户偏好用 Rust"
axima mem search "Rust"
axima mem list
axima mem stats
```

### compress

```bash
echo "我们决定用Rust。待办：测试。事实：X。" | axima compress
```

输出：

```
[决定] 我们决定用Rust
[待办] 待办：测试
[事实] 事实：X
```

压缩文件：

```bash
python axima_cli.py compress --file conversation.txt
```

### bench

```bash
axima bench --file prompts.txt
```

### tool

```bash
axima tool list
```

### gui

```bash
axima gui
```

Windows 双击 `release/axima.exe` 或安装 `installer/Axima-Setup.exe` 也可。

---

# 第四部分：AI 底座四模块

## 4.1 Axima-WIRE（模型 API 统一封装）

**定位**：统一本地 Ollama 与 OpenAI 兼容 API，处理格式差异、串流、重试、限流。

**模块**：`provider.py`（统一调用）、`retry.py`（退避重试）、`scheduler.py`（尖离峰排程）、`stream.py`（串流解析）。

**用法**：

```python
from provider import chat
from config import load_config

cfg = load_config()
reply = chat(cfg, [
    {"role": "system", "content": "你是助手"},
    {"role": "user", "content": "你好"},
], num_predict=1024, temperature=0.3)
print(reply)
```

**配置**：`backend: "api"`（云端）或 `"ollama"`（本地）。

**协作**：被 Agent、KIT 调用，是所有模型调用的统一出口。

**测试**：`python test_wire.py`

## 4.2 Axima-MEM（跨项目长期记忆）

**定位**：把记忆从单次对话抽离，用 SQLite 长期保存跨项目的踩坑经验、架构决策、个人习惯。

**模块**：`memory.py`（MemoryStore）、`retriever.py`（MemoryRetriever）、`exporter.py`（导入导出）。

**数据模型**：`id, category, project, content, tags, created_at, accessed_at, access_count`
- `category` ∈ `pitfall | decision | habit | note`
- 检索覆盖 `content + tags + project`，命中刷新 `accessed_at` 并递增 `access_count`

**用法**：

```python
from memory import MemoryStore
from retriever import MemoryRetriever
from exporter import export_json, import_json

store = MemoryStore()  # 默认 ~/.axima/mem.db
store.add("pitfall", "Windows 路径用正斜杠", project="axima", tags=["windows", "path"])

text = MemoryRetriever(store).retrieve_for_task("处理 Windows 路径", max_chars=1500)
# 把 text 注入 prompt

export_json(store, "backup.json")
import_json(MemoryStore("/new/path/mem.db"), "backup.json")
```

**配置**：默认 `~/.axima/mem.db`，路径可配置。

**协作**：Agent 通过它获取跨项目记忆；与 axima-flux 的分层记忆互补。

**测试**：`py test_mem.py`（用临时数据库，不污染真实数据）

## 4.3 Axima-KIT（工具积木 + MCP 插槽）

**定位**：标准化工具积木、工具注册表、SSRF 防护、并发调度。

**模块**：`tools.py`（内置工具）、`registry.py`（工具注册表）、`mcp_adapter.py`（MCP 插槽）、`web.py`（上网）。

**用法**：

```python
from tools import read_file, write_file
from registry import ToolRegistry

reg = ToolRegistry()
reg.register("read_file", read_file)
print(reg.discover())
```

**内置工具**：`read_file` `write_file` `append_file` `list_dir` `search_files` `run_command` `web_fetch` `web_search` `web_note` `web_api`

**协作**：Agent 的工具来源；GUARD 对工具调用做权限检查。

**测试**：`py test_kit.py` / `py test_web.py`

## 4.4 Axima-EVOLVE（Skill 自创建）

**定位**：AI 自动进化，从成功轨迹沉淀可复用 Skill，自动匹配复用并淘汰失效。

**核心闭环**：

```
遇到场景 → 执行工作流 → 成功 → 沉淀为 SKILL.md
        → 下次相似场景 → 自动匹配复用 → 追踪成功率 → 淘汰失效
```

**用法**：

```python
from engine import EvolutionEngine

e = EvolutionEngine()  # 默认 ~/.axima/skills

# 成功后沉淀技能
e.distill("修复 Python import 错误",
          ["读报错", "搜索模块", "修正路径", "测试"],
          ["read_file", "search_files", "run_command"])

# 下次相似场景自动匹配
skill = e.match("代码报 ModuleNotFoundError")
if skill:
    print(skill.steps)  # 直接复用

# 追踪效果 / 淘汰
e.record_outcome(skill.name, success=True)
e.prune()
```

**Skill 格式**：SKILL.md 用 YAML frontmatter + Markdown，兼容 Claude Code skill 风格。

**测试**：`py test_evolve.py`（8 tests）

---

# 第五部分：核心能力五模块

## 5.1 Axima-Flux（压缩引擎，核心技术）

**定位**：可验证零模型上下文压缩。评分竞争 + 双通道保留 + 去重 + 撤销检测，Compact-Bench 官方数据 81.6% 细节保留。

**两个版本**：
- Rust 引擎（原仓库 Axima-Flux）：`cargo build --release`
- Python 封装（context-compress）：`from py_compress import compress`

**Python 用法**：

```python
from py_compress import compress

messages = [
    {"role": "user", "content": "我们决定用 Rust 重写压缩核心。"},
    {"role": "assistant", "content": "好的，我会先读现有代码。"},
    # ... 更多消息
]
result = compress(messages, max_sentences=20)
print(result["summary"])       # [决定]/[待办]/[事实] 结构化摘要
print(result["dropped_count"]) # 可验证报告
```

**Rust 用法**：

```bash
cargo build --release
axima-flux compress <file>
```

**接入方式**（四种，详见 HOW_TO_USE.md）：Rust 库 / CLI / Python / MCP 服务。

**子系统**：`layered_memory.py`（分层记忆）、`prompt_cache.py`（前缀缓存对齐）、`tool_pruning.py`（工具输出蒸馏）。

**测试**：`cargo test --release`（23 tests）+ `python test_flux.py`

## 5.2 Axima-MAP（代码理解层）

**定位**：让 Agent 看懂代码「结构」而不只搜「文字」。

**模块**：`ast_index.py`（AST 索引）、`repo_map.py`（仓库地图）、`hybrid_search.py`（混合检索）、`lsp_bridge.py`（LSP 桥接）。

**用法**：

```python
from axima_map import ASTIndex, RepoMap, HybridSearch, LSPBridge

# AST：谁调用了 login
idx = ASTIndex(); idx.index_repo("myproject")
print(idx.get_function("login"))
print(idx.get_callers("helper"))

# 仓库地图：挑最相关的文件
rm = RepoMap().build("myproject")
print(rm.top_files("login retry", k=3))

# 混合检索：BM25 + bigram Jaccard
hs = HybridSearch().index(["def login(): retry ...", "def render(): ..."])
print(hs.search("login retry", top_k=2, alpha=0.6))

# LSP：未配置 server 时安全降级
print(LSPBridge().diagnostics("a.py").status)  # "unavailable"
```

**设计原则**：零重依赖（tree-sitter/LSP 可选降级）、结构优先、语义可替换（bigram Jaccard 可换 embedding）。

**测试**：`python test_map.py`

## 5.3 Axima-GUARD（安全容错层）

**定位**：让 Agent 敢动工具又不炸项目。影子 Git 检查点、三级权限沙箱、Fuzzy Patch。

**模块**：
- `shadow_git.py`：隐藏 Git 仓库（`.axima-shadow-git`）检查点，不碰用户真实 `.git`
- `permissions.py`：三级权限 `READ_ONLY` / `SAFE_WRITE` / `HIGH_RISK`
- `fuzzy_patch.py`：对空白/换行/缩排差异容错，唯一匹配才替换

**用法**：

```python
from shadow_git import ShadowGit
from permissions import PermissionGuard, HIGH_RISK
from fuzzy_patch import FuzzyPatcher

# 1) 影子 Git 检查点
sg = ShadowGit(); sg.init("/path/to/project")
cid = sg.checkpoint("before refactor")
sg.restore(cid)                       # 精准还原

# 2) 权限检查
g = PermissionGuard()
g.classify("read_file", {"path": "a.txt"})        # -> READ_ONLY
g.check("shell", {"command": "rm -rf /"})         # -> (False, reason) 被拦截
g.check("shell", {"command": "rm -rf /"},
        mode=HIGH_RISK, confirm=True)              # 显式确认后允许
g.execute("python -c '...'", timeout=5)           # 超时强制中断

# 3) 模糊修补
new, info = FuzzyPatcher().apply(original, search, replace)
if not info["ok"]:
    print(info["error"], info["message"])
```

**测试**：`python test_guard.py`（临时目录，不污染真实项目）

## 5.4 Axima-BENCH（可重放评测）

**定位**：用可重放轨迹验证压缩/推理真的有效，Token/正确率基准，TDD 闭环。

**模块**：`eval_harness.py`（评测框架）、`trace.py`（轨迹记录/回放）、`tdd_loop.py`（TDD 闭环）。

**用法**：

```python
from trace import TraceRecorder

rec = TraceRecorder()
rec.record_call(model="m", messages=[...], response="...", tokens_in=100, tokens_out=50)
rec.save("trace.json")
# 从磁盘恢复并统计 / replay
```

**评测**：`axima bench --file prompts.txt`

**测试**：`python test_bench.py`

## 5.5 Axima-Agent（主 Agent，整合层）

**定位**：整合上述所有模块，三场景独立 workflow/rules，工具循环、MCP、压缩、WebUI。

**模块**：`plan_act.py`（Plan-Act DAG）、`model_router.py`（模型路由）、`hooks.py`（Hook）。

**三场景**：`daily`（日常）/ `coding`（代码）/ `office`（办公），各自独立 system prompt、工作流、规则（见 `agents/` 目录）。

**WebUI**：`python webui/axima-webui.py`，三步向导、执行时间线、思考折叠、键盘导航、插件市场、遥测。

**CLI 启动**：

```bash
axima agent coding
# 或 WebUI
python webui/axima-webui.py
# 或托盘常驻
python webui/axima_tray.py
```

---

# 第六部分：规格与孵化

## 6.1 Axima-SPEC（规格书）

5 份纯文档，定义跨语言行为契约：

- `compression-format.md` — 压缩格式
- `memory-record.md` — 记忆记录
- `skill-format.md` — Skill 格式
- `task-state-card.md` — 任务状态卡
- `tool-call-format.md` — 工具调用格式

**用法**：作为实现各模块时的契约参考，零代码。

## 6.2 Axima-TERM（CLI 视觉）

**定位**：CLI 视觉与手感共用库：Diff 对照、串流打印、进度显示、主题。

**模块**：`prompt.py` / `render.py` / `theme.py`

**测试**：`python test_term.py`

## 6.3 Axima-SIM（数值模拟）

**定位**：物理与数值模拟沙盒：粒子、力学、算法可视化。

**模块**：`mechanics.py` / `particles.py` / `algorithm_viz.py`

**用法示例**：

```python
from particles import ParticleSystem
ps = ParticleSystem()
ps.step(dt=0.016)
```

**测试**：`python test_sim.py`

## 6.4 Axima-LAB（实验孵化）

**定位**：新技术原型孵化场，目录含 `experiments/` / `graduated/` / `ideas/`。

## 6.5 Axima-DOCS（系列文档）

**定位**：系列总文件与技术志，含 `overview.md` / `reports/` / `rfc/` / 本教程。

---

# 第七部分：RT 渲染模块（22 个）

## 7.1 Axima-RT 主仓库

**定位**：零依赖 WebGPU 混合光栅+路径追踪 3D 渲染库（Axima-RT）。

```bash
git clone https://github.com/alanchan-io/Axima-RT.git
```

## 7.2 22 个模块清单

| 模块 | 功能 |
|---|---|
| axima-rt-bvh | BVH 加速结构 |
| axima-rt-pathtracer | 路径追踪器 |
| axima-rt-hybrid-renderer | 混合光栅+光追 |
| axima-rt-blue-noise | 蓝噪声采样 |
| axima-rt-dual-mode-textures | 双模纹理 |
| axima-rt-fft-ocean | FFT 海洋模拟 |
| axima-rt-gpu-contract | GPU 资源契约 |
| axima-rt-hdri-environment | HDRI 环境光 |
| axima-rt-heterogeneous-fog | 异质雾 |
| axima-rt-ibl-prefilter | IBL 预滤波 |
| axima-rt-light-cdf | 光源 CDF 采样 |
| axima-rt-postfx | 后处理效果 |
| axima-rt-procedural-builders | 程序化构建器 |
| axima-rt-procedural-geometry | 程序化几何 |
| axima-rt-procedural-materials | 程序化材质 |
| axima-rt-scene-tools | 场景工具 |
| axima-rt-single-file-bundler | 单文件打包器 |
| axima-rt-temporal-reprojection | 时域重投影 |
| axima-rt-texture-atlas | 纹理图集 |
| axima-rt-catmull-clark | Catmull-Clark 细分 |
| axima-rt-atrous-denoiser | À-Trous 降噪 |
| axima-rt-asset-io | 资产 IO |

## 7.3 通用用法

RT 模块均为 **JavaScript ES Modules，零外部依赖**，用 Node.js 跑测试：

```bash
node tests/smoke.mjs
```

以 `axima-rt-asset-io` 为例：

```javascript
import { parseGLB, exportGLB } from './src/importers/glb_loader.js';
// 解析 GLB / load GLB
const scene = parseGLB(buffer);
```

模块间可组合：程序化几何 → 材质 → BVH → 路径追踪 → 降噪 → 后处理 → 单文件打包。

## 7.4 各模块详细 API

每个模块 README 有完整 API（技术栈/内容/适用场景/优缺点/快速开始）。22 份 README 汇总在 `axima-rt-facts/all_facts.txt`。

---

# 第八部分：模块组合实战

## 8.1 实战一：懂代码的 Agent

组合 **AGENT + MAP + MEM + GUARD**：

```python
# 1. 用 MAP 理解代码库
from axima_map import RepoMap
files = RepoMap().build("myproject").top_files("login retry", k=5)

# 2. 用 MEM 取跨项目经验
from axima_mem import MemoryStore, MemoryRetriever
hints = MemoryRetriever(MemoryStore()).retrieve_for_task("login retry")

# 3. 用 GUARD 做安全检查点
from axima_guard import ShadowGit
sg = ShadowGit(); sg.init("myproject")
cid = sg.checkpoint("before agent edit")

# 4. 让 Agent 干活（WebUI 或 CLI）
axima agent coding
```

## 8.2 实战二：验证压缩效果

组合 **FLUX + BENCH**：

```bash
# 1. 用 FLUX 压缩
echo "长对话内容..." | axima compress > compressed.txt

# 2. 用 BENCH 验证
axima bench --file prompts.txt
```

## 8.3 实战三：Skill 自沉淀

组合 **AGENT + EVOLVE + MEM**：

```python
from evolve import EvolutionEngine
e = EvolutionEngine()
e.distill("修 import 错误", ["读报错", "搜索", "修正", "测试"],
          ["read_file", "search_files", "run_command"])
skill = e.match("ModuleNotFoundError")
```

## 8.4 实战四：3D 渲染管线

组合多个 RT 模块：`procedural-geometry` → `procedural-materials` → `bvh` → `pathtracer` → `atrous-denoiser` → `postfx` → `single-file-bundler`。

---

# 第九部分：安装部署与测试

## 9.1 全模块测试

```bash
cd axima
py test_all.py    # 全模块集成测试（52 项）
```

## 9.2 各模块测试入口

```bash
python test_wire.py     # wire
py test_mem.py          # mem
py test_kit.py          # kit
py test_evolve.py       # evolve
python test_flux.py     # flux
python test_map.py      # map
python test_guard.py    # guard
python test_bench.py    # bench
python test_term.py     # term
python test_sim.py      # sim
```

## 9.3 压缩引擎测试

```bash
cd context-compress
cargo test --release    # Rust 23 tests
```

## 9.4 CI

`.github/workflows/ci.yml` 自动跑：Python 语法 + 系统工程自检 + 会话格式 + webui API + agent 核心 + Rust。

## 9.5 部署

```bash
# 单一 EXE（Windows）
release/axima.exe

# 安装包
installer/Axima-Setup.exe

# WebUI
python webui/axima-webui.py

# 托盘常驻
python webui/axima_tray.py
```

---

# 第十部分：常见问题

### Q1：`axima` 命令找不到
```bash
export PATH="$HOME/.local/bin:$PATH"
```

### Q2：Ollama 连接失败
```bash
ollama serve
```
或配置改 `backend: "api"`。

### Q3：测试失败
涉及真实模型的测试（test_scenarios/test_agents）需先启动 Ollama；其他测试不需要。

### Q4：模块 import 失败
确认 `axima_cli.py` 已把各模块路径加入 `sys.path`（顶部 for 循环）。

### Q5：WebUI 打不开
换端口：`AXIMA_WEBUI_PORT=9000 python webui/axima-webui.py`

### Q6：想深入某个模块
看该模块 README；RT 模块看 `axima-rt-facts/all_facts.txt`；规格看 `axima-spec/`。

---

## 附录：模块速查命令

```bash
# 总入口
axima --help

# 压缩
echo "..." | axima compress

# 记忆
axima mem add "..." && axima mem search "..."

# Skill
axima skill list

# 评测
axima bench --file prompts.txt

# 全测试
cd axima && py test_all.py
```

---

**英文版见 `SERIES_TUTORIAL_EN.md`（完全独立的英文文档）。**
