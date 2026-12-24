"""Token 成本预算控制 / Token cost budgeting.

按模型定价计算每次调用成本，累计跟踪，并用 ``Budget`` 做限额检查。
价格为每 1M token 的美元数（行业标准报价单位），可自定义覆盖内置定价表。
Compute per-call cost by model pricing, track totals, and check limits with
``Budget``. Prices are USD per 1M tokens (the industry-standard unit);
built-in table can be overridden.

标准库实现，零重依赖 / Standard library only, no heavy deps.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional


class CostError(RuntimeError):
    """预算超限等错误 / Budget exceeded and related errors."""


@dataclass(frozen=True)
class Price:
    """每 1K token 的价格（美元）/ Price per 1K tokens (USD)."""

    input: float
    output: float

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        """计算给定 token 数的成本 / Compute cost for given token counts."""
        return (input_tokens / 1_000_000.0) * self.input + (output_tokens / 1_000_000.0) * self.output


# 内置定价（美元/1M token），仅为示例，可覆盖 / Built-in prices (USD/1M), examples, overridable.
PRICING: Dict[str, Price] = {
    "gpt-4o": Price(2.5, 10.0),
    "gpt-4o-mini": Price(0.15, 0.6),
    "claude-3.5-sonnet": Price(3.0, 15.0),
    "deepseek-chat": Price(0.27, 1.1),
}


@dataclass
class Usage:
    """一次调用的用量 / Usage of one call."""

    model: str
    input_tokens: int
    output_tokens: int
    cost: float

    def to_dict(self) -> Dict[str, Any]:
        """转为可 JSON 序列化的字典 / Convert to a JSON-serializable dict."""
        return asdict(self)


class CostTracker:
    """累计成本跟踪 / Accumulated cost tracking."""

    def __init__(self, pricing: Optional[Dict[str, Price]] = None) -> None:
        self._pricing = dict(PRICING)
        if pricing:
            self._pricing.update(pricing)
        self._usage: list[Usage] = []

    def price_for(self, model: str) -> Price:
        """取模型定价；未知模型抛错 / Get price for a model; raise if unknown."""
        if model not in self._pricing:
            raise CostError(f"unknown model pricing: {model}")
        return self._pricing[model]

    def record(self, model: str, input_tokens: int, output_tokens: int) -> Usage:
        """记录一次调用并返回其用量 / Record a call and return its usage."""
        cost = self.price_for(model).cost(input_tokens, output_tokens)
        usage = Usage(model, input_tokens, output_tokens, cost)
        self._usage.append(usage)
        return usage

    @property
    def total_cost(self) -> float:
        """累计成本 / Total accumulated cost."""
        return sum(u.cost for u in self._usage)

    @property
    def total_tokens(self) -> int:
        """累计 token 数 / Total tokens."""
        return sum(u.input_tokens + u.output_tokens for u in self._usage)

    @property
    def usage(self) -> list[Usage]:
        """所有用量记录 / All usage records."""
        return list(self._usage)

    def by_model(self) -> Dict[str, float]:
        """按模型汇总成本 / Cost totals by model."""
        result: Dict[str, float] = {}
        for u in self._usage:
            result[u.model] = result.get(u.model, 0.0) + u.cost
        return result


class Budget:
    """成本预算限额 / A cost budget limit.

    ``check`` 在超限前返回是否还能承担；``enforce`` 超限则抛错。
    ``check`` returns whether more cost fits; ``enforce`` raises when exceeded.
    """

    def __init__(self, limit: float, tracker: Optional[CostTracker] = None) -> None:
        self.limit = limit
        self.tracker = tracker or CostTracker()

    def remaining(self) -> float:
        """剩余额度 / Remaining budget."""
        return self.limit - self.tracker.total_cost

    def check(self, additional_cost: float = 0.0) -> bool:
        """再花 additional_cost 是否不超限 / Whether additional cost fits."""
        return self.tracker.total_cost + additional_cost <= self.limit

    def enforce(self, additional_cost: float = 0.0) -> None:
        """超限则抛 CostError / Raise CostError if exceeded."""
        if not self.check(additional_cost):
            raise CostError(
                f"budget exceeded: {self.tracker.total_cost + additional_cost:.4f} > {self.limit:.4f}"
            )
