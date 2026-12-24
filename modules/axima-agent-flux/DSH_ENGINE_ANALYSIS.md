# DeepSeek Harness (DSH) Agent 引擎架构分析

> 面向 Axima 的只读研究。目标：拆解 DSH 的 Agent 引擎分层与压缩机制，找出值得借鉴的设计。
>
> 来源：`github.com/deepseek-ai/deepseek-harness`（master，2026-12-21，~298k stars），通过 `gh api` 读取
> `docs/architecture.zh.md`、`docs/subsystems/*`、`packages/*/README.zh.md` 及源码地图。
> 项目定位：**"Everything is a Plugin"**，底层由 Cordis 驱动。

---

## 1. DSH 引擎架构总览（分层）

DSH 不是"一个带工具的 Agent"，而是**一棵可替换的插件树**。核心信条：

- 没有特权内核：模型适配器、工具注册表、会话日志、agent loop 本身都是插件，各自可从配置替换。
- 插件向共享上下文贡献**服务（ctx.*）+ 类型化事件 + 可逆副作用**；插件卸载时注册自动撤销。
- 能力以 **seam** 组织：Service Definition（接口）/ Service Provider（实现）/ Consumer（通常是面向模型的工具）。

### 五层结构

```
┌─ L5 应用层 ──────────────────────────────────────────────────────┐
│ apps/cli（dsh --profile）、apps/desktop（Electron）、             │
│ client/（Web GUI 浏览器半侧）、host/（Web 宿主服务）、            │
│ sdk/ + acp/（进程外 JSON-RPC / 自动化协议）                     │
└──────────────────────────────────────────────────────────────────┘
┌─ L4 组合/启动层 ─────────────────────────────────────────────────┐
│ profile（Harness home 中的具名组装）+ bundle（dsh-base 等有序    │
│ patch 层）。最终配置树决定 HMR；任何条目都可被用户 patch 替换。  │
│ 关键：应用 = profile + 有序 patch，而非另一个可执行文件或内联树 │
└──────────────────────────────────────────────────────────────────┘
┌─ L3 主干层 core/ ────────────────────────────────────────────────┐
│ scope  → session / session-data / session-store（仅追加日志）    │
│ system-prompt（有序段 + 工具 schema + systemUpdates）            │
│ tools（作用域注册表 + 带把关执行流水线）                         │
│ agent（公开句柄 + 实时注册表 + agent/* 事件）                     │
│ agent-loop（默认驱动器：ReactLoop，可替换）                       │
└──────────────────────────────────────────────────────────────────┘
┌─ L2 能力 seam 层（60+ 包）───────────────────────────────────────┐
│ 模型: llm/*（抽象 + 适配器）、token-meter                         │
│ 执行: shell/、subprocess/、terminal/、sandbox/、fs/、ssh/         │
│ 上下文: context/（@file、AGENTS.md、时间、工作目录、会话引用）    │
│ 压缩: compaction/*（SD + basic + pruner + image-offload + /compact）│
│ 控制: goal/、plan/、todo/、schedule/、jobs/、subagent/、team/      │
│ 交互: interaction/（命令、审批、权限预设、ask_user）、guard/       │
│ 产出: deliverables/、document/（Office）、attachment/             │
│ 扩展: skill/、mcp/、extensions/（运行时自修改）、preset/、bundle/  │
└──────────────────────────────────────────────────────────────────┘
┌─ L1 基座 ────────────────────────────────────────────────────────┐
│ Cordis：插件上下文、服务注册、类型化事件、可逆副作用、HMR        │
└──────────────────────────────────────────────────────────────────┘
```

### 三类事件（扩展点的骨架）

| 域 | 事件 | 持久化 | 用途 |
|---|---|---|---|
| 会话事件 | `turn/*`、`step/*`、`system/message`、`user/message`、`assistant/message`、`tool/*`、`compaction/*` | ✅ 追加到日志 | **模型可见即已记录**：任何请求都能从日志重建 |
| Agent 事件 | `agent/pre-step`、`agent/request`、`agent/assistant-stream`、`agent/turn-stopping` 等 | ❌ 实时 | 观察/拦截进行中的工作；waterfall 事件须 `next()` 委托 |
| 能力事件 | `fs/*`、`tools/*`、`llm/stream`、`compaction/summary-error` 等 | ❌ 实时 | 无导入循环地给 seam 附加策略/适配器 |

### 轮次（turn）/ 步骤（step）模型

- **step** = 一次模型请求 + 它调用的工具；**turn** = 零到多个 step（领取首条输入时打开，不再欠工作时关闭）。
- 关键 waterfall 拦截点：`agent/pre-step`（接纳/改写/拒绝已领取消息）、`agent/request`（调控制参数）、`llm/stream`、`tools/pre-execute`/`execute`/`post-execute`；`agent/turn-stopping` 是 serial 事件，可停止轮次。
- **模型选择 / ToolStep 在组装前冻结**，重试保留二者；失败步骤会为尚无结果的工具调用记录 `TOOL_OUTCOME_UNKNOWN` / `TOOL_NOT_STARTED`，保证后续历史工具配对完整。
- 工具执行：独占调用形成屏障，并行安全调用用有界滚动池，`maxParallelToolCalls` 默认 10（volatile，可热改）。
- **没有内置轮次预算**——防跑飞靠 `agent/turn-stopping` 扩展点做取消（对比 Axima 写死的 5 轮）。

---

## 2. 关键包摘要 + 关键设计

> 说明：DSH **没有**独立的 `prompt` / `tool` 包——提示词在 `core/system-prompt`，工具在 `core/tools` + 各 `tool-*`。

### 2.1 core/agent-loop — Agent 默认驱动器
- **做什么**：通过 `ctx.agents.create/resume` 创建或恢复会话，驱动"调模型 → 流式 → 执行工具 → 重复"的轮次/步骤状态机；每个可观察效果都通过会话事件与 `agent/*` 发生。
- **关键设计**：
  - 请求头（request header）与适配器默认值分离：步骤前 `agent.model.current()` 冻结 provider/model/推理强度；header 变化触发 `developer/message`，同一序列内内容未变则继承最新 header。
  - **请求深冻结**：派生消息首次进入请求时深冻结并缓存证明，仅复用完全冻结的对象；保留取消信号可变性。
  - 运行时上下文用 `<system-reminder>` 包装的 user 消息，结构化 `source.sections` 比较，避免"文案变了就刷新"；文本转义结束标签（格式约定，非安全边界）。
  - 创建/恢复共用**受回滚保护的初始化**，setup / commit / listener 失败或 dispose 都会回滚；teardown 精确绑定到进入的对象（陈旧 disposer 无法删新对象）。
  - 工具并发：独占调用屏障 + 有界滚动池，模型顺序的结果保序。

### 2.2 core/system-prompt — 提示词组装
- **做什么**：有序段（`PromptSection`，按 `order` 升序、同名最近作用域覆盖）+ 工具 schema + `{{variable}}` 插值 + `systemUpdates()` 增量写入。
- **关键设计**：
  - `systemUpdates()` 把捕获的段与 Session **已提交**状态比较：普通段 → 追加；重建 → 清空后续系统节点并用完整提示词替换头节点。**压缩后下一次模型尝试会强制完整重建头节点**——这是压缩与提示词的契约点。
  - `complete: true` 段可把整份提示词声明为单一来源（仍跑 waterfall 让工具/变量参与）。
  - `PromptContext`（动态上下文）以**持久 user 角色快照**进入历史，因此可回放、可压缩；`required: true` 在抑制可选运行时上下文时保留。

### 2.3 core/tools — 工具注册表与执行流水线
- 作用域化注册表；`ToolProviderResult.schemas` 是本轮模型可见 schema；`knownNames` 区分"配置名拼错"与"有意隐藏"。
- `ctx.tools.execute()` 走 `pre-execute → execute → post-execute` waterfall，内置根注册表保序 + 独占屏障 + 有界批次执行。
- 工具名变化时按 `developer/message` 进历史（与 header 关联）。

### 2.4 context/ — 模型可见上下文（不定义工具）
- `agent-instructions`：加载 `AGENTS.md`/`CLAUDE.md`，编辑后刷新。
- `session-reference`：引用其他会话的**有界只读快照**（提及 URI + 快照语义 + 稳定错误分类）。
- `file-reference`：`@file` 提及 + 路径补全（宿主 UI 共用语法）。
- `time-context` / `latest-reminder` / `tmux-context` / `working-directory-context`：时间、时区、tmux 位置、工作目录。
- **关键设计**：工作区指令与会话引用以 user 消息进入历史 → 与其他内容一样持久、可回放、**可压缩**。

### 2.5 goal/ — 目标管理
- 每会话**一个**持久目标（`ctx.goals`）：create/edit/pause/resume/complete/block/clear，通过持久 `goal/change` 事件。
- `tool-goal` 暴露 `get_goal`/`create_goal`/`update_goal`；`command-goal` 提供 `/goal`（不消耗模型轮次）。
- `goal-round-driver` **单独启用**才能把进行中的目标变成连续 Round。
- **关键设计**：目标只记录完成状态、**不调度工作**——调度与状态解耦。

### 2.6 guard/ — 循环卫生（注意：不是权限系统！）
- `repeat-tool-reminder`：模型重复完全相同的工具调用时提醒其改变方法或结束（防卡循环浪费 token）。
- `timeout-policy`：为声明限时的工具调用设上限，返回清晰超时错误而非拖死会话。
- **权限/审批在 `interaction/`**：`user-approval`（一次性 allow/deny，默认拒绝）、`permission-presets`（沙箱模式 + 审批策略打包成用户可见选择器）、`user-questions` + `tool-ask-user`（agent 可暂停提问）、`commands`、`action-cards`。
- **对比 Axima**：axima-guard（白名单 + 确认）对应 DSH 的 `interaction/user-approval + permission-presets`；DSH 的 `guard` 是 Axima 缺失的"循环卫生"层。

### 2.7 fs/ — 文件系统
- seam 拆分：`ctx.fs` 接口 + `fs-local`/`fs-sandbox`/`fs-exec-host` 三种可换后端 + `fs-observation-policy`（**编辑前读取**，通过 `fs/*` 事件防护变更）+ `tool-fs`（read/read_image/write/edit/apply_patch）+ `tool-fs-search`（打包 ripgrep 的 glob/grep）+ `fs-patch`（Codex 风格补丁解析）。
- **关键设计**：
  - 策略是插件不是工具注入的服务：移除策略 = 裸提供方的无条件变更，工具不受影响。
  - 沙箱模式围栏 + 编辑前读取门禁可组合。
  - **文件 I/O 有意不设超时**（超时只会杀掉 OS 仍会完成的工作，取消只是系统调用边界的尽力而为信号）。

### 2.8 document/ — Office 文档
- `office-kit`：把已授权 Office 字节转 PDF/PNG/转换文件/重算工作簿，共享 LibreOffice kit（有界队列 + 缓存；原生引擎优先，其余 WASM）。
- `tool-document`：`document_render`/`document_convert`/`document_recalculate`（需先加载 Office skill）。
- 消费者负责源文件授权与展示（职责分离）。

### 2.9 deliverables/ — 交付物
- `tool-present`：模型用 `present` 工具把已有文件声明为最终交付物。
- `workspace-changes`：用 git 工作树快照 + 整文件捕获记录每个顶层轮次改动的文件与行数，提供逐文件 diff。
- `deliverable-file-references`：向 `ctx.systemPrompt` 注册文件链接与交付指导。
- **关键设计**：全部是**仅客户端读取的持久 Session 事件**；Web 插件在轮末渲染成卡片。命令生命周期不进模型历史。

### 2.10 compaction/ — 压缩（见第 3 节深度展开）
- 5 个子包：`compaction`（SD）、`compaction-basic`（默认后端）、`compaction-tool-result-pruner`、`compaction-image-offload`、`command-compact`。

---

## 3. 重点：compaction 机制深度拆解

### 3.1 定位：压缩是一个**可选能力 seam**，不属于 agent loop 主干

```
Service Definition: dsh-compaction (ctx.compaction)  —— 动词作用于 agent 的所有 Session
Service Provider:   dsh-compaction-basic             —— 阈值/保留/排序/摘要调用/配置
Consumer:           dsh-command-compact (/compact)  —— 用户按需触发
配套:               tool-result-pruner（确定性预剪枝）、image-offload（图片占位）
计量:               ctx.tokenMeter（独立 LLM 家族服务，所有决策共用）
```

摘要事件使用 `ContentBlock` 词汇；压缩词汇定义在 compaction 子系统而非 core，正体现"能力可拆可换"。

### 3.2 怎么压缩（算法）

一次成功的压缩 = **"确定性预剪枝 → （如仍超压）模型摘要 + 检查点替换"**：

1. **触发**（见 3.3）后，先调用可选的 `ctx.toolResultPruner`：
   - 对每个超过 `thresholdChars=8192` 码点的工具结果文本，替换为 **前 4096 + `\n\n[... tool result middle pruned ...]\n\n` + 后 1024**（按 Unicode 码点切片，不拆代理项对）。
   - 富内容块（图片等）保序保留；只改文本内容。
   - **不发起模型调用**；若剪枝后已低于阈值，则**完全跳过摘要**。
2. 用 `ctx.tokenMeter` 在同一日志 revision 上**重新测量**。
3. 仍超压 → 选择**最旧的、工具调用/结果配对平衡的范围**（`compactRegion` 严格要求两端 balanced，且不含初始系统消息；区域边界可落在轮次中部，但保持工具对）：
   - **保留尾部逐字不变**：预算 `W − O` 的 `retainRatio=0.16`（`W`=上下文窗口，`O`=输出上限）。
   - 把最旧的平衡范围压缩成**一条摘要消息**。
4. **摘要调用**（一次额外 LLM 请求）：
   - 目标模型选择优先级：配置显式 `summarizationProvider/Model` → 产生最新助手消息的模型 → 最新已路由请求目标 → `AgentOptions` 对。
   - **回放真实前缀**：把 surface 节点 0 的 `system/message`、该路由的工具声明、被遮蔽区域消息**逐字回放**作为 `messages` 前缀 → 辅助调用是会话的真正前缀，**只有尾随指令与输出未进 KV cache**（热前缀复用）。
   - 最后追加固定压缩指令（"为另一个 LLM 生成交接摘要：当前进展/关键决策/约束偏好/待办/关键数据…只输出摘要文本，不调用工具；若已有 `<compacted-summary>` 则合并事实而非照抄"）。
   - `GenerateOptions.purpose = 'compaction'`；**只保留返回文本**，推理与工具调用被排除；图片输出以 `UNSUPPORTED_CONTENT` 失败而非静默丢弃。
5. **替换**：摘要用 `<compacted-summary>…</compacted-summary>` 框定，前面加固定前导（"这是自动生成的检查点…不要提及它，直接从后续消息继续"），作为**一条 `user/message`** 写入，带 `surfaceOp: { op: 'replace', startSeq, endSeq }`。
6. **缩减验证**：框定后的摘要必须小于被选范围，否则不提交。

### 3.3 触发条件

| 触发 | 监听点 | 行为 |
|---|---|---|
| **pressure（压力）** | `agent/pre-step`（按已提交 header）、`agent/request`（目标变化时） | 阈值 `floor(min(W × 0.8, W − O − headroomTokens))`，`B=headroomTokens=65536`。跨阈值 → 先剪枝再摘要。`compactionRetries=1`（压力仍高时额外尝试次数）。 |
| **context-overflow（溢出恢复）** | `agent/request-error`，识别 `CONTEXT_WINDOW_EXCEEDED` | 绕过常规阈值与保留策略，做一次**最大平衡头部缩减**，仅在 surface generation 前进后才授权重试；`maxOverflowRetries=1`。 |
| **model switch（模型切换）** | `agent/pre-step`（步骤选择变化时） | 按目标模型的容量/余量测量；估算放行但目标首请求溢出 → 用"上一个回答过的模型"摘要后重试目标请求。失败报 `MODEL_SWITCH_COMPACTION_FAILED` 且保留原 header。 |
| **manual（手动 `/compact`）** | `ctx.commands` | 空闲会话才可用；忙时提示暂不可用，期间发送的消息 FIFO 排队，压缩结束后再开始。 |

- **`auto: false`** 关闭自动与恢复，只留手动。
- 按模型覆盖：`modelPolicies: [{ provider, model, thresholdRatio, headroomTokens, maxTokens, retainTokens }]`。
- 配置加载期快速失败（未知设置、重复覆盖、无效 token、保留比例 ≥ 阈值比例等）。

### 3.4 检查点（checkpoint）与事务——最值得学的部分

**事务 = 日志标记的标记对（marker pair）**：

```
compaction/start  ─▶  （摘要调用；可触发 compaction/summary-error waterfall 做持久恢复）
                  ─▶  compaction/summary + user/message 替换（surfaceOp replace）
compaction/end    ─▶  恰好一次闭合
```

- 锁覆盖**整个**操作：中途崩溃留下"有 start 无 end"的**可检测遗留锁**，而不是谎称完成。
- 较新 `session/end-seed` 之前的未匹配 start 视为**陈旧证据忽略**；之后的未匹配 start 报 `busy`。
- 手动 `compactNow()` 用 `turn: null` 标记对，预留空闲接纳；摘要期间的空闲注入可落在 start/end 之间，**只要求所选 span 稳定**（检查点之后注入仍保留）。
- `compaction/summary` 事件记录：`summary`、`rawOutput?`、`llmStreamCall?`（标记时须提供完整 rawOutput，使调用可从日志+代码重建）、`shadowedRange`、`shadowedSeqs`、`shadowedTokenCount`、`provider`、`model`、`maxTokens?`、`usage?`。
- 替换用的 `user/message` 用 `compactCheckpointSource(compactionId, sourceCommandId?)` 创建——检查点识别**不依赖任何特定后端**。
- 手动失败分类：`busy` / `cancelled` / `changed` / `summary` / `commit` / `persistence`；失败尝试也写入日志，`changed`/`summary` 闭合失败尝试但不写替换。
- **可重建性**：摘要调用由日志 + 代码完整重建（这也是它能安全做 rewind / fork / 回放的根基）。

### 3.5 tokenMeter：所有决策共用的一把尺

- 回放持久日志 → **确定性、无模型调用**；压缩规划、占用 UI、遥测读同一个 fold。
- 文本用固定启发式（**每 token 4 字符**），图片/文件在适配器声明定价时按路由价格；只在请求 envelope **完全一致**且用量 ≥ 锚点时复用 provider 报告的 usage。
- 维护 `tokenUsage`（uncached/cacheRead/cacheWrite/output）、`contextPressure`（provider 报告的 pressureTokens / projectedTokens / contextWindow）、`contextBreakdown`（system/tools/message 近似构成）。
- **官方自承**：4 字符/token 对 CJK 与 JSON Schema **严重低估**——这是 Axima 的 CJK 1.5 估算的明确优势点。

### 3.6 与 Axima 确定性压缩的优劣对比

| 维度 | DSH compaction-basic | Axima（py_compress.py + token_counter） |
|---|---|---|
| 核心手段 | **模型摘要**（一次额外 LLM 请求） | **零模型**：评分竞争 + 双通道保留 + 去重 + 撤销检测 |
| 成本/延迟 | 每次压缩一次模型调用，收敛重试可能多次付费 | **零成本、零延迟**，纯标准库 |
| 确定性 | 摘要由模型生成，**不保证可复现**；provider 措辞变化需适配 | **完全确定、多轮不漂移、可验证报告**（dropped_count / ratio / decisions/todos/facts） |
| 输出形态 | 交接式叙事摘要（`<compacted-summary>`） | 结构化标签 `[决定]/[待办]/[事实]` |
| 触发 | 阈值公式 + 溢出恢复 + 模型切换 + 手动；**按模型策略** | `TokenBudget.should_compress(messages, threshold)`，单一阈值，无按模型策略 |
| token 计量 | 回放 fold + provider 用量锚点；4 字符/token（**CJK 低估**） | CJK 1.5 + 其它 0.25，**CJK 更准**；但仅粗粒度文本求和 |
| 可逆性 | **完整日志 + 检查点 → 可回放/rewind/fork**，原始内容不丢 | 就地重写 `messages`，原始内容丢失，不可逆 |
| 并发/安全 | 日志事务锁 + 失败分类 + 陈旧锁检测 + 取消优先 | 无锁、无事务、无并发语义（单线程同步） |
| 结构保护 | 工具调用/结果配对平衡边界；系统头/工具/schema 不压缩 | 按句子切分（仅中文标点），不理解工具配对，可能切断语义 |
| 溢出恢复 | `CONTEXT_WINDOW_EXCEEDED` → 压缩 + **自动重试** | 无（超限由 provider 报错终止） |
| KV cache | 摘要调用回放热前缀，复用 provider 前缀缓存 | 无感知 |
| 预剪枝 | 工具结果 head/middle/tail 剪枝，常能免掉模型调用 | 无（压缩统一处理所有消息） |
| 不可分单元 | 明确拒绝：系统提示/工具/前缀/超大单工具无法缩减 | 句子级切分，理论上更细 |
| 复杂度 | 5 包 + seam + 事件 + 配置，工程量大 | 单文件 ~175 行，极简 |

**结论**：两者不是替代关系，而是**互补**。
- Axima 赢在"**信号保真 + 零成本 + CJK 准确 + 可验证**"——它保证决策/待办/细节不被模型" summarize 掉"。
- DSH 赢在"**工程完备性**"——可逆、事务、溢出恢复、按模型策略、与 provider 路由/KV cache 协同。
- 最佳组合：**保留 Axima 的确定性压缩作为"语义保真内核"，外壳套上 DSH 式的日志事务 + 可回放检查点 + 工具预剪枝 + 溢出恢复**。

---

## 4. 值得抄的 5–10 点（按价值排序）

难度标注：低=几天内可加；中=需引入新抽象/事件；高=需改架构或依赖 provider 能力。

| # | 设计点 | 抄的难度 | 对 Axima 的收益 |
|---|---|---|---|
| 1 | **日志优先 + 可回放检查点**：压缩不就地改写真实历史，而是追加"替换事件"；保留原始内容，支持 rewind/fork | 中 | ★★★★★ 直接补上 Axima 最大短板（不可逆）；让"可验证压缩"升级为"可验证 + 可回溯"，也是 AGENT_GAP_ANALYSIS 里 P1 的"压缩检查点" |
| 2 | **压缩前确定性工具结果预剪枝**（head/middle/tail，按码点，原文留日志）：很多场景剪完就够，免掉压缩本身 | **低** | ★★★★★ 与"零模型"哲学天然契合；可与 py_compress 串联成两级流水线，进一步降低压缩频率 |
| 3 | **溢出恢复闭环**：识别 `CONTEXT_WINDOW_EXCEEDED` → 压缩 → 自动重试原请求 | 中 | ★★★★★ 目前超限即失败；这是"长会话不崩"的关键，用户体感提升最大 |
| 4 | **统一 token meter（回放确定、provider 用量锚点）** + 保留 Axima 的 CJK 1.5 修正 | 中 | ★★★★☆ 统一压缩/UI/遥测的尺子；把"Axima 更准的 CJK 估算"注入 DSH 式 fold，形成差异化计量 |
| 5 | **压缩事务锁 + 失败分类**（busy/changed/summary/commit/persistence）+ 取消优先 | 中 | ★★★★☆ 防并发压缩破坏历史；失败可诊断、可恢复，是产品化的必备护栏 |
| 6 | **按模型策略**（thresholdRatio/retainTokens/headroomTokens/modelPolicies） | **低** | ★★★★☆ Axima 单阈值对多模型不友好；小上下文模型尤其需要独立配置 |
| 7 | **压缩后强制重建系统头 + 运行时上下文重新注入**的契约 | 中 | ★★★☆☆ 避免"压缩后提示词残留旧段"；DSH 用 systemUpdates 比较已提交状态，值得照搬机制 |
| 8 | **`summarize()` 可插拔钩子**（默认模型摘要，子类可换模板/远程摘要器） | **低** | ★★★☆☆ 让 Axima 能在"确定性内核"之外提供可选的"模型交接摘要"模式，两全其美 |
| 9 | **工具调用/结果配对平衡边界**（区域压缩不拆工具对） | 中 | ★★★☆☆ 防止压缩把 tool_call 与 result 拆散导致后续请求历史非法 |
| 10 | **图片 offload 占位**（路由拒图时用文本占位替换，可恢复） | 中 | ★★☆☆○ Axima 多模态"结构有未接"，这是低成本接法 |
| 11 | **循环卫生 guard**：重复工具调用提醒 + 工具超时策略 | **低** | ★★★☆☆ Axima 写死 5 轮上限很粗糙；换成"重复调用提醒 + 超时 + 可配置轮次"更优雅 |

**优先级建议**：先做 2、6、11（低难度高收益），再攻 1、3（结构性提升），最后按需要补 4/5/7/8/9。

---

## 5. Axima 已有、DSH 没有的（差异化）

1. **可验证的确定性压缩（核心壁垒）**：零模型、零成本、多轮不漂移；输出 `decisions/todos/facts` + `dropped_count` + `compression_ratio` 可验证报告。DSH 的摘要是模型生成，不保证保真、不保证复现，且**每次付费**。
2. **CJK token 估算更准**：Axima `CJK ≈ 1.5 token`；DSH token-meter 官方承认 4 字符/token 对 CJK 与 JSON Schema **严重低估**。中文场景下 Axima 的预算判断更可靠。
3. **撤销/改主意检测（REVOKE）**：Axima 主动丢弃"改主意/不确定/暂缓"类句子，避免把作废决定带进后续上下文；DSH 摘要器无此语义保证。
4. **跨项目记忆（axima-mem）**：DSH 的上下文/记忆是会话内 + 工作区文件，无跨项目持久化记忆抽象。
5. **Skill 自沉淀（axima-evolve）**：从成功轨迹自动提取 Skill；DSH 有 skill provider/loader，但无"从轨迹自动沉淀"的闭环。
6. **三场景 Agent 完全独立**（daily/coding/office，独立 workflow/rules/sessions）：DSH 用 preset + scope 做能力隔离，但无这种面向用户的场景级独立人格/规则包。
7. **三 Agent 共用压缩 MCP**：让 Claude/DSH 也能调用 Axima 压缩——"压缩即服务"的对外输出，DSH 生态内无对应能力。
8. **结构化压缩输出**（`[决定]/[待办]/[事实]`）比 DSH 的叙事摘要更利于下游程序化消费与可验证性。

---

## 附：关键源码/文档路径（便于深挖）

- 架构总览：`docs/architecture.zh.md`；轮次流程同文件 "轮次流程" 节
- 压缩子系统：`docs/subsystems/compaction.zh.md`
- token 计量：`packages/llm/token-meter/README.zh.md`（`src/estimate.ts` = 4 字符/token 启发式）
- 默认后端：`packages/compaction/compaction-basic/README.zh.md`（`src/region.ts` 保留选择 + 事务；`src/summarizer.ts` 摘要；`src/index.ts` 入口）
- 预剪枝：`packages/compaction/compaction-tool-result-pruner/README.zh.md`
- 手动命令：`packages/compaction/command-compact/README.zh.md`
- Agent loop：`packages/core/agent-loop/README.zh.md`
- 提示词：`docs/subsystems/system-prompt.zh.md`
- 权限/审批：`packages/interaction/README.zh.md`、`docs/subsystems/approval.zh.md`

> 本报告为只读研究，未修改任何仓库文件。
