"""Agent 任务分解与规划 / Agent task decomposition and planning.

把一个目标拆成有依赖关系的步骤（DAG），用拓扑排序决定执行顺序，
支持查询就绪步骤、标记完成、失败重试与状态持久化。
供 ``axima-agent-kit``（执行）、``axima-agent-bench``（评测）、
``axima-agent-trace``（记录）消费。

Decompose a goal into dependent steps (DAG), topologically sort them for
execution order, and support ready-step queries, completion marking, retries
and state persistence. Feeds ``axima-agent-kit`` / ``bench`` / ``trace``.

标准库实现，零重依赖 / Standard library only, no heavy deps.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set


class PlanError(ValueError):
    """规划错误（环、未知依赖等）/ Planning error (cycle, unknown dep, ...)."""


@dataclass
class Step:
    """一个执行步骤 / An execution step.

    ``id`` 唯一，``depends_on`` 是前置步骤 id 列表。 ``retries`` 是
    剩余可重试次数，``status`` 为 ``pending`` / ``done`` / ``failed``。
    ``id`` is unique; ``depends_on`` lists prerequisite step ids. ``retries``
    is the remaining retry count; ``status`` is pending/done/failed.
    """

    id: str
    description: str = ""
    depends_on: List[str] = field(default_factory=list)
    retries: int = 0
    status: str = "pending"

    def to_dict(self) -> Dict[str, Any]:
        """转为可 JSON 序列化的字典 / Convert to a JSON-serializable dict."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Step":
        """从字典构造 / Build from a dict."""
        return cls(
            id=str(data["id"]),
            description=str(data.get("description", "")),
            depends_on=[str(d) for d in data.get("depends_on", [])],
            retries=int(data.get("retries", 0)),
            status=str(data.get("status", "pending")),
        )


class Plan:
    """步骤 DAG / A DAG of steps.

    步骤按插入顺序保存；执行顺序由 ``order()`` 给出（拓扑排序）。
    Steps are kept in insertion order; ``order()`` gives the execution order
    (topological sort).
    """

    def __init__(self, goal: str = "") -> None:
        self.goal = goal
        self._steps: Dict[str, Step] = {}

    @property
    def steps(self) -> List[Step]:
        """所有步骤（插入顺序）/ All steps (insertion order)."""
        return list(self._steps.values())

    def add(self, step: Step) -> Step:
        """添加步骤；id 重复时抛错 / Add a step; duplicate id raises."""
        if step.id in self._steps:
            raise PlanError(f"duplicate step id: {step.id}")
        self._steps[step.id] = step
        return step

    def get(self, step_id: str) -> Step:
        """按 id 取步骤，不存在则抛错 / Get a step by id; raise if missing."""
        if step_id not in self._steps:
            raise PlanError(f"unknown step id: {step_id}")
        return self._steps[step_id]

    def _validate_dependencies(self) -> None:
        """确保所有依赖 id 存在 / Ensure all dependency ids exist."""
        for step in self._steps.values():
            for dep in step.depends_on:
                if dep not in self._steps:
                    raise PlanError(f"step {step.id!r} depends on unknown step {dep!r}")

    def order(self) -> List[str]:
        """拓扑排序返回步骤 id 列表；有环则抛错。

        Kahn 算法，稳定排序（同层按插入顺序）。
        Topological sort returning step ids; raise on cycles. Kahn's algorithm,
        stable (same level in insertion order).
        """
        self._validate_dependencies()
        ids = list(self._steps.keys())
        indegree: Dict[str, int] = {i: 0 for i in ids}
        dependents: Dict[str, List[str]] = {i: [] for i in ids}
        for step_id in ids:
            for dep in self._steps[step_id].depends_on:
                indegree[step_id] += 1
                dependents[dep].append(step_id)

        queue = [i for i in ids if indegree[i] == 0]
        result: List[str] = []
        while queue:
            current = queue.pop(0)
            result.append(current)
            for dependent in dependents[current]:
                indegree[dependent] -= 1
                if indegree[dependent] == 0:
                    queue.append(dependent)

        if len(result) != len(ids):
            cyclic = [i for i in ids if i not in result]
            raise PlanError(f"cycle detected among steps: {cyclic}")
        return result

    def ready(self) -> List[str]:
        """返回当前可执行的步骤 id（依赖已完成、未完成）。

        Return ids of steps ready to run (dependencies done, not done yet).
        """
        result: List[str] = []
        for step_id in self.order():
            step = self._steps[step_id]
            if step.status == "done":
                continue
            if all(self._steps[dep].status == "done" for dep in step.depends_on):
                result.append(step_id)
        return result

    def complete(self, step_id: str) -> None:
        """标记步骤完成 / Mark a step done."""
        self.get(step_id).status = "done"

    def fail(self, step_id: str) -> bool:
        """标记步骤失败，返回是否还能重试。

        Mark a step failed; return whether it can still be retried.
        """
        step = self.get(step_id)
        if step.retries > 0:
            step.retries -= 1
            step.status = "pending"
            return True
        step.status = "failed"
        return False

    @property
    def is_complete(self) -> bool:
        """是否全部完成 / Whether all steps are done."""
        return all(s.status == "done" for s in self._steps.values())

    def to_dict(self) -> Dict[str, Any]:
        """整条规划转字典 / Convert the plan to a dict."""
        return {
            "goal": self.goal,
            "steps": [s.to_dict() for s in self._steps.values()],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Plan":
        """从字典构造 / Build from a dict."""
        plan = cls(goal=str(data.get("goal", "")))
        for raw in data.get("steps", []):
            plan.add(Step.from_dict(raw))
        return plan

    def write_json(self, path: str | Path) -> Path:
        """把规划写成 JSON 文件 / Write the plan to a JSON file."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return target

    @classmethod
    def read_json(cls, path: str | Path) -> "Plan":
        """从 JSON 文件读回规划 / Read a plan from a JSON file."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls.from_dict(data)
