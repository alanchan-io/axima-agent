# -*- coding: utf-8 -*-
"""Plan-Act 双阶段 / Plan-Act two-phase execution

大改动先切到唯读模式，拆解成有前后依赖的小步骤（DAG 任务图）并确认边界，
再切到执行模式一步步修改与验收。
Large changes first enter read-only planning mode, decomposing into a DAG of
dependent steps, then switch to execution mode with step-by-step verification.
"""
from dataclasses import dataclass, field
from typing import Callable, List, Optional


@dataclass
class Step:
    """一个任务步骤 / A task step"""
    id: str
    description: str
    action: Optional[Callable] = None
    depends_on: List[str] = field(default_factory=list)
    readonly: bool = True
    status: str = "pending"  # pending / done / failed


class PlanAct:
    """规划与执行分离 / Plan-Act separation"""

    def __init__(self):
        self.steps: List[Step] = []
        self.mode = "plan"  # plan / act

    def add_step(self, step: Step):
        self.steps.append(step)

    def plan(self) -> str:
        """显示计划（唯读）/ Show the plan (read-only)"""
        self.mode = "plan"
        lines = ["=== 执行计划 / Execution Plan (只读 / read-only) ==="]
        for step in self.steps:
            deps = ", ".join(step.depends_on) or "无 / none"
            lines.append("  [%s] %s (依赖 / deps: %s)" % (step.id, step.description, deps))
        return "\n".join(lines)

    def _topological_order(self) -> List[Step]:
        """拓扑排序（DAG）/ Topological sort"""
        done = set()
        order = []
        remaining = list(self.steps)
        while remaining:
            progressed = False
            for step in remaining:
                if all(d in done for d in step.depends_on):
                    order.append(step)
                    done.add(step.id)
                    remaining.remove(step)
                    progressed = True
            if not progressed:
                raise ValueError("circular dependency / 循环依赖")
        return order

    def act(self, executor: Optional[Callable] = None) -> List[str]:
        """执行计划 / Execute the plan"""
        self.mode = "act"
        results = []
        for step in self._topological_order():
            try:
                if step.action:
                    step.action()
                elif executor:
                    executor(step)
                step.status = "done"
                results.append("[OK] " + step.id)
            except Exception as e:
                step.status = "failed"
                results.append("[FAIL] %s: %s" % (step.id, e))
                break
        return results

    def report(self) -> str:
        """执行报告 / Execution report"""
        lines = ["=== 执行报告 / Execution Report ==="]
        for step in self.steps:
            lines.append("  [%s] %s" % (step.status, step.description))
        return "\n".join(lines)


if __name__ == "__main__":
    p = PlanAct()
    p.add_step(Step("1", "读取文件", readonly=True))
    p.add_step(Step("2", "修改代码", depends_on=["1"], readonly=False,
                    action=lambda: print("  执行修改 / applying change")))
    p.add_step(Step("3", "运行测试", depends_on=["2"], readonly=False,
                    action=lambda: print("  执行测试 / running tests")))
    print(p.plan())
    print()
    for r in p.act():
        print(r)
    print()
    print(p.report())
