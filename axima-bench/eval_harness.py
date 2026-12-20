# -*- coding: utf-8 -*-
"""评测基准 / Evaluation harness

建立固定的真实考题集合（代码理解、压缩质量、工具调用等），用可注入的
candidate_fn 比较 baseline 与 candidate 的 token 节省、正确率与耗时。
标准库实现，不依赖真实模型。
A fixed set of realistic cases (code comprehension, compression quality,
tool calling, ...) with injectable candidate functions. Compares baseline
vs candidate on token savings, accuracy and latency. Standard library only.
"""
import time
from dataclasses import dataclass, asdict
from typing import Any, Callable, Dict, List, Optional


def estimate_tokens(text: Any) -> int:
    """粗略估算 token 数 / Roughly estimate token count.

    按每 4 个字符约 1 个 token 估算（无 tokenizer 依赖）。
    Approximates 1 token per 4 characters (no tokenizer dependency).
    """
    s = str(text)
    return max(1, (len(s) + 3) // 4)


@dataclass
class EvalCase:
    """一道考题 / One evaluation case.

    Attributes:
        name: 用例名 / case name
        input: 输入 / input payload
        expected_fn: 判定输出是否正确的函数 / predicate for the output
    """
    name: str
    input: Any
    expected_fn: Callable[[Any], bool]


@dataclass
class CaseResult:
    """单个用例的执行结果 / Execution result of one case."""
    name: str
    passed: bool
    elapsed: float
    tokens_in: int
    tokens_out: int
    output: Any


class EvalHarness:
    """评测基准 / Evaluation harness.

    通过 add_case 建立考题，run 执行候选函数，compare 对比两个函数。
    Build cases with add_case, execute a candidate with run, compare two
    functions with compare.
    """

    def __init__(self, token_counter: Optional[Callable[[Any], int]] = None,
                 with_defaults: bool = True):
        self.token_counter = token_counter or estimate_tokens
        self.cases: List[EvalCase] = []
        if with_defaults:
            for case in self.build_default_cases():
                self.add_case(case.name, case.input, case.expected_fn)

    def add_case(self, name: str, input: Any,
                 expected_fn: Callable[[Any], bool]) -> "EvalHarness":
        """添加考题 / Add a case. Returns self for chaining."""
        self.cases.append(EvalCase(name=name, input=input, expected_fn=expected_fn))
        return self

    @staticmethod
    def build_default_cases() -> List[EvalCase]:
        """构造固定真实考题集合 / Build the fixed realistic case set.

        - 代码理解：输出需包含正确答案 5 / code comprehension, answer 5
        - 压缩质量：输出需保留关键信息且更短 / compression keeps key info, shorter
        - 工具调用：输出需以 tool: 开头 / tool call starts with tool:
        """
        long_text = (
            "Axima 是一套用户技术系列，确立于 2026-12-21。"
            "Axima Flux 负责上下文压缩新术、工具输出蒸馏、前缀缓存对齐、分层记忆。"
            "Axima Map 负责 AST 索引与混合检索。"
            "Axima Guard 负责 Shadow Git 检查点与沙盒执行。"
            "Axima Bench 负责可重放轨迹与评测基准。"
            "Axima Agent 整合上述模块。"
        )

        def compression_ok(out: Any) -> bool:
            s = str(out)
            return "Axima" in s and len(s) < len(long_text)

        return [
            EvalCase(
                name="code_comprehension",
                input="What is len('axima')? Answer with a number.",
                expected_fn=lambda out: "5" in str(out),
            ),
            EvalCase(
                name="compression_quality",
                input=long_text,
                expected_fn=compression_ok,
            ),
            EvalCase(
                name="tool_call",
                input="search for axima in the repo",
                expected_fn=lambda out: str(out).startswith("tool:"),
            ),
        ]

    def _invoke(self, fn: Callable[[Any], Any], case_input: Any):
        """执行函数并返回 (输出, 输入 token, 输出 token, 耗时)。

        Execute fn and return (output, tokens_in, tokens_out, elapsed).
        If fn returns a dict with an 'output' key, explicit token fields
        ('tokens_in'/'tokens_out') override the estimates.
        """
        tokens_in = self.token_counter(case_input)
        start = time.perf_counter()
        raw = fn(case_input)
        elapsed = time.perf_counter() - start
        if isinstance(raw, dict) and "output" in raw:
            output = raw["output"]
            tokens_in = int(raw.get("tokens_in", tokens_in))
            tokens_out = int(raw.get("tokens_out", self.token_counter(output)))
        else:
            output = raw
            tokens_out = self.token_counter(output)
        return output, tokens_in, tokens_out, elapsed

    def run(self, candidate_fn: Callable[[Any], Any]) -> List[CaseResult]:
        """在全部考题上运行候选函数 / Run a candidate over all cases.

        Returns:
            每题的 CaseResult 列表 / a list of CaseResult
        """
        results: List[CaseResult] = []
        for case in self.cases:
            output, t_in, t_out, elapsed = self._invoke(candidate_fn, case.input)
            try:
                passed = bool(case.expected_fn(output))
            except Exception:
                passed = False
            results.append(CaseResult(
                name=case.name,
                passed=passed,
                elapsed=elapsed,
                tokens_in=t_in,
                tokens_out=t_out,
                output=output,
            ))
        return results

    @staticmethod
    def _stats(results: List[CaseResult]) -> Dict[str, Any]:
        """汇总一组结果 / Aggregate a list of results."""
        n = len(results)
        passed = sum(1 for r in results if r.passed)
        t_in = sum(r.tokens_in for r in results)
        t_out = sum(r.tokens_out for r in results)
        elapsed = sum(r.elapsed for r in results)
        return {
            "total_cases": n,
            "passed": passed,
            "accuracy": round(passed / n, 4) if n else 0.0,
            "total_tokens": t_in + t_out,
            "tokens_in": t_in,
            "tokens_out": t_out,
            "total_elapsed": round(elapsed, 6),
            "avg_elapsed": round(elapsed / n, 6) if n else 0.0,
        }

    def compare(self, baseline_fn: Callable[[Any], Any],
                candidate_fn: Callable[[Any], Any]) -> Dict[str, Any]:
        """对比 baseline 与 candidate / Compare baseline against candidate.

        Returns:
            包含 baseline、candidate 统计与 token 节省、正确率差、耗时差的字典。
            A dict with baseline/candidate stats plus token savings,
            accuracy delta and elapsed delta.
        """
        base = self.run(baseline_fn)
        cand = self.run(candidate_fn)
        base_stats = self._stats(base)
        cand_stats = self._stats(cand)

        base_tokens = base_stats["total_tokens"]
        cand_tokens = cand_stats["total_tokens"]
        saved = base_tokens - cand_tokens
        saved_pct = round(saved / base_tokens, 4) if base_tokens else 0.0

        return {
            "num_cases": len(self.cases),
            "baseline": base_stats,
            "candidate": cand_stats,
            "summary": {
                "token_savings": saved,
                "token_savings_pct": saved_pct,
                "accuracy_delta": round(
                    cand_stats["accuracy"] - base_stats["accuracy"], 4),
                "elapsed_delta": round(
                    cand_stats["total_elapsed"] - base_stats["total_elapsed"], 6),
            },
            "details": {
                "baseline": [asdict(r) for r in base],
                "candidate": [asdict(r) for r in cand],
            },
        }


if __name__ == "__main__":
    harness = EvalHarness()
    # baseline：原样返回输入（不压缩）/ baseline echoes input (no compression)
    baseline = lambda x: x
    # candidate：按用例给出精简答案 / candidate gives concise answers
    def candidate(x):
        s = str(x)
        if "len('axima')" in s:
            return "5"
        if "tool:" in s or "search" in s:
            return "tool:search"
        return "Axima Flux 负责上下文压缩。"
    result = harness.compare(baseline, candidate)
    print("cases:", result["num_cases"])
    print("baseline:", result["baseline"])
    print("candidate:", result["candidate"])
    print("summary:", result["summary"])
