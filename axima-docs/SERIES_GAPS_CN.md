# Axima 全系列缺口分析（中文版）

> 用户问：「我哋依个系列仲有冇乜嘢缺嘅地方？」
> 本文基于 **GitHub 实测数据**（2026-12-21）+ 全系列 12 个 Agent 模块 + 22 个 RT 模块源码研读。
> 诚实、不粉饰。英文版见 `SERIES_GAPS_EN.md`（完全分开）。
> 模型能力唔算（用户自己拣），只讲计算机/工程层面。

---

## 零、先讲实测数据（事实基础）

我直接用 GitHub API 查咗 11 个主要 repo：

| Repo | CI workflows | Releases | License | Open Issues | Stars | README |
|---|---:|---:|---|---:|---:|---|
| axima-agent | 0 | 0 | 无 | 0 | 0 | ✅ |
| axima-agent-flux | **1** | 0 | **MIT** | 0 | 0 | ✅ |
| axima-agent-wire | 0 | 0 | 无 | 0 | 0 | ✅ |
| axima-agent-mem | 0 | 0 | 无 | 0 | 0 | ✅ |
| axima-agent-kit | 0 | 0 | 无 | 0 | 0 | ✅ |
| axima-agent-evolve | 0 | 0 | 无 | 0 | 0 | ✅ |
| axima-agent-map | 0 | 0 | 无 | 0 | 0 | ✅ |
| axima-agent-guard | 0 | 0 | 无 | 0 | 0 | ✅ |
| axima-agent-bench | 0 | 0 | 无 | 0 | 0 | ✅ |
| axima-agent-spec | 0 | 0 | 无 | 0 | 0 | ✅ |
| Axima-RT | **1** | 0 | 无 | 0 | 1 | ✅ |

**从数据直接睇到嘅四个硬事实**：
1. **11 个 repo 得 2 个有 CI**（flux + RT），其余 9 个完全无自动化质量门禁。
2. **11 个 repo 零 release**——无正式版本发布、无 CHANGELOG、无语义化版本。
3. **11 个 repo 得 1 个有 License**（flux 系 MIT），其余法律上「保留所有权利」——别人唔敢用。
4. **Stars 几乎全 0**（RT 得 1）——系列有技术但无社区认知；Issues 全 0（可能关闭咗，外部反馈无渠道）。

呢啲系**采用层面嘅硬伤**，同代码写得几好无关。

---

## 一、工程基础设施缺口（最影响采用）

### 1. License 缺失（严重度 ★★★★★）
10/11 repo 无 LICENSE 文件。法律上默认「保留所有权利」，即系其他人**无权合法使用/修改/分发**。
**做法**：统一加 MIT（或 Apache-2.0）LICENSE 到每个 repo，README 写明。
**成本**：极低（每个 repo 一个文件）。**收益**：解除采用障碍。**建议第一时间做。**

### 2. CI 覆盖不足（★★★★★）
得 flux + RT 有 CI。其余 9 个模块（wire/mem/kit/evolve/map/guard/bench/agent/spec）无自动化验证。
虽然本地有 `test_all.py`（52 项），但无 CI 就等于「改完唔知有冇坏」。
**做法**：统一 CI workflow 模板，复制到每个 repo（跑该模块 test_*.py）。

### 3. Release / 版本管理缺失（★★★★☆）
11 repo 零 release、无版本号、无 CHANGELOG。用户唔知「边个版本修咗乜」，亦无法锁定稳定版本。
**做法**：语义化版本（v0.x.y）+ tag + release note + CHANGELOG.md。

### 4. Issues 关闭 / 无反馈渠道（★★★★☆）
全 0 open issues。如果系有意关闭（同 DSH 一样），外部用户无处报 bug、提需求。
**做法**：开启 Issues + 提供 discussion / 反馈模板。

### 5. 统一安装体验缺失（★★★★☆）
而家装全系列要手动 clone 多个 repo + 手动加 `sys.path`（模块名带连字符，import 要平铺）。
无 `pip install axima`、无统一 package、无依赖声明（pyproject.toml）。
**做法**：
- 短期：提供 `install.sh` / `install.ps1` 一键 clone + 设 PATH
- 中期：统一 PyPI 包（namespace package `axima.*`），解决连字符目录名问题
- 长期：解耦连字符命名，改用合法包名

---

## 二、质量工程缺口

### 6. 覆盖率门禁（★★★★☆）
有测试但无覆盖率门槛。`test_all.py` 讲 52 项，`overview.md` 讲 80+，数字唔一致——反映测试覆盖无统一度量。
**做法**：`coverage.py` + 按模块设最低覆盖率（如 70%），CI 强制。

### 7. 性能基准 gate（★★★☆☆）
压缩引擎有 benchmark（Compact-Bench 81.6% 数据），但无 CI 性能回归检测。
**做法**：baseline 记录 + 超阈值 fail（对标 DSH benchmark gate）。

### 8. 快照测试缺失（★★★☆☆）
压缩输出靠手工 assert，格式改动无法快速确认。
**注意**：DSH postmortem 教训——快照会把错误固化为预期，需要定期人工复核。
**做法**：golden test + 定期 review。

---

## 三、可靠性缺口

### 9. 进程级崩溃恢复（★★★★☆）
`SessionManager` 有 interrupted 标记 + `--load` 手动恢复；WebUI 无自动恢复。
进程崩咗重启，要用户手动 `--load`，而非自动重建状态。
**做法**：启动时读 `~/.axima/last_state.json` 原子恢复。

### 10. 增量会话存储（★★★☆☆）
`save_session` 每次整文件重写。长会话（几千条消息）I/O 浪费，崩溃时易损坏。
**做法**：append-only JSONL + 定期快照 + 原子写（临时文件 + rename）。

### 11. trace ID 贯穿（★★★☆☆）
Telemetry 记事件，但无 trace ID 串起「一次请求 → 多次模型/工具调用」。
调试复杂 Agent 执行路径困难。
**做法**：`/api/chat` 入口生成 trace_id，透传到所有事件。

---

## 四、生态与架构缺口

### 12. 插件沙箱隔离（★★★★☆）
`PluginMarket` 支持 JSON 声明插件 + 热重载，但只执行内建 action（echo），无第三方代码执行。
要开放第三方插件就要隔离（子进程 / WASM），否则有安全风险。

### 13. 跨语言契约自动验证（★★★☆☆）
`axima-spec` 定义咗 5 份格式契约，但 Python / JS 实现是否满足契约，无自动验证。
**做法**：契约测试（contract test）读 spec 生成测试用例，跑跨模块实现。

### 14. RT 模块与 Agent 生态割裂（★★★☆☆）
22 个 RT 模块系独立 JS 渲染库，同 Agent / 压缩生态无集成。
"压缩即服务" 愿景包含渲染场景嘅上下文管理，但目前两条线无关。
**做法**：RT 场景状态接入压缩/记忆系统（例如场景描述压缩、渲染参数记忆）。

### 15. 模块组合 API 缺失（★★★☆☆）
各模块独立可用，但组合要手工写胶水代码（教程第八部分嘅实战就系手工组合）。
无统一 `AximaClient` / facade 一次初始化所有模块。
**做法**：提供 facade API，一行初始化 + 注入。

### 16. 插件依赖解析（★★☆☆☆）
插件独立 JSON，无 `depends` 字段、无加载顺序/版本解析。生态规模化时需要。

---

## 五、社区与采用缺口

### 17. 行业认知近乎零（★★★★☆）
Stars 几乎全 0，无 benchmark 论文、无采用案例。技术有创新但「无人知」。
**做法**：公开可复现 benchmark（脚本 + 数据）、写技术博客、GitHub Discussions。

### 18. 文档虽全但分散（★★★☆☆）
教程已补（全系列 CN/EN 各 769 行），但分散喺各 repo，无统一文档站。
无 API 参考（自动生成）、无 ADR（架构决策记录）。
**做法**：mkdocs / docsify 文档站 + pdoc 生成 API 参考 + `docs/adr/`。

### 19. benchmark 数据可复现性（★★★☆☆）
81.6% 细节保留系官方数据，但外部无法一行命令复现。
**做法**：`make benchmark` 一键跑 + 公开结果 JSON。

---

## 六、按 ROI 排序嘅建议执行顺序

| 优先级 | 项目 | 成本 | 收益 |
|---|---|---|---|
| 1 | 加 MIT License 到 10 个 repo | 极低 | 解除采用障碍 |
| 2 | 统一 CI 到 9 个 repo | 低 | 质量门禁 |
| 3 | Release + CHANGELOG | 低 | 版本可追踪 |
| 4 | 开启 Issues + 文档站 | 低 | 社区入口 |
| 5 | 统一安装脚本 | 中 | 降低门槛 |
| 6 | 崩溃恢复 + 增量存储 | 中 | 用户体感 |
| 7 | 覆盖率门禁 + 性能 gate | 中 | 防回归 |
| 8 | trace ID + facade API | 中 | 可观测/易用 |
| 9 | 插件沙箱 + 跨语言契约测试 | 高 | 生态基础 |
| 10 | RT 与 Agent 集成 | 高 | 系列闭环 |

---

## 七、结论（诚实）

Axima 系列嘅**技术底子唔差**：
- 压缩有真创新（可验证、零成本、CJK 准）
- 12 个 Agent 模块 + 22 个 RT 模块覆盖面广
- 教程已补齐（全系列 CN/EN）

但**「工程外围」明显不足**：License/CI/Release/Issues 呢啲「唔写代码但好重要」嘅嘢几乎全缺。
呢啲系**采用门槛**，唔系技术深度问题——补咗就可以由「技术项目」变成「可用产品」。

> 最值得先做嘅系**第 1-4 项**（License / CI / Release / Issues），成本低、收益高，而且全部可以自动化批量完成。
