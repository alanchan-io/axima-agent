"""Agent 执行轨迹记录 / Agent execution trace.

记录 LLM 调用、工具调用、token 用量与耗时，导出 JSONL 供
``axima-agent-bench``（评测）与 ``axima-agent-evolve``（从成功轨迹沉淀 skill）消费。

Log LLM calls, tool calls, token usage and timing, export to JSONL for
``axima-agent-bench`` (evaluation) and ``axima-agent-evolve`` (skill extraction).

标准库实现，零重依赖 / Standard library only, no heavy deps.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional


@dataclass
class TraceEvent:
    """单条轨迹事件 / A single trace event.

    ``kind`` 为 ``"llm"`` 或 ``"tool"``，其余字段按类型可选。
    ``kind`` is ``"llm"`` or ``"tool"``; other fields are optional by kind.
    """

    kind: str
    name: str
    started_at: float
    duration_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    success: bool = True
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转为可 JSON 序列化的字典 / Convert to a JSON-serializable dict."""
        return asdict(self)


class Trace:
    """一条完整执行轨迹 / A complete execution trace.

    事件按记录顺序保存。``record_llm`` / ``record_tool`` 是便捷入口，
    也支持直接 ``add`` 一个 ``TraceEvent``。
    Events are kept in insertion order. ``record_llm`` / ``record_tool`` are
    convenience entry points; ``add`` accepts a full ``TraceEvent`` as well.
    """

    def __init__(self, session_id: str = "") -> None:
        self.session_id = session_id
        self.events: List[TraceEvent] = []

    def add(self, event: TraceEvent) -> TraceEvent:
        """追加一条事件 / Append an event."""
        self.events.append(event)
        return event

    def record_llm(
        self,
        name: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        duration_ms: float = 0.0,
        success: bool = True,
        error: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> TraceEvent:
        """记录一次 LLM 调用 / Record an LLM call."""
        return self.add(
            TraceEvent(
                kind="llm",
                name=name,
                started_at=time.time(),
                duration_ms=duration_ms,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                success=success,
                error=error,
                metadata=metadata or {},
            )
        )

    def record_tool(
        self,
        name: str,
        duration_ms: float = 0.0,
        success: bool = True,
        error: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> TraceEvent:
        """记录一次工具调用 / Record a tool call."""
        return self.add(
            TraceEvent(
                kind="tool",
                name=name,
                started_at=time.time(),
                duration_ms=duration_ms,
                success=success,
                error=error,
                metadata=metadata or {},
            )
        )

    @property
    def total_tokens(self) -> int:
        """总 token 数（输入 + 输出）/ Total tokens (input + output)."""
        return sum(e.input_tokens + e.output_tokens for e in self.events if e.kind == "llm")

    @property
    def total_duration_ms(self) -> float:
        """总耗时 / Total duration across all events."""
        return sum(e.duration_ms for e in self.events)

    @property
    def success(self) -> bool:
        """全部事件是否都成功 / Whether every event succeeded."""
        return all(e.success for e in self.events)

    def to_dict(self) -> Dict[str, Any]:
        """整条轨迹转字典 / Convert the whole trace to a dict."""
        return {
            "session_id": self.session_id,
            "events": [e.to_dict() for e in self.events],
            "total_tokens": self.total_tokens,
            "total_duration_ms": self.total_duration_ms,
            "success": self.success,
        }

    def iter_jsonl(self) -> Iterator[str]:
        """逐行生成 JSONL（每行一条事件）/ Yield JSONL lines (one event per line)."""
        for event in self.events:
            yield json.dumps(event.to_dict(), ensure_ascii=False)

    def write_jsonl(self, path: str | Path) -> Path:
        """把轨迹写成 JSONL 文件 / Write the trace to a JSONL file."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8") as handle:
            for line in self.iter_jsonl():
                handle.write(line + "\n")
        return target


def read_jsonl(path: str | Path) -> List[TraceEvent]:
    """从 JSONL 文件读回事件 / Read events back from a JSONL file."""
    events: List[TraceEvent] = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                events.append(TraceEvent(**json.loads(line)))
    return events


class Timer:
    """上下文计时器 / Context manager for timing.

    用法 / Usage::

        with Timer() as t:
            do_work()
        trace.record_tool("do_work", duration_ms=t.elapsed_ms)
    """

    def __init__(self) -> None:
        self._start = 0.0
        self.elapsed_ms = 0.0

    def __enter__(self) -> "Timer":
        self._start = time.perf_counter()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.elapsed_ms = (time.perf_counter() - self._start) * 1000.0
