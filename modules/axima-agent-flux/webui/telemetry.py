# -*- coding: utf-8 -*-
"""Axima 可观测性 / Observability (otel-style)

对标 DSH telemetry/otel 的轻量 Python 版：
  - 双通道：批量事件通道（结构化事件）+ 字节上限日志通道（追加日志）
  - 脱敏：URL/KEY/token 自动打码，绝不记录密钥
  - 环境快照：shell / sandbox / 平台 / Python 版本
  - 统一尺：token 计数复用 token_counter

纯标准库，零依赖。本地优先，绝不上传。
"""
import json
import os
import platform
import re
import threading
import time

# 脱敏规则 / redaction rules
_SENSITIVE_PATTERNS = [
    (re.compile(r"sk-[A-Za-z0-9_-]{8,}"), "[REDACTED_KEY]"),   # API key
    (re.compile(r"(?i)(api[_-]?key|token|password|secret)\s*[:=]\s*['\"]?([^\s'\",}]+)"), r"\1=[REDACTED]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._-]+"), r"\1[REDACTED]"),
]


def redact(text):
    """脱敏：把密钥/token 打码（递归处理 dict/list/str）。"""
    if isinstance(text, dict):
        return {k: redact(v) for k, v in text.items()}
    if isinstance(text, (list, tuple)):
        return [redact(v) for v in text]
    if not isinstance(text, str):
        return text
    out = text
    for pat, repl in _SENSITIVE_PATTERNS:
        out = pat.sub(repl, out)
    return out


def environment_snapshot():
    """环境快照：只读事实，不含敏感信息。"""
    return {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "shell": os.environ.get("SHELL", ""),
        "sandbox": os.environ.get("AXIMA_SANDBOX", "none"),
        "backend": os.environ.get("AXIMA_BACKEND", "unknown"),
        "ts": time.time(),
    }


class Telemetry:
    """遥测收集器：批量事件 + 字节上限日志，双通道独立。"""

    def __init__(self, log_path=None, max_bytes=1_000_000, batch_size=50):
        self.log_path = log_path
        self.max_bytes = max_bytes
        self.batch_size = batch_size
        self.events = []          # 批量事件通道
        self._lock = threading.RLock()
        self._flushed = False

    def event(self, kind, payload=None):
        """记录一个结构化事件（自动脱敏）。"""
        ev = {"kind": kind, "payload": redact(payload or {}), "ts": time.time()}
        with self._lock:
            self.events.append(ev)
            if len(self.events) >= self.batch_size:
                self.flush()
        return ev

    def flush(self):
        """把批量事件写入日志通道（带字节上限）。"""
        with self._lock:
            if not self.events or not self.log_path:
                self.events.clear()
                return
            lines = [json.dumps(e, ensure_ascii=False) for e in self.events]
            self.events.clear()
            try:
                existing = ""
                if os.path.exists(self.log_path):
                    with open(self.log_path, "r", encoding="utf-8") as f:
                        existing = f.read()
                combined = existing + "\n".join(lines) + "\n"
                # 字节上限：超限时保留尾部（最新事件优先）
                if len(combined.encode("utf-8")) > self.max_bytes:
                    combined = combined.encode("utf-8")[-self.max_bytes:].decode("utf-8", "ignore")
                    # 截到完整行 / cut to a complete line
                    idx = combined.find("\n")
                    combined = combined[idx + 1:] if idx >= 0 else combined
                with open(self.log_path, "w", encoding="utf-8") as f:
                    f.write(combined)
            except OSError:
                pass  # 遥测失败不影响主流程

    def status(self):
        """返回遥测状态（供 UI 展示 / 调试）。"""
        with self._lock:
            return {
                "buffered_events": len(self.events),
                "log_path": self.log_path,
                "max_bytes": self.max_bytes,
                "environment": environment_snapshot(),
            }


if __name__ == "__main__":
    import tempfile
    # 脱敏
    assert "[REDACTED_KEY]" in redact("key=sk-abcdefgh12345678")
    assert "[REDACTED]" in redact("api_key: secret123")
    assert redact({"k": "sk-abcdefgh123"})["k"] == "[REDACTED_KEY]"
    print("[OK] 脱敏规则")
    # 环境快照
    env = environment_snapshot()
    assert "platform" in env and "python" in env
    print("[OK] 环境快照")
    # 双通道 + 字节上限
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "telemetry.jsonl")
        t = Telemetry(log_path=p, max_bytes=400, batch_size=2)
        t.event("model.call", {"model": "m", "tokens": 10})
        t.event("tool.call", {"tool": "read_file", "key": "sk-abcdefgh123"})
        assert os.path.exists(p), "batch flush 应写入日志"
        text = open(p, encoding="utf-8").read()
        assert "[REDACTED_KEY]" in text and "sk-abcdefgh123" not in text
        print("[OK] 批量事件 + 脱敏落盘")
        # 字节上限：再写多条，文件不应超过上限
        for i in range(20):
            t.event("loop", {"i": i, "pad": "x" * 50})
        t.flush()
        assert os.path.getsize(p) <= 500, "字节上限生效"
        print("[OK] 字节上限")
    print("\n全部遥测自检通过 / All telemetry self-tests passed")
