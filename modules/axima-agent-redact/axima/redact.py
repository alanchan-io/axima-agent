"""确定性脱敏 / Deterministic redaction for Agent→LLM data.

Agent 把日志、代码、配置送给 LLM 之前，先脱敏密钥、token、个人信息。
完全确定性（同样输入得同样输出）、可逆映射可选、可验证（能列出脱敏了什么）。
纯标准库，无第三方依赖。

Redact secrets / tokens / PII before an Agent sends data to an LLM. Fully
deterministic, optional reversible map, and verifiable (reports what changed).
Standard library only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

# 规则：名称 + 正则 + 占位符 / name + regex + placeholder
_RULES: List[Tuple[str, re.Pattern, str]] = [
    ("OPENAI_KEY", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"), "[REDACTED_OPENAI_KEY]"),
    ("AWS_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    ("GITHUB_TOKEN", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    ("PRIVATE_KEY", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S), "[REDACTED_PRIVATE_KEY]"),
    ("BEARER", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{10,}\b"), "Bearer [REDACTED]"),
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    ("PHONE", re.compile(r"\b1[3-9]\d{9}\b"), "[REDACTED_PHONE]"),
    ("IPV4", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[REDACTED_IP]"),
]


@dataclass
class RedactionReport:
    """脱敏报告 / Redaction report."""

    counts: Dict[str, int] = field(default_factory=dict)
    total: int = 0

    def to_dict(self) -> dict:
        """转为字典 / Convert to a dict."""
        return {"counts": dict(self.counts), "total": self.total}


def redact(text: str, reversible: bool = False) -> Tuple[str, RedactionReport]:
    """脱敏文本，返回（脱敏后文本, 报告）。

    reversible=True 时占位符带序号（如 [REDACTED_EMAIL#1]），配合
    ``restore()`` 可还原；默认不可逆、占位符固定。
    """
    report = RedactionReport()
    output = text
    for name, pattern, placeholder in _RULES:
        matches = list(pattern.finditer(output))
        if not matches:
            continue
        report.counts[name] = len(matches)
        report.total += len(matches)
        # 从后往前替换，避免下标偏移；reversible 时按出现顺序编号
        for idx, match in reversed(list(enumerate(matches, 1))):
            token = f"{placeholder[:-1]}#{idx}]" if reversible else placeholder
            output = output[: match.start()] + token + output[match.end() :]
    return output, report


def restore(text: str, original_text: str) -> str:
    """把带序号的占位符还原为原文（需传入原始文本）。

    Restore numbered placeholders using the original text. This is a simple
    sequential restore: it re-derives the originals by running redact with
    reversible=True on ``original_text`` and mapping tokens back.
    """
    # 为每条规则生成 编号占位符 -> 原始命中 的映射
    restored = text
    for name, pattern, placeholder in _RULES:
        originals = [m.group(0) for m in pattern.finditer(original_text)]
        for idx, original in enumerate(originals, 1):
            token = f"{placeholder[:-1]}#{idx}]"
            if token in restored:
                restored = restored.replace(token, original)
    return restored


def verify(text: str, expected_counts: Dict[str, int]) -> bool:
    """验证脱敏结果符合预期数量 / Verify expected redaction counts."""
    _, report = redact(text)
    return report.counts == expected_counts
