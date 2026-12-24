<div align="center"><img src="https://raw.githubusercontent.com/alanchan-io/Axima/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent-harness · Harness 补强

补现有 `eval_harness.py` 两个真实缺口：CJK 感知 token 计数 + 可验证评测结果。

## 这是什么 / What is it

**中文**：检查发现 `axima-agent/axima-bench/eval_harness.py` 有两个真实缺口：① token 用「每 4 字符 ≈ 1 token」粗估，对中文系统性低估（「中文分词与上下文压缩技术」12 字只算 3 token）；② 评测结果 `compare()` 输出一个 dict，无 hash 承诺、无语料指纹，不可独立复算。本模块补上：CJK 感知计数（中文按字、英文按词、数字/标点分开）+ 可验证评测结果（hash 承诺绑定全部指标与语料指纹，篡改可检出）。纯标准库，可注入 `eval_harness` 的 `token_counter`。

**English**: Augments the existing eval_harness with two real gaps: CJK-aware token counting (Chinese by character, English by word) and verifiable evaluation results (hash commitment binding all metrics + corpus fingerprint, tamper-detectable). Can be injected as `token_counter` into eval_harness. Standard library only.

## 如何使用 / How to use

**中文**：

```python
from harness import count_tokens, run_eval, verify_result

print(count_tokens("中文分词 hello world"))  # 6（4 中文 + 2 英文词）

cases = [("压缩", "Axima 可验证压缩", lambda o: "压缩" in str(o))]
result = run_eval(cases, lambda x: str(x), corpus_fingerprint="fp-1")
assert verify_result(result)
print(result.commitment)
```

**English**: `count_tokens()` counts CJK-aware; `run_eval()` produces a `VerifiableResult` with a commitment; `verify_result()` recomputes to detect tampering.

## 真正能在 Agent 上使用 / Callable by real Agents

**中文**：已接入真实宿主（集成测试实测通过）：`axima-cli` 的 `harness-tokens` / `harness-eval` 命令（`discover()` 自动加载）、`axima-mcp` 的 `harness_tokens` / `harness_eval` 工具（标准 `tools/call`）。

**English**: Integrated with `axima-cli` and `axima-mcp`, verified by `test_integration.py`.

## 能力与边界 / Scope and limits

**中文（诚实）**：token 计数系「确定性近似规则」（中文 1 字 1 token、英文 1 词 1 token），唔系真实 tokenizer（BPE 等）；价值系纠正旧法对中文嘅系统性低估、可复现、可注入。凭证保证「结果没被篡改」，唔保证「评测设计本身合理」。

**English (honest)**: Token counting is a deterministic approximation (not a real BPE tokenizer); value is correcting the legacy Chinese underestimate, reproducibility and injectability. The receipt guarantees result integrity, not evaluation-design validity.

## 单独使用 / Standalone use

**中文**：克隆即可用，零第三方依赖。运行 `python test_harness.py` 与 `python test_integration.py`。

**English**: Clone and use with zero dependencies. Run both test files.

## 与其他 Axima 技术的关系 / Relation

补 `axima-agent-bench/eval_harness.py` 嘅缺口，与 `axima-benchmark`（测量）、`axima-proof`（凭证）、`axima-corpus`（语料）技术同源。系列总览见 https://github.com/alanchan-io/Axima

## 免费 / Free

Axima 全系列完全免费 / The entire Axima series is free. 纯标准库、零依赖。

## 许可 / License

MIT © 2026 alanchan-io
