<div align="center"><img src="https://raw.githubusercontent.com/alanchan-io/Axima/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent-flow · 工作流编排

按顺序执行步骤，保存检查点，支持断点续跑。

## 这是什么 / What is it

**中文**：`axima-agent-flow` 是 Axima 系列的工作流编排层。它接住 `axima-agent-plan` 给出的步骤顺序，按顺序执行、保存检查点、失败时停止并可断点续跑。步骤状态为 pending/running/done/failed，记录尝试次数与最后错误。

**English**: `axima-agent-flow` is the workflow orchestration layer of the Axima series. It takes the step order from `axima-agent-plan`, executes them in order, saves checkpoints, stops on failure and supports resuming. Step states are pending/running/done/failed with attempt counts and last error.

## 如何使用 / How to use

**中文**：

```python
from flow import Flow

flow = Flow("deploy", ["build", "test", "release"])
ok = flow.run(lambda step: do(step))
if not ok:
    flow.save_checkpoint("flow.json")
    # 修复后恢复：flow = Flow.load_checkpoint("flow.json"); flow.run(handler)
```

**English**: Create a `Flow` with ordered step ids, call `run(handler)`, `save_checkpoint()` on failure and `load_checkpoint()` to resume. Done steps are skipped on resume.

## 单独使用 / Standalone use

**中文**：克隆本仓库即可使用，零第三方依赖。运行 `python test_flow.py` 验证。

**English**: Clone this repo; zero third-party dependencies. Run `python test_flow.py` to verify.

## 与 PLAN 的分工 / Division with PLAN

**中文**：`PLAN` 负责「拆任务、定顺序」（拓扑排序、环检测）；`FLOW` 负责「跑任务、存状态」（执行、检查点、断点续跑）。两者组合覆盖规划到执行的完整链路。

**English**: `PLAN` decomposes and orders tasks (topological sort, cycle detection); `FLOW` runs them and persists state (execution, checkpoints, resume). Together they cover planning through execution.

## 许可 / License

MIT © 2026 alanchan-io
