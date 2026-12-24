<div align="center"><img src="https://raw.githubusercontent.com/alanchan-io/Axima/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent-plan · 任务分解与规划

把目标拆成有依赖关系的步骤（DAG），用拓扑排序决定执行顺序。

## 这是什么 / What is it

**中文**：`axima-agent-plan` 是 Axima 系列的规划层。它把目标拆成有依赖的步骤，做拓扑排序、检测环、查询就绪步骤、标记完成与失败重试，并可持久化。填补了 Agent 生命周期中「规划/任务分解」的缺口，衔接 `axima-agent-kit`（执行）、`axima-agent-bench`（评测）、`axima-agent-trace`（记录）。

**English**: `axima-agent-plan` is the planning layer of the Axima series. It decomposes a goal into dependent steps, topologically sorts them, detects cycles, queries ready steps, tracks completion and retries, and persists state. It fills the planning/decomposition gap in the agent lifecycle.

## 如何使用 / How to use

**中文**：

```python
from plan import Plan, Step

plan = Plan(goal="ship feature")
plan.add(Step(id="design"))
plan.add(Step(id="code", depends_on=["design"]))
plan.add(Step(id="test", depends_on=["code"], retries=1))

print(plan.order())   # ['design', 'code', 'test']
print(plan.ready())   # ['design']
plan.complete("design")
print(plan.ready())   # ['code']
plan.write_json("plan.json")
```

**English**: Import `Plan` and `Step`, add steps with `depends_on`, call `order()` for topological order, `ready()` for runnable steps, `complete()` / `fail()` to advance, `write_json()` / `read_json()` to persist.

## 单独使用 / Standalone use

**中文**：克隆本仓库即可使用，零第三方依赖。运行 `python test_plan.py` 验证。

**English**: Clone this repo; zero third-party dependencies. Run `python test_plan.py` to verify.

## 接入其他 Axima 模块 / Integration

**中文**：`plan.ready()` 给出当前可执行的步骤 id，可交给 `axima-agent-kit` 的 `ToolRegistry` 执行；`plan.complete/fail` 推进状态；`axima-agent-trace` 记录每步轨迹；`axima-agent-bench` 评测整体结果。

**English**: `plan.ready()` yields runnable step ids for `axima-agent-kit` to execute; `complete/fail` advance state; `axima-agent-trace` records per-step traces; `axima-agent-bench` evaluates the result.

## 许可 / License

MIT © 2026 alanchan-io
