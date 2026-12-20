# Axima Bench — 自我证明层

证明压缩新术真的比较强：可重放轨迹、Token/正确率评测基准、TDD 闭环。
Python 3 标准库实现，不依赖真实模型（全部用可注入函数）。

## 模块 / Modules

| 文件 | 说明 |
|---|---|
| `trace.py` | `TraceRecorder` 可重放轨迹：记录模型/工具调用、token、耗时、是否通过；`save/load` JSON；`replay_summary()` 统计总调用数、总 token、平均耗时、工具调用次数。 |
| `eval_harness.py` | `EvalHarness` 评测基准：固定真实考题集合（代码理解、压缩质量、工具调用）；`add_case/run/compare`；`compare` 输出 baseline vs candidate 的 token 节省、正确率、耗时。 |
| `tdd_loop.py` | `TDDLoop` 红→绿状态机：`write_repro/run_red/apply_fix/run_green/report`；测试执行器可注入。 |
| `__init__.py` | 统一导出接口。 |
| `test_bench.py` | 统一测试入口。 |

## 用法 / Usage

> 目录名含连字符（`axima-bench`），不能直接 `import axima-bench`。
> 将本目录加入 `sys.path` 后按模块导入（与 `test_bench.py` 一致），
> 或用 `importlib.util.spec_from_file_location("axima_bench", ...)` 作为包加载。

```python
import sys
sys.path.insert(0, "axima-bench")
from trace import TraceRecorder
from eval_harness import EvalHarness
from tdd_loop import TDDLoop

# 轨迹
t = TraceRecorder("demo")
t.start()
t.record_call("qwen3.5:4b", msgs, "2", 0.12, 10, 1)
t.record_tool("search", {"q": "axima"}, "axima-bench")
t.end()
print(t.replay_summary())
t.save("trace.json")
t2 = TraceRecorder.load("trace.json")

# 评测
h = EvalHarness()
result = h.compare(baseline_fn, candidate_fn)
print(result["summary"])  # token_savings / accuracy_delta / elapsed_delta

# TDD
loop = TDDLoop(test_runner=runner)
loop.write_repro("assert add(1, 2) == 3")
loop.run_red()
loop.apply_fix(fix_fn)
loop.run_green()
print(loop.report())
```

## 测试 / Tests

```bash
py test_bench.py
```

所有测试使用模拟函数，无需真实模型或网络。
All tests use mock functions — no real model or network required.
