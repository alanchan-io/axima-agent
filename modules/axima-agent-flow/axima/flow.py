"""工作流编排与状态持久化 / Workflow orchestration and state persistence.

按顺序执行步骤（顺序可由 ``axima-agent-plan`` 的拓扑排序给出），
保存检查点，支持断点续跑。步骤状态为 ``pending`` / ``running`` /
``done`` / ``failed``。

Execute steps in order (e.g. from ``axima-agent-plan`` topological order),
save checkpoints, and resume from them. Step states are pending/running/
done/failed.

标准库实现，零重依赖 / Standard library only, no heavy deps.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


class FlowError(RuntimeError):
    """工作流错误（未知步骤、状态非法等）/ Flow error (unknown step, bad state, ...)."""


@dataclass
class StepState:
    """单步执行状态 / Execution state of a single step."""

    id: str
    status: str = "pending"
    attempts: int = 0
    last_error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """转为可 JSON 序列化的字典 / Convert to a JSON-serializable dict."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StepState":
        """从字典构造 / Build from a dict."""
        return cls(
            id=str(data["id"]),
            status=str(data.get("status", "pending")),
            attempts=int(data.get("attempts", 0)),
            last_error=data.get("last_error"),
        )


class Flow:
    """一个可恢复的工作流 / A resumable workflow.

    ``steps`` 为步骤 id 列表（执行顺序）。``handler`` 签名为
    ``(step_id) -> None``，抛异常表示失败。
    ``steps`` is the ordered list of step ids. ``handler`` has signature
    ``(step_id) -> None``; raising means failure.
    """

    def __init__(self, name: str, steps: List[str]) -> None:
        self.name = name
        self._states: Dict[str, StepState] = {step_id: StepState(step_id) for step_id in steps}

    @property
    def steps(self) -> List[str]:
        """步骤 id 列表（插入顺序）/ Step ids (insertion order)."""
        return list(self._states.keys())

    def state(self, step_id: str) -> StepState:
        """取某步状态 / Get a step's state."""
        if step_id not in self._states:
            raise FlowError(f"unknown step: {step_id}")
        return self._states[step_id]

    def run(
        self,
        handler: Callable[[str], None],
        resume: bool = True,
    ) -> bool:
        """执行工作流；返回是否全部成功。

        ``resume=True`` 时跳过已完成步骤（断点续跑）。某步失败则停止，
        状态标为 ``failed``，下次 ``run`` 可从失败处继续。
        Run the workflow; return whether all steps succeeded. With
        ``resume=True``, done steps are skipped. On failure, stop and mark
        the step failed; a later ``run`` can continue from there.
        """
        for step_id, state in self._states.items():
            if resume and state.status == "done":
                continue
            state.status = "running"
            state.attempts += 1
            try:
                handler(step_id)
            except Exception as exc:  # noqa: BLE001 - surface as state, not crash
                state.status = "failed"
                state.last_error = str(exc)
                return False
            state.status = "done"
            state.last_error = None
        return True

    @property
    def complete(self) -> bool:
        """是否全部完成 / Whether all steps are done."""
        return all(s.status == "done" for s in self._states.values())

    @property
    def failed_step(self) -> Optional[str]:
        """第一个失败的步骤 id / First failed step id, if any."""
        for step_id, state in self._states.items():
            if state.status == "failed":
                return step_id
        return None

    def to_dict(self) -> Dict[str, Any]:
        """整条工作流转字典 / Convert the workflow to a dict."""
        return {
            "name": self.name,
            "steps": [self._states[s].to_dict() for s in self._states],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Flow":
        """从字典构造 / Build from a dict."""
        flow = cls(name=str(data.get("name", "")), steps=[])
        for raw in data.get("steps", []):
            state = StepState.from_dict(raw)
            flow._states[state.id] = state
        return flow

    def save_checkpoint(self, path: str | Path) -> Path:
        """保存检查点 / Save a checkpoint."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return target

    @classmethod
    def load_checkpoint(cls, path: str | Path) -> "Flow":
        """从检查点恢复 / Load from a checkpoint."""
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
