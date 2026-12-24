"""Agent harness 补强 / Harness augmentation for Axima agents.

补 `axima-agent-bench/eval_harness.py` 两个真实缺口：
1. CJK 感知 token 计数——中文按字、英文按词，纠正「每 4 字符 1 token」
   对中文的系统性低估；
2. 可验证评测结果——评测输出带 hash 承诺 + 语料指纹，独立可复算、篡改可检出。

纯标准库、零依赖。与 eval_harness 互补（可注入 token_counter）。

Augments the existing eval_harness with CJK-aware token counting and
verifiable evaluation receipts. Standard library only.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence

_WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z']*")
_NUM_RE = re.compile(r"\d+(?:\.\d+)?")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def count_tokens(text: str) -> int:
    """CJK 感知 token 计数 / CJK-aware token counting.

    规则（可复核）：CJK 每字 1 token；英文每词 1 token；数字串 1 token；
    其余非空白字符（标点等）每个 1 token；空白不单独计。
    """
    cjk = len(_CJK_RE.findall(text))
    words = len(_WORD_RE.findall(text))
    numbers = len(_NUM_RE.findall(text))
    # 标点：直接数「非字母数字、非 CJK、非空白」的字符，避免字符数/个术混淆
    punctuation = sum(
        1 for ch in text
        if not ch.isspace() and not ch.isalnum() and not _CJK_RE.match(ch)
    )
    return cjk + words + numbers + punctuation


def legacy_estimate_tokens(text: str) -> int:
    """旧估算（每 4 字符 1 token）/ Legacy estimate, for honest comparison."""
    return max(1, (len(text) + 3) // 4)


@dataclass
class CaseResult:
    """单用例结果 / One case result."""
    name: str
    passed: bool
    tokens_in: int
    tokens_out: int
    elapsed: float

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class VerifiableResult:
    """带凭证的评测结果 / Evaluation result with a receipt."""
    num_cases: int
    passed: int
    accuracy: float
    tokens_in: int
    tokens_out: int
    cases: List[CaseResult]
    corpus_fingerprint: str = ""
    commitment: str = ""

    def to_dict(self) -> dict:
        return {
            "num_cases": self.num_cases,
            "passed": self.passed,
            "accuracy": self.accuracy,
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "cases": [c.to_dict() for c in self.cases],
            "corpus_fingerprint": self.corpus_fingerprint,
            "commitment": self.commitment,
        }


def _result_commitment(result: VerifiableResult) -> str:
    """结果承诺：绑定全部指标与语料指纹 / Commitment binding all metrics."""
    return _sha256(_canonical({
        "num_cases": result.num_cases,
        "passed": result.passed,
        "accuracy": round(result.accuracy, 6),
        "tokens_in": result.tokens_in,
        "tokens_out": result.tokens_out,
        # elapsed 是运行耗时（非确定性），不纳入承诺，保证同输入可复算
        "cases": [
            {"name": c.name, "passed": c.passed,
             "tokens_in": c.tokens_in, "tokens_out": c.tokens_out}
            for c in result.cases
        ],
        "corpus_fingerprint": result.corpus_fingerprint,
    }))


def run_eval(
    cases: Sequence[tuple],
    candidate_fn: Callable[[Any], Any],
    corpus_fingerprint: str = "",
    token_counter: Optional[Callable[[str], int]] = None,
) -> VerifiableResult:
    """跑评测并生成可验证结果 / Run evaluation and produce a verifiable result.

    cases: [(name, input, expected_fn), ...]，与 eval_harness 的用例格式兼容。
    """
    counter = token_counter or count_tokens
    results: List[CaseResult] = []
    import time
    for name, case_input, expected_fn in cases:
        start = time.perf_counter()
        output = candidate_fn(case_input)
        elapsed = time.perf_counter() - start
        passed = bool(expected_fn(output))
        results.append(CaseResult(
            name=name,
            passed=passed,
            tokens_in=counter(str(case_input)),
            tokens_out=counter(str(output)),
            elapsed=round(elapsed, 6),
        ))
    n = len(results)
    passed = sum(1 for r in results if r.passed)
    result = VerifiableResult(
        num_cases=n,
        passed=passed,
        accuracy=round(passed / n, 6) if n else 0.0,
        tokens_in=sum(r.tokens_in for r in results),
        tokens_out=sum(r.tokens_out for r in results),
        cases=results,
        corpus_fingerprint=corpus_fingerprint,
    )
    result.commitment = _result_commitment(result)
    return result


def verify_result(result: VerifiableResult) -> bool:
    """独立复算验证结果未被篡改 / Verify a result has not been tampered with."""
    return _result_commitment(result) == result.commitment
