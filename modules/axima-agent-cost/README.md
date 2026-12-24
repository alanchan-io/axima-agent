<div align="center"><img src="https://raw.githubusercontent.com/alanchan-io/Axima/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent-cost · Token 成本预算控制

按模型定价计算成本、累计跟踪、限额检查。

## 这是什么 / What is it

**中文**：`axima-agent-cost` 是 Axima 系列的成本控制模块。`CostTracker` 按模型定价（**美元/1M token**，与行业标准报价一致）记录每次 LLM 调用的 token 与成本，累计汇总；`Budget` 提供限额检查与强制。内置几个示例定价，可用 `pricing=` 覆盖。价格是示例值，请按实际供应商调整。

> **本模块完全免费、不收取任何费用。** Axima 系列全部开源免费；此模块只是帮你估算**模型供应商**的 API 开销，不涉及任何 Axima 收费。

**English**: `axima-agent-cost` is the cost control module of the Axima series. `CostTracker` records tokens and cost per LLM call by model pricing (USD/1K tokens) and aggregates totals; `Budget` checks and enforces limits. Built-in prices are examples — override with `pricing=`.

## 如何使用 / How to use

**中文**：

```python
from cost import CostTracker, Budget

tracker = CostTracker()
tracker.record("gpt-4o", input_tokens=1000, output_tokens=500)
print(tracker.total_cost, tracker.by_model())

budget = Budget(limit=1.0, tracker=tracker)
if budget.check(0.1):
    tracker.record("gpt-4o", 100, 50)
budget.enforce(0.1)  # 超限抛 CostError
```

**English**: Record calls with `CostTracker.record()`, read `total_cost` / `by_model()`, guard spending with `Budget.check()` / `enforce()`.

## 单独使用 / Standalone use

**中文**：克隆本仓库即可使用，零第三方依赖。运行 `python test_cost.py` 验证。

**English**: Clone this repo; zero third-party dependencies. Run `python test_cost.py` to verify.

## 注意 / Note

**中文**：内置定价仅为示例（单位：美元/1M token），不保证与供应商实时价格一致；生产环境请传入自己的 `pricing` 字典。本模块与 Axima 全系列一样**完全免费**，不收任何费用，仅估算供应商 API 成本。

**English**: Built-in prices are examples, not guaranteed current; pass your own `pricing` dict in production.

## 许可 / License

MIT © 2026 alanchan-io
