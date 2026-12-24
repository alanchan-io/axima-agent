"""在线评估与质量门禁 / Online evaluation and quality gates.

对 Agent 输出做运行时质量检查（区别于 ``axima-agent-bench`` 的离线评测）。
规则是纯函数，不执行代码、无副作用，返回结构化的 ``EvalResult``。
Run runtime quality checks on agent output (vs ``axima-agent-bench``'s offline
evaluation). Rules are pure functions with no code execution or side effects,
returning structured ``EvalResult``.

标准库实现，零重依赖 / Standard library only, no heavy deps.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, List, Optional

Rule = Callable[[str], Optional[str]]


@dataclass
class EvalResult:
    """一次评估的结果 / Result of one evaluation.

    ``passed`` 为是否全部规则通过；``issues`` 是失败规则的消息列表。
    ``passed`` is whether all rules passed; ``issues`` lists failing messages.
    """

    passed: bool
    issues: List[str] = field(default_factory=list)
    score: float = 1.0

    def to_dict(self) -> Dict[str, Any]:
        """转为可 JSON 序列化的字典 / Convert to a JSON-serializable dict."""
        return asdict(self)


class QualityGate:
    """一组质量规则 / A set of quality rules.

    每条规则接收输出字符串，返回 ``None``（通过）或错误消息（失败）。
    Each rule takes the output string and returns ``None`` (pass) or an
    error message (fail).
    """

    def __init__(self, name: str = "") -> None:
        self.name = name
        self._rules: List[tuple[str, Rule]] = []

    def add(self, rule: Rule, label: str = "") -> "QualityGate":
        """添加规则 / Add a rule."""
        self._rules.append((label or getattr(rule, "__name__", "rule"), rule))
        return self

    @property
    def rule_count(self) -> int:
        """规则数量 / Number of rules."""
        return len(self._rules)

    def evaluate(self, output: str) -> EvalResult:
        """运行所有规则 / Run all rules."""
        issues: List[str] = []
        for label, rule in self._rules:
            problem = rule(output)
            if problem:
                issues.append(f"{label}: {problem}")
        total = len(self._rules)
        passed = not issues
        score = (total - len(issues)) / total if total else 1.0
        return EvalResult(passed=passed, issues=issues, score=score)


def min_length(n: int) -> Rule:
    """输出至少 n 个字符 / Output must have at least n characters."""
    def rule(text: str) -> Optional[str]:
        if len(text) < n:
            return f"too short ({len(text)} < {n})"
        return None
    rule.__name__ = f"min_length({n})"
    return rule


def max_length(n: int) -> Rule:
    """输出至多 n 个字符 / Output must have at most n characters."""
    def rule(text: str) -> Optional[str]:
        if len(text) > n:
            return f"too long ({len(text)} > {n})"
        return None
    rule.__name__ = f"max_length({n})"
    return rule


def must_contain(*terms: str) -> Rule:
    """必须包含所有给定词 / Must contain all given terms."""
    def rule(text: str) -> Optional[str]:
        missing = [t for t in terms if t not in text]
        if missing:
            return f"missing terms: {missing}"
        return None
    rule.__name__ = "must_contain"
    return rule


def must_not_contain(*terms: str) -> Rule:
    """不得包含任何给定词 / Must not contain any given term."""
    def rule(text: str) -> Optional[str]:
        found = [t for t in terms if t in text]
        if found:
            return f"forbidden terms: {found}"
        return None
    rule.__name__ = "must_not_contain"
    return rule


def valid_json() -> Rule:
    """输出必须是合法 JSON / Output must be valid JSON."""
    def rule(text: str) -> Optional[str]:
        try:
            json.loads(text)
        except (ValueError, TypeError) as exc:
            return f"invalid JSON: {exc}"
        return None
    rule.__name__ = "valid_json"
    return rule


def non_empty() -> Rule:
    """输出不能为空（去空白后）/ Output must not be blank."""
    def rule(text: str) -> Optional[str]:
        if not text.strip():
            return "empty output"
        return None
    rule.__name__ = "non_empty"
    return rule
