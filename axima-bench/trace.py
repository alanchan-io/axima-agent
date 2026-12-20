# -*- coding: utf-8 -*-
"""可重放轨迹 / Replayable trace

记录每次模型与工具调用（含 token 数、耗时、是否通过），可序列化到磁盘并
从磁盘恢复，用于确定性回放与统计。纯标准库实现。
Records every model/tool call (token counts, elapsed time, pass status),
serializes to disk and restores from disk for deterministic replay and stats.
Standard library only.
"""
import json
import os
import time
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional


@dataclass
class CallRecord:
    """一次模型调用记录 / One model call record.

    Attributes:
        model: 模型名 / model name
        messages: 输入消息 / input messages
        response: 模型响应 / model response
        elapsed: 耗时（秒）/ elapsed seconds
        tokens_in: 输入 token 数 / input token count
        tokens_out: 输出 token 数 / output token count
        passed: 是否通过 / whether the call passed
        seq: 调用序号 / call sequence number
    """
    model: str
    messages: Any
    response: Any
    elapsed: float
    tokens_in: int
    tokens_out: int
    passed: bool = True
    seq: int = 0


@dataclass
class ToolRecord:
    """一次工具调用记录 / One tool call record.

    Attributes:
        tool: 工具名 / tool name
        args: 调用参数 / call arguments
        result: 返回结果 / returned result
        passed: 是否通过 / whether the call passed
        seq: 调用序号 / call sequence number
    """
    tool: str
    args: Any
    result: Any
    passed: bool = True
    seq: int = 0


class TraceRecorder:
    """可重放轨迹记录器 / Replayable trace recorder.

    采集模型调用与工具调用，支持保存、加载与统计回放。
    Collects model calls and tool calls; supports save, load and summary replay.
    """

    def __init__(self, name: str = ""):
        self.name = name
        self.calls: List[CallRecord] = []
        self.tools: List[ToolRecord] = []
        self.started_at: Optional[float] = None
        self.ended_at: Optional[float] = None
        self._running = False

    def start(self):
        """开始一次录制（清空旧数据）/ Begin a recording (clears old data).

        Returns:
            self，便于链式调用 / self for chaining
        """
        self.calls = []
        self.tools = []
        self.started_at = time.time()
        self.ended_at = None
        self._running = True
        return self

    def record_call(self, model: str, messages: Any, response: Any,
                    elapsed: float, tokens_in: int, tokens_out: int,
                    passed: Optional[bool] = None) -> CallRecord:
        """记录一次模型调用 / Record one model call.

        若未显式给出 passed，则按 response 是否为真值推断是否通过。
        If passed is not given, infer it from whether response is truthy.
        """
        if passed is None:
            passed = bool(response)
        rec = CallRecord(
            model=model,
            messages=messages,
            response=response,
            elapsed=float(elapsed),
            tokens_in=int(tokens_in),
            tokens_out=int(tokens_out),
            passed=bool(passed),
            seq=len(self.calls),
        )
        self.calls.append(rec)
        return rec

    def record_tool(self, tool: str, args: Any, result: Any,
                    passed: Optional[bool] = None) -> ToolRecord:
        """记录一次工具调用 / Record one tool call.

        若未显式给出 passed，则按 result 是否为真值推断是否通过。
        If passed is not given, infer it from whether result is truthy.
        """
        if passed is None:
            passed = bool(result)
        rec = ToolRecord(
            tool=tool,
            args=args,
            result=result,
            passed=bool(passed),
            seq=len(self.tools),
        )
        self.tools.append(rec)
        return rec

    def end(self):
        """结束录制 / End the recording.

        Returns:
            self，便于链式调用 / self for chaining
        """
        self.ended_at = time.time()
        self._running = False
        return self

    def replay_summary(self) -> Dict[str, Any]:
        """回放统计：调用数、token、平均耗时、工具调用次数等。

        Produce replay statistics: call count, tokens, average elapsed
        time, tool call count, and pass rates. Never divides by zero.
        """
        n = len(self.calls)
        total_in = sum(c.tokens_in for c in self.calls)
        total_out = sum(c.tokens_out for c in self.calls)
        total_tokens = total_in + total_out
        total_elapsed = sum(c.elapsed for c in self.calls)
        avg_elapsed = total_elapsed / n if n else 0.0
        passed_calls = sum(1 for c in self.calls if c.passed)
        passed_tools = sum(1 for t in self.tools if t.passed)
        duration = (self.ended_at - self.started_at) if (
            self.started_at is not None and self.ended_at is not None) else 0.0
        return {
            "name": self.name,
            "total_calls": n,
            "total_tokens": total_tokens,
            "tokens_in": total_in,
            "tokens_out": total_out,
            "total_elapsed": round(total_elapsed, 6),
            "avg_elapsed": round(avg_elapsed, 6),
            "tool_calls": len(self.tools),
            "passed_calls": passed_calls,
            "failed_calls": n - passed_calls,
            "passed_tools": passed_tools,
            "duration": round(duration, 6),
        }

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典 / Serialize to a dictionary."""
        return {
            "version": 1,
            "name": self.name,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "calls": [asdict(c) for c in self.calls],
            "tools": [asdict(t) for t in self.tools],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TraceRecorder":
        """从字典恢复 / Restore from a dictionary."""
        rec = cls(name=data.get("name", ""))
        rec.started_at = data.get("started_at")
        rec.ended_at = data.get("ended_at")
        rec.calls = [CallRecord(**c) for c in data.get("calls", [])]
        rec.tools = [ToolRecord(**t) for t in data.get("tools", [])]
        rec._running = rec.ended_at is None and rec.started_at is not None
        return rec

    def save(self, path: str) -> str:
        """保存到 JSON 文件 / Save to a JSON file.

        Returns:
            写入的文件路径 / the path written to
        """
        directory = os.path.dirname(os.path.abspath(path))
        if directory and not os.path.isdir(directory):
            os.makedirs(directory, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, ensure_ascii=False, default=str, indent=2)
        return path

    @classmethod
    def load(cls, path: str) -> "TraceRecorder":
        """从 JSON 文件加载 / Load from a JSON file.

        Returns:
            恢复的 TraceRecorder 实例 / a restored TraceRecorder instance
        """
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return cls.from_dict(data)


if __name__ == "__main__":
    t = TraceRecorder("demo")
    t.start()
    t.record_call("qwen3.5:4b", [{"role": "user", "content": "1+1?"}], "2",
                  elapsed=0.12, tokens_in=10, tokens_out=1)
    t.record_tool("search", {"q": "axima"}, "axima-bench")
    t.end()
    print(json.dumps(t.replay_summary(), ensure_ascii=False, indent=2))
