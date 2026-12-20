# -*- coding: utf-8 -*-
"""模型动态路由 / Dynamic model routing

轻工作（选档案、摘要日志、格式修正）交给便宜快速的小模型；
架构设计、棘手除错才升级叫大模型。
Light tasks go to cheap fast models; hard tasks escalate to large models.
"""
from dataclasses import dataclass


@dataclass
class RouteDecision:
    tier: str          # light / standard / heavy
    model: str
    reason: str


class ModelRouter:
    """按任务难度路由模型 / Route models by task difficulty"""

    LIGHT_KEYWORDS = ["格式", "format", "摘要", "summar", "选档案", "pick file", "分类", "classify"]
    HEAVY_KEYWORDS = ["架构", "architect", "设计", "design", "除错", "debug", "重构", "refactor", "复杂", "complex"]

    def __init__(self, light_model="qwen3.5:4b", standard_model="qwen3.5:4b",
                 heavy_model="deepseek-v4.1-flash-1214"):
        self.models = {
            "light": light_model,
            "standard": standard_model,
            "heavy": heavy_model,
        }

    def route(self, task: str) -> RouteDecision:
        """决定用哪个模型 / Decide which model to use"""
        lowered = task.lower()
        if any(k in lowered for k in self.HEAVY_KEYWORDS):
            return RouteDecision("heavy", self.models["heavy"], "复杂任务 / complex task")
        if any(k in lowered for k in self.LIGHT_KEYWORDS):
            return RouteDecision("light", self.models["light"], "轻量任务 / light task")
        return RouteDecision("standard", self.models["standard"], "一般任务 / standard task")


if __name__ == "__main__":
    r = ModelRouter()
    for task in ["帮我格式化这段 JSON", "摘要这个日志", "设计一个分布式架构", "写一个 hello world"]:
        d = r.route(task)
        print("%s -> %s (%s)" % (task, d.model, d.reason))
