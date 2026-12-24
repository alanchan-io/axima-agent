# DeepSeek Harness (DSH) 三大能力 → Axima 可抄落地方案

> 只读研究。来源：`deepseek-ai/deepseek-harness`（master，2026-12-21）通过 `gh api` 读取
> `packages/interaction/*`、`packages/guard/*`、`packages/llm/llm-retry`、`packages/core/{tools,agent-loop}`、
> `packages/mcp/*`、`packages/bundle/*`、`docs/subsystems/*`、`apps/cli/src/plugin.ts` 的 README.zh.md 与源码地图。
> 目标：找出 Axima 能"抄设计、不抄生态"的具体改法。配套文档：`DSH_ENGINE_ANALYSIS.md`（引擎/压缩）。

---

## 0. 结论速览（按优先级）

| 优先级 | 抄什么 | 改哪个文件 | 难度 | 收益 |
|---|---|---|---|---|
| **P0** | 重复工具调用提醒（替代写死 5 轮） | `agent/offline_agent.py` | 低 | ★★★★★ |
| **P0** | 审批 fail-closed + 闭合结果 + 审计 | `axima-guard/confirm.py` | 低 | ★★★★★ |
| **P0** | 工具超时策略（TOOL_TIMEOUT） | `agent/offline_agent.py` | 低 | ★★★★☆ |
| **P0** | MCP 服务器限定命名 + 缓存工具列表 | `agent/mcp_client.py` / `agent/tool_registry.py` | 低 | ★★★★☆ |
| **P1** | 权限预设（ask/never + 沙箱/审批捆绑） | `axima-guard/confirm.py` + WebUI | 中 | ★★★★☆ |
| **P1** | 模型请求有界重试（失败分类 + 退避） | `agent/offline_agent.py::call_model` | 低 | ★★★★☆ |
| **P1** | 工具执行前/后钩子 + 单一注册源 | `agent/tool_registry.py` | 中 | ★★★★☆ |
| **P1** | 失败步骤补齐工具结果（配对完整） | `agent/offline_agent.py` | 低 | ★★★☆☆ |
| **P2** | MCP 指数退避重连 + 按需加载 | `agent/mcp_client.py` | 中 | ★★★☆☆ |
| **P2** | 配置 patch overlay + 场景级工具开关 | 新增轻量配置层 | 中 | ★★★☆☆ |
| **P3** | 日志事务/检查点、cancel 信号竞速、OAuth、PTC | 多文件 + 新抽象 | 高 | 视需求 |

---

## 1. 权限系统（user-approval / permission-presets）

### 1.1 设计摘要

DSH 的权限由 `interaction/` 组内 4 个小包协作，**没有"特权内核"**：

| 包 | 职责 | ctx 键 |
|---|---|---|
| `interaction/user-approval` | 一次性 allow/deny 审批 seam，默认拒绝 | `ctx.approval` |
| `interaction/permission-presets` | 把"沙箱模式 + 审批策略"捆绑成用户可见选择器 | `ctx.permissionPresets` |
| `interaction/user-questions` | 校验过的问题 schema + 作用域 answerer waterfall | `ctx.userQuestions` |
| `interaction/tool-ask-user` | 暴露 `ask_user_question` 工具（支持 timed/pending） | 注册到 `ctx.tools` |

关键文件路径：
- `packages/interaction/user-approval/src/index.ts` — `ApprovalService`，`request()` / `decide()` / `setPolicy()`
- `packages/interaction/user-approval/src/types.ts` — `ApprovalOutcome`、`ApprovalRequestEvent`
- `packages/interaction/permission-presets/src/index.ts` — `PermissionPresetService`，`set()` / `current()` / `catalog()`
- `packages/interaction/permission-presets/src/types.ts` — 进程级目录、`permissions` 当前选择类型
- `docs/subsystems/approval.zh.md` — 共享词汇与 Cordis API
- `docs/subsystems/permission-presets.zh.md` — 预设表与旋钮写穿
- `packages/interaction/tool-ask-user/src/{index,timed}.ts` — 阻塞式 / 限时式工具

核心机制（**Axima 最该抄的部分**）：

1. **闭合结果枚举 + 失败时拒绝（fail-closed）**
   ```ts
   type ApprovalOutcome = 'allowed-once' | 'rejected' | 'cancelled' | 'unavailable'
   ```
   只有 `allowed-once` 是授权；`rejected`/`cancelled`/`unavailable` 一律拒绝。
   应答者缺失、抛异常、返回非词汇值 → 全部归一化为 `unavailable`（拒绝），**绝不静默放行**。

2. **策略在分发前确定性生效**
   ```ts
   type ApprovalPolicy = 'ask' | 'never'
   ```
   `never` 在服务内部、`waterfall` 分发**之前**返回 `rejected`——即使之后有人用 `prepend` 注册监听器也无法绕过（CI/无人值守的严格无头模式）。`ask` 才委托给应答者链。

3. **审批与取消信号竞速**
   `decide()` 把"应答者 promise"与 `AbortSignal` 赛跑：中断先到 → `cancelled`，迟到回答被丢弃（已 settle 的 promise 是 no-op）。

4. **审计事件对**
   `request()` 先追加 `approval/asked`，再追加 `approval/decided`（带最终 outcome），都只写日志、**不进模型上下文**。模型只看到消费方给出的最终工具结果与策略快照。

5. **权限预设 = 旋钮捆绑，不是新权限**
   预设把一个 `sandbox` 模式与一个 `approval` 策略绑成一条（如 `workspace-write: {sandbox: workspace-write, approval: ask}`、`danger-full-access: {... approval: never}`）。
   - `defaultPreset` 固定新会话默认值；会话一旦创建就不再随默认值变化（"会话固定"）。
   - `custom` 只能推导、不能被选中；不匹配任何预设的旋钮组合显示为 `custom`。
   - 切换只改"实际值不同"的旋钮；`/permission` 命令无参时报告当前 + 所有条目。
   - **移除预设包后最后一次取值依然生效**（执行与审批各自保留自己的值）。

6. **ask_user 的 timed 模式**：`mode: timed` + `timeout` 秒；到期返回 `{pending:true, callId}`，模型可继续工作，回答稍后以用户消息送达；`timeout:-1` 无限等待；超时**绝不代表批准**；活着的 subagent 调用被 `DELEGATED_CALLER` 拒绝。

> ⚠️ 命名澄清：DSH **没有** `default/acceptEdits/plan/bypassPermissions` 这套 Claude Code 风格的预设名。它的"预设"是 `sandbox × approval` 的捆绑（上面第 5 点）。可抄的是**抽象**（多旋钮捆绑 + 默认 + 会话固定 + 用户选择器），不是具体名字。

### 1.2 对 Axima 的可抄点

Axima 现状：`axima-guard/confirm.py` 只有 `once/deny/always` 三态 + 白名单 `~/.axima/allowlist.json`；WebUI 的 `/api/confirm` 目前是**空 stub**（`axima-webui.py:637` 直接返回 `{"ok":True}`）。差距：无策略分级、无 fail-closed 归一化、无审计、无取消语义、无预设。

**改 `axima-guard/confirm.py`：**

- 新增闭合结果类型（替代散落的 bool/str）：
  ```python
  class Outcome(Enum):
      ALLOWED_ONCE = "allowed-once"
      REJECTED = "rejected"
      CANCELLED = "cancelled"
      UNAVAILABLE = "unavailable"   # 应答者缺失/异常 → 拒绝
  ```
  `confirm()` 返回 `Outcome`，调用方只对 `ALLOWED_ONCE` 放行（对齐 DSH `decide()` 归一化逻辑）。

- 新增策略枚举与"分发前判定"：
  ```python
  class ApprovalPolicy(Enum): ASK = "ask"; NEVER = "never"
  ```
  `confirm()` 开头：`if policy == NEVER: return Outcome.REJECTED`（在任何 prompter 调用之前），对应 DSH `decide()` 第 302 行。

- 新增 `prompter` 异常隔离：把 `self.prompter(...)` 包在 try/except，异常/超时/返回非词汇值 → `UNAVAILABLE`（当前 `_stdin_prompter` 只捕获 EOF/KeyboardInterrupt，其它异常会冒出去）。

- 新增审计对（写本地 jsonl，不进 messages）：`confirm()` 进入时记一条 `approval/asked`，结算时记 `approval/decided {id, outcome}`；`id` 用 `uuid4`，配对一次决定。

- 新增可取消参数 `cancel_event: threading.Event = None`：轮询/竞速，取消优先返回 `CANCELLED`，迟到回答丢弃（对齐 DSH signal race）。

- 把"永远允许"白名单**降级为显式策略**而非隐式副作用：保留 `ALWAYS` 作为 opt-in，但默认值改为一次性；文档里说明 DSH 原生**没有 allow-always**（`docs/subsystems/approval.zh.md` "仅存在一次性授权"）。

**改 `webui/axima-webui.py`：**
- 把 `/api/confirm`（637 行 stub）改成真正的应答者：复用已有的 `raise_question`/`poll_question`/`answer_question`（173–219 行）把审批请求推给前端卡片，返回闭合 outcome；把 `STATE["pending_confirm"]`（54 行）接入这条链。
- 新增 `/api/permission`（GET 返回当前预设 + 可选项；POST 切换预设）与 `/api/permission/policy`（ask/never）——对应 DSH `/permission` 命令与 `setPolicy()`。
- WebUI 加一个"权限"选择器：展示 `workspace-write` / `danger-full-access` / `custom`，显示当前值与默认值，复用现有 locale/卡片组件。

**新增 `axima-guard/presets.py`（小文件）：**
```python
PRESETS = {
  "read-only":        {"sandbox": "workspace-read", "approval": "never"},
  "workspace-write":  {"sandbox": "workspace-write", "approval": "ask"},
  "full-access":      {"sandbox": "danger-full-access", "approval": "ask"},
}
DEFAULT_PRESET = "workspace-write"
def current(session_state) -> str: ...      # 推导 custom
def set_preset(session_state, name) -> None:  # 只改值不同的旋钮
```
会话固定：会话创建时把预设写入 session meta，之后默认值变化不影响老会话（对齐 DSH "会话固定"）。

---

## 2. 稳定性（loop 卫生 / 重试 / 超时）

### 2.1 设计摘要

DSH 的稳定性由 4 个独立 seam 组成，**没有内置轮次预算**——这是与 Axima 最大的哲学差异。

| 包 | 职责 | 关键路径 |
|---|---|---|
| `guard/repeat-tool-reminder` | 精确重复工具调用时"提醒"模型换方法 | `packages/guard/repeat-tool-reminder/src/index.ts` |
| `guard/timeout-policy` | 协作式工具调用截止时间 → `TOOL_TIMEOUT` | `packages/guard/timeout-policy/src/index.ts` |
| `llm/llm-retry` | agent 步骤边界的有界/无界重试执行器 | `packages/llm/llm-retry/src/index.ts` |
| `core/agent-loop` | turn/step 状态机、停止、取消语义 | `packages/core/agent-loop/src/agent.ts`；README "失败与取消" 节 |

核心机制：

1. **重复工具提醒（仅建议，不否决）**
   - 检测在 `tools/post-execute`；键 = `(tool name, canonical arguments)`，规范化 = 深度键排序 + `JSON.stringify`（忽略属性顺序）。
   - 阈值 `[3,5,8]`：第一次短提醒，后续详细提醒（列出工具 + 参数预览，上限 `argumentsPreviewChars=500`）。
   - 每个 agent 独立（`WeakMap<Agent, Chain>`）；**新用户消息清零计数**；被拒绝的调用也计数。
   - `include`/`exclude`/`restartCountAfter`（如 `wait_agent`/`job_output`/`ask_user_question` 成功调用结束链且自身不计数）——让合理的幂等轮询不被误报。
   - 提醒作为 `additionalContexts`（来源 `{kind:'repeat-tool-reminder'}`）注入 user 消息，不替换工具结果。
   - 只检测**精确**重复；近似变体绕过；压缩不重置链。

2. **工具超时（协作式，非硬杀）**
   - 限时由工具自己在 `ToolDefinition.timeoutMs` 声明；`timeout-policy` 在 `tools/execute` 包装层用 `deadline(exec.signal, timeoutMs, TOOL_TIMEOUT)` 派生信号。
   - 分发时把派生信号换到 `exec` 上，`finally` 恢复调用方信号——`tools/post-execute` 永远看不到可能已中止的信号。
   - 触发后返回结构化错误：`isError:true` + `Error: tool call timed out after <ms>ms` + `{name:'ToolTimeoutError', code:'TOOL_TIMEOUT'}`。
   - **忽略 `exec.signal` 的工具仍会拖住调用方**——这是有意的：超时只通知，不硬停 OS 工作。

3. **LLM 重试（先持久化，后等待）**
   - 挂载在 `agent/request-error` waterfall（**打开的步骤扩展点**），不在 `ctx.llm.stream()` 外包——原始流无法可靠区分已发出分片。
   - normal mode：对 `EMPTY_RESPONSE`/`INVALID_TOOL_ARGUMENTS`/`RATE_LIMIT`/`SERVER`/`TIMEOUT`/`TRANSPORT` 最多重试**5 次**，退避 500ms→10s、10% 抖动；always mode 无上限（直到成功/取消/释放）。
   - 计划重试先追加 `llm/retry`，等待前再追加 `llm/retry-started`；`Retry-After` 在边界内覆盖本地退避；取消后历史一致。
   - 重试在同一打开的轮次内重跑失败步骤，复用持久历史；重试/延迟/部分输出**不对模型可见**。

4. **agent-loop 的取消/失败语义**
   - **没有内置轮次预算**：`agent/turn-stopping` 扩展点做取消；工具调用/steering 会让轮次继续。
   - 取消后未分发的工具调用补 `ABORTED_BEFORE_DISPATCH` 结果对；取消的流保留已交付文本前缀（`interrupted:true` 锚点）。
   - 失败步骤关闭前，为无结果的 assistant 工具调用补 `TOOL_OUTCOME_UNKNOWN`（有 call 记录）/`TOOL_NOT_STARTED`（无记录）——保证后续请求工具调用/结果**配对完整**，但不自动重试结果不明的操作。
   - 轮次在 `step/start` 前失败/Stop 时，已领取输入放回 next-turn 队首（inbox claim/putback）。

### 2.2 对 Axima 的可抄点

Axima 现状：`offline_agent.py:579-599` 写死 `while tool_rounds < 5`，超限靠 `else` 分支强制总结；`call_model` 里 Ollama 只有 `for attempt in range(2)` + `sleep(2)`；`run_tool` 里 `subprocess.run(timeout=30)` 是唯一超时，且无分类、无重试记录。

**改 `agent/offline_agent.py`——新增 `RepeatGuard` 并替换写死 5 轮：**

```python
class RepeatGuard:
    def __init__(self, thresholds=(3,5,8), exclude=(), restart_after=(), preview_chars=500):
        self.chains = {}          # key -> count（单机单 agent，用 dict 即可，无需 WeakMap）
    @staticmethod
    def _canonical(name, args):  # 深度键排序 + json.dumps(sort_keys=True)
        return name + "::" + json.dumps(args, sort_keys=True, ensure_ascii=False)
    def note(self, name, args, ok=True):
        # post-execute 调用；exclude 透明；restart_after 成功则清链；新用户消息由外部调 reset()
        ...
        return reminder_or_none   # 命中阈值时返回要注入的 user 消息
    def reset(self): self.chains.clear()
```

- 把循环改成 `while True`，每轮 `run_tool` 后调用 `guard.note(...)`；命中阈值就把提醒 `messages.append({"role":"user","content":reminder})`——**只提醒、不中断**。
- 在收到新用户输入时 `guard.reset()`（对齐 DSH "新用户消息清零"）。
- 把"5 轮上限"改为**可配置 + 扩展点**：`max_tool_rounds = cfg.get(..., None)`；到限时仍走现有强制总结分支，但默认值交给配置；等价 DSH `agent/turn-stopping` 的最小版是一个 `on_stop(context) -> bool` 回调。
- 加 `exclude=("todo_write","mem_add")`、`restart_after=("wait_agent","ask_user_question")` 之类配置，避免记忆/提问类工具被误判。

**改 `agent/offline_agent.py::run_tool`——加超时策略：**
- 在 `TOOL_PARAMS` 旁加 `TOOL_TIMEOUTS = {"web_fetch": 30000, "web_search": 30000, "run_cmd": 30000, ...}`（DSH 限时放在工具定义上）。
- 工具执行统一走一个 `run_tool_with_timeout(name, args, timeout_ms)`：用 `threading.Event` 作为协作取消信号（参考 `mcp_client.py:70-83` 的线程读超时模式），超时返回结构化错误字典 `{"is_error":True,"code":"TOOL_TIMEOUT","text":"tool call timed out after ...ms"}`；模型看到清晰错误而非无限等待。
- 注意：Python 无法安全强杀线程，照抄 DSH "协作式、只通知" 的诚实边界——文档写清楚"忽略取消的工具仍可能拖住"。

**改 `agent/offline_agent.py::call_model`——有界重试：**
- 用 `RETRYABLE = {"RATE_LIMIT","SERVER","TIMEOUT","TRANSPORT","EMPTY_RESPONSE"}` + 失败分类函数替换裸 `for attempt in range(2)`：
  ```python
  def retry_call(fn, *, max_attempts=5, base_ms=500, max_ms=10000, jitter=0.1,
                 classify=None, log_path=None):
      # 每次重试前追加一条 {"kind":"llm/retry", "attempt":n, "reason":...} 到本地日志
      # backoff = min(max_ms, base_ms * 2**n) * (1 ± jitter)
  ```
- 失败分类：从 provider 异常/错误串映射出 code；不在 `RETRYABLE` 内直接抛出（对齐 DSH normal mode "不合格 code 委派"）。
- 把对模型可见的内容保持不变：重试事件只写日志，不进 `messages`（对齐 DSH）。

**改 `agent/offline_agent.py` 工具循环——失败步骤补齐结果：**
- 在执行工具前记录 tool_call；若执行抛异常/超时，确保 `messages` 里 tool_call 与 tool_result 成对出现：无结果时补 `TOOL_OUTCOME_UNKNOWN`/`TOOL_NOT_STARTED` 错误结果（避免后续请求历史非法），且不自动重试不确定操作。

---

## 3. 工具生态（tools registry / MCP / hooks）

### 3.1 设计摘要

| 主题 | 关键路径 | 核心设计 |
|---|---|---|
| 工具注册表 | `packages/core/tools/src/{index,registry,contracts,pipeline,schema,batch,agent-tools,native-registry}.ts` | `defineTool` 类型化定义；作用域注册表；`ToolSchema` 投影（回调不泄漏到协议）；`ctx.tools.register/guard/restrict/setRoot` |
| 执行流水线 | `docs/subsystems/tools.zh.md` | `tools/pre-execute`（允许/拒绝/询问）→ 单调 guard → `tools/execute`（包装）→ `tools/post-execute`（检查/替换/附加上下文）→ `finalizeContent` → `tools/result`（仅观测） |
| MCP | `packages/mcp/mcp-client/src/{tools,connection,generation,tool-loading,transport}.ts` | 服务器限定命名 `mcp__<server>__<tool>`；世代原子交换；指数退避重连；按需加载；OAuth；凭据脱敏 |
| 组合/插件 | `packages/bundle/*/cordis.patch.yml`、`apps/cli/src/plugin.ts` | 应用 = profile + 有序 patch；HMR；CLI 用 pnpm 管理插件 + 精确版本豁免（带文件锁） |
| hooks | Cordis 事件系统（waterfall/emit）+ effect 绑定 | 插件通过监听类型化事件附加策略，卸载时注册自动撤销；无中心化"hook 配置" |

核心机制：

1. **`defineTool` + 单一注册源**：`ctx.tools.register(defineTool({name, description, parameters, output, execute}))`。参数执行前校验，无效输入变普通错误结果。`ToolDefinition` 含 `execute`/`finalizeContent`/`timeoutMs`/`host`/呈现回调，但投影给模型时只留 `ToolSchema`。

2. **作用域与组合**：`ToolRegistry` 支持 `register/include/get/getAll`；更近的作用域遮蔽更远的；同名不同定义 → `INVALID_TOOL_COMPOSITION` 快速失败。`agent/pre-step` 前把 `getAll(agent)` 冻结为 `ToolStep`，步骤只执行捕获的定义；`ctx.tools.restrict(filter)` 做 allow/deny 掩码。

3. **MCP 桥接（最值得抄的细节）**：
   - 工具名 `(serverName, rawName)` 的纯函数：`mcp__<serverName>__<rawName>`，**namespace 用本地配置名，绝不用远程 `serverInfo.name`**（远程名不可信、不唯一、升级会变）。有损规范化追加 12 位 SHA-256 防折叠。
   - `tools/call` 始终发原始名；公开名绝不发给服务器，也不被解析还原。
   - "要么完整世代，要么没有"：同步原子交换工具集，获取失败保留上一代，注册冲突整体回滚。
   - 重连：500ms 起翻倍、上限 30s；连续失败 10 次后移除该服务器工具并停止重连，成功连接一段时间后计数重置；中断期间最后已知工具仍列出但调用失败。
   - 按需加载：`toolLoading: on-demand` 时工具不进列表，只列原始名 + 描述首行，模型用 `mcp__<server>__load_tools` 加载；加载只对调用方 agent 生效。
   - 凭据模板 `${credential:REF}` + 失败诊断值替换为 `[redacted]`；OAuth 失败分类 `missing/expired/binding/rejected/scope`。

4. **bundle/patch**：应用 = profile + 有序 patch 层；任何条目可被用户 patch 替换；配置树变化触发 HMR。CLI `dsh plugin` 本质是 pnpm 包管理 + 精确版本兼容性豁免（带 `withFileLock`）。

5. **hooks 等价物**：DSH 没有独立"hooks 配置文件"，而是类型化事件 + waterfall + effect 绑定。工具可暴露 `presentCall()/presentResult()` 纯函数给宿主展示。

### 3.2 对 Axima 的可抄点

Axima 现状有**两个**工具注册表但未统一：`agent/tool_registry.py`（209 行，`register/unregister/discover/call/describe`）与 `offline_agent.py::run_tool`（硬编码 `TOOL_PARAMS` + 分支分发）；`webui/module_bridge.py` 又是第三个硬编码 `MODULES` dict。`mcp_client.py` 用**原始工具名**注册，跨服务器同名会互相覆盖。

**改 `agent/tool_registry.py`——统一为单一注册源 + 钩子链：**
- 让 `offline_agent.py::run_tool` 改为 `registry.call(name, **args)`；把 `TOOL_PARAMS` 的校验并入 registry 的 schema（`discover()` 已有 schema 雏形，`describe()` 已能生成提示词段）。
- 新增钩子注册表（对齐 `tools/pre-execute` → `execute` → `tools/post-execute`）：
  ```python
  self._hooks = {"pre": [], "post": []}
  def hook(self, phase):   # 装饰器：@registry.hook("pre")
      def deco(fn): self._hooks[phase].append(fn); return fn
      return deco
  def call(self, name, **kwargs):
      for h in self._hooks["pre"]: decision = h(name, kwargs)  # 可拒绝/改写
      result = entry["fn"](**kwargs)
      for h in self._hooks["post"]: result = h(name, kwargs, result, self._hooks)
      return result
  ```
  把 `axima-guard/confirm.py` 的审批挂到 `"pre"` 钩子，把 `repeat-tool-reminder` 挂到 `"post"` 钩子——**审批/循环卫生从散落调用变成可插拔策略**。
- 新增 `timeout_ms` 字段到注册项，配合第 2 节的超时包装。
- 新增 `restrict(allow=None, deny=None)` 掩码，替代 `run_tool` 里散落的 `allowed_tools` 判断（DSH `ctx.tools.restrict`）。

**改 `agent/mcp_client.py`——抄 MCP 命名与重连：**
- 工具名改为 `mcp__<serverName>__<rawName>`（`MCP_PREFIX + client.name + "__" + tool["name"]`）；`MCPManager.call_tool` 按这个全名索引，不再每次 `list_tools()` 全扫（当前 142–146 行每次调用都遍历所有服务器所有工具）。
- 建 `self.tools_by_name` 缓存 + `tools/list` 变化时刷新；发现失败保留上一组工具（DSH "要么完整世代，要么没有"）。
- 加指数退避重连（500ms→30s，10 次失败后停止），参考 DSH `connection.ts`；连接状态写日志。
- 加 `on-demand` 选项：`toolLoading: on-demand` 时只注册 `mcp__<server>__load_tools`，模型调用后按需注册目标工具（Axima 工具多时省 token）。

**改 `webui/module_bridge.py`——把 `MODULES` dict 迁进 registry：**
- 把 15 个模块用 `registry.register(name, fn, schema, source="builtin", description=...)` 注册；`list_modules()`/`call_module()` 改为读 registry；`self_test()` 保留为 `/api/modules/selftest` 的自检入口。这样前端模块测试与 Agent 工具调用走同一份定义（消除"两套真相"）。

**新增轻量配置 patch（P2）：**
- 用 YAML 场景 patch（类似 `cordis.patch.yml`）声明"该场景允许/禁止哪些工具 + 权限预设"，替代代码里写死的 `allowed_tools`；Axima 已有三场景（daily/coding/office），正好对应 DSH 的 profile + patch 思路。

---

## 4. 优先级排序（低难度高收益优先）

**P0 — 立刻做（1–2 天，纯 Python，不碰架构）**
1. `RepeatGuard` 替换写死 5 轮（第 2 节）：改动集中、体感明显、无新依赖。
2. `confirm.py` fail-closed + 闭合 Outcome + 策略分发前判定 + 审计（第 1 节）：安全收益最大。
3. MCP 服务器限定命名 + 工具列表缓存（第 3 节）：10 行级改动，解决跨服务器覆盖 + 每次全扫。
4. `run_tool` 超时策略（TOOL_TIMEOUT）：复用现有线程超时模式。

**P1 — 接着做（需小抽象）**
5. 权限预设 + WebUI 选择器 + `/api/permission`（第 1 节）。
6. `call_model` 有界重试 + 失败分类 + 退避（第 2 节）。
7. `tool_registry.py` 统一注册源 + pre/post 钩子（第 3 节）——做完后 1/2 节的审批与提醒都变成钩子，架构更干净。
8. 失败步骤补齐工具结果（配对完整）。

**P2 — 按需做**
9. MCP 指数退避重连 + 按需加载。
10. YAML 场景 patch overlay。

**P3 — 暂缓（需新抽象/生态）**
11. 日志事务/检查点、取消信号竞速、OAuth/凭据提供方、PTC `run_code`、完整 profile+bundle+HMR。

---

## 5. 诚实说明：哪些抄不了

1. **Cordis 生态不可直接移植**：DSH 是整个 TypeScript/Cordis 插件树（服务注册、类型化事件、waterfall、effect 卸载自动撤销、HMR）。Axima 是 Python 单进程 CLI + 简单 HTTP WebUI。上面所有"抄"都是**抄设计语义的轻量 Python 版**（dict 代替 WeakMap、Event 代替 AbortSignal、钩子列表代替 waterfall），不是代码级复用。

2. **沙箱是 OS 级能力，抄不来**：DSH 预设里的 `sandbox: workspace-write/danger-full-access` 依赖 `fs-sandbox`/bash 沙箱执行器（会报告 `sandboxMode`）。Axima 的 `safe_path`/`safe_command` 是路径/命令字符串校验，不是真正的隔离。预设里"沙箱"那一半只能先做成**策略标记**，无法等价 DSH 的强隔离。

3. **OAuth / 凭据提供方 / WebServer / device-hub 需要外部服务与浏览器回调**：DSH 的 OAuth 授权码流程、PKCE、动态客户端注册、`webserver/request` 回调、凭据轮换都依赖其宿主生态。Axima 本地 CLI 场景不建议照搬；`${credential:REF}` 模板 + `[redacted]` 脱敏可以抄思路，但需要自建凭据存储。

4. **PTC `run_code` SDK 生成**：DSH 的 PTC 根注册表把工具声明成 SDK、模型写代码调用，需要运行时代码生成 + 嵌套分发 + 图片上下文。Axima 无此运行时，跳过。

5. **`always mode` 无上限重试不建议照搬**：DSH 自己承认 always mode 会重试永久性失败（认证/配额/无效请求）直到成功/取消/释放，部署方自行控制成本。Axima 应只用 normal mode 的有界重试。

6. **预设命名差异**：DSH 没有 `default/acceptEdits/plan/bypassPermissions` 这套名字，只有 `sandbox × approval` 捆绑。Axima 若想要 Claude Code 风格的四档，需**自己定义语义**（例如 `plan = approval:never + 只读工具`），不能说"照抄 DSH 预设名"。

7. **取消的硬终止语义抄不了**：DSH `timeout-policy` 与 Axima 的线程超时一样，都只能"请求工具停止"；忽略信号的工具仍会拖住调用方。Python 线程无法安全强杀，这是必须写进文档的诚实边界。

---

> 本报告为只读研究，未修改任何 DSH 仓库文件；Axima 侧仅给出"改哪个文件、加什么函数"的建议，尚未落地。
