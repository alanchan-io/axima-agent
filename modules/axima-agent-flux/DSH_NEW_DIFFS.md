# DSH 对比（续）：8 个新差异点 + 11 个 DSH 自身缺点

> 第二十八轮补充研究。已有对比文档（`DSH_ENGINE_ANALYSIS.md` / `DSH_BORROW.md` /
> `FAIR_COMPARISON.md` / `AGENT_GAP_ANALYSIS.md`）覆盖了架构、压缩、权限、工具生态、UI；
> 本文只收录**尚未对比过的新角度**与**DSH 引擎自身的缺点局限**，不重复旧内容。
>
> 来源：`gh api repos/deepseek-ai/deepseek-harness/...`（master，2026-12-21）读取
> `docs/testing.zh.md`、4 篇 `docs/postmortem/*`、`docs/subsystems/{subagent,agent-team,skills,otel}.zh.md`、
> `docs/session-format-status.zh.md`、`docs/experimental-persistence-catalog.zh.md` 及仓库元数据。
> 立场：诚实、公平，不偏袒 Axima，也不神化 DSH。

---

## A. Axima 尚未对比过的 8 个新差异点

| # | 维度 | DSH 怎么做 | Axima 现状 | 差距 |
|---|---|---|---|---|
| 1 | **测试/CI** | 七层测试（单元、按文件 100% 覆盖门禁、真实 API e2e、expected、性能基准 gate、会话快照、Web 快照）+ 40+ GitHub workflows | 仅 `test_all.py` 等 52 项手工 assert，无 CI 配置 | **大**：无自动化质量门禁 |
| 2 | **可观测性/遥测** | `telemetry/otel` 双通道（批量事件 + 字节上限日志）+ 执行环境快照 + 授权脱敏 | 仅本地 `trace.py` JSON | **中**：无统一遥测/脱敏 |
| 3 | **会话迁移/格式版本化** | `SESSION_FORMAT_VERSION` 单一真源 + V1→V4 相邻迁移 + 定稿/发布记录 + timeline 两阶段导入 | 无版本化、无迁移 | **中**：旧会话无法跨版本 |
| 4 | **hooks/事件系统** | 三类事件 + waterfall `next()` 委托/拒绝 + effect 卸载自动撤销 + HMR | `hooks.py` 仅 35 行平铺回调列表 | **大**：无拦截/撤销/热更 |
| 5 | **subagent/team** | 9 包统一 activation API、6 种后端、共享任务 DAG（CAS revision / owner / blockedBy / writeScopes） | `plan_act.py` 98 行单机规划 | **大**：无真正多 Agent 协作 |
| 6 | **skill 系统** | 注册表分层合并、6 级发现目录、watcher + LRU、调用策略 | `axima-evolve` 有自沉淀 + SKILL.md，但无发现治理 | **中**：会沉淀不会治理 |
| 7 | **失败/崩溃恢复** | 事务锁 + 遗留锁检测 + 失败分类 + 工具结果补齐 + 输入放回队列 | 仅 `shadow_git.py` 快照 | **大**：无事务级恢复 |
| 8 | **性能工程** | 请求深冻结 + KV 热前缀复用 + 有界并发池 + benchmark gate | 仅 wire/flux 局部优化 | **中**：无系统性性能门禁 |

**证据路径**：
- DSH：`docs/testing.zh.md`、`.github/workflows`、`docs/subsystems/otel.zh.md`、
  `docs/session-format-status.zh.md`、`docs/experimental-persistence-catalog.zh.md`、
  `docs/subsystems/subagent.zh.md`、`docs/subsystems/agent-team.zh.md`、
  `docs/subsystems/skills.zh.md`、`docs/architecture.zh.md`
- Axima：`axima/test_all.py`、`axima/axima-bench/trace.py`、`axima/axima-agent/hooks.py`、
  `axima/axima-agent/plan_act.py`、`axima/axima-evolve/skill.py`、`axima/axima-guard/shadow_git.py`

---

## B. DSH 引擎自身的 11 个缺点/局限（诚实列出）

> 这一节此前完全没做。用户明确要「引擎有乜嘢缺点」——不能只夸 DSH，也要指出它的短板。
> 有 4 条来自 DSH **官方事故复盘（postmortem）** 的一手证据，可信度高。

1. **复杂度与生态锁定**：61 个主包 + 83 个 experimental 包、约 480MB，Cordis 的服务/事件/HMR 全自研。
   想用 DSH 就要接受整套插件树，难以只摘取单个能力。（证据：GitHub API contents、`DSH_BORROW.md` 第 5 节）

2. **配置繁琐易踩坑**：`!!js` 只在插件 config 内求值、`disabled` 元数据不求值，连官方自己都踩坑并写进复盘。
   （证据：`docs/postmortem/0002`）

3. **100% 覆盖 ≠ 正确**：178 个绿测 + 100% 行覆盖率下，ACP 仍被 Zed 一连接就崩（两个 bug）。
   覆盖率是必要非充分条件。（证据：`docs/postmortem/0001`）

4. **快照固化错误**：快照刷新把 `UNKNOWN_TOOL` 当成新预期输出——「证明的是回放而非正确性」。
   这是 DSH 官方的自省。（证据：`docs/postmortem/0002`）

5. **沙箱归因脆弱**：Landlock 部分执行通知 + 任意非零退出被误判为 `SANDBOX_UNAVAILABLE`；
   stderr 带内信息可伪造。（证据：`docs/postmortem/0004`）

6. **Web 验收盲区**：web agent 不知道当前 GUI 的 URL/进程/模式，验收了替代服务器，用户连纠三次。
   自动化验收与真实运行环境脱节。（证据：`docs/postmortem/0003`）

7. **tokenMeter CJK 低估**：官方自承 4 字符/token 对 CJK 与 JSON Schema 严重低估——**这是 Axima CJK≈1.5 的明确优势点**。
   （证据：`packages/llm/token-meter/README.zh.md`、`DSH_ENGINE_ANALYSIS.md` 3.5）

8. **关闭 GitHub Issues**：`has_issues: false`、0 issues，社区痛点不可见（仅有 discussions）。
   对外部采用者而言，问题追踪不透明。（证据：GitHub 仓库元数据）

9. **超时/取消只尽力而为**：协作式超时，忽略 signal 的工具仍会拖住调用方；文件 I/O 有意不设超时。
   这一点与 Axima 的线程超时是同样的诚实边界，非 DSH 独有。（证据：`DSH_BORROW.md` 第 2 节）

10. **成熟度参差**：83 个 experimental 包；timeline 导入属「实验性持久化记录」，格式迁移仅尽力而为。
    「一切皆插件」的代价是大量半成品。（证据：`docs/experimental-persistence-catalog.zh.md`）

11. **资源占用/维护成本**：40+ workflows、多平台打包（exe/desktop/linux/macos/windows/ssh helper/CUA）。
    个人开发者难以长期维护这种规模。（证据：`.github/workflows`）

---

## C. 综合结论（不偏袒）

1. **新差异点里，Axima 真正的大缺口**是：自动化测试/CI（#1）、hooks 拦截撤销（#4）、
   subagent/team 协作（#5）、事务级崩溃恢复（#7）——都是「工程完备性」老问题的延伸，
   与旧报告结论一致，只是这次更深、有具体子系统佐证。
2. **DSH 的缺点说明**：它并非不可战胜——复杂度、配置坑、测试盲区、 Issues 关闭、成熟度参差，
   都是 Axima 可以差异化竞争的地方（轻量、零配置、诚实可验证、CJK 准）。
3. **可抄的优先级不变**：先用低难度高收益项（工具预剪枝、按模型策略、循环卫生），
   再攻结构性项（日志检查点、溢出恢复），不要盲目追 DSH 的 83 个实验包规模。
4. **诚实定位**：Axima 是「可验证压缩内核 + 轻量 Agent」，不是「另一个 DSH」；
   DSH 是「重工程插件生态」，两者定位不同，各有生存空间。

---

## 附：路径基准

- DSH 文档根：`https://github.com/deepseek-ai/deepseek-harness/blob/master/`（本文 DSH 路径均接此；
  workflows 用 `/tree/master/.github/workflows`）
- Axima 本地根：`c:/Users/alanc/WorkBuddy/2026-12-20-21-15-01/axima/`（本文 `axima/` 短路径均接此）

> 本文为只读研究整理，结论基于一手源码与官方 postmortem，未修改任何 DSH 文件。
